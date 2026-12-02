"""
Modular MCP Server for Splunk

This is the new modular version that uses the core framework for
automatic discovery and loading of tools, resources, and prompts.
"""

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from importlib.metadata import entry_points

from dotenv import load_dotenv
from fastmcp import Context, FastMCP
from fastmcp.server.dependencies import get_http_headers, get_http_request
from fastmcp.server.middleware import Middleware, MiddlewareContext
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp_server_for_splunk.cli.paths import source_checkout
from mcp_server_for_splunk.core.base import SplunkContext
from mcp_server_for_splunk.core.client_config_cache import (
    ClientConfigCache,
    ClientConfigCacheKeyResolver,
    normalize_header_token,
)
from mcp_server_for_splunk.core.http_session_mode import HttpSessionModeAdvertiser
from mcp_server_for_splunk.core.http_session_mode_middleware import HttpSessionModeHeaderMiddleware
from mcp_server_for_splunk.core.inbound_auth import (
    InboundAuthConfigError,
    auth_disabled,
    enforce_http_auth_policy,
    server_token_verifier,
)
from mcp_server_for_splunk.core.loader import ComponentLoader
from mcp_server_for_splunk.core.otel import (
    OtelJsonFormatter,
    OtelToolSpanMiddleware,
    init_otel,
    instrument_httpx,
    instrument_starlette,
    is_otel_enabled,
)
from mcp_server_for_splunk.core.sentry import init_sentry
from mcp_server_for_splunk.core.session_disconnect_middleware import SessionDisconnectMiddleware
from mcp_server_for_splunk.core.shared_context import http_headers_context
from mcp_server_for_splunk.core.utils import extract_client_config_from_headers, parse_verify_flag
from mcp_server_for_splunk.routes import setup_health_routes

_sentry_enabled = init_sentry()
if _sentry_enabled:
    from mcp_server_for_splunk.core.sentry import SentryHTTPMiddleware, SentryMCPMiddleware

# Checkout-only contrib packages live beside src, outside the installed package.
# File-based FastMCP launches otherwise put only the server directory on sys.path.
_checkout = source_checkout()
if _checkout is not None and str(_checkout) not in sys.path:
    sys.path.insert(0, str(_checkout))

# Load .env before reading MCP_SPLUNK_* or MCP_LOG_LEVEL from the environment.
# stdio launches often rely on a cwd .env file rather than client-supplied env vars.
load_dotenv()

# Runtime files belong to the working directory, never the installed package.
log_dir = os.path.join(os.getcwd(), "logs")
os.makedirs(log_dir, exist_ok=True)

# Enhanced logging configuration (configurable via MCP_LOG_LEVEL)
# Resolve log level from environment with safe defaults
LOG_LEVEL_NAME = os.getenv("MCP_LOG_LEVEL", "INFO").upper()
LOG_LEVEL = getattr(logging, LOG_LEVEL_NAME, logging.INFO)

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(log_dir, "mcp_splunk_server.log")),
        logging.StreamHandler(),
    ],
)

# Map Python logging level to uvicorn's expected string level
_UVICORN_LEVEL_MAP = {
    logging.DEBUG: "debug",
    logging.INFO: "info",
    logging.WARNING: "warning",
    logging.ERROR: "error",
    logging.CRITICAL: "critical",
}
UVICORN_LOG_LEVEL = _UVICORN_LEVEL_MAP.get(LOG_LEVEL, "info")
logger = logging.getLogger(__name__)

# Suppress noisy Pydantic JSON schema warnings for non-serializable defaults
try:
    import warnings as _warnings

    from pydantic.json_schema import PydanticJsonSchemaWarning

    _warnings.filterwarnings(
        "ignore",
        category=PydanticJsonSchemaWarning,
        message="Default value .* is not JSON serializable; excluding default from JSON schema",
    )
except Exception:  # nosec B110
    pass  # Intentionally suppressed: warning filter is optional, not critical

# Dual-era cache: X-Session-ID → MCP-Session-ID (legacy) → Splunk identity hash.
# Modern 2026-07-28 connections may have no MCP-Session-ID.
HEADER_CLIENT_CONFIG_CACHE = ClientConfigCache()
_CACHE_KEY_RESOLVER = ClientConfigCacheKeyResolver()

# Session correlation for logs
current_session_id: ContextVar[str] = ContextVar("current_session_id", default="-")

# Ensure every LogRecord has a 'session' attribute to avoid formatting errors
_old_record_factory = logging.getLogRecordFactory()


def _record_factory(*args, **kwargs):
    record = _old_record_factory(*args, **kwargs)
    if not hasattr(record, "session"):
        try:
            record.session = current_session_id.get()
        except Exception:
            record.session = "-"
    return record


logging.setLogRecordFactory(_record_factory)


# ------------------------------
# OpenTelemetry (optional distributed tracing)
# ------------------------------
# Activates only when the [otel] extra is installed and
# OTEL_EXPORTER_OTLP_ENDPOINT is set. When enabled, log records gain trace IDs
# and are re-formatted as JSON so logs can be correlated with traces.
# _otel_enabled reflects a *successful* init_otel(), so downstream middleware
# and instrumentation never run against a half-initialized provider.
_otel_enabled = False
if is_otel_enabled():
    try:
        if init_otel() is not None:
            _otel_enabled = True
            _json_formatter = OtelJsonFormatter()
            for _handler in logging.getLogger().handlers:
                _handler.setFormatter(_json_formatter)
            logger.info("OpenTelemetry tracing and JSON logging enabled")
        else:
            logger.warning(
                "OTEL_EXPORTER_OTLP_ENDPOINT is set but OpenTelemetry "
                "initialization failed; tracing disabled"
            )
    except Exception as _otel_err:  # nosec B110 - tracing is best-effort
        logger.warning("OpenTelemetry setup failed: %s", _otel_err)


