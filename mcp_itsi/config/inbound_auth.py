"""Inbound MCP authentication policy.

The HTTP transport must never serve unauthenticated by omission:

* ``MCP_AUTH_PROVIDER`` (dynamic verifier) or ``MCP_SERVER_TOKEN`` (shared
  bearer secret, compared in constant time) must be configured, or
* ``MCP_AUTH_DISABLED=true`` with a loopback bind, or with the explicit second
  opt-in ``MCP_AUTH_DISABLED_ACK_INTERNAL_ONLY=true`` for a private network.
"""

from __future__ import annotations

import hmac
import ipaddress
import logging
import os

from fastmcp.server.auth import AccessToken, TokenVerifier

logger = logging.getLogger(__name__)

MIN_SERVER_TOKEN_LENGTH = 32
SERVER_TOKEN_CLIENT_ID = "mcp-server-token"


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
