"""splunklib HTTP handler that pins the TCP connection to a validated address.

The host policy resolves and validates a caller-supplied hostname; resolving
it again at connect time would let DNS rebinding swap in a private address.
This handler connects to the validated IP while the URL, ``Host`` header, TLS
SNI and certificate hostname check all keep using the original hostname.
"""

from __future__ import annotations

import socket
import ssl
from collections.abc import Callable
from http import client as http_client
from typing import Any

from splunklib import __version__ as splunk_sdk_version
from splunklib.binding import ResponseReader, _spliturl


def pinned_handler(
    *, pinned_host: str, pinned_address: str, timeout: float | None, verify: bool
) -> Callable[[str, dict[str, Any]], dict[str, Any]]:
    """Return a splunklib-compatible request handler pinned to ``pinned_address``."""

    def _connect_pinned(address: tuple[str, int], *args: Any, **kwargs: Any) -> socket.socket:
        return socket.create_connection((pinned_address, address[1]), *args, **kwargs)

    def connect(scheme: str, host: str, port: int) -> http_client.HTTPConnection:
        kwargs: dict[str, Any] = {}
        if timeout is not None:
            kwargs["timeout"] = timeout
        if scheme == "http":
            conn: http_client.HTTPConnection = http_client.HTTPConnection(host, port, **kwargs)
        elif scheme == "https":
            context = ssl.create_default_context()
            if not verify:
                # Operator lab opt-out (SPLUNK_VERIFY_SSL=false / allowed header); default verifies.
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE
            # Context is always explicit (TLS defaults above), not the legacy implicit API.
            conn = http_client.HTTPSConnection(  # nosemgrep: httpsconnection-detected
                host, port, context=context, **kwargs
            )
        else:
            raise ValueError(f"unsupported scheme: {scheme}")
        request_host = host.strip("[]").lower()
        if request_host != pinned_host:
            # Fail closed: a mismatch would fall back to DNS and undo rebinding protection.
            raise ValueError(
                f"pinned request host {request_host!r} does not match pinned_host {pinned_host!r}"
            )
        conn._create_connection = _connect_pinned  # type: ignore[attr-defined]
        return conn

    def request(url: str, message: dict[str, Any], **_kwargs: Any) -> dict[str, Any]:
        scheme, host, port, path = _spliturl(url)
        body = message.get("body", "")
        head = {
            "Content-Length": str(len(body)),
            "Host": host,
            "User-Agent": f"splunk-sdk-python/{splunk_sdk_version}",
            "Accept": "*/*",
            "Connection": "Close",
        }
        for key, value in message["headers"]:
            head[key] = value
        connection = connect(scheme, host, port)
        is_keepalive = False
        try:
            connection.request(message.get("method", "GET"), path, body, head)
            if timeout is not None and connection.sock is not None:
                connection.sock.settimeout(timeout)
            response = connection.getresponse()
            is_keepalive = "keep-alive" in response.getheader("connection", "close").lower()
        finally:
            if not is_keepalive:
                connection.close()
        return {
            "status": response.status,
            "reason": response.reason,
            "headers": response.getheaders(),
            "body": ResponseReader(response, connection if is_keepalive else None),
        }

    return request