# ------------------------------
# Session / client-config cache keys (dual-era)
# ------------------------------
def _normalize_session_id(value: str | None) -> str | None:
    """Normalize comma-duplicated session header values to one token."""
    return normalize_header_token(value)


def _extract_session_id_from_headers(headers: dict) -> str | None:
    """Resolve a dual-era cache key from headers (X-Session-ID preferred)."""
    return _CACHE_KEY_RESOLVER.resolve(headers, mcp_session_id=None)


# ------------------------------
# Plugin loading (entry points)
# ------------------------------
# Group name can be overridden for testing/advanced scenarios
PLUGIN_GROUP = os.getenv("MCP_PLUGIN_GROUP", "mcp_splunk.plugins")


def load_plugins(mcp: FastMCP, root_app: Starlette | None = None) -> int:
    """Load premium/third-party plugins via Python entry points.

    Each plugin must expose a callable `setup(mcp, root_app=None)`.
    Set MCP_DISABLE_PLUGINS=true to skip loading.
    """
    try:
        if os.getenv("MCP_DISABLE_PLUGINS", "false").lower() == "true":
            logger.info("Plugin loading disabled by MCP_DISABLE_PLUGINS")
            return 0
    except Exception:  # nosec B110
        pass  # Intentionally suppressed: env var check is best-effort

    loaded = 0
    try:
        # Prefer modern .select API; if unavailable, no plugins
        try:
            eps = entry_points().select(group=PLUGIN_GROUP)  # type: ignore[attr-defined]
        except Exception:
            eps = []

        # Track loaded plugins on the FastMCP instance so the toolset
        # filter middleware and /health endpoint can query them. List of
        # {"name": str} dicts; future fields (version, prefix, ...) can
        # be added without breaking consumers.
        if not hasattr(mcp, "_loaded_plugins"):
            mcp._loaded_plugins = []
        existing_names = {p["name"] for p in mcp._loaded_plugins}

        for ep in eps:
            ep_name = getattr(ep, "name", str(ep))
            try:
                setup = ep.load()
                setup(mcp=mcp, root_app=root_app)
                loaded += 1
                if ep_name not in existing_names:
                    mcp._loaded_plugins.append({"name": ep_name})
                    existing_names.add(ep_name)
                logger.info("Loaded plugin: %s", ep_name)
            except Exception as e:
                logger.warning("Plugin %s failed during setup: %s", ep_name, e)
    except Exception as e:
        logger.warning("Plugin discovery failed: %s", e)

    logger.info("Plugins loaded: %d", loaded)
    return loaded


def install_toolset_filter(mcp: FastMCP) -> bool:
    """Install :class:`ToolsetFilterMiddleware` on the host server.

    The known-toolsets callable is evaluated lazily per request, so any
    plugins loaded after this helper runs are still picked up. The
    universe is ``{"splunk"}`` (the host's own toolset) unioned with
    every entry-point name recorded on ``mcp._loaded_plugins``.

    Returns the value of :meth:`ToolsetFilterMiddleware.install_once`
    (``True`` on first install, ``False`` if already installed).
    """
    from mcp_server_for_splunk.core.toolset_filter import ToolsetFilterMiddleware

    def _known() -> set[str]:
        plugin_names = {p["name"] for p in getattr(mcp, "_loaded_plugins", [])}
        return {"splunk"} | plugin_names

    return ToolsetFilterMiddleware.install_once(mcp, known_toolsets=_known)


def _cache_summary(include_values: bool = True) -> dict:
    """Return a sanitized summary of the header client-config cache.

    When include_values=True, includes key/value pairs with sensitive values masked.
    Sensitive keys: '*password*', 'authorization', 'token'.
    """
    try:
        summary: dict[str, dict | list[str]] = {}
        for session_key, cfg in HEADER_CLIENT_CONFIG_CACHE.items():
            if not include_values:
                summary[session_key] = list(cfg.keys())
                continue

            sanitized: dict[str, object] = {}
            for k, v in cfg.items():
                k_lower = k.lower()
                if any(s in k_lower for s in ["password", "authorization", "token"]):
                    sanitized[k] = "***"
                else:
                    sanitized[k] = v
            summary[session_key] = sanitized
        return summary
    except Exception:
        return {"error": "unavailable"}


# ASGI Middleware to capture HTTP headers
class HeaderCaptureMiddleware(BaseHTTPMiddleware):
    """
    ASGI middleware that captures HTTP headers and stores them in a context variable
    so they can be accessed by MCP middleware downstream.
    """

    async def dispatch(self, request: Request, call_next):
        """Capture headers and store in context variable before processing request."""
        token = None
        try:
            # Convert headers to dict (case-insensitive)
            headers = dict(request.headers)
            logger.debug(f"Captured headers: {list(headers.keys())}")

            # Set session correlation id as early as possible for all downstream logs
            session_key = _extract_session_id_from_headers(headers) or "-"
            token = current_session_id.set(session_key)

            logger.info("HeaderCaptureMiddleware: Processing request to %s", request.url.path)

            # Store headers in context variable
            http_headers_context.set(headers)
            logger.debug(f"Captured headers: {list(headers.keys())}")

            # Log header extraction for debugging
            splunk_headers = {k: v for k, v in headers.items() if k.lower().startswith("x-splunk-")}
            if splunk_headers:
                logger.debug("Captured Splunk headers: %s", list(splunk_headers.keys()))
            else:
                logger.debug("No Splunk headers found. Available headers: %s", list(headers.keys()))

            # Extract and attach client config to the Starlette request state for tools to use
            try:
                client_config = extract_client_config_from_headers(headers)
                if client_config:
                    # Attach to request.state so BaseTool can retrieve it
                    request.state.client_config = client_config
                    logger.debug(
                        "HeaderCaptureMiddleware: attached client_config to request.state (keys=%s)",
                        list(client_config.keys()),
                    )

                    # Persist for subsequent Streamable HTTP requests (dual-era key)
                    session_key = _extract_session_id_from_headers(headers)
                    if session_key:
                        HEADER_CLIENT_CONFIG_CACHE.set(session_key, client_config)
                        logger.debug(
                            "HeaderCaptureMiddleware: cached client_config for key %s (keys=%s)",
                            session_key,
                            list(client_config.keys()),
                        )
            except Exception as e:
                logger.warning(f"Failed to attach client_config to request.state: {e}")

        except Exception as e:
            logger.error(f"Error capturing HTTP headers: {e}")
            # Set empty dict as fallback
            http_headers_context.set({})

        # Continue processing the request
        try:
            response = await call_next(request)
            return response
        finally:
            # Reset session correlation id for this request
            if token is not None:
                try:
                    current_session_id.reset(token)
                except Exception:  # nosec B110
                    pass  # Intentionally suppressed: ContextVar reset is best-effort cleanup


