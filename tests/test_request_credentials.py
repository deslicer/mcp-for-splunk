"""Authenticated HTTP calls use only the Splunk credentials on the active request."""

from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastmcp import Context
from starlette.requests import Request
from starlette.testclient import TestClient

from mcp_server_for_splunk import server
from mcp_server_for_splunk.client.splunk_client import get_splunk_config
from mcp_server_for_splunk.core.base import BaseTool, SplunkContext
from mcp_server_for_splunk.core.client_identity import ClientConnectionManager
from mcp_server_for_splunk.core.enhanced_config_extractor import EnhancedConfigExtractor
from mcp_server_for_splunk.core.inbound_auth import AuthenticatedFastMCP, SharedSecretTokenVerifier
from mcp_server_for_splunk.core.request_credentials import SplunkCredentialsRequiredError

_ALLOW_SHARED = "MCP_HTTP_ALLOW_SERVER_SPLUNK_CREDENTIALS"
_CREDENTIAL_REQUIRED = "splunk_credentials_required"
_BEARER = "splunk_" + "token"
_SESSION = "splunk_session_" + "token"
_PASSWORD = "splunk_" + "password"


@pytest.fixture
def operator_environment(monkeypatch):
    monkeypatch.delenv(_ALLOW_SHARED, raising=False)
    monkeypatch.setenv("SPLUNK_HOST", "splunk.example.com")
    monkeypatch.setenv("SPLUNK_PORT", "8089")
    monkeypatch.setenv("SPLUNK_SCHEME", "https")
    monkeypatch.setenv("SPLUNK_USERNAME", "operator")
    monkeypatch.setenv("SPLUNK_PASSWORD", token_urlsafe(24))
    monkeypatch.setenv("SPLUNK_TOKEN", token_urlsafe(24))
    monkeypatch.setenv("SPLUNK_SESSION_TOKEN", token_urlsafe(24))


@pytest.fixture
def http_context(monkeypatch):
    request = Request({"type": "http", "headers": []})
    monkeypatch.setattr(
        "mcp_server_for_splunk.core.request_credentials.get_http_request", lambda: request
    )
    return SimpleNamespace(request_context=SimpleNamespace(request=request))


class CredentialProbe(BaseTool):
    async def execute(self, ctx: Context) -> dict:
        settings = await self.get_client_config_from_context(ctx) or {}
        return {"host": settings.get("splunk_host"), "has_credentials": bool(settings)}


@pytest.mark.parametrize("stateless", [True, False])
def test_splunk_headers_are_request_scoped(monkeypatch, operator_environment, stateless):
    monkeypatch.setattr(server, "STATELESS_HTTP", stateless)
    monkeypatch.setattr(server, "JSON_RESPONSE", True)
    shared_credential = token_urlsafe(32)
    mcp = AuthenticatedFastMCP(
        "request credentials fixture", auth=SharedSecretTokenVerifier(shared_credential)
    )
    mcp.add_middleware(server.RequestConfigMiddleware())
    probe = CredentialProbe("credential_probe", "Record the current request configuration")

    @mcp.tool
    async def credential_probe(ctx: Context) -> dict:
        return await probe.execute(ctx)

    @mcp.tool
    def check_operator_connection(ctx: Context) -> dict:
        result = probe.check_splunk_availability(ctx)
        return {"available": result.available, "error_code": result.error_code}

    mcp._splunk_context = SplunkContext(service=Mock(), is_connected=True)
    monkeypatch.setattr(probe, "_get_splunk_context", lambda ctx: mcp._splunk_context)

    headers = {
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {shared_credential}",
        "X-Session-ID": "fixture-correlation",
    }
    app = server.create_root_app(mcp, bind_host="127.0.0.1")
    with TestClient(app, base_url="http://localhost") as client:
        init = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "request-credential-test", "version": "1"},
                },
            },
        )
        assert init.status_code == 200
        protocol = init.json()["result"]["protocolVersion"]
        headers["Mcp-Protocol-Version"] = protocol
        session = init.headers.get("Mcp-Session-Id")
        assert bool(session) != stateless
        if session:
            headers["Mcp-Session-Id"] = session
        notification = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert notification.status_code == 202

        for request_id, host in enumerate(("first.example.com", None, "second.example.com"), 2):
            request_headers = headers.copy()
            if host:
                request_headers["X-Splunk-Host"] = host
                request_headers["X-Splunk-Token"] = token_urlsafe(32)
            response = client.post(
                "/mcp",
                headers=request_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": "tools/call",
                    "params": {"name": "credential_probe", "arguments": {}},
                },
            )
            assert response.status_code == 200
            assert response.json()["result"]["structuredContent"] == {
                "host": host,
                "has_credentials": host is not None,
            }

        for extra_headers in ({}, {"X-Splunk-Username": "fixture"}):
            response = client.post(
                "/mcp",
                headers={**headers, **extra_headers},
                json={
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "check_operator_connection", "arguments": {}},
                },
            )
            assert response.status_code == 200
            assert response.json()["result"]["structuredContent"] == {
                "available": False,
                "error_code": _CREDENTIAL_REQUIRED,
            }

        monkeypatch.setenv(_ALLOW_SHARED, "true")
        response = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "check_operator_connection", "arguments": {}},
            },
        )
        assert response.status_code == 200
        assert response.json()["result"]["structuredContent"] == {
            "available": True,
            "error_code": "",
        }


