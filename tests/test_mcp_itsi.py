"""Tests for the ITSI MCP server package.

These tests focus on the parts of ``mcp_itsi`` that don't require a live
Splunk instance: configuration parsing, base tool dispatch, registration,
the knowledge bundle, and the FastMCP wiring.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from mcp_itsi.client.http_client import ITSIClient, ITSIError, ITSINotFoundError, _SplunkSessionAuth
from mcp_itsi.config.headers import extract_request_config
from mcp_itsi.config.settings import ITSIServerSettings, load_settings
from mcp_itsi.core.base import BaseITSITool, ToolMetadata
from mcp_itsi.core.responses import error_response, success_response
from mcp_itsi.knowledge import catalog
from mcp_itsi.server import build_server

# ---------------------------------------------------------------------------
# Configuration / headers
# ---------------------------------------------------------------------------


def test_load_settings_returns_defaults(monkeypatch):
    for key in (
        "MCP_ITSI_SERVER_HOST",
        "MCP_ITSI_SERVER_PORT",
        "MCP_ITSI_PORT",
        "MCP_ITSI_TRANSPORT",
        "MCP_TRANSPORT",
        "SPLUNK_HOST",
        "SPLUNK_USERNAME",
        "SPLUNK_PASSWORD",
        "SPLUNK_TOKEN",
        "MCP_SPLUNK_TOKEN",
        "SPLUNK_SESSION_TOKEN",
        "MCP_SPLUNK_SESSION_TOKEN",
        "ITSI_APP",
        "ITSI_USER_NS",
        "ITSI_API_VERSION",
        "MCP_STATELESS_HTTP",
        "MCP_JSON_RESPONSE",
        "SPLUNK_VERIFY_SSL",
    ):
        monkeypatch.delenv(key, raising=False)
    s = load_settings()
    assert s.server_port == 8004
    assert s.transport == "http"
    assert s.default_itsi_app == "SA-ITOA"
    assert s.default_itsi_user_ns == "nobody"
    assert s.default_splunk_verify_ssl is None  # unset: verify unless a header opts out


def test_extract_request_config_uses_headers():
    settings = ITSIServerSettings(default_splunk_host="so1")
    headers = {
        "X-Splunk-Host": "so1",
        "X-Splunk-Port": "8089",
        "X-Splunk-Username": "admin",
        "X-Splunk-Password": "Chang3d!",
        "X-Splunk-Scheme": "https",
        "X-Splunk-Verify-SSL": "false",
        "X-ITSI-App": "MyApp",
    }
    cfg = extract_request_config(headers, settings)
    assert cfg.splunk_host == "so1"
    assert cfg.splunk_port == 8089
    assert cfg.splunk_username == "admin"
    assert cfg.itsi_app == "MyApp"
    assert cfg.base_url == "https://so1:8089"
    assert cfg.itsi_namespace == "/servicesNS/nobody/MyApp"
    assert cfg.has_credentials() is True


def test_extract_request_config_token_auth():
    settings = ITSIServerSettings(default_splunk_host="so1")
    cfg = extract_request_config({"X-Splunk-Token": "abc"}, settings)
    assert cfg.splunk_token == "abc"
    assert cfg.has_credentials() is True


@pytest.mark.parametrize("headers", [{}, {"X-Splunk-Scheme": "ftp"}])
def test_extract_request_config_rejects_unsupported_scheme(headers):
    settings = ITSIServerSettings(
        default_splunk_host="splunk.example.com",
        default_splunk_scheme="https" if headers else "ftp",
    )

    with pytest.raises(ValueError, match="Splunk scheme must be http or https"):
        extract_request_config({**headers, "X-Splunk-Token": "abc"}, settings)


@pytest.mark.parametrize("scheme, expected", [("http", "http"), (" HTTPS ", "https")])
def test_extract_request_config_accepts_http_schemes(scheme, expected):
    settings = ITSIServerSettings(
        default_splunk_host="splunk.example.com", default_splunk_verify_ssl=False
    )
    config = extract_request_config(
        {"X-Splunk-Scheme": scheme, "X-Splunk-Token": "abc"},
        settings,
    )

    assert config.base_url == f"{expected}://splunk.example.com:8089"


def test_extract_request_config_http_requires_operator_opt_out():
    settings = ITSIServerSettings(default_splunk_host="splunk.example.com")
    with pytest.raises(ValueError, match="requires the operator setting"):
        extract_request_config({"X-Splunk-Scheme": "http", "X-Splunk-Verify-SSL": "false"}, settings)


@pytest.mark.parametrize("override", [{"X-Splunk-Port": "8443"}, {"X-Splunk-Scheme": "http"}])
def test_extract_request_config_keeps_operator_credentials_on_configured_endpoint(override):
    settings = ITSIServerSettings(
        default_splunk_host="splunk.example.com",
        default_splunk_username="operator",
        default_splunk_password="operator-password-fixture",
        default_splunk_token="operator-fixture",
        default_splunk_session_token="operator-session-fixture",
        default_splunk_verify_ssl=False,
    )

    with pytest.raises(ValueError, match="No Splunk credentials provided"):
        extract_request_config(override, settings)

    config = extract_request_config({**override, "X-Splunk-Token": "request-fixture"}, settings)
    assert config.splunk_token == "request-fixture"
    assert config.splunk_username is None
    assert config.splunk_password is None
    assert config.splunk_session_token is None


def test_extract_request_config_auth_token_header_alias():
    settings = ITSIServerSettings(default_splunk_host="so1")
    cfg = extract_request_config({"auth_token": "from-alias"}, settings)
    assert cfg.splunk_token == "from-alias"


def test_extract_request_config_session_token():
    settings = ITSIServerSettings(default_splunk_host="so1")
    cfg = extract_request_config({"X-Splunk-Session-Token": "sess-1"}, settings)
    assert cfg.splunk_session_token == "sess-1"
    assert cfg.splunk_token is None
    assert cfg.has_credentials() is True


def test_extract_request_config_authorization_bearer_when_mcp_auth_disabled(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    settings = ITSIServerSettings(default_splunk_host="so1")
    cfg = extract_request_config({"Authorization": "Bearer hdr-token"}, settings)
    assert cfg.splunk_token == "hdr-token"


def test_extract_request_config_ignores_local_db_authorization_bearer_when_mcp_auth_disabled(
    monkeypatch,
):
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    settings = ITSIServerSettings(default_splunk_host="so1")
    cfg = extract_request_config(
        {
            "X-Splunk-Username": "admin",
            "X-Splunk-Password": "password",
            "Authorization": "Bearer local-db-session-token",
        },
        settings,
    )
    assert cfg.splunk_token is None
    assert cfg.splunk_username == "admin"
    assert cfg.has_credentials() is True


def test_extract_request_config_rejects_local_db_authorization_only_when_mcp_auth_disabled(
    monkeypatch,
):
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    settings = ITSIServerSettings(default_splunk_host="so1")
    with pytest.raises(ValueError, match="No Splunk credentials"):
        extract_request_config({"Authorization": "Bearer local-db-session-token"}, settings)


def test_extract_request_config_ignores_authorization_bearer_when_mcp_auth_enabled(monkeypatch):
    monkeypatch.delenv("MCP_AUTH_DISABLED", raising=False)
    settings = ITSIServerSettings(default_splunk_host="so1")
    with pytest.raises(ValueError, match="No Splunk credentials"):
        extract_request_config({"Authorization": "Bearer ignored"}, settings)


def test_extract_request_config_requires_host():
    settings = ITSIServerSettings()
    with pytest.raises(ValueError, match="No Splunk host"):
        extract_request_config({"X-Splunk-Token": "abc"}, settings)


def test_extract_request_config_requires_credentials():
    settings = ITSIServerSettings(default_splunk_host="so1")
    with pytest.raises(ValueError, match="No Splunk credentials"):
        extract_request_config({}, settings)


# ---------------------------------------------------------------------------
# Knowledge bundle
# ---------------------------------------------------------------------------


def test_knowledge_catalog_lists_all_docs():
    docs = catalog.list_docs()
    slugs = {d.slug for d in docs}
    expected = {
        "overview",
        "api/reference",
        "api/schema",
        "service-insights",
        "entity-integrations",
        "event-analytics",
        "modules",
        "best-practices",
        "cookbook/header-auth",
    }
    assert expected.issubset(slugs)


def test_knowledge_get_doc_round_trip():
    entry = catalog.get_doc("api/reference")
    assert entry is not None
    assert entry.uri == "itsi://docs/api/reference"
    text = entry.read()
    assert "ITSI REST API reference" in text
    assert "itoa_interface" in text


def test_knowledge_search_returns_matches():
    hits = catalog.search("KPI")
    assert hits, "expected at least one doc to match 'KPI'"
    slugs = [h[0].slug for h in hits]
    assert "service-insights" in slugs or "best-practices" in slugs


# ---------------------------------------------------------------------------
# Base tool dispatch
# ---------------------------------------------------------------------------


class _PingTool(BaseITSITool):
    METADATA = ToolMetadata(
        name="itsi_ping",
        description="No-op tool used in unit tests.",
        category="test",
        requires_connection=False,
    )

    async def execute(self, mcp_ctx, ctx, message: str = "pong") -> dict[str, Any]:
        return success_response(message=message)


@pytest.mark.asyncio
async def test_base_tool_no_connection_required():
    tool = _PingTool()
    result = await tool(MagicMock(), message="hi")
    assert result == {"status": "success", "message": "hi"}


class _BoomTool(BaseITSITool):
    METADATA = ToolMetadata(
        name="itsi_boom",
        description="Tool that always raises.",
        category="test",
        requires_connection=False,
    )

    async def execute(self, mcp_ctx, ctx) -> dict[str, Any]:
        raise RuntimeError("kaboom")


@pytest.mark.asyncio
async def test_base_tool_handles_exceptions():
    tool = _BoomTool()
    result = await tool(MagicMock())
    assert result["status"] == "error"
    assert "kaboom" in result["error"]


# ---------------------------------------------------------------------------
# HTTP client error mapping
# ---------------------------------------------------------------------------


def test_splunk_session_auth_sets_authorization_header():
    req = httpx.Request("GET", "https://example.invalid/foo")
    list(_SplunkSessionAuth("abc123").auth_flow(req))
    assert req.headers["Authorization"] == "Splunk abc123"
    req2 = httpx.Request("GET", "https://example.invalid/bar")
    list(_SplunkSessionAuth("Splunk already").auth_flow(req2))
    assert req2.headers["Authorization"] == "Splunk already"


@pytest.mark.asyncio
async def test_itsi_client_maps_404_to_not_found():
    cfg = MagicMock()
    cfg.base_url = "https://example.invalid:8089"
    cfg.splunk_token = None
    cfg.splunk_username = None
    cfg.splunk_password = None
    cfg.itsi_namespace = "/servicesNS/nobody/SA-ITOA"

    client = ITSIClient(cfg, timeout=1.0)
    client._client = MagicMock()
    response = httpx.Response(
        404,
        request=httpx.Request("GET", "https://example.invalid:8089/foo"),
        json={"messages": [{"text": "not found"}]},
    )
    client._client.request = AsyncMock(return_value=response)
    with pytest.raises(ITSINotFoundError):
        await client.get_json("/itoa_interface/service/missing")


@pytest.mark.asyncio
async def test_itsi_client_maps_500_to_error():
    cfg = MagicMock()
    cfg.base_url = "https://example.invalid:8089"
    cfg.splunk_token = None
    cfg.splunk_username = None
    cfg.splunk_password = None
    cfg.itsi_namespace = "/servicesNS/nobody/SA-ITOA"

    client = ITSIClient(cfg, timeout=1.0)
    client._client = MagicMock()
    response = httpx.Response(
        500,
        request=httpx.Request("GET", "https://example.invalid:8089/foo"),
        text="boom",
    )
    client._client.request = AsyncMock(return_value=response)
    with pytest.raises(ITSIError):
        await client.get_json("/itoa_interface/service")


# ---------------------------------------------------------------------------
# FastMCP wiring (the canary test)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_build_server_registers_everything():
    mcp, _ = build_server(settings=ITSIServerSettings(enable_writes=True))
    tools = await mcp.list_tools()
    resources = await mcp.list_resources()
    prompts = await mcp.list_prompts()

    tool_names = {getattr(t, "name", "") for t in tools}
    # Read-side
    assert "itsi_list_services" in tool_names
    assert "itsi_list_notable_events" in tool_names
    assert "itsi_read_doc" in tool_names

    # Mutating side: every supported object type has full CRUD tools
    for verb in ("create", "update", "delete"):
        for obj in (
            "service",
            "service_template",
            "entity",
            "entity_type",
            "kpi_base_search",
            "kpi_threshold_template",
            "glass_table",
            "home_view",
            "deep_dive",
            "aggregation_policy",
            "correlation_search",
        ):
            tool = f"itsi_{verb}_{obj}"
            assert tool in tool_names, f"missing tool: {tool}"

    resource_uris = {str(getattr(r, "uri", "")) for r in resources}
    assert "itsi://docs/api/reference" in resource_uris
    assert "itsi://llms.txt" in resource_uris

    prompt_names = {getattr(p, "name", "") for p in prompts}
    assert "itsi_service_onboarding" in prompt_names


def test_error_response_helpers():
    assert success_response(a=1) == {"status": "success", "a": 1}
    assert error_response("boom", b=2) == {"status": "error", "error": "boom", "b": 2}


# ---------------------------------------------------------------------------
# Plugin / entry-point wiring
# ---------------------------------------------------------------------------


def test_mcp_splunk_plugin_entry_point_resolves():
    """The mcp_splunk.plugins.itsi entry point must point at our setup hook."""
    from importlib.metadata import entry_points

    eps = list(entry_points(group="mcp_splunk.plugins"))
    by_name = {ep.name: ep for ep in eps}
    assert "itsi" in by_name, f"missing 'itsi' entry point; found: {list(by_name)}"

    setup = by_name["itsi"].load()
    from mcp_itsi.plugin import setup as expected

    assert setup is expected


@pytest.mark.asyncio
async def test_plugin_setup_registers_on_existing_mcp(monkeypatch):
    """plugin.setup must register tools/resources/prompts on a host MCP."""
    monkeypatch.setenv("MCP_ITSI_ENABLE_WRITES", "true")
    from fastmcp import FastMCP

    from mcp_itsi.plugin import setup

    host = FastMCP(name="host-mcp", version="0.0.1")

    @host.tool(name="host_marker_tool")
    async def _marker() -> dict:
        return {"ok": True}

    setup(host)

    tools = await host.list_tools()
    names = {getattr(t, "name", "") for t in tools}
    # Host's own tool survived
    assert "host_marker_tool" in names
    # ITSI plugin tools were added
    assert "itsi_list_services" in names
    assert "itsi_create_correlation_search" in names

    resources = await host.list_resources()
    uris = {str(getattr(r, "uri", "")) for r in resources}
    assert "itsi://docs/api/reference" in uris
