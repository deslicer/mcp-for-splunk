"""Decorators for MCP and Splunk operation tracing."""

import asyncio
import functools
import inspect
import logging
from collections.abc import Callable
from typing import Any, TypeVar

from .config import is_sentry_initialized, mcp_session_id, mcp_tool_name
from .spans import set_span_data, set_span_payload, set_span_status, start_span

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


def _is_coroutine_function(func) -> bool:
    """Check if a function is a coroutine function."""
    return asyncio.iscoroutinefunction(func) or inspect.iscoroutinefunction(func)


def _sanitize_kwargs(kwargs: dict) -> dict:
    """Sanitize keyword arguments for safe logging/tracing."""
    sensitive_keys = {"password", "token", "secret", "authorization", "api_key", "apikey"}
    sanitized = {}

    for key, value in kwargs.items():
        key_lower = key.lower()
        if any(s in key_lower for s in sensitive_keys):
            sanitized[key] = "***REDACTED***"
        elif isinstance(value, str) and len(value) > 500:
            sanitized[key] = f"{value[:100]}...(truncated, {len(value)} chars)"
        else:
            sanitized[key] = value

    return sanitized


def trace_mcp_tool(tool_name: str | None = None):
    """Decorator to trace MCP tool executions with Sentry spans."""

    def decorator(func: F) -> F:
        name = tool_name or func.__name__

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            if not is_sentry_initialized():
                return await func(*args, **kwargs)

            try:
                import sentry_sdk

                token = mcp_tool_name.set(name)

                try:
                    with start_span(
                        op="mcp.tool",
                        name=f"tools/call {name}",
                        description=f"Execute MCP tool: {name}",
                    ) as span:
                        set_span_data(span, "mcp.tool.name", name)
                        set_span_data(span, "mcp.method.name", "tools/call")

                        session_id = mcp_session_id.get()
                        if session_id:
                            set_span_data(span, "mcp.session.id", session_id)

                        sanitized_kwargs = _sanitize_kwargs(kwargs)
                        set_span_payload(span, "mcp.tool.arguments", sanitized_kwargs)

                        try:
                            result = await func(*args, **kwargs)
                            set_span_data(span, "mcp.tool.status", "success")

                            if isinstance(result, dict):
                                set_span_data(span, "mcp.tool.result_keys", list(result.keys()))

                            return result

                        except Exception as e:
                            set_span_data(span, "mcp.tool.status", "error")
                            set_span_data(span, "mcp.tool.error_type", type(e).__name__)
                            set_span_status(span, "internal_error")
                            sentry_sdk.capture_exception(e)
                            raise

                finally:
                    mcp_tool_name.reset(token)

            except ImportError:
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            if not is_sentry_initialized():
                return func(*args, **kwargs)

            try:
                import sentry_sdk

                token = mcp_tool_name.set(name)

                try:
                    with start_span(
                        op="mcp.tool",
                        name=f"tools/call {name}",
                    ) as span:
                        set_span_data(span, "mcp.tool.name", name)

                        try:
                            result = func(*args, **kwargs)
                            set_span_data(span, "mcp.tool.status", "success")
                            return result
                        except Exception as e:
                            set_span_data(span, "mcp.tool.status", "error")
                            set_span_status(span, "internal_error")
                            sentry_sdk.capture_exception(e)
                            raise
                finally:
                    mcp_tool_name.reset(token)

            except ImportError:
                return func(*args, **kwargs)

        if _is_coroutine_function(func):
            return async_wrapper  # type: ignore
        return sync_wrapper  # type: ignore

    return decorator


