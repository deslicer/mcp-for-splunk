"""Inbound MCP authentication policy.

The HTTP transport must never serve unauthenticated by omission:

* ``MCP_AUTH_PROVIDER`` (dynamic verifier) or ``MCP_SERVER_TOKEN`` (shared
  bearer secret, compared in constant time) must be configured, or
* ``MCP_AUTH_DISABLED=true`` with a loopback bind, or with the explicit second
  opt-in ``MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY=true`` for a private network.
"""

from __future__ import annotations

import hmac
import importlib
import inspect
import ipaddress
import json
import logging
import os
from contextvars import ContextVar
from typing import Any

from fastmcp import FastMCP, settings
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.http import StarletteWithLifespan

logger = logging.getLogger(__name__)

MIN_SERVER_TOKEN_LENGTH = 32
# OAuth-style client_id after MCP_SERVER_TOKEN verification (not the shared secret).
SERVER_TOKEN_CLIENT_ID = "mcp-server-token"  # nosec B105
_http_bind: ContextVar[tuple[FastMCP, str | None] | None] = ContextVar(
    "splunk_mcp_http_bind", default=None
)


class InboundAuthConfigError(SystemExit):
    """Raised when the inbound auth configuration is unsafe; exits the process."""


def _env_true(name: str) -> bool:
    return (os.getenv(name) or "false").strip().lower() == "true"


def auth_disabled() -> bool:
    return _env_true("MCP_AUTH_DISABLED")


def ack_internal_only() -> bool:
    return _env_true("MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY")


def is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    value = host.strip().strip("[]").lower()
    if value == "localhost":
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


class SharedSecretTokenVerifier(TokenVerifier):
    """Accept exactly one operator-provisioned bearer secret."""

    def __init__(self, expected: str) -> None:
        super().__init__()
        self._expected = expected.encode("utf-8")

    def __repr__(self) -> str:
        return f"{type(self).__name__}(secret=***)"

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token or not hmac.compare_digest(token.encode("utf-8"), self._expected):
            return None
        return AccessToken(token=token, client_id=SERVER_TOKEN_CLIENT_ID, scopes=[])


def server_token_verifier() -> SharedSecretTokenVerifier | None:
    """Build the shared-secret verifier from ``MCP_SERVER_TOKEN`` (None when unset)."""
    configured = (os.getenv("MCP_SERVER_TOKEN") or "").strip()
    if not configured:
        return None
    if len(configured) < MIN_SERVER_TOKEN_LENGTH:
        raise InboundAuthConfigError(
            f"MCP_SERVER_TOKEN must be at least {MIN_SERVER_TOKEN_LENGTH} characters "
            "(generate one with: openssl rand -hex 32)."
        )
    return SharedSecretTokenVerifier(configured)


