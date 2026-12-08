"""The HTTP transport must fail closed without inbound auth."""

import asyncio
import importlib
import json

import pytest
from fastmcp import FastMCP
from starlette.testclient import TestClient

from mcp_itsi.config import inbound_auth as itsi_inbound_auth
from mcp_itsi.config.settings import ITSIServerSettings
from mcp_server_for_splunk.core import inbound_auth
from mcp_server_for_splunk.core.inbound_auth import (
    InboundAuthConfigError,
    SharedSecretTokenVerifier,
    enforce_http_auth_policy,
    server_token_verifier,
)

GOOD_TOKEN = "a" * 64
AUTH_ENV = (
    "MCP_AUTH_DISABLED",
    "MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY",
    "MCP_SERVER_TOKEN",
    "MCP_AUTH_PROVIDER",
)


@pytest.fixture(autouse=True)
def _clean_auth_env(monkeypatch):
    for key in AUTH_ENV:
        monkeypatch.delenv(key, raising=False)


def test_no_auth_and_not_disabled_refuses_http():
    with pytest.raises(InboundAuthConfigError, match="MCP_SERVER_TOKEN"):
        enforce_http_auth_policy(auth_configured=False, host="0.0.0.0")


def test_no_auth_and_not_disabled_refuses_even_on_loopback():
    with pytest.raises(InboundAuthConfigError):
        enforce_http_auth_policy(auth_configured=False, host="127.0.0.1")


def test_configured_auth_is_accepted_on_any_bind():
    enforce_http_auth_policy(auth_configured=True, host="0.0.0.0")


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1", "[::1]", "127.1.2.3"])
def test_disabled_auth_allowed_on_loopback(monkeypatch, host):
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    enforce_http_auth_policy(auth_configured=False, host=host)


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "10.0.0.5", "mcp.internal", None])
def test_disabled_auth_refused_on_non_loopback_without_ack(monkeypatch, host):
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    with pytest.raises(InboundAuthConfigError, match="ACK_INTERNAL_ONLY"):
        enforce_http_auth_policy(auth_configured=False, host=host)


def test_disabled_auth_with_ack_warns_loudly(monkeypatch, caplog):
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    monkeypatch.setenv("MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY", "true")
    with caplog.at_level("WARNING", logger=inbound_auth.__name__):
        enforce_http_auth_policy(auth_configured=False, host="0.0.0.0")
    assert "SECURITY WARNING" in caplog.text


def test_server_token_unset_returns_none():
    assert server_token_verifier() is None


def test_server_token_too_short_is_refused(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_TOKEN", "short")
    with pytest.raises(InboundAuthConfigError, match="at least"):
        server_token_verifier()


def test_server_token_repr_redacts_secret(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_TOKEN", GOOD_TOKEN)
    verifier = server_token_verifier()
    assert GOOD_TOKEN not in repr(verifier)


def test_shared_secret_verifier_accepts_only_exact_token():
    verifier = SharedSecretTokenVerifier(GOOD_TOKEN)
    assert asyncio.run(verifier.verify_token(GOOD_TOKEN)) is not None
    assert asyncio.run(verifier.verify_token(GOOD_TOKEN[:-1])) is None
    assert asyncio.run(verifier.verify_token(GOOD_TOKEN + "x")) is None
    assert asyncio.run(verifier.verify_token("")) is None


def _post_initialize(client: TestClient, headers: dict[str, str]):
    return client.post(
        "/mcp",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            **headers,
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "t", "version": "0"},
            },
        },
    )


def test_asgi_mcp_endpoint_requires_bearer():
    mcp = inbound_auth.AuthenticatedFastMCP(
        name="auth-probe", auth=SharedSecretTokenVerifier(GOOD_TOKEN)
    )
    app = mcp.http_app(path="/mcp", transport="http", stateless_http=True, json_response=True)
    with TestClient(app, base_url="http://localhost") as client:
        assert _post_initialize(client, {}).status_code == 401
        assert _post_initialize(client, {"Authorization": "Bearer wrong"}).status_code == 401
        ok = _post_initialize(client, {"Authorization": f"Bearer {GOOD_TOKEN}"})
        assert ok.status_code == 200


