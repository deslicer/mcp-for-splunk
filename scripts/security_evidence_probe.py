#!/usr/bin/env python3
"""Print Tier-1 security evidence from an in-process HTTP ASGI probe (no live Splunk)."""

from __future__ import annotations

import json
import os
import sys

from fastmcp import FastMCP
from starlette.testclient import TestClient

from mcp_itsi.tools import enabled_tools
from mcp_server_for_splunk.client.splunk_client import get_splunk_config
from mcp_server_for_splunk.core import splunk_host_policy as host_policy
from mcp_server_for_splunk.core.inbound_auth import SharedSecretTokenVerifier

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