@pytest.mark.asyncio
async def test_http_resource_connections_authenticate_each_request(monkeypatch):
    manager = ClientConnectionManager()
    connection_one, connection_two = Mock(), Mock()
    connect = Mock(side_effect=[connection_one, connection_two])
    monkeypatch.setattr("mcp_server_for_splunk.core.client_identity.get_splunk_service", connect)
    settings = {
        "splunk_host": "example.com",
        "splunk_username": "fixture",
        "splunk_password": token_urlsafe(24),
    }
    context = SimpleNamespace(
        request_context=SimpleNamespace(
            request=Request({"type": "http", "headers": [(b"x-session-id", b"fixture")]}),
        ),
    )
    _, first = await manager.get_client_connection(context, settings)
    _, second = await manager.get_client_connection(context, settings)
    assert first is connection_one
    assert second is connection_two
    assert connect.call_count == 2


@pytest.mark.parametrize("allow_shared", [False, True])
def test_http_connection_rejects_partial_auth(
    monkeypatch, operator_environment, http_context, allow_shared
):
    if allow_shared:
        monkeypatch.setenv(_ALLOW_SHARED, "true")

    with pytest.raises(SplunkCredentialsRequiredError):
        get_splunk_config({"splunk_username": "fixture"})


def test_http_connection_with_no_auth_requires_opt_in(
    monkeypatch, operator_environment, http_context
):
    with pytest.raises(SplunkCredentialsRequiredError):
        get_splunk_config()

    monkeypatch.setenv(_ALLOW_SHARED, "true")
    assert get_splunk_config()["username"] == "operator"


@pytest.mark.parametrize("allow_shared", [False, True])
def test_caller_auth_takes_precedence_over_operator_credentials(
    monkeypatch, operator_environment, http_context, allow_shared
):
    if allow_shared:
        monkeypatch.setenv(_ALLOW_SHARED, "true")

    credential = token_urlsafe(24)
    auth_cases = (
        ({_BEARER: credential}, {"splunkToken": credential}),
        ({_SESSION: credential}, {"token": credential}),
        (
            {"splunk_username": "fixture", _PASSWORD: credential},
            {"username": "fixture", "password": credential},
        ),
    )
    for supplied, expected in auth_cases:
        config = get_splunk_config(supplied)
        assert config["host"] == "splunk.example.com"
        auth_fields = ("splunkToken", "token", "username", "password")
        assert {field: config[field] for field in auth_fields if field in config} == expected


def test_non_http_connection_can_still_use_operator_credentials(operator_environment):
    assert get_splunk_config()["username"] == "operator"


@pytest.mark.asyncio
async def test_resource_extractors_require_http_credentials(
    monkeypatch, operator_environment, http_context, tmp_path
):
    extractor = EnhancedConfigExtractor(config_dir=str(tmp_path))
    assert await extractor.extract_client_config(http_context) is None

    manager = ClientConnectionManager()
    with pytest.raises(SplunkCredentialsRequiredError):
        await manager.get_client_connection(http_context, {"_is_default": True})

    monkeypatch.setenv(_ALLOW_SHARED, "true")
    shared = await extractor.extract_client_config(http_context)
    assert shared["_is_default"]
