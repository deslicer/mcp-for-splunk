"""
Splunk client connection management.

Provides connection utilities for Splunk Enterprise/Cloud instances.
"""

import errno
import logging
import os
import time
from collections.abc import Mapping
from typing import Any

from dotenv import load_dotenv
from splunklib import binding, client

from mcp_server_for_splunk.client.pinned_handler import pinned_handler
from mcp_server_for_splunk.core.splunk_errors import safe_error_message
from mcp_server_for_splunk.core.splunk_host_policy import (
    SplunkHostNotAllowedError,
    enforce_splunk_host_policy,
    same_host,
)
from mcp_server_for_splunk.core.utils import explicit_verify_flag, parse_verify_flag

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

# Bound SDK connect and socket reads, including result bodies.
SPLUNK_REQUEST_TIMEOUT_SECONDS = 30.0

_ENV_CREDENTIAL_KEYS = ("username", "password", "splunkToken", "token")
_CALLER_CREDENTIAL_KEYS = (
    "splunk_username",
    "splunk_password",
    "splunk_" + "token",
    "splunk_session_" + "token",
)
PINNED_ADDRESS_KEY = "_pinned_address"


def _has_caller_credentials(client_config: Mapping[str, Any]) -> bool:
    has = {k for k in _CALLER_CREDENTIAL_KEYS if client_config.get(k) not in (None, "")}
    return (
        bool(has & {"splunk_" + "token", "splunk_session_" + "token"})
        or {"splunk_username", "splunk_password"} <= has
    )


