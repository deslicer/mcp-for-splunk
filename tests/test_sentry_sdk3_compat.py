"""Compatibility checks for the sentry-sdk 3 migration."""

from __future__ import annotations

import pytest


@pytest.fixture
def sentry_dsn(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://public@127.0.0.1/1")
    monkeypatch.setenv("SENTRY_TRACES_SAMPLE_RATE", "1.0")
    monkeypatch.setenv("SENTRY_PROFILE_SESSION_SAMPLE_RATE", "0")
    monkeypatch.setenv("SENTRY_SEND_PII", "false")
    yield


def test_init_sentry_with_sdk3(sentry_dsn, monkeypatch):
    pytest.importorskip("sentry_sdk")

    import mcp_server_for_splunk.core.sentry.config as config

    monkeypatch.setattr(config, "_sentry_initialized", False)
    assert config.init_sentry() is True
    assert config.is_sentry_initialized() is True


def test_span_helpers_use_sdk3_apis(sentry_dsn, monkeypatch):
    pytest.importorskip("sentry_sdk")

    import mcp_server_for_splunk.core.sentry.config as config
    from mcp_server_for_splunk.core.sentry.spans import set_span_data, set_span_status, start_span

    monkeypatch.setattr(config, "_sentry_initialized", False)
    assert config.init_sentry() is True

    with start_span(name="compat-check", op="test.op", description="desc") as span:
        set_span_data(span, "mcp.tool.name", "demo")
        set_span_data(span, "mcp.tool.arguments", {"token": "secret", "n": 1})
        set_span_status(span, "ok")
        attrs = span.get_attributes()
        assert attrs.get("mcp.tool.name") == "demo"
        assert isinstance(attrs.get("mcp.tool.arguments"), str)
        assert span.status == "ok"


def test_set_mcp_context_and_capture_use_new_scope_apis(sentry_dsn, monkeypatch):
    pytest.importorskip("sentry_sdk")

    import mcp_server_for_splunk.core.sentry.config as config
    from mcp_server_for_splunk.core.sentry.context import capture_mcp_error, set_mcp_context

    monkeypatch.setattr(config, "_sentry_initialized", False)
    assert config.init_sentry() is True

    set_mcp_context(session_id="s1", request_id="r1", user_id="u1", extra={"k": "v"})
    try:
        raise RuntimeError("compat boom")
    except RuntimeError as exc:
        capture_mcp_error(exc, tool_name="demo_tool")
