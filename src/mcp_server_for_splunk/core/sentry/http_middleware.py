"""Sentry HTTP middleware for request tracing."""

import logging
import os
import time
import uuid
from typing import cast

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from .config import is_sentry_initialized, mcp_request_id, mcp_session_id
from .context import add_breadcrumb
from .spans import set_span_data, set_span_status, start_span

logger = logging.getLogger(__name__)


class SentryHTTPMiddleware(BaseHTTPMiddleware):
    """ASGI middleware for Sentry HTTP request tracing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        """Process HTTP request with Sentry tracing."""
        if not is_sentry_initialized():
            return cast(Response, await call_next(request))

        try:
            import sentry_sdk
        except ImportError:
            return cast(Response, await call_next(request))

        # Extract session ID from headers
        session_id = (
            request.headers.get("MCP-Session-ID")
            or request.headers.get("mcp-session-id")
            or request.headers.get("X-Session-ID")
            or request.headers.get("x-session-id")
        )

        # Normalize session ID (handle "id, id" format)
        if session_id and "," in session_id:
            session_id = session_id.split(",")[0].strip()

        # Generate request ID
        request_id = (
            request.headers.get("X-Request-ID")
            or request.headers.get("x-request-id")
            or str(uuid.uuid4())[:8]
        )

        # Set context for downstream use
        session_token = mcp_session_id.set(session_id)
        request_token = mcp_request_id.set(request_id)

        # Determine transaction name based on path
        path = request.url.path
        method = request.method

        if "/mcp" in path:
            transaction_name = f"MCP {method} {path}"
        else:
            transaction_name = f"{method} {path}"

        start_time = time.perf_counter()

        try:
            with start_span(name=transaction_name, op="http.server") as transaction:
                scope = sentry_sdk.get_isolation_scope()
                scope.set_tag("mcp.transport", "http")
                if session_id:
                    scope.set_tag("mcp.session.id", session_id)
                scope.set_tag("mcp.request.id", request_id)

                set_span_data(transaction, "http.method", method)
                # Prefer path over full URL so query-string secrets never leave the host
                # when SENTRY_SEND_PII is off (data_collection does not scrub span attrs).
                set_span_data(transaction, "http.path", path)

                if request.client and os.getenv("SENTRY_SEND_PII", "false").lower() == "true":
                    set_span_data(transaction, "client.ip", request.client.host)

                add_breadcrumb(
                    message=f"HTTP {method} {path}",
                    category="http.request",
                    level="info",
                    data={"method": method, "path": path, "session_id": session_id},
                )

                response = cast(Response, await call_next(request))

                duration_ms = (time.perf_counter() - start_time) * 1000
                set_span_data(transaction, "http.status_code", response.status_code)
                set_span_data(transaction, "http.duration_ms", round(duration_ms, 2))

                if response.status_code >= 500:
                    set_span_status(transaction, "internal_error")
                elif response.status_code >= 400:
                    set_span_status(transaction, "invalid_argument")
                else:
                    set_span_status(transaction, "ok")

                return response

        except Exception as e:
            sentry_sdk.capture_exception(e)
            raise

        finally:
            try:
                mcp_session_id.reset(session_token)
                mcp_request_id.reset(request_token)
            except Exception as e:
                logger.debug("Error resetting context: %s", e)
