"""Authenticated HTTP calls use only the Splunk credentials on the active request."""

from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastmcp import Context
from starlette.requests import Request
from starlette.testclient import TestClient

from mcp_server_for_splunk import server
from mcp_server_for_splunk.core.base import BaseTool
from mcp_server_for_splunk.core.client_identity import ClientConnectionManager
from mcp_server_for_splunk.core.inbound_auth import AuthenticatedFastMCP, SharedSecretTokenVerifier


class CredentialProbe(BaseTool):
    async def execute(self, ctx: Context) -> dict:
        settings = await self.get_client_config_from_context(ctx) or {}
        return {"host": settings.get("splunk_host"), "has_credentials": bool(settings)}


@pytest.mark.parametrize("stateless", [True, False])
def test_splunk_headers_are_request_scoped(monkeypatch, stateless):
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
