"""SENTRY_SEND_PII gates user data that the server attaches to spans by hand.

`data_collection` only filters what Sentry's integrations collect, so tool arguments,
SPL and request/response bodies set via span attributes must be gated in our code (#413).
"""

from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from mcp_server_for_splunk.core.sentry import decorators
from mcp_server_for_splunk.core.sentry.mcp_middleware import SentryMCPMiddleware
from mcp_server_for_splunk.core.sentry.spans import set_span_payload

PAYLOAD_KEYS = {
    "mcp.tool.arguments",
    "mcp.prompt.arguments",
    "request.body",
    "request.full_params",
    "response.body",
    "response.content_preview",
    "splunk.query_preview",
}

SPL = "search index=main user=alice@example.com"


class FakeSpan:
    def __init__(self):
        self.attrs: dict = {}
        self.status = None

    def set_attribute(self, key, value):
        self.attrs[key] = value


@pytest.fixture
def span(monkeypatch):
    fake = FakeSpan()

    @contextmanager
    def fake_start_span(*args, **kwargs):
        yield fake

    pytest.importorskip("sentry_sdk")
    monkeypatch.setattr(decorators, "is_sentry_initialized", lambda: True)
    monkeypatch.setattr(decorators, "start_span", fake_start_span)
    return fake


@pytest.fixture(params=[False, True], ids=["pii_off", "pii_on"])
def send_pii(request, monkeypatch):
    monkeypatch.setenv("SENTRY_SEND_PII", "true" if request.param else "false")
    return request.param


def test_set_span_payload_follows_flag(send_pii):
    span = FakeSpan()
    set_span_payload(span, "request.body", '{"query": "x"}')
    assert ("request.body" in span.attrs) is send_pii


def test_send_pii_unset_means_off(monkeypatch):
    monkeypatch.delenv("SENTRY_SEND_PII", raising=False)
    span = FakeSpan()
    set_span_payload(span, "request.body", "x")
    assert span.attrs == {}


async def test_tool_decorator_gates_arguments(span, send_pii):
    @decorators.trace_mcp_tool("run_splunk_search")
    async def tool(query: str):
        return {"results": []}

    await tool(query=SPL)

    assert span.attrs["mcp.tool.name"] == "run_splunk_search"
    assert span.attrs["mcp.tool.status"] == "success"
    assert ("mcp.tool.arguments" in span.attrs) is send_pii


async def test_splunk_decorator_gates_query_preview(span, send_pii):
    @decorators.trace_splunk_operation("oneshot_search")
    async def run(query: str):
        return {"results": [1, 2]}

    await run(query=SPL)

    assert span.attrs["splunk.query_length"] == len(SPL)
    assert span.attrs["splunk.result_count"] == 2
    assert ("splunk.query_preview" in span.attrs) is send_pii


def test_middleware_gates_request_payloads(send_pii):
    span = FakeSpan()
    context = SimpleNamespace(
        method="tools/call",
        params={"name": "run_splunk_search", "arguments": {"query": SPL}},
    )

    SentryMCPMiddleware()._set_method_specific_data(span, context)

    assert span.attrs["mcp.tool.name"] == "run_splunk_search"
    assert "request.params_summary" in span.attrs
    for key in ("mcp.tool.arguments", "request.body", "request.full_params"):
        assert (key in span.attrs) is send_pii, key


def test_middleware_gates_prompt_arguments(send_pii):
    span = FakeSpan()
    context = SimpleNamespace(
        method="prompts/get",
        params={"name": "triage", "arguments": {"user": "alice@example.com"}},
    )

    SentryMCPMiddleware()._set_method_specific_data(span, context)

    assert span.attrs["mcp.prompt.name"] == "triage"
    assert ("mcp.prompt.arguments" in span.attrs) is send_pii
    assert ("request.body" in span.attrs) is send_pii


@pytest.mark.parametrize(
    "result",
    [
        {"content": [{"type": "text", "text": "alice@example.com logged in"}]},
        {"content": "alice@example.com logged in"},
        ["alice@example.com"],
        "alice@example.com",
        None,
    ],
    ids=["content_list", "content_str", "list", "str", "none"],
)
def test_middleware_gates_response_payloads(send_pii, result):
    span = FakeSpan()

    SentryMCPMiddleware()._set_result_metadata(span, result)

    assert "mcp.result.type" in span.attrs
    if not send_pii:
        assert PAYLOAD_KEYS.isdisjoint(span.attrs), sorted(PAYLOAD_KEYS & span.attrs.keys())
    else:
        assert "response.body" in span.attrs