def test_server_main_refuses_to_serve_without_auth(monkeypatch):
    server = importlib.import_module("mcp_server_for_splunk.server")
    monkeypatch.setattr(server.mcp, "auth", None)

    async def _must_not_load(_mcp):
        raise AssertionError("main() must refuse before loading components")

    monkeypatch.setattr(server, "ensure_components_loaded", _must_not_load)
    with pytest.raises(SystemExit):
        asyncio.run(server.main(host="0.0.0.0", port=18999))


def test_root_app_factory_requires_auth_without_a_loopback_opt_out():
    server = importlib.import_module("mcp_server_for_splunk.server")
    with pytest.raises(InboundAuthConfigError, match="MCP_SERVER_TOKEN"):
        server.create_root_app(FastMCP(name="no-auth"))


@pytest.mark.parametrize("auth", [inbound_auth, itsi_inbound_auth], ids=["sdk", "itsi"])
def test_direct_http_app_requires_auth_for_unknown_bind(auth, monkeypatch):
    mcp = auth.AuthenticatedFastMCP(name="no-auth")
    with pytest.raises(auth.InboundAuthConfigError, match="MCP_SERVER_TOKEN"):
        mcp.http_app()

    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    with pytest.raises(auth.InboundAuthConfigError, match="ACK_INTERNAL_ONLY"):
        mcp.http_app()

    assert mcp.http_app(bind_host="127.0.0.1") is not None


@pytest.mark.parametrize("auth", [inbound_auth, itsi_inbound_auth], ids=["sdk", "itsi"])
@pytest.mark.asyncio
async def test_http_runner_uses_effective_bind_for_auth_policy(auth, monkeypatch):
    async def build_only(self, *, host=None, sockets=None):
        self.http_app()

    monkeypatch.setattr(FastMCP, "run_http_async", build_only)
    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    mcp = auth.AuthenticatedFastMCP(name="no-auth")

    await mcp.run_http_async(host="127.0.0.1")
    with pytest.raises(auth.InboundAuthConfigError, match="ACK_INTERNAL_ONLY"):
        await mcp.run_http_async(host="0.0.0.0")
    with pytest.raises(auth.InboundAuthConfigError, match="ACK_INTERNAL_ONLY"):
        await mcp.run_http_async(host="127.0.0.1", sockets=[])
    with pytest.raises(auth.InboundAuthConfigError, match="ACK_INTERNAL_ONLY"):
        mcp.http_app()


def test_itsi_standalone_refuses_http_without_auth(monkeypatch):
    from mcp_itsi import server as itsi_server

    def _must_not_run(*_a, **_kw):
        raise AssertionError("run_standalone must refuse before serving")

    monkeypatch.setattr(FastMCP, "run", _must_not_run)
    with pytest.raises(SystemExit):
        itsi_server.run_standalone(ITSIServerSettings(server_host="0.0.0.0", transport="http"))


def test_itsi_standalone_uses_server_token(monkeypatch):
    from mcp_itsi import server as itsi_server

    monkeypatch.setenv("MCP_SERVER_TOKEN", GOOD_TOKEN)
    mcp, _ = itsi_server.build_server(settings=ITSIServerSettings())
    assert mcp.auth is not None


def test_itsi_standalone_rejects_disabled_plus_token(monkeypatch):
    from mcp_itsi import server as itsi_server

    monkeypatch.setenv("MCP_AUTH_DISABLED", "true")
    monkeypatch.setenv("MCP_SERVER_TOKEN", GOOD_TOKEN)
    with pytest.raises(SystemExit, match="conflicts"):
        itsi_server.build_server(settings=ITSIServerSettings())


def test_itsi_standalone_uses_auth_provider(monkeypatch):
    from mcp_itsi import server as itsi_server
    from mcp_itsi.config.inbound_auth import SharedSecretTokenVerifier

    monkeypatch.setenv("MCP_AUTH_PROVIDER", f"{SharedSecretTokenVerifier.__module__}:SharedSecretTokenVerifier")
    monkeypatch.setenv("MCP_AUTH_PROVIDER_KWARGS", json.dumps({"expected": GOOD_TOKEN}))

    mcp, _ = itsi_server.build_server(settings=ITSIServerSettings())
    assert mcp.auth is not None
