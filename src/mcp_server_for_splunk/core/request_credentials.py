"""Credential policy for Splunk operations initiated by MCP clients."""

import os
from typing import Any

from fastmcp.server.dependencies import get_http_request
from starlette.requests import Request


class SplunkCredentialsRequiredError(ValueError):
    """The HTTP request did not supply a complete Splunk credential."""

    def __init__(self) -> None:
        super().__init__("Supply Splunk credentials on this HTTP request.")


def active_http_request(ctx: Any = None) -> Request | None:
    """Resolve the current HTTP request across FastMCP transports."""
    request = getattr(getattr(ctx, "request_context", None), "request", None)
    if isinstance(request, Request):
        return request
    try:
        request = get_http_request()
    except RuntimeError:
        return None
    return request if isinstance(request, Request) else None


def require_request_splunk_credentials(ctx: Any = None) -> bool:
    """Keep operator credentials unavailable to HTTP callers by default."""
    allow_server = os.getenv("MCP_HTTP_ALLOW_SERVER_SPLUNK_CREDENTIALS", "").strip().lower()
    return allow_server != "true" and active_http_request(ctx) is not None