def _import_dynamic_auth_provider(provider_spec: str) -> TokenVerifier:
    """Import and instantiate ``MCP_AUTH_PROVIDER``; exit the process on misconfiguration."""
    module_name, attr_name = None, None
    if ":" in provider_spec:
        module_name, attr_name = provider_spec.split(":", 1)
    else:
        parts = provider_spec.rsplit(".", 1)
        if len(parts) == 2:
            module_name, attr_name = parts[0], parts[1]
    if not module_name or not attr_name:
        logger.error("Invalid MCP_AUTH_PROVIDER format: %s", provider_spec)
        raise InboundAuthConfigError(
            "MCP_AUTH_PROVIDER is set but invalid. Set MCP_AUTH_DISABLED=true to bypass."
        )

    try:
        mod = importlib.import_module(module_name)
        target = getattr(mod, attr_name)
    except Exception as exc:
        logger.error("Failed to import dynamic auth provider '%s': %s", provider_spec, exc)
        raise InboundAuthConfigError(
            "MCP_AUTH_PROVIDER is set but failed to load. Set MCP_AUTH_DISABLED=true to bypass."
        ) from exc

    kwargs_str = (os.getenv("MCP_AUTH_PROVIDER_KWARGS") or "").strip()
    kwargs: dict[str, object] = {}
    if kwargs_str:
        try:
            parsed = json.loads(kwargs_str)
        except json.JSONDecodeError as json_err:
            logger.error(
                "Invalid MCP_AUTH_PROVIDER_KWARGS JSON (length=%s): %s",
                len(kwargs_str),
                json_err,
            )
            raise InboundAuthConfigError(
                "Invalid MCP_AUTH_PROVIDER_KWARGS JSON. Fix the JSON or unset MCP_AUTH_PROVIDER_KWARGS."
            ) from json_err
        if not isinstance(parsed, dict):
            raise InboundAuthConfigError("MCP_AUTH_PROVIDER_KWARGS must be a JSON object.")
        kwargs = parsed

    auth_verifier: TokenVerifier | None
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
            accepts_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
            if kwargs:
                call_kwargs = kwargs if accepts_var_kw else {k: v for k, v in kwargs.items() if k in params}
                auth_verifier = target(**call_kwargs)
            elif required:
                logger.warning(
                    "Dynamic auth provider '%s' requires arguments but none provided; "
                    "set MCP_AUTH_PROVIDER_KWARGS",
                    provider_spec,
                )
                auth_verifier = None
            else:
                auth_verifier = target()
        except (ValueError, TypeError) as sig_err:
            logger.warning(
                "Dynamic auth provider '%s' signature inspection/call issue: %s",
                provider_spec,
                sig_err,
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

    if auth_verifier is None:
        logger.error("MCP_AUTH_PROVIDER is set but no auth provider instance was created.")
        raise InboundAuthConfigError(
            "Auth provider missing. Set MCP_AUTH_DISABLED=true to explicitly disable auth."
        )
    logger.info("Using dynamic auth provider: %s", provider_spec)
    return auth_verifier


def resolve_inbound_auth_verifier() -> TokenVerifier | None:
    """Configure inbound auth from ``MCP_AUTH_PROVIDER``, ``MCP_SERVER_TOKEN``, or disable flags."""
    if auth_disabled():
        if (os.getenv("MCP_SERVER_TOKEN") or "").strip():
            raise InboundAuthConfigError(
                "MCP_AUTH_DISABLED=true conflicts with MCP_SERVER_TOKEN. Remove MCP_AUTH_DISABLED."
            )
        logger.warning("Auth disabled via MCP_AUTH_DISABLED=true")
        return None

    provider_spec = (os.getenv("MCP_AUTH_PROVIDER") or "").strip()
    if provider_spec:
        verifier = _import_dynamic_auth_provider(provider_spec)
        if (os.getenv("MCP_SERVER_TOKEN") or "").strip():
            logger.warning("MCP_SERVER_TOKEN is ignored because MCP_AUTH_PROVIDER is set")
        return verifier

    shared_verifier = server_token_verifier()
    if shared_verifier is not None:
        logger.info("Using shared bearer secret auth (MCP_SERVER_TOKEN)")
    return shared_verifier


def enforce_http_auth_policy(*, auth_configured: bool, host: str | None) -> None:
    """Refuse to serve HTTP unless auth is configured or explicitly and safely disabled."""
    if auth_configured:
        return
    if not auth_disabled():
        raise InboundAuthConfigError(
            "Refusing to serve HTTP without inbound authentication. Set MCP_SERVER_TOKEN "
            "(shared bearer secret) or MCP_AUTH_PROVIDER. For local development only, set "
            "MCP_AUTH_DISABLED=true and bind to 127.0.0.1."
        )
    if is_loopback_host(host):
        logger.warning("MCP inbound auth is DISABLED (loopback bind %s only).", host)
        return
    if ack_internal_only():
        logger.warning(
            "SECURITY WARNING: MCP inbound auth is DISABLED on non-loopback bind %s "
            "(MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY=true). Any client that can reach this "
            "port can call every tool. Set MCP_SERVER_TOKEN instead.",
            host,
        )
        return
    raise InboundAuthConfigError(
        f"MCP_AUTH_DISABLED=true on non-loopback bind {host!r} is refused. Bind to "
        "127.0.0.1, set MCP_SERVER_TOKEN, or (private network only) also set "
        "MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY=true."
    )


class AuthenticatedFastMCP(FastMCP):
    """Apply the inbound auth policy whenever an HTTP app is built."""

    def http_app(
        self, *args: Any, bind_host: str | None = None, **kwargs: Any
    ) -> StarletteWithLifespan:
        bind = _http_bind.get()
        if bind is not None and bind[0] is self:
            bind_host = bind[1]
        enforce_http_auth_policy(auth_configured=self.auth is not None, host=bind_host)
        return super().http_app(*args, **kwargs)

    async def run_http_async(self, *args: Any, **kwargs: Any) -> None:
        run = super().run_http_async
        # FastMCP knows the actual bind address here, but doesn't pass it to http_app().
        options = inspect.signature(run).bind(*args, **kwargs).arguments
        host = options.get("host")
        if host is None:
            host = settings.host
        uvicorn_config = options.get("uvicorn_config") or {}
        if options.get("sockets") is not None or any(
            uvicorn_config.get(key) is not None for key in ("fd", "uds")
        ):
            host = None
        binding_scope = _http_bind.set((self, host))
        try:
            await run(*args, **kwargs)
        finally:
            _http_bind.reset(binding_scope)