def extract_client_config_from_env() -> dict | None:
    """
    Extract Splunk configuration from MCP client environment variables.

    These are separate from server environment variables and allow
    MCP clients to provide their own Splunk connection settings.

    Returns:
        Dict with Splunk configuration from client environment
    """
    client_config = {}

    # Check for MCP client-specific environment variables
    env_mapping = {  # nosec B105 - these are config key names, not passwords
        "MCP_SPLUNK_HOST": "splunk_host",
        "MCP_SPLUNK_PORT": "splunk_port",
        "MCP_SPLUNK_USERNAME": "splunk_username",
        "MCP_SPLUNK_PASSWORD": "splunk_password",
        "MCP_SPLUNK_TOKEN": "splunk_token",
        "MCP_SPLUNK_SESSION_TOKEN": "splunk_session_token",
        "MCP_SPLUNK_SCHEME": "splunk_scheme",
        "MCP_SPLUNK_VERIFY_SSL": "splunk_verify_ssl",
        "MCP_SPLUNK_WEB_URL": "splunk_web_url",
        "MCP_SPLUNK_WEB_PORT": "splunk_web_port",
        "MCP_SPLUNK_WEB_LOCALE": "splunk_web_locale",
    }

    for env_var, config_key in env_mapping.items():
        env_value = os.getenv(env_var)
        if env_value:
            # Handle type conversions
            if config_key in ("splunk_port", "splunk_web_port"):
                client_config[config_key] = int(env_value)
            elif config_key == "splunk_verify_ssl":
                client_config[config_key] = parse_verify_flag(env_value)
            else:
                client_config[config_key] = env_value

    return client_config if client_config else None


@asynccontextmanager
async def splunk_lifespan(server: FastMCP) -> AsyncIterator[SplunkContext]:
    """Manage Splunk connection lifecycle with client configuration support"""
    logger.info("Initializing Splunk connection with client configuration support...")
    service = None
    is_connected = False
    client_config = None

    try:
        # Check for MCP client configuration from environment (for stdio transport)
        client_config = extract_client_config_from_env()

        if client_config:
            logger.info("Found MCP client configuration in environment variables")
            logger.info(f"Client config keys: {list(client_config.keys())}")

        # Import the safe version that doesn't raise exceptions
        from mcp_server_for_splunk.client.splunk_client import get_splunk_service_safe

        service = get_splunk_service_safe(client_config)

        if service:
            config_source = "client environment" if client_config else "server environment"
            logger.info(f"Splunk connection established successfully using {config_source}")
            is_connected = True
        else:
            logger.warning("Splunk connection failed - running in degraded mode")
            logger.warning("Some tools will not be available until Splunk connection is restored")

        # Create the context with client configuration
        context = SplunkContext(
            service=service, is_connected=is_connected, client_config=client_config
        )

        # Load all components using the modular framework
        logger.info("Loading MCP components...")
        component_loader = ComponentLoader(server)
        results = component_loader.load_all_components()

        logger.info(f"Successfully loaded components: {results}")

        # Store component loading results on the MCP server instance globally for health endpoints to access
        # This ensures health endpoints can access the data even when called outside the lifespan context
        server._component_loading_results = results
        server._splunk_context = context

        yield context

    except Exception as e:
        logger.error(f"Unexpected error during server initialization: {str(e)}")
        logger.exception("Full traceback:")
        # Still yield a context with no service to allow MCP server to start
        yield SplunkContext(service=None, is_connected=False, client_config=client_config)
    finally:
        logger.info("Shutting down Splunk connection")


async def ensure_components_loaded(server: FastMCP) -> None:
    """Ensure components are loaded at server startup, not just during MCP lifespan"""
    logger.info("Ensuring components are loaded at server startup...")

    try:
        # Check if components are already loaded
        if hasattr(server, "_component_loading_results") and server._component_loading_results:
            logger.info("Components already loaded, skipping startup loading")
            return

        # Initialize Splunk context for component loading
        client_config = extract_client_config_from_env()

        # Import the safe version that doesn't raise exceptions
        from mcp_server_for_splunk.client.splunk_client import get_splunk_service_safe

        service = get_splunk_service_safe(client_config)
        is_connected = service is not None

        if service:
            config_source = "client environment" if client_config else "server environment"
            logger.info(f"Splunk connection established for startup loading using {config_source}")
        else:
            logger.warning("Splunk connection failed during startup - components will still load")

        # Create context for component loading
        context = SplunkContext(
            service=service, is_connected=is_connected, client_config=client_config
        )

        # Load components at startup
        logger.info("Loading MCP components at server startup...")
        component_loader = ComponentLoader(server)
        results = component_loader.load_all_components()

        # Store results for health endpoints
        server._component_loading_results = results
        server._splunk_context = context

        logger.info(f"Successfully loaded components at startup: {results}")

    except Exception as e:
        logger.error(f"Error during startup component loading: {str(e)}")
        logger.exception("Full traceback:")
        # Set default values so health endpoints don't crash
        server._component_loading_results = {"tools": 0, "resources": 0, "prompts": 0}
        server._splunk_context = SplunkContext(service=None, is_connected=False, client_config=None)