def trace_mcp_resource(resource_uri: str | None = None):
    """Decorator to trace MCP resource access with Sentry spans."""

    def decorator(func: F) -> F:
        uri = resource_uri or f"resource://{func.__name__}"

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            if not is_sentry_initialized():
                return await func(*args, **kwargs)

            try:
                import sentry_sdk

                with start_span(
                    op="mcp.resource",
                    name=f"resources/read {uri}",
                    description=f"Read MCP resource: {uri}",
                ) as span:
                    set_span_data(span, "mcp.resource.uri", uri)
                    set_span_data(span, "mcp.method.name", "resources/read")

                    try:
                        result = await func(*args, **kwargs)
                        set_span_data(span, "mcp.resource.status", "success")

                        if isinstance(result, str):
                            set_span_data(span, "mcp.resource.size_bytes", len(result.encode()))

                        return result
                    except Exception as e:
                        set_span_data(span, "mcp.resource.status", "error")
                        set_span_status(span, "internal_error")
                        sentry_sdk.capture_exception(e)
                        raise

            except ImportError:
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            if not is_sentry_initialized():
                return func(*args, **kwargs)

            try:
                import sentry_sdk

                with start_span(
                    op="mcp.resource",
                    name=f"resources/read {uri}",
                ) as span:
                    set_span_data(span, "mcp.resource.uri", uri)

                    try:
                        result = func(*args, **kwargs)
                        set_span_data(span, "mcp.resource.status", "success")
                        return result
                    except Exception as e:
                        set_span_data(span, "mcp.resource.status", "error")
                        set_span_status(span, "internal_error")
                        sentry_sdk.capture_exception(e)
                        raise

            except ImportError:
                return func(*args, **kwargs)

        if _is_coroutine_function(func):
            return async_wrapper  # type: ignore
        return sync_wrapper  # type: ignore

    return decorator


def trace_splunk_operation(operation: str):
    """Decorator to trace Splunk-specific operations."""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            if not is_sentry_initialized():
                return await func(*args, **kwargs)

            try:
                import sentry_sdk

                with start_span(
                    op="splunk.api",
                    name=f"splunk/{operation}",
                    description=f"Splunk operation: {operation}",
                ) as span:
                    set_span_data(span, "splunk.operation", operation)

                    query = kwargs.get("query")
                    if not query and args:
                        first_arg = args[0] if len(args) > 0 else None
                        if isinstance(first_arg, str) and (
                            "search" in first_arg.lower()
                            or first_arg.startswith("|")
                            or "index=" in first_arg.lower()
                        ):
                            query = first_arg

                    if query and isinstance(query, str):
                        set_span_payload(span,
                            "splunk.query_preview", query[:200] if len(query) > 200 else query
                        )
                        set_span_data(span, "splunk.query_length", len(query))

                    try:
                        result = await func(*args, **kwargs)
                        set_span_data(span, "splunk.status", "success")

                        if isinstance(result, dict):
                            if "results" in result and isinstance(result["results"], list):
                                set_span_data(span, "splunk.result_count", len(result["results"]))
                            elif "count" in result:
                                set_span_data(span, "splunk.result_count", result["count"])

                        return result

                    except Exception as e:
                        set_span_data(span, "splunk.status", "error")
                        set_span_data(span, "splunk.error_type", type(e).__name__)
                        set_span_status(span, "internal_error")
                        sentry_sdk.capture_exception(e)
                        raise

            except ImportError:
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            if not is_sentry_initialized():
                return func(*args, **kwargs)

            try:
                import sentry_sdk

                with start_span(
                    op="splunk.api",
                    name=f"splunk/{operation}",
                ) as span:
                    set_span_data(span, "splunk.operation", operation)

                    try:
                        result = func(*args, **kwargs)
                        set_span_data(span, "splunk.status", "success")
                        return result
                    except Exception as e:
                        set_span_data(span, "splunk.status", "error")
                        set_span_status(span, "internal_error")
                        sentry_sdk.capture_exception(e)
                        raise

            except ImportError:
                return func(*args, **kwargs)

        if _is_coroutine_function(func):
            return async_wrapper  # type: ignore
        return sync_wrapper  # type: ignore

    return decorator


# Convenience aliases
def trace_tool_call(tool_name: str):
    """Convenience decorator alias for trace_mcp_tool."""
    return trace_mcp_tool(tool_name)


def trace_resource_read(resource_uri: str):
    """Convenience decorator alias for trace_mcp_resource."""
    return trace_mcp_resource(resource_uri)
