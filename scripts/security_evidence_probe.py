#!/usr/bin/env python3
"""Print Tier-1 security evidence from an in-process HTTP ASGI probe (no live Splunk)."""

from __future__ import annotations

import json
import os
import socket
import sys
from unittest.mock import patch

from fastmcp import Context, FastMCP
from starlette.testclient import TestClient

from mcp_itsi.tools import enabled_tools
from mcp_server_for_splunk.client.splunk_client import get_splunk_config
from mcp_server_for_splunk.core import splunk_host_policy as host_policy
from mcp_server_for_splunk.core.inbound_auth import SharedSecretTokenVerifier
from mcp_server_for_splunk.server import ClientConfigMiddleware, create_root_app
from mcp_server_for_splunk.tools.health.status import GetSplunkHealth

WRITE_SAMPLES = {
    "itsi_create_service",
    "itsi_delete_entity",
    "itsi_update_correlation_search",
    "itsi_acknowledge_notable_event",
    "itsi_close_notable_event",
    "itsi_templatize_service",
}

GOOD_TOKEN = "evidence-" + ("x" * 55)
PUBLIC = "34.120.1.2"


def _initialize(client: TestClient, headers: dict[str, str]) -> tuple[int, str]:
    response = client.post(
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
                "clientInfo": {"name": "evidence", "version": "0"},
            },
        },
    )
    body = response.text[:500]
    return response.status_code, body


def _tools_call(client: TestClient, headers: dict[str, str], name: str = "get_splunk_health") -> tuple[int, str]:
    response = client.post(
        "/mcp",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            **headers,
        },
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": name, "arguments": {}},
        },
    )
    body = response.text[:1200]
    return response.status_code, body


def _list_tools(client: TestClient, headers: dict[str, str]) -> tuple[int, str]:
    response = client.post(
        "/mcp",
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            **headers,
        },
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        },
    )
    body = response.text[:800]
    return response.status_code, body


def _host_denied(host: str, resolved: list[str] | None = None) -> str:
    resolver = lambda _h: list(resolved or [])  # noqa: E731
    try:
        host_policy.evaluate_host(
            host,
            trusted_hosts=(),
            allowlist=host_policy.HostAllowlist.parse(""),
            resolver=resolver,
        )
        return "ALLOWED (unexpected)"
    except host_policy.SplunkHostNotAllowedError as exc:
        return str(exc)


def main() -> int:
    mcp = FastMCP(name="evidence", auth=SharedSecretTokenVerifier(GOOD_TOKEN))
    app = mcp.http_app(path="/mcp", transport="http", stateless_http=True, json_response=True)
    auth = {"Authorization": f"Bearer {GOOD_TOKEN}"}

    print("=== /mcp inbound auth ===")
    with TestClient(app, base_url="http://localhost") as client:
        for label, headers in [
            ("no token", {}),
            ("wrong token", {"Authorization": "Bearer wrong"}),
        ]:
            status, body = _initialize(client, headers)
            print(f"{label}: HTTP {status}\n{body}\n")

        status, body = _initialize(client, auth)
        print(f"valid token initialize: HTTP {status}\n{body}\n")
        status, body = _list_tools(client, auth)
        print(f"valid token tools/list: HTTP {status}\n{body}\n")

    print("=== X-Splunk-Host policy (no Splunk connection) ===")
    cases = [
        ("169.254.169.254", None),
        ("10.0.0.5", None),
        ("[::ffff:7f00:1]", None),
        ("splunk-mcp", None),
        ("corp.internal", [PUBLIC]),
        ("rebind.example.net", ["10.0.0.5"]),
        ("168.63.129.16", None),
    ]
    for host, resolved in cases:
        print(f"host={host!r}: {_host_denied(host, resolved)}")

    print("\n=== tools/call via /mcp + X-Splunk-Host (middleware path) ===")
    health = GetSplunkHealth("get_splunk_health", "health")
    probe_mcp = FastMCP(name="evidence-http", auth=SharedSecretTokenVerifier(GOOD_TOKEN))
    probe_mcp.add_middleware(ClientConfigMiddleware())

    @probe_mcp.tool(name="get_splunk_health", tags={"health", "splunk"})
    async def get_splunk_health(ctx: Context) -> dict:
        return await health.execute(ctx)

    meta_headers = {
        "Authorization": f"Bearer {GOOD_TOKEN}",
        "X-Splunk-Host": "169.254.169.254",
        "X-Splunk-Token": "caller-bearer",
        "X-Splunk-Port": "8089",
    }
    env = {"SPLUNK_HOST": "splunk.corp", "SPLUNK_TOKEN": "server-bearer"}
    connects: list[tuple] = []
    real_connect = socket.socket.connect

    def _track_connect(sock, address):
        connects.append(address)
        return real_connect(sock, address)

    with patch.dict("os.environ", env, clear=True):
        with patch.object(socket.socket, "connect", _track_connect):
            with TestClient(create_root_app(probe_mcp), base_url="http://localhost") as client:
                status, body = _initialize(client, meta_headers)
                print(f"initialize (metadata host header): HTTP {status}\n{body}\n")
                status, body = _tools_call(client, meta_headers)
                print(f"tools/call get_splunk_health: HTTP {status}\n{body}\n")
                print(f"outbound socket.connect attempts: {len(connects)}")
                if connects:
                    print(f"connect targets (unexpected): {connects}")

    print("\n=== Public host without caller credentials ===")
    os.environ.clear()
    os.environ.update(
        {
            "SPLUNK_HOST": "splunk.corp",
            "SPLUNK_USERNAME": "svc",
            "SPLUNK_PASSWORD": "server-secret",
        }
    )
    try:
        get_splunk_config({"splunk_host": PUBLIC})
        print("ALLOWED (unexpected)")
    except host_policy.SplunkHostNotAllowedError as exc:
        print(exc)

    print("\n=== ITSI write tools (MCP_ITSI_ENABLE_WRITES unset) ===")
    listed = {t.METADATA.name for t in enabled_tools(enable_writes=False)}
    print(
        json.dumps(
            {
                "write_samples_absent": sorted(WRITE_SAMPLES - listed),
                "listed_count": len(listed),
            }
        )
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