# Initialize FastMCP with lifespan so tools can access the shared SplunkContext.
# Components are still preloaded below for fastmcp CLI and health endpoint compatibility.
# Optionally load auth verifier dynamically (module:attr) or via Supabase API fallback
auth_verifier = None
# Disable entirely (HTTP serving still requires loopback or an explicit ack; see main()).
if auth_disabled():
    if (os.getenv("MCP_SERVER_TOKEN") or "").strip():
        raise InboundAuthConfigError(
            "MCP_AUTH_DISABLED=true conflicts with MCP_SERVER_TOKEN. Remove MCP_AUTH_DISABLED."
        )
    logger.warning("Auth disabled via MCP_AUTH_DISABLED=true")
else:
    # Highest priority: dynamic provider path from env
    provider_spec = (os.getenv("MCP_AUTH_PROVIDER") or "").strip()
    if provider_spec:
        try:
            import importlib
            import inspect

            module_name, attr_name = None, None
            if ":" in provider_spec:
                module_name, attr_name = provider_spec.split(":", 1)
            else:
                parts = provider_spec.rsplit(".", 1)
                if len(parts) == 2:
                    module_name, attr_name = parts[0], parts[1]
            if module_name and attr_name:
                mod = importlib.import_module(module_name)
                target = getattr(mod, attr_name)
                kwargs_str = (os.getenv("MCP_AUTH_PROVIDER_KWARGS") or "").strip()
                kwargs = {}
                if kwargs_str:
                    try:
                        kwargs = json.loads(kwargs_str)
                    except json.JSONDecodeError as _json_err:
                        logger.error(
                            "Invalid MCP_AUTH_PROVIDER_KWARGS JSON (length=%s): %s",
                            len(kwargs_str),
                            _json_err,
                        )
                        raise SystemExit(
                            "Invalid MCP_AUTH_PROVIDER_KWARGS JSON. Fix the JSON or unset MCP_AUTH_PROVIDER_KWARGS."
                        ) from _json_err
                if callable(target):
                    try:
                        sig = inspect.signature(target)
                        params = sig.parameters
                        required = [
                            p
                            for p in params.values()
                            if p.default is inspect._empty
                            and p.kind
                            in (
                                inspect.Parameter.POSITIONAL_ONLY,
                                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                inspect.Parameter.KEYWORD_ONLY,
                            )
                        ]
                        accepts_var_kw = any(
                            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
                        )
                        if kwargs:
                            if accepts_var_kw:
                                call_kwargs = kwargs
                            else:
                                call_kwargs = {k: v for k, v in kwargs.items() if k in params}
                            auth_verifier = target(**call_kwargs)
                        else:
                            if required:
                                logger.warning(
                                    "Dynamic auth provider '%s' requires arguments but none provided; set MCP_AUTH_PROVIDER_KWARGS",
                                    provider_spec,
                                )
                                auth_verifier = None
                            else:
                                auth_verifier = target()
                    except (ValueError, TypeError) as _sig_err:
                        logger.warning(
                            "Dynamic auth provider '%s' signature inspection/call issue: %s",
                            provider_spec,
                            _sig_err,
                        )
                        try:
                            auth_verifier = target()
                        except Exception as fallback_err:
                            logger.debug(
                                "Dynamic auth provider '%s' fallback bare call failed: %s",
                                provider_spec,
                                fallback_err,
                            )
                            auth_verifier = None
                else:
                    auth_verifier = target
                if auth_verifier:
                    logger.info("Using dynamic auth provider: %s", provider_spec)
            else:
                logger.error("Invalid MCP_AUTH_PROVIDER format: %s", provider_spec)
                raise SystemExit(
                    "MCP_AUTH_PROVIDER is set but invalid. Set MCP_AUTH_DISABLED=true to bypass."
                )
        except Exception as _e:
            logger.error("Failed to import dynamic auth provider '%s': %s", provider_spec, _e)
            raise SystemExit(
                "MCP_AUTH_PROVIDER is set but failed to load. Set MCP_AUTH_DISABLED=true to bypass."
            ) from _e

        # If a provider was specified but did not yield a verifier, fail fast for security
        if auth_verifier is None:
            logger.error("MCP_AUTH_PROVIDER is set but no auth provider instance was created.")
            raise SystemExit(
                "Auth provider missing. Set MCP_AUTH_DISABLED=true to explicitly disable auth."
            )
        if (os.getenv("MCP_SERVER_TOKEN") or "").strip():
            logger.warning("MCP_SERVER_TOKEN is ignored because MCP_AUTH_PROVIDER is set")
    else:
        auth_verifier = server_token_verifier()
        if auth_verifier is not None:
            logger.info("Using shared bearer secret auth (MCP_SERVER_TOKEN)")

# Handshake-era (pre-2026-07-28) Streamable HTTP can require sticky sessions.
# Modern era is sessionless; MCP_STATELESS_HTTP still relaxes handshake-era coupling.
# Default true so LB deployments work with both eras unless explicitly disabled.
STATELESS_HTTP = os.getenv("MCP_STATELESS_HTTP", "true").strip().lower() == "true"
JSON_RESPONSE = os.getenv("MCP_JSON_RESPONSE", "true").strip().lower() == "true"
HOST_ORIGIN_PROTECTION = os.getenv("FASTMCP_HTTP_HOST_ORIGIN_PROTECTION", "auto")
HTTP_SESSION_MODE = HttpSessionModeAdvertiser.from_env()

mcp = FastMCP(
    name="MCP Server for Splunk",
    version=HTTP_SESSION_MODE.version,
    auth=auth_verifier,
    lifespan=splunk_lifespan,
)

