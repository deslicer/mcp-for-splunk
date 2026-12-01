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


def test_traces_sampler_honors_parent_sampled(sentry_dsn, monkeypatch):
    pytest.importorskip("sentry_sdk")

    import mcp_server_for_splunk.core.sentry.config as config

    monkeypatch.setattr(config, "_sentry_initialized", False)
    captured: dict = {}

    def fake_init(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(config.sentry_sdk, "init", fake_init)
    assert config.init_sentry() is True
    sampler = captured["traces_sampler"]
    assert sampler({"parent_sampled": True}) == 1.0
    assert sampler({"parent_sampled": False}) == 0.0
    assert sampler({"parent_sampled": None, "transaction_context": {"name": "MCP tools/call", "op": "mcp.tool"}}) == 1.0


def test_enable_logs_gates_logging_integration(sentry_dsn, monkeypatch):
    pytest.importorskip("sentry_sdk")
    from sentry_sdk.integrations.logging import LoggingIntegration

    import mcp_server_for_splunk.core.sentry.config as config

    monkeypatch.setenv("SENTRY_ENABLE_LOGS", "false")
    monkeypatch.setattr(config, "_sentry_initialized", False)

    captured: dict = {}

    def fake_init(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(config.sentry_sdk, "init", fake_init)
    assert config.init_sentry() is True
    integrations = captured.get("integrations") or []
    assert not any(isinstance(i, LoggingIntegration) for i in integrations)

    monkeypatch.setenv("SENTRY_ENABLE_LOGS", "true")
    monkeypatch.setattr(config, "_sentry_initialized", False)
    captured.clear()
    assert config.init_sentry() is True
    integrations = captured.get("integrations") or []
    assert any(isinstance(i, LoggingIntegration) for i in integrations)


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


def test_set_mcp_context_sets_isolation_scope_session_tag(sentry_dsn, monkeypatch):
    """stdio traces rely on isolation-scope tags (no before_send_transaction in SDK 3)."""
    pytest.importorskip("sentry_sdk")
    import sentry_sdk

    import mcp_server_for_splunk.core.sentry.config as config
    from mcp_server_for_splunk.core.sentry.context import capture_mcp_error, set_mcp_context

    monkeypatch.setattr(config, "_sentry_initialized", False)
    assert config.init_sentry() is True

    set_mcp_context(session_id="s1", request_id="r1", user_id="u1", extra={"k": "v"})
    tags = sentry_sdk.get_isolation_scope()._tags
    assert tags.get("mcp.session.id") == "s1"
    assert tags.get("mcp.request.id") == "r1"

    try:
        raise RuntimeError("compat boom")
    except RuntimeError as exc:
        capture_mcp_error(exc, tool_name="demo_tool")


def test_sync_splunk_decorator_sets_error_status(sentry_dsn, monkeypatch):
    pytest.importorskip("sentry_sdk")

    import mcp_server_for_splunk.core.sentry.config as config
    import mcp_server_for_splunk.core.sentry.decorators as decorators

    monkeypatch.setattr(config, "_sentry_initialized", False)
    assert config.init_sentry() is True

    statuses: list[str] = []

    real_set_status = decorators.set_span_status

    def tracking_set_status(span, status):
        statuses.append(status)
        return real_set_status(span, status)

    monkeypatch.setattr(decorators, "set_span_status", tracking_set_status)

    @decorators.trace_splunk_operation("demo")
    def boom():
        raise ValueError("sync fail")

    with pytest.raises(ValueError, match="sync fail"):
        boom()

    assert "internal_error" in statuses
