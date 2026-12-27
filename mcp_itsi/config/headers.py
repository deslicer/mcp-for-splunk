"""Per-request configuration extracted from MCP HTTP headers.

The ITSI MCP server intentionally re-uses the same ``X-Splunk-*`` headers used
by the parent ``mcp-for-splunk`` server so AI clients can talk to both
servers with a single set of credentials. Optional ``X-ITSI-*`` overrides let
clients target a non-default ITSI app namespace or API version per request.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from mcp_itsi.config.endpoint_url import SplunkEndpointUrl
from mcp_itsi.config.host_policy import HostAllowlist, evaluate_host, same_host
from mcp_itsi.config.settings import ITSIServerSettings
from mcp_itsi.config.tls_policy import TLSVerificationPolicy

logger = logging.getLogger(__name__)

HEADER_PREFIX_SPLUNK = "X-Splunk-"
HEADER_PREFIX_ITSI = "X-ITSI-"


def _normalize_scheme(value: str) -> str:
    scheme = value.strip().lower()
    if scheme not in ("http", "https"):
        raise ValueError("Splunk scheme must be http or https")
    return scheme


@dataclass
class ITSIRequestConfig:
    """Effective configuration for a single MCP request."""

    splunk_host: str
    splunk_port: int = 8089
    splunk_scheme: str = "https"
    splunk_username: str | None = None
    splunk_password: str | None = None
    splunk_token: str | None = None
    splunk_session_token: str | None = None
    verify_ssl: bool = True

    itsi_app: str = "SA-ITOA"
    user_ns: str = "nobody"
    api_version: str = "vLatest"

    extra_headers: dict[str, str] = field(default_factory=dict)
    # Validated IP the host policy resolved; connections go here (DNS rebinding).
    connect_address: str | None = None

    def __post_init__(self) -> None:
        self.splunk_scheme = _normalize_scheme(self.splunk_scheme)

    @staticmethod
    def _url_host(host: str) -> str:
        return f"[{host}]" if ":" in host else host

    @property
    def base_url(self) -> str:
        return SplunkEndpointUrl(self.splunk_scheme, self.splunk_host, self.splunk_port).value

    @property
    def connect_base_url(self) -> str:
        """Base URL to dial: the pinned address when set, else :attr:`base_url`."""
        if not self.connect_address:
            return self.base_url
        return SplunkEndpointUrl(
            self.splunk_scheme, self.connect_address, self.splunk_port
        ).value

    @property
    def host_header(self) -> str:
        return f"{self._url_host(self.splunk_host)}:{self.splunk_port}"

    @property
    def itsi_namespace(self) -> str:
        return f"/servicesNS/{self.user_ns}/{self.itsi_app}"

    def has_credentials(self) -> bool:
        return (
            bool(self.splunk_token)
            or bool(self.splunk_session_token)
            or bool(self.splunk_username and self.splunk_password)
        )


def _ci_get(headers: Mapping[str, str], name: str) -> str | None:
    """Case-insensitive header lookup."""
    if name in headers:
        return headers[name]
    lower = name.lower()
    for key, value in headers.items():
        if key.lower() == lower:
            return value
    return None


def _int_header(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _mcp_auth_disabled() -> bool:
    """True when MCP server-level auth is off (matches parent ``mcp-for-splunk``)."""
    return (os.getenv("MCP_AUTH_DISABLED") or "false").strip().lower() == "true"


def _extract_bearer_from_authorization(headers: Mapping[str, str]) -> str | None:
    auth_header = _ci_get(headers, "Authorization")
    if not auth_header:
        return None
    parts = auth_header.strip().split(None, 1)
    if len(parts) != 2:
        return None
    scheme, credentials = parts
    if scheme.lower() != "bearer":
        return None
    cred_value = credentials.strip()
    return cred_value or None


def _first_non_empty_ci(headers: Mapping[str, str], names: tuple[str, ...]) -> str | None:
    for name in names:
        v = _ci_get(headers, name)
        if v and v.strip():
            return v.strip()
    return None


def extract_request_config(
    headers: Mapping[str, str] | None,
    settings: ITSIServerSettings,
) -> ITSIRequestConfig:
    """Build an :class:`ITSIRequestConfig` from the incoming request headers.

    Defaults fall back to the server-level settings when a header is missing.
    """

    headers = headers or {}

    default_host = settings.default_splunk_host
    default_scheme = settings.default_splunk_scheme.strip().lower()
    scheme = _normalize_scheme(_ci_get(headers, "X-Splunk-Scheme") or default_scheme)
    port = _int_header(_ci_get(headers, "X-Splunk-Port"), settings.default_splunk_port)
    if scheme == "http" and settings.default_splunk_verify_ssl is not False:
        raise ValueError("Splunk HTTP requires the operator setting SPLUNK_VERIFY_SSL=false")

    header_host = _ci_get(headers, "X-Splunk-Host")
    authority = _ci_get(headers, "X-Splunk-Hostname")
    if authority is not None and not header_host:
        raise ValueError("X-Splunk-Hostname requires a pinned X-Splunk-Host")
    connect_address: str | None = None
    if header_host:
        decision = evaluate_host(
            authority if authority is not None else header_host,
            requested_address=header_host if authority is not None else None,
            trusted_hosts=(default_host, os.getenv("MCP_SPLUNK_HOST")),
            allowlist=HostAllowlist.parse(settings.splunk_host_allowlist),
        )
        host, connect_address = decision.host, decision.address
    else:
        host = default_host
    if not host:
        raise ValueError(
            "No Splunk host provided. Send X-Splunk-Host or set SPLUNK_HOST in the env."
        )
    # Build the URL before copying operator credentials onto this request.
    SplunkEndpointUrl(scheme, host, port)
    use_defaults = (
        authority is None
        and same_host(host, default_host)
        and port == settings.default_splunk_port
        and scheme == default_scheme
    )
    default_username = settings.default_splunk_username if use_defaults else None
    default_password = settings.default_splunk_password if use_defaults else None
    default_token = settings.default_splunk_token if use_defaults else None
    default_session = settings.default_splunk_session_token if use_defaults else None

    bearer_from_headers = _first_non_empty_ci(
        headers,
        (
            "X-Splunk-Token",
            "auth_token",
            "X-Auth-Token",
            "X-Splunk-Auth-Token",
        ),
    )
    splunk_token = bearer_from_headers or default_token
    if not splunk_token and _mcp_auth_disabled():
        bearer_from_auth = _extract_bearer_from_authorization(headers)
        # ITSI is also a standalone distribution: do not import the parent server.
        if bearer_from_auth and not bearer_from_auth.startswith("local-db-"):
            splunk_token = bearer_from_auth

    session_from_headers = _ci_get(headers, "X-Splunk-Session-Token")
    splunk_session_token = (
        session_from_headers.strip() if session_from_headers else None
    ) or default_session
    tls_policy = TLSVerificationPolicy(settings.default_splunk_verify_ssl)

    cfg = ITSIRequestConfig(
        splunk_host=host,
        splunk_port=port,
        splunk_scheme=scheme,
        splunk_username=_ci_get(headers, "X-Splunk-Username") or default_username,
        splunk_password=_ci_get(headers, "X-Splunk-Password") or default_password,
        splunk_token=splunk_token,
        splunk_session_token=splunk_session_token,
        verify_ssl=tls_policy.resolve(_ci_get(headers, "X-Splunk-Verify-SSL")),
        itsi_app=_ci_get(headers, "X-ITSI-App") or settings.default_itsi_app,
        user_ns=_ci_get(headers, "X-ITSI-User-NS") or settings.default_itsi_user_ns,
        api_version=_ci_get(headers, "X-ITSI-API-Version") or settings.default_itsi_version,
        connect_address=connect_address,
    )

    if not cfg.has_credentials():
        raise ValueError(
            "No Splunk credentials provided. Send X-Splunk-Token (or auth_token), "
            "X-Splunk-Session-Token, or X-Splunk-Username and X-Splunk-Password. "
            "When MCP_AUTH_DISABLED=true, Authorization: Bearer <token> is also accepted."
        )

    return cfg