# Import and setup health routes
setup_health_routes(mcp, advertiser=HTTP_SESSION_MODE)

# NOTE: Plugins are loaded once after the Starlette app is created so plugins can
# register both MCP-level and HTTP-level integrations in a single call.

# Ensure components are loaded when module is imported for fastmcp cli compatibility
# Load components synchronously during module initialization
try:
    if not hasattr(mcp, "_component_loading_results"):
        logger.info("Loading MCP components during module initialization...")

        # Load components synchronously (non-async version)
        # Create minimal context for component loading
        client_config = extract_client_config_from_env()

        # Import the safe version that doesn't raise exceptions
        from mcp_server_for_splunk.client.splunk_client import get_splunk_service_safe

        service = get_splunk_service_safe(client_config)
        is_connected = service is not None

        if service:
            config_source = "client environment" if client_config else "server environment"
            logger.info(
                f"Splunk connection established for module initialization using {config_source}"
            )
        else:
            logger.warning(
                "Splunk connection failed during module initialization - components will still load"
            )

        # Create context for component loading
        context = SplunkContext(
            service=service, is_connected=is_connected, client_config=client_config
        )

        # Load components synchronously
        from mcp_server_for_splunk.core.loader import ComponentLoader

        component_loader = ComponentLoader(mcp)
        results = component_loader.load_all_components()

        # Store results for health endpoints
        mcp._component_loading_results = results
        mcp._splunk_context = context

        logger.info(f"✅ Components loaded during module initialization: {results}")

except Exception as e:
    logger.warning(f"Could not load components during module initialization: {e}")
    logger.warning("Components will be loaded during server startup instead")
    # Set default values so server can still start
    mcp._component_loading_results = {"tools": 0, "resources": 0, "prompts": 0}
    mcp._splunk_context = SplunkContext(service=None, is_connected=False, client_config=None)


# Middleware to extract client configuration from HTTP headers
class ClientConfigMiddleware(Middleware):
    """
    Middleware to extract client configuration from HTTP headers for tools to use.

    This middleware allows MCP clients to provide Splunk configuration
    via HTTP headers instead of environment variables.
    """

    def __init__(self):
        super().__init__()
        self.client_config_cache = {}
        logger.info("ClientConfigMiddleware initialized")

    async def on_request(self, context: MiddlewareContext, call_next):
        """Handle all MCP requests and extract client configuration from headers if available."""

        # Log context information for debugging
        session_id_val = getattr(context, "session_id", None)
        logger.info(
            "ClientConfigMiddleware: processing %s (session_id=%s)", context.method, session_id_val
        )

        # Set session correlation id for downstream logs (including splunklib binding)
        # Prefer explicit session id; otherwise try X-Session-ID header; else '-'
        headers = {}
        try:
            headers = http_headers_context.get({})
            logger.debug(
                "ClientConfigMiddleware: http_headers_context contains %d headers", len(headers)
            )
        except Exception as e:
            logger.debug("ClientConfigMiddleware: failed to get http_headers_context: %s", e)
            headers = {}
        derived_session = session_id_val or _extract_session_id_from_headers(headers) or "-"
        token = current_session_id.set(derived_session)

        client_config = None

        # Try to access HTTP headers from context variable (set by ASGI middleware)
        try:
            headers = http_headers_context.get({})

            # Dual-era cache key (X-Session-ID → MCP-Session-ID → Splunk identity)
            session_key = _CACHE_KEY_RESOLVER.resolve(
                headers, mcp_session_id=getattr(context, "session_id", None)
            )

            if headers:
                logger.info(
                    "ClientConfigMiddleware: found HTTP headers (keys=%s)",
                    list(headers.keys()),
                )

                client_config = extract_client_config_from_headers(headers)

                if client_config:
                    logger.info(
                        "ClientConfigMiddleware: extracted client_config from headers (keys=%s, cache_key=%s)",
                        list(client_config.keys()),
                        session_key,
                    )
                    if session_key:
                        self.client_config_cache[session_key] = client_config
                        HEADER_CLIENT_CONFIG_CACHE.set(session_key, client_config)
                else:
                    logger.debug("No Splunk headers found in HTTP request")
            else:
                logger.debug("No HTTP headers found in context variable")

            if not client_config and session_key:
                client_config = self.client_config_cache.get(
                    session_key
                ) or HEADER_CLIENT_CONFIG_CACHE.get(session_key)
                if client_config:
                    logger.info(
                        "ClientConfigMiddleware: using cached client_config for key %s",
                        session_key,
                    )

            # Write per-request config and session into context state for tools
            try:
                if (
                    client_config
                    and hasattr(context, "fastmcp_context")
                    and context.fastmcp_context
                ):
                    effective_session = session_key or derived_session
                    current_session_id.set(effective_session)
                    await context.fastmcp_context.set_state("client_config", client_config)
                    if effective_session:
                        await context.fastmcp_context.set_state("session_id", effective_session)
                    _redact_keys = {
                        "splunk_password",
                        "splunk_token",
                        "splunk_session_token",
                    }
                    logger.info(
                        "ClientConfigMiddleware: wrote client_config to context state (keys=%s, session=%s, config=%s)",
                        list(client_config.keys()),
                        effective_session,
                        {k: ("***" if k in _redact_keys else v) for k, v in client_config.items()},
                    )
                elif client_config:
                    logger.warning(
                        "ClientConfigMiddleware: client_config extracted but context.fastmcp_context not available (has_attr=%s, is_none=%s)",
                        hasattr(context, "fastmcp_context"),
                        (
                            context.fastmcp_context is None
                            if hasattr(context, "fastmcp_context")
                            else "N/A"
                        ),
                    )
            except Exception as e:
                logger.warning(
                    f"ClientConfigMiddleware: failed to set context state: {e}", exc_info=True
                )

        except Exception as e:
            logger.error(f"Error extracting client config from headers: {e}")
            logger.exception("Full traceback:")

        # Do not write per-request client_config into global lifespan context to avoid cross-session leakage

        # If this request is a session termination, clean up cached credentials
        try:
            if isinstance(getattr(context, "method", None), str):
                if context.method in ("session/terminate", "session/end", "session/close"):
                    headers = headers if isinstance(headers, dict) else {}
                    session_key = _CACHE_KEY_RESOLVER.resolve(
                        headers, mcp_session_id=getattr(context, "session_id", None)
                    )
                    if session_key and session_key in self.client_config_cache:
                        self.client_config_cache.pop(session_key, None)
                        logger.info(
                            "ClientConfigMiddleware: cleared cached client_config for key %s",
                            session_key,
                        )
                    if session_key and session_key in HEADER_CLIENT_CONFIG_CACHE:
                        HEADER_CLIENT_CONFIG_CACHE.clear(session_key)
                        logger.info(
                            "ClientConfigMiddleware: cleared global cached client_config for key %s",
                            session_key,
                        )
        except Exception:  # nosec B110
            pass  # Intentionally suppressed: cache eviction is best-effort

        # Continue with the request
        try:
            result = await call_next(context)
            return result
        finally:
            # Clear session correlation after request completes
            try:
                current_session_id.reset(token)
            except Exception:  # nosec B110
                pass  # Intentionally suppressed: ContextVar reset is best-effort cleanup


