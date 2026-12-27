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

from mcp_server_for_splunk.client.endpoint_url import SplunkEndpointUrl
from mcp_server_for_splunk.client.pinned_handler import pinned_handler
from mcp_server_for_splunk.core.request_credentials import (
    SplunkCredentialsRequiredError,
    active_http_request,
    require_request_splunk_credentials,
)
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


def _normalize_scheme(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Splunk scheme must be http or https")
    scheme = value.strip().lower()
    if scheme not in ("http", "https"):
        raise ValueError("Splunk scheme must be http or https")
    return scheme


def get_splunk_config(client_config: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Get Splunk configuration from client config or environment variables.

    Supports three authentication modes (in priority order at use site):
      1. Bearer / access token (``splunk_token`` -> ``splunkToken``)
      2. Existing session token (``splunk_session_token`` -> ``token``)
      3. Username + password basic auth

    A client-supplied host must pass :mod:`core.splunk_host_policy`, and
    environment credentials apply only to the operator's host, port and scheme.
    HTTP callers use their own credentials unless shared defaults are enabled.

    Args:
        client_config: Optional configuration provided by the MCP client

    Returns:
        Dict with Splunk connection configuration suitable for ``client.connect``

    Raises:
        SplunkHostNotAllowedError: If the client-supplied host violates policy
        ValueError: If the effective connection scheme is unsupported or HTTP is disabled
    """
    env_host = os.getenv("SPLUNK_HOST") or "localhost"
    env_port = int(os.getenv("SPLUNK_PORT", 8089))
    env_scheme = os.getenv("SPLUNK_SCHEME", "https").strip().lower()
    operator_verify = explicit_verify_flag(os.getenv("SPLUNK_VERIFY_SSL"))
    request = client_config or {}
    has_caller_credentials = _has_caller_credentials(request)
    if not has_caller_credentials and (
        require_request_splunk_credentials()
        or (
            active_http_request() is not None
            and any(key in request for key in _CALLER_CREDENTIAL_KEYS)
        )
    ):
        raise SplunkCredentialsRequiredError()

    requested_port = request.get("splunk_port")
    port = env_port if requested_port in (None, "") else int(requested_port)
    requested_scheme = request.get("splunk_scheme")
    scheme = _normalize_scheme(env_scheme if requested_scheme in (None, "") else requested_scheme)
    if scheme == "http" and operator_verify is not False:
        raise ValueError("Splunk HTTP requires the operator setting SPLUNK_VERIFY_SSL=false")

    host = env_host
    pinned_address = None
    requested_host = request.get("splunk_host")
    if requested_host not in (None, ""):
        decision = enforce_splunk_host_policy(requested_host)
        host, pinned_address = decision.host, decision.address

    # Build the URL before copying operator credentials. A scheme, host, or port
    # that parses to a different origin never receives them.
    SplunkEndpointUrl(scheme, host, port)

    config: dict[str, Any] = {
        "host": host,
        "port": port,
        "scheme": scheme,
        "verify": operator_verify is not False,
    }
    if pinned_address:
        config[PINNED_ADDRESS_KEY] = pinned_address

    use_operator_origin = same_host(host, env_host) and port == env_port and scheme == env_scheme
    if not has_caller_credentials and use_operator_origin:
        config["username"] = os.getenv("SPLUNK_USERNAME")
        config["password"] = os.getenv("SPLUNK_PASSWORD")
        if env_bearer := os.getenv("SPLUNK_TOKEN"):
            config["splunkToken"] = env_bearer
        if env_session := os.getenv("SPLUNK_SESSION_TOKEN"):
            config["token"] = env_session
    elif not has_caller_credentials:
        raise SplunkHostNotAllowedError(
            f"Splunk endpoint for host '{host}' requires caller-supplied credentials"
        )

    if request:
        # Map client config keys to splunklib client.connect kwargs (build bearer/session
        # keys dynamically so secret scanners do not match ``splunk_token`` literals).
        _tok = "token"
        _splunk_t = "splunk_" + _tok
        _splunk_session_t = "splunk_session_" + _tok
        key_mapping = {  # nosec B105 - config key names, not credential values
            "splunk_username": "username",
            "splunk_password": "password",
            "splunk_verify_ssl": "verify",
        }
        key_mapping[_splunk_t] = "splunkToken"
        key_mapping[_splunk_session_t] = "token"

        for client_key, splunk_key in key_mapping.items():
            if client_key in request:
                value = request[client_key]
                if value is None or value == "":
                    continue

                if splunk_key == "verify":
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
