"""Helpers for resolving an :class:`ITSIRequestConfig` from an MCP request."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastmcp.server.dependencies import get_http_request
from starlette.requests import Request

from mcp_itsi.client.http_client import ITSIClient
from mcp_itsi.config.headers import ITSIRequestConfig, extract_request_config
from mcp_itsi.config.settings import ITSIServerSettings, load_settings


@dataclass
class ITSICallContext:
    """Wraps a :class:`ITSIRequestConfig` with helpers for tools.

    Tools should never construct :class:`ITSIClient` directly; instead, do::

        async with ctx.client() as itsi:
            ...
    """

    request_config: ITSIRequestConfig
    settings: ITSIServerSettings

    def client(self) -> ITSIClient:
        return ITSIClient(self.request_config, timeout=self.settings.request_timeout_seconds)


def _active_http_request(mcp_ctx: Any) -> Request | None:
    request = getattr(getattr(mcp_ctx, "request_context", None), "request", None)
    if isinstance(request, Request):
        return request
    try:
        request = get_http_request()
    except RuntimeError:
        return None
    return request if isinstance(request, Request) else None


def build_call_context(
    mcp_ctx: Any,
    settings: ITSIServerSettings | None = None,
) -> ITSICallContext:
    """Resolve a per-request :class:`ITSICallContext`.

    Raises :class:`ValueError` when no Splunk host/credentials are available.
    """
    settings = settings or load_settings()
    request = _active_http_request(mcp_ctx)
    headers = dict(request.headers) if request is not None else {}
    cfg = extract_request_config(headers, settings, is_http_request=request is not None)
    return ITSICallContext(request_config=cfg, settings=settings)