# Add the middleware to the server
mcp.add_middleware(ClientConfigMiddleware())
mcp.add_middleware(SessionDisconnectMiddleware())

# Add Sentry MCP middleware if enabled
if _sentry_enabled:
    try:
        mcp.add_middleware(SentryMCPMiddleware())
        logger.info("Sentry MCP middleware added for request tracing")
    except Exception as e:
        logger.warning("Failed to add Sentry MCP middleware: %s", e)

# Add OpenTelemetry per-tool span middleware if enabled
if _otel_enabled:
    try:
        mcp.add_middleware(OtelToolSpanMiddleware())
        logger.info("OpenTelemetry tool span middleware added")
    except Exception as e:
        logger.warning("Failed to add OpenTelemetry MCP middleware: %s", e)


# Sentry test endpoint for verifying integration
@mcp.custom_route("/sentry-test", methods=["GET"])
async def sentry_test_endpoint(request) -> JSONResponse:
    """Test endpoint to verify Sentry integration is working.

    Query params:
        error=true - Trigger a test error
    """
    import time

    if not _sentry_enabled:
        return JSONResponse(
            {
                "status": "disabled",
                "message": "Sentry is not enabled. Set SENTRY_DSN in environment.",
                "hint": "Add SENTRY_DSN to your .env file",
            }
        )

    try:
        import sentry_sdk

        from mcp_server_for_splunk.core.sentry.spans import set_span_data, start_span

        trigger_error = request.query_params.get("error", "").lower() == "true"

        # Create a test root span with proper MCP attributes
        with start_span(name="GET /sentry-test", op="http.test") as transaction:
            scope = sentry_sdk.get_isolation_scope()
            scope.set_tag("test.type", "http_endpoint")
            scope.set_tag("mcp.transport", "http")
            set_span_data(transaction, "test.timestamp", time.time())

            # Create child spans
            with start_span(name="Validate Request", op="test.validate"):
                await asyncio.sleep(0.01)

            with start_span(name="Process Test", op="test.process"):
                await asyncio.sleep(0.02)

                # Send a test message
                sentry_sdk.capture_message(
                    f"HTTP Sentry test from MCP Server at {time.strftime('%H:%M:%S')}", level="info"
                )

            if trigger_error:
                with start_span(name="Trigger Error", op="test.error"):
                    raise ValueError("Test error triggered via /sentry-test?error=true")

        return JSONResponse(
            {
                "status": "success",
                "message": "Test span and message sent to Sentry!",
                "dsn_configured": True,
                "check": {
                    "performance": "Check Sentry Performance/Traces for 'GET /sentry-test' span",
                    "issues": "Check Sentry Issues tab for the test message",
                },
                "trigger_error_url": "/sentry-test?error=true",
            }
        )
    except ValueError as e:
        # Let Sentry capture this
        import sentry_sdk

        sentry_sdk.capture_exception(e)
        return JSONResponse(
            {
                "status": "error_captured",
                "message": str(e),
                "note": "This error was captured by Sentry - check your Issues dashboard!",
            },
            status_code=500,
        )
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)}, status_code=500)


# Legacy health check resource for MCP Inspector compatibility
@mcp.resource("health://status")
def health_check_resource() -> str:
    """Health check endpoint for Docker and load balancers"""
    return "OK"


# Add more test resources for MCP Inspector testing
@mcp.resource("info://server")
def server_info() -> str:
    """Server information and capabilities"""
    payload = {
        "name": "MCP Server for Splunk",
        "transport": "http",
        "capabilities": ["tools", "resources", "prompts"],
        "description": "Modular MCP Server providing Splunk integration",
        "status": "running",
    }
    payload.update(HTTP_SESSION_MODE.as_server_info_fields())
    return json.dumps(payload)


# Hot reload endpoint for development
@mcp.resource("debug://reload")
def hot_reload() -> str:
    """Hot reload components for development (only works when MCP_HOT_RELOAD=true)"""
    if os.environ.get("MCP_HOT_RELOAD", "false").lower() != "true":
        return json.dumps(
            {"status": "error", "message": "Hot reload is disabled (MCP_HOT_RELOAD != true)"}
        )

    try:
        logger.info("Triggering hot reload of MCP components...")
        component_loader = ComponentLoader(mcp)
        results = component_loader.reload_all_components()

        return json.dumps(
            {
                "status": "success",
                "message": "Components hot reloaded successfully",
                "results": results,
                "timestamp": time.time(),
            }
        )
    except Exception as e:
        logger.error(f"Hot reload failed: {e}")
        return json.dumps({"status": "error", "message": f"Hot reload failed: {str(e)}"})


