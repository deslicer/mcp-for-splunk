"""Build a Splunk base URL that parses back to the same scheme, host, and port.

This module is duplicated in ``mcp_server_for_splunk.client.endpoint_url``. The
ITSI package is installed on its own and cannot import the parent server.
"""

from __future__ import annotations

import ipaddress
from urllib.parse import ParseResult, urlparse


class SplunkEndpointUrl:
    """Scheme, host, and port that survive URL parsing unchanged."""

    def __init__(self, scheme: str, host: str, port: int) -> None:
        self.scheme = scheme
        self.host = host
        self.port = port
        self.value = self._compose()

    def _compose(self) -> str:
        if self.scheme not in ("http", "https"):
            raise ValueError("Splunk scheme must be http or https")
        if isinstance(self.port, bool) or not isinstance(self.port, int):
            raise ValueError("Splunk port must be an integer")
        if not isinstance(self.host, str) or not self.host.strip():
            raise ValueError(_MISMATCH)
        url = f"{self.scheme}://{_format_host(self.host)}:{self.port}"
        parsed = urlparse(url)
        if not _matches(self.scheme, self.host, self.port, parsed):
            raise ValueError(_MISMATCH)
        return url


_MISMATCH = "Splunk endpoint does not match the validated scheme, host, and port"


def _format_host(host: str) -> str:
    bare = host[1:-1] if host.startswith("[") and host.endswith("]") else host
    if ":" in bare:
        return f"[{bare}]"
    return bare


def _matches(scheme: str, host: str, port: int, parsed: ParseResult) -> bool:
    if parsed.scheme != scheme or parsed.port != port:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if parsed.path not in ("",) or parsed.query or parsed.fragment:
        return False
    if parsed.hostname is None:
        return False
    return _hosts_match(host, parsed.hostname)


def _hosts_match(expected: str, parsed: str) -> bool:
    left, left_zone = _split_zone(expected.strip("[]"))
    right, right_zone = _split_zone(parsed.strip("[]"))
    if left_zone.lower() != right_zone.lower():
        return False
    try:
        return ipaddress.ip_address(left) == ipaddress.ip_address(right)
    except ValueError:
        return left.lower().rstrip(".") == right.lower().rstrip(".")


def _split_zone(value: str) -> tuple[str, str]:
    host, separator, zone = value.partition("%")
    if not separator:
        return value, ""
    return host, zone