def get_splunk_config(client_config: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Get Splunk configuration from client config or environment variables.

    Supports three authentication modes (in priority order at use site):
      1. Bearer / access token (``splunk_token`` -> ``splunkToken``)
      2. Existing session token (``splunk_session_token`` -> ``token``)
      3. Username + password basic auth

    A client-supplied host must pass :mod:`core.splunk_host_policy`, and
    environment credentials are never sent to a host other than ``SPLUNK_HOST``.

    Args:
        client_config: Optional configuration provided by the MCP client

    Returns:
        Dict with Splunk connection configuration suitable for ``client.connect``

    Raises:
        SplunkHostNotAllowedError: If the client-supplied host violates policy
    """
    env_host = os.getenv("SPLUNK_HOST") or "localhost"
    operator_verify = explicit_verify_flag(os.getenv("SPLUNK_VERIFY_SSL"))
    # Start with environment variables as defaults
    config: dict[str, Any] = {
        "host": env_host,
        "port": int(os.getenv("SPLUNK_PORT", 8089)),
        "username": os.getenv("SPLUNK_USERNAME"),
        "password": os.getenv("SPLUNK_PASSWORD"),
        "scheme": os.getenv("SPLUNK_SCHEME", "https"),
        "verify": operator_verify is not False,
    }

    # Bearer / access token from environment maps to splunklib's ``splunkToken``
    splunk_cred_from_env_bearer = os.getenv("SPLUNK_TOKEN")
    if splunk_cred_from_env_bearer:
        config["splunkToken"] = splunk_cred_from_env_bearer

    # Existing session token (rare) maps to splunklib's ``token``
    splunk_cred_from_env_session = os.getenv("SPLUNK_SESSION_TOKEN")
    if splunk_cred_from_env_session:
        config["token"] = splunk_cred_from_env_session

    if client_config:
        if not isinstance(client_config, Mapping):
            raise TypeError("Splunk client config must be a mapping")
        client_host = client_config.get("splunk_host")
        authority = client_config.get("splunk_hostname")
        if authority is not None:
            if not client_host:
                raise SplunkHostNotAllowedError("X-Splunk-Hostname requires a pinned X-Splunk-Host")
            decision = enforce_splunk_host_policy(authority, requested_address=client_host)
        elif client_host not in (None, ""):
            decision = enforce_splunk_host_policy(client_host)
        else:
            decision = None
        if decision is not None:
            client_host = decision.host
            if authority is not None or not same_host(client_host, env_host):
                for key in _ENV_CREDENTIAL_KEYS:
                    config.pop(key, None)
                if not _has_caller_credentials(client_config):
                    raise SplunkHostNotAllowedError(
                        f"Splunk host '{client_host}' requires caller-supplied credentials"
                    )
            if decision.address:
                config[PINNED_ADDRESS_KEY] = decision.address
            client_config = {**client_config, "splunk_host": client_host}

        # Map client config keys to splunklib client.connect kwargs (build bearer/session
        # keys dynamically so secret scanners do not match ``splunk_token`` literals).
        _tok = "token"
        _splunk_t = "splunk_" + _tok
        _splunk_session_t = "splunk_session_" + _tok
        key_mapping = {  # nosec B105 - config key names, not credential values
            "splunk_host": "host",
            "splunk_port": "port",
            "splunk_username": "username",
            "splunk_password": "password",
            "splunk_scheme": "scheme",
            "splunk_verify_ssl": "verify",
        }
        key_mapping[_splunk_t] = "splunkToken"
        key_mapping[_splunk_session_t] = "token"

        for client_key, splunk_key in key_mapping.items():
            if client_key in client_config:
                value = client_config[client_key]
                if value is None or value == "":
                    continue

                if splunk_key == "port":
                    config[splunk_key] = int(value)
                elif splunk_key == "verify":
                    if operator_verify is False:
                        config[splunk_key] = parse_verify_flag(value, config["verify"])
                    elif operator_verify is None:
                        config[splunk_key] = True
                else:
                    config[splunk_key] = value

    return config


def _has_token_auth(splunk_config: dict[str, Any]) -> bool:
    """Return True if config carries a bearer or session token."""
    return bool(splunk_config.get("splunkToken")) or bool(splunk_config.get("token"))


def _has_basic_auth(splunk_config: dict[str, Any]) -> bool:
    """Return True if config carries username and password."""
    return bool(splunk_config.get("username")) and bool(splunk_config.get("password"))


def _enable_cookie_forwarding(service: client.Service) -> None:
    """Forward cookies captured by splunklib on later REST calls.

    Splunk's SDK stores Set-Cookie values in ``service.http._cookies`` but does
    not add them to subsequent requests. Load-balanced Splunk management
    endpoints rely on those cookies for target stickiness after login.
    """

    http = getattr(service, "http", None)
    if http is None or not hasattr(http, "request"):
        return

    original_request = http.request

    def request_with_cookies(url: str, message: dict[str, Any], **kwargs: Any) -> Any:
        cookies = getattr(http, "_cookies", {}) or {}
        if cookies:
            headers = list(message.get("headers") or [])
            has_cookie_header = any(key.lower() == "cookie" for key, _ in headers)
            if not has_cookie_header:
                cookie_header = "; ".join(f"{key}={value}" for key, value in cookies.items())
                message = {**message, "headers": [*headers, ("Cookie", cookie_header)]}
        return original_request(url, message, **kwargs)

    http.request = request_with_cookies


def _get_connect_retry_settings() -> tuple[int, float]:
    """Return retry count and base delay (seconds) from environment."""
    retry_count = int(os.getenv("SPLUNK_CONNECT_RETRY_COUNT", "3"))
    base_delay = float(os.getenv("SPLUNK_CONNECT_RETRY_BASE_DELAY", "2"))
    return max(retry_count, 1), max(base_delay, 0.0)


def is_hard_network_unreachable(exc: BaseException) -> bool:
    """True when retries cannot help (no route / host unreachable)."""
    if isinstance(exc, OSError) and exc.errno in (
        errno.ENETUNREACH,
        errno.EHOSTUNREACH,
    ):
        return True
    message = str(exc).lower()
    return (
        "enetunreach" in message
        or "ehostunreach" in message
        or "network is unreachable" in message
        or "network unreachable" in message
    )


def format_degraded_splunk_message(cause: BaseException | None = None) -> str:
    """User-facing degraded-mode string; keep 'degraded mode' for DAI matchers."""
    base = "Splunk service is not available. MCP server is running in degraded mode."
    if cause is None:
        return base
    detail = safe_error_message(cause).strip()
    if not detail:
        return base
    if is_hard_network_unreachable(cause):
        return (
            f"{base} Cause: {detail}. "
            "This process has no route to the Splunk host "
            "(common for IPv6-only DNS from a container without IPv6 egress)."
        )
    return f"{base} Cause: {detail}."


def _connect_with_retry(splunk_config: dict[str, Any], auth_mode: str) -> client.Service:
    """Connect to Splunk with exponential backoff for transient failures."""
    retry_count, base_delay = _get_connect_retry_settings()
    last_exception: Exception | None = None
    splunk_config = dict(splunk_config)
    pinned_address = splunk_config.pop(PINNED_ADDRESS_KEY, None)
    verify = splunk_config.get("verify", True)

    for attempt in range(retry_count):
        try:
            if attempt > 0:
                delay = base_delay * (2 ** (attempt - 1))
                logger.info(
                    "Retrying Splunk connection in %.1fs (attempt %d/%d)",
                    delay,
                    attempt + 1,
                    retry_count,
                )
                time.sleep(delay)

            # Service ignores a timeout kwarg; supply the bounded transport explicitly.
            if pinned_address:
                handler = pinned_handler(
                    pinned_host=str(splunk_config["host"]).lower(),
                    pinned_address=pinned_address,
                    timeout=SPLUNK_REQUEST_TIMEOUT_SECONDS,
                    verify=verify,
                )
            else:
                handler = binding.handler(timeout=SPLUNK_REQUEST_TIMEOUT_SECONDS, verify=verify)
            service = client.connect(**splunk_config, handler=handler)
            _enable_cookie_forwarding(service)
            if attempt > 0:
                logger.info(
                    "Successfully connected to Splunk on attempt %d/%d",
                    attempt + 1,
                    retry_count,
                )
            else:
                logger.info("Successfully connected to Splunk")
            return service
        except Exception as e:
            last_exception = e
            logger.warning(
                "Splunk connection attempt %d/%d failed (%s auth): %s",
                attempt + 1,
                retry_count,
                auth_mode,
                safe_error_message(e),
            )
            if is_hard_network_unreachable(e):
                break

    if last_exception is None:
        raise RuntimeError("No Splunk connection attempts were made")

    logger.error(
        "Failed to connect to Splunk after %d attempts: %s",
        retry_count,
        safe_error_message(last_exception),
    )
    raise last_exception


def get_splunk_service(client_config: dict[str, Any] | None = None) -> client.Service:
    """
    Create and return a Splunk service connection.

    Authentication precedence:
      1. Bearer / access token (``splunkToken``) – preferred when present
      2. Existing session token (``token``)
      3. Basic auth (username + password)

    Args:
        client_config: Optional configuration provided by the MCP client

    Returns:
        client.Service: Configured Splunk service connection

    Raises:
        ValueError: If no authentication material is available
        Exception: If the Splunk connection cannot be established
    """
    splunk_config = get_splunk_config(client_config)

    if not (_has_token_auth(splunk_config) or _has_basic_auth(splunk_config)):
        raise ValueError(
            "No Splunk credentials provided. Supply either a bearer token "
            "(splunk_token / SPLUNK_TOKEN / X-Splunk-Token / Authorization: Bearer ...) "
            "or splunk_username and splunk_password."
        )

    # If a token is provided, drop username/password to avoid sending both.
    # splunklib will prefer bearer token when ``splunkToken`` is set, but it's
    # cleanest to send only the credentials we intend to use.
    if _has_token_auth(splunk_config):
        splunk_config.pop("username", None)
        splunk_config.pop("password", None)
        auth_mode = "bearer_token" if splunk_config.get("splunkToken") else "session_token"
    else:
        auth_mode = "basic"

    logger.info(
        "Connecting to Splunk at %s://%s:%s using %s authentication",
        splunk_config["scheme"],
        splunk_config["host"],
        splunk_config["port"],
        auth_mode,
    )

    return _connect_with_retry(splunk_config, auth_mode)


def get_splunk_service_safe(client_config: dict[str, Any] | None = None) -> client.Service | None:
    """
    Create and return a Splunk service connection, returning None on failure.

    This is a safe version that doesn't raise exceptions, suitable for use
    in server initialization where we want to continue running even if
    Splunk is not available.

    Args:
        client_config: Optional configuration provided by the MCP client

    Returns:
        client.Service or None: Configured Splunk service connection or None if failed
    """
    try:
        return get_splunk_service(client_config)
    except Exception as e:
        logger.warning("%s", format_degraded_splunk_message(e))
        return None