@mcp.resource("test://greeting/{name}")
def personalized_greeting(name: str) -> str:
    """Generate a personalized greeting message"""
    return f"Hello, {name}! Welcome to the MCP Server for Splunk."


@mcp.tool
async def sentry_test(ctx: Context, trigger_error: bool = False, test_type: str = "full") -> dict:
    """Test Sentry integration by sending traces, spans, and optionally errors.

    This tool creates a complete transaction with nested spans to verify
    that tracing is working correctly in your Sentry dashboard.

    Args:
        trigger_error: If True, triggers a test exception to verify error tracking.
        test_type: Type of test to run:
                   - "full": Complete test with transaction, spans, and message
                   - "trace": Only create transaction and spans
                   - "error": Only trigger an error
                   - "message": Only send a test message

    Returns:
        Status of the test with details on what was sent
    """
    import time

    if not _sentry_enabled:
        return {
            "status": "disabled",
            "message": "Sentry is not enabled. Set SENTRY_DSN environment variable.",
            "hint": "Add SENTRY_DSN=https://your-key@sentry.io/project-id to your .env file",
        }

    try:
        import sentry_sdk

        from mcp_server_for_splunk.core.sentry import add_breadcrumb, set_mcp_context
        from mcp_server_for_splunk.core.sentry.spans import set_span_data, start_span

        results = {
            "transaction_sent": False,
            "spans_created": 0,
            "message_sent": False,
            "error_triggered": False,
        }

        # Set MCP context for this request
        set_mcp_context(
            session_id="sentry-test-session",
            request_id=f"test-{int(time.time())}",
        )

        # Add breadcrumbs to trace the flow
        add_breadcrumb(
            message="Sentry test initiated",
            category="test",
            level="info",
            data={"test_type": test_type, "trigger_error": trigger_error},
        )

        if test_type in ("full", "trace"):
            # Create a proper root span with nested spans
            with start_span(name="MCP Sentry Integration Test", op="mcp.tool.test") as transaction:
                # Set span/scope metadata
                scope = sentry_sdk.get_isolation_scope()
                scope.set_tag("mcp.tool.name", "sentry_test")
                scope.set_tag("test.type", test_type)
                set_span_data(transaction, "mcp.session.id", "sentry-test-session")

                results["transaction_sent"] = True

                # Create nested spans to simulate MCP operations
                with start_span(name="Prepare Tool Execution", op="mcp.tool.prepare") as span1:
                    set_span_data(span1, "step", "preparation")
                    set_span_data(span1, "tool_name", "sentry_test")
                    await asyncio.sleep(0.05)  # Simulate work
                    results["spans_created"] += 1

                with start_span(name="Execute Tool Logic", op="mcp.tool.execute") as span2:
                    set_span_data(span2, "step", "execution")

                    # Create child spans for detailed tracing
                    with start_span(
                        name="Simulated Splunk Query",
                        op="splunk.api.simulate",
                    ) as child_span:
                        set_span_data(child_span, "query_type", "test")
                        set_span_data(child_span, "index", "main")
                        await asyncio.sleep(0.1)  # Simulate API call
                        results["spans_created"] += 1

                    results["spans_created"] += 1

                with start_span(name="Finalize Response", op="mcp.tool.finalize") as span3:
                    set_span_data(span3, "step", "finalization")
                    set_span_data(span3, "success", True)
                    await asyncio.sleep(0.02)
                    results["spans_created"] += 1

        if test_type in ("full", "message"):
            # Send a test message that appears in Issues
            sentry_sdk.capture_message(
                f"MCP Server Test: sentry_test tool executed successfully at {time.strftime('%Y-%m-%d %H:%M:%S')}",
                level="info",
            )
            results["message_sent"] = True

        if trigger_error or test_type == "error":
            results["error_triggered"] = True
            # This will be captured by Sentry with full MCP context
            raise ValueError(
                f"Test error from MCP sentry_test tool at {time.strftime('%H:%M:%S')} - "
                "This error should appear in your Sentry Issues dashboard!"
            )

        return {
            "status": "success",
            "message": "Test data sent to Sentry successfully!",
            "results": results,
            "next_steps": [
                "1. Open your Sentry dashboard at https://sentry.io",
                "2. Check 'Performance' tab for the transaction 'MCP Sentry Integration Test'",
                "3. Check 'Issues' tab for the test message",
                "4. Use trigger_error=true to test error capture",
            ],
        }

    except ValueError:
        # Re-raise test errors so Sentry captures them
        raise
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to send test data: {str(e)}",
            "exception_type": type(e).__name__,
        }


@mcp.tool
async def user_agent_info(ctx: Context) -> str:
    """Return request headers and context details for debugging.

    Includes all HTTP headers (with sensitive values masked) and core context metadata.
    """
    import json as _json

    request: Request = get_http_request()
    headers = get_http_headers(include_all=True)

    def mask_sensitive(data: dict) -> dict:
        masked: dict[str, object] = {}
        for k, v in (data or {}).items():
            kl = str(k).lower()
            if any(s in kl for s in ["password", "authorization", "token"]):
                masked[k] = "***"
            else:
                masked[k] = v
        return masked

    state: dict[str, object] = {}
    try:
        sess = await ctx.get_state("session_id")  # type: ignore[attr-defined]
        if sess:
            state["session_id"] = sess
    except Exception:  # nosec B110
        pass  # Intentionally suppressed: state retrieval is optional diagnostic info
    try:
        cfg = await ctx.get_state("client_config")  # type: ignore[attr-defined]
        if isinstance(cfg, dict):
            state["client_config"] = mask_sensitive(cfg)
    except Exception:  # nosec B110
        pass  # Intentionally suppressed: state retrieval is optional diagnostic info

    return _json.dumps(
        {
            "request": {
                "method": request.method,
                "path": request.url.path,
                "url": str(request.url),
                "client_ip": request.client.host if request.client else "Unknown",
            },
            "headers": mask_sensitive(headers),
            "context": {
                "request_id": getattr(ctx, "request_id", None),
                "client_id": getattr(ctx, "client_id", None),
                "session_id": getattr(ctx, "session_id", None),
                "server": {"name": getattr(getattr(ctx, "fastmcp", None), "name", None)},
                "state": state,
            },
        }
    )


