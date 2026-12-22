"""Sentry SDK configuration and initialization."""

from __future__ import annotations

import logging
import os
from contextvars import ContextVar
from importlib.metadata import PackageNotFoundError, version
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sentry_sdk._types import Event, Hint

logger = logging.getLogger(__name__)

_sentry_sdk_available = False
try:
    import sentry_sdk

    _sentry_sdk_available = True
except ImportError:
    sentry_sdk = None  # type: ignore

_sentry_initialized = False

# Context variables for MCP request tracking
mcp_session_id: ContextVar[str | None] = ContextVar("mcp_session_id", default=None)
mcp_request_id: ContextVar[str | None] = ContextVar("mcp_request_id", default=None)
mcp_tool_name: ContextVar[str | None] = ContextVar("mcp_tool_name", default=None)


def is_sentry_initialized() -> bool:
    """Read current initialization state without copying a module-level boolean."""
    return _sentry_initialized


def _default_sentry_release() -> str:
    """Release name when SENTRY_RELEASE is unset. Uses the installed package version."""
    try:
        return f"mcp-server-for-splunk@{version('mcp-server-for-splunk')}"
    except PackageNotFoundError:
        return "mcp-server-for-splunk@unknown"


def is_sentry_enabled() -> bool:
    """Check if Sentry is enabled via environment configuration and SDK is available."""
    if not _sentry_sdk_available:
        return False
    dsn = os.getenv("SENTRY_DSN", "").strip()
    return bool(dsn)


def send_pii_enabled() -> bool:
    """Whether SENTRY_SEND_PII allows user data (tool arguments, queries, bodies) on spans."""
    return os.getenv("SENTRY_SEND_PII", "false").lower() == "true"


def _restricted_data_collection() -> dict[str, Any]:
    """Approximate previous send_default_pii=False behaviour under sentry-sdk 3."""
    return {
        "user_info": False,
        "http_bodies": [],
        "graphql": {
            "document": False,
            "variables": False,
        },
        "gen_ai": {
            "inputs": False,
            "outputs": False,
        },
        "mcp": {
            "inputs": False,
            "outputs": False,
        },
        "database_query_data": False,
        "queues": False,
        "http_headers": {
            "request": {
                "mode": "denylist",
                "terms": ["forwarded", "-ip", "remote-", "via", "-user"],
            },
        },
        "cookies": {
            "mode": "denylist",
            "terms": ["forwarded", "-ip", "remote-", "via", "-user"],
        },
        "url_query_params": {
            "mode": "denylist",
            "terms": ["forwarded", "-ip", "remote-", "via", "-user"],
        },
    }


def init_sentry() -> bool:
    """Initialize Sentry SDK. Returns True if initialized successfully."""
    global _sentry_initialized  # noqa: PLW0603 - read through is_sentry_initialized

    if _sentry_initialized:
        return True

    if not _sentry_sdk_available:
        logger.info("sentry-sdk not installed")
        return False

    dsn = os.getenv("SENTRY_DSN", "").strip()
    if not dsn:
        logger.info("SENTRY_DSN not set, Sentry disabled")
        return False

    try:
        from sentry_sdk.integrations.asyncio import AsyncioIntegration
        from sentry_sdk.integrations.httpx import HttpxIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration

        try:
            from sentry_sdk.integrations.mcp import MCPIntegration

            _mcp_integration_available = True
        except ImportError:
            MCPIntegration = None  # type: ignore  # noqa: N806
            _mcp_integration_available = False

        environment = os.getenv("SENTRY_ENVIRONMENT", "development")
        release = os.getenv("SENTRY_RELEASE") or _default_sentry_release()
        traces_sample_rate = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "1.0"))
        # sentry-sdk 3 replaced transaction profiling with continuous profiling.
        profile_session_sample_rate = float(
            os.getenv(
                "SENTRY_PROFILE_SESSION_SAMPLE_RATE",
                os.getenv("SENTRY_PROFILES_SAMPLE_RATE", "0.1"),
            )
        )
        debug = os.getenv("SENTRY_DEBUG", "false").lower() == "true"
        send_pii = send_pii_enabled()
        # sentry-sdk 3 removed init(enable_logs=...). Logging capture is controlled by
        # whether LoggingIntegration is registered (SENTRY_ENABLE_LOGS, default true).
        enable_logs = os.getenv("SENTRY_ENABLE_LOGS", "true").lower() == "true"

        def traces_sampler(sampling_context: dict) -> float:
            """Custom sampler - always trace MCP/tool ops, lower rate for health checks."""
            # Respect inbound W3C/Sentry sampling so propagated traces stay complete.
            parent_sampled = sampling_context.get("parent_sampled")
            if parent_sampled is not None:
                return 1.0 if parent_sampled else 0.0

            ctx = sampling_context.get("transaction_context", {})
            name = ctx.get("name", "")
            op = ctx.get("op", "")

            if "mcp" in op.lower() or "mcp" in name.lower() or "tool" in op.lower():
                return 1.0
            if "/health" in name or "health" in op.lower():
                return 0.01
            return traces_sample_rate

        integrations: list[Any] = [
            *([MCPIntegration()] if _mcp_integration_available else []),
            AsyncioIntegration(),
            StarletteIntegration(
                failed_request_status_codes={400, 401, 403, 404, 500, 502, 503},
            ),
            HttpxIntegration(),
        ]
        if enable_logs:
            integrations.append(
                LoggingIntegration(
                    level=logging.INFO,
                    event_level=logging.ERROR,
                    breadcrumb_level=logging.INFO,
                )
            )

        init_kwargs: dict[str, Any] = {
            "dsn": dsn,
            "environment": environment,
            "release": release,
            "debug": debug,
            "traces_sampler": traces_sampler,
            "profile_session_sample_rate": profile_session_sample_rate,
            "auto_session_tracking": True,
            "integrations": integrations,
            "attach_stacktrace": True,
            "max_breadcrumbs": 100,
            # SDK 3 removed before_send_transaction. Session/request tags for traces
            # come from isolation-scope tags (set_mcp_context / HTTP middleware) and
            # per-span attributes; error events still go through before_send.
            "before_send": _before_send_hook,
        }
        if not send_pii:
            init_kwargs["data_collection"] = _restricted_data_collection()

        sentry_sdk.init(**init_kwargs)

        _sentry_initialized = True
        logger.info(
            "Sentry initialized (env=%s, release=%s, mcp=%s)",
            environment,
            release,
            "yes" if _mcp_integration_available else "no",
        )
        return True

    except ImportError as e:
        logger.warning("Sentry SDK import error: %s", e)
        return False
    except Exception as e:
        logger.error("Failed to initialize Sentry: %s", e)
        return False


def _before_send_hook(event: Event, hint: Hint) -> Event | None:
    """Enrich error events with MCP context before sending to Sentry."""
    try:
        session_id = mcp_session_id.get()
        request_id = mcp_request_id.get()
        tool_name = mcp_tool_name.get()

        if "tags" not in event:
            event["tags"] = {}

        if session_id:
            event["tags"]["mcp.session.id"] = session_id
        if request_id:
            event["tags"]["mcp.request.id"] = request_id
        if tool_name:
            event["tags"]["mcp.tool.name"] = tool_name

        if "extra" not in event:
            event["extra"] = {}

        event["extra"]["mcp_context"] = {
            "session_id": session_id,
            "request_id": request_id,
            "tool_name": tool_name,
        }

    except Exception as e:
        logger.debug("Error enriching event: %s", e)

    return event

