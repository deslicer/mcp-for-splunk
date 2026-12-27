"""ITSI tool calls authenticate to Splunk using the current request."""

from secrets import token_urlsafe
from unittest.mock import AsyncMock

import pytest
from starlette.testclient import TestClient

from mcp_itsi.config.headers import extract_request_config
from mcp_itsi.config.settings import load_settings
from mcp_itsi.core.context import build_call_context
from mcp_itsi.plugin import setup as setup_itsi_plugin
from mcp_itsi.server import build_server
from mcp_itsi.tools import service
from mcp_server_for_splunk.core.inbound_auth import AuthenticatedFastMCP, SharedSecretTokenVerifier


@pytest.fixture
def operator_environment(monkeypatch):
    monkeypatch.delenv("MCP_HTTP_ALLOW_SERVER_SPLUNK_CREDENTIALS", raising=False)
    monkeypatch.delenv("MCP_AUTH_DISABLED", raising=False)
    monkeypatch.delenv("MCP_AUTH_PROVIDER", raising=False)
    monkeypatch.setenv("SPLUNK_HOST", "splunk.example.com")
    monkeypatch.setenv("SPLUNK_USERNAME", "operator")
    monkeypatch.setenv("SPLUNK_PASSWORD", token_urlsafe(24))
    monkeypatch.setenv("SPLUNK_TOKEN", token_urlsafe(24))
    monkeypatch.setenv("SPLUNK_SESSION_TOKEN", token_urlsafe(24))


@pytest.mark.parametrize("standalone", [True, False])
@pytest.mark.parametrize("stateless", [True, False])
def test_itsi_http_tools_use_current_credentials(
    monkeypatch, operator_environment, standalone, stateless
):
    mcp_credential = token_urlsafe(32)
    monkeypatch.setenv("MCP_SERVER_TOKEN", mcp_credential)
    if standalone:
        mcp, _ = build_server()
    else:
        mcp = AuthenticatedFastMCP(
            "ITSI plugin fixture", auth=SharedSecretTokenVerifier(mcp_credential)
        )
        setup_itsi_plugin(mcp)
    list_objects = AsyncMock(return_value=[])
    monkeypatch.setattr(service.ops, "list_objects", list_objects)

    headers = {
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {mcp_credential}",
    }
    app = mcp.http_app(stateless_http=stateless, json_response=True)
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
                    "clientInfo": {"name": "itsi-credential-test", "version": "1"},
                },
            },
        )
        assert init.status_code == 200
        headers["Mcp-Protocol-Version"] = init.json()["result"]["protocolVersion"]
        session = init.headers.get("Mcp-Session-Id")
        assert bool(session) != stateless
        if session:
            headers["Mcp-Session-Id"] = session
        initialized = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert initialized.status_code == 202

        caller_credential = token_urlsafe(24)
        response = _list_services(client, {**headers, "X-Splunk-Session-Token": caller_credential})
        assert response["status"] == "success"
        assert list_objects.await_count == 1
        config = list_objects.await_args.args[0].request_config
        assert config.splunk_session_token == caller_credential
        assert config.splunk_token is None
        assert config.splunk_username is None
        assert config.splunk_password is None

        for credentials in ({}, {"X-Splunk-Username": "fixture"}):
            result = _list_services(client, {**headers, **credentials})
            assert result["status"] == "error"
            assert "No Splunk credentials provided" in result["error"]
        assert list_objects.await_count == 1

        monkeypatch.setenv("MCP_HTTP_ALLOW_SERVER_SPLUNK_CREDENTIALS", "true")
        assert _list_services(client, headers)["status"] == "success"
        config = list_objects.await_args.args[0].request_config
        assert config.splunk_username == "operator"
        assert config.splunk_token == load_settings().default_splunk_token
        restricted = _list_services(client, {**headers, "X-Splunk-Username": "fixture"})
        assert restricted["status"] == "error"
        assert list_objects.await_count == 2


def _list_services(client, headers):
    response = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "itsi_list_services", "arguments": {}},
        },
    )
    assert response.status_code == 200
    return response.json()["result"]["structuredContent"]


def test_itsi_stdio_keeps_operator_defaults(operator_environment):
    config = build_call_context(None).request_config
    assert config.splunk_username == "operator"
    assert config.splunk_token == load_settings().default_splunk_token


def test_itsi_http_basic_auth_is_independent_of_operator_token(monkeypatch, operator_environment):
    monkeypatch.setenv("MCP_HTTP_ALLOW_SERVER_SPLUNK_CREDENTIALS", "true")
    fixture_password = token_urlsafe(24)
    config = extract_request_config(
        {"X-Splunk-Username": "caller", "X-Splunk-Password": fixture_password},
        load_settings(),
        is_http_request=True,
    )
    assert config.splunk_username == "caller"
    assert config.splunk_password == fixture_password
    assert config.splunk_token is None
    assert config.splunk_session_token is None