def get_mcp() -> FastMCP:
    """Return the configured FastMCP instance for embedding/wrapping."""
    return mcp


def create_root_app(server: FastMCP) -> Starlette:
    """Create the Starlette root app hosting the MCP HTTP app and middleware.

    - Builds the MCP app with path "/mcp"
    - Applies `HeaderCaptureMiddleware` at the root level
    - Loads plugins once with both `mcp` and `root_app` available
    - Mounts the MCP app at "/"
    """
    # Build the MCP Starlette app with the /mcp path (FastMCP 4 / SDK v2).
    http_app_kwargs: dict = {
        "path": "/mcp",
        "transport": "http",
        "stateless_http": STATELESS_HTTP,
        "json_response": JSON_RESPONSE,
    }
    # Host/Origin DNS-rebinding protection (FastMCP 4); "auto" is valid.
    try:
        protection: bool | str = HOST_ORIGIN_PROTECTION
        if isinstance(protection, str) and protection.lower() in {"true", "false"}:
            protection = protection.lower() == "true"
        http_app_kwargs["host_origin_protection"] = protection
    except Exception:  # nosec B110
        pass
    mcp_app = server.http_app(**http_app_kwargs)

    # Parent Starlette application that applies middleware to the initial HTTP handshake
    root_app = Starlette(lifespan=mcp_app.lifespan)
    root_app.add_middleware(HeaderCaptureMiddleware)
    root_app.add_middleware(HttpSessionModeHeaderMiddleware, advertiser=HTTP_SESSION_MODE)

    # Instrument the app for OpenTelemetry: extract the W3C traceparent on
    # incoming requests (server spans) and emit httpx client child spans.
    if _otel_enabled:
        try:
            instrument_starlette(root_app)
            instrument_httpx()
        except Exception as _otel_err:
            logger.warning("Failed to apply OpenTelemetry instrumentation: %s", _otel_err)

    # Add Sentry HTTP middleware if enabled (must be added after HeaderCaptureMiddleware)
    if _sentry_enabled:
        try:
            root_app.add_middleware(SentryHTTPMiddleware)
            logger.info("Sentry HTTP middleware added for request tracing")
        except Exception as e:
            logger.warning("Failed to add Sentry HTTP middleware: %s", e)

    # Allow plugins to attach HTTP middleware/routes once the Starlette app exists
    try:
        load_plugins(server, root_app)
    except Exception as _e:
        logger.warning("Plugin load (HTTP stage) failed: %s", _e)

    # Install the per-client toolset filter middleware. install_once is a
    # no-op if it was already added by an earlier code path.
    try:
        install_toolset_filter(server)
    except Exception as _e:
        logger.warning("Failed to install ToolsetFilterMiddleware: %s", _e)

    # Mount the entire MCP app at root since it already includes /mcp in its path
    root_app.mount("/", mcp_app)
    return root_app


async def main(host: str | None = None, port: int | None = None):
    """Main function for running the MCP server"""
    # Resolve host/port with precedence: CLI args > env > defaults
    env_port = int(os.environ.get("MCP_SERVER_PORT", 8001))
    env_host = os.environ.get(
        "MCP_SERVER_HOST", "0.0.0.0"
    )  # nosec B104 - intended for containerized deployments
    port = port or env_port
    host = host or env_host

    enforce_http_auth_policy(auth_configured=auth_verifier is not None, host=host)
    logger.info(f"Starting modular MCP server on {host}:{port}")

    # Ensure components are loaded at server startup for health endpoints
    await ensure_components_loaded(mcp)

    # Build the application via factory
    root_app = create_root_app(mcp)
    # Use uvicorn to run the server
    try:
        import uvicorn

        # Serve the root Starlette app so the MCP app is available under "/mcp"
        # and the HeaderCaptureMiddleware is applied to incoming HTTP requests
        config = uvicorn.Config(
            root_app,
            host=host,
            port=port,
            log_level=UVICORN_LOG_LEVEL,
            ws="wsproto",
        )

        server = uvicorn.Server(config)
        await server.serve()
    except ImportError:
        logger.error("uvicorn is required for HTTP transport. Install with: pip install uvicorn")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Modular MCP Server for Splunk")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="http",
        help="Transport mode for MCP server",
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",  # nosec B104 - intended for containerized deployments
        help="Host to bind the HTTP server (only for http transport)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8001,
        help="Port to bind the HTTP server (only for http transport, default 8001 to avoid conflict with Splunk)",
    )

    args = parser.parse_args()

    logger.info("Starting Modular MCP Server for Splunk...")

    try:
        if args.transport == "stdio":
            logger.info("Running in stdio mode for direct MCP client communication")
            # Use FastMCP's built-in run method for stdio
            mcp.run(transport="stdio")
        else:
            # HTTP mode: Use FastMCP's recommended approach for HTTP transport
            logger.info("Running in HTTP mode with Streamable HTTP transport")

            # Option 1: Use FastMCP's built-in HTTP server (recommended for simple cases)
            # mcp.run(transport="http", host=args.host, port=args.port, path="/mcp/")

            # Option 2: Use custom uvicorn setup for advanced middleware (current approach)
            asyncio.run(main(host=args.host, port=args.port))
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Fatal server error: {str(e)}", exc_info=True)
        sys.exit(1)
