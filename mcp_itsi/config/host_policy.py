"""Outbound Splunk host policy.

Callers name the Splunk host per request (``X-Splunk-Host``, tool parameters,
client metadata). In SaaS those are arbitrary customer hosts, so public
targets are allowed by default and the policy only stops the server from
being used to reach private or internal networks:

* The operator-configured host (``SPLUNK_HOST`` / ``MCP_SPLUNK_HOST``) is
  always allowed, without resolution.
* Any other host must resolve, and every resolved address must be public
  unicast. Single-label names (Docker service names) and internal suffixes
  (``.internal``, ``.local``, ``.lan``, ...) are denied. Unresolvable names
  are denied.
* ``SPLUNK_HOST_ALLOWLIST`` (optional, enterprise/on-prem) additionally
  permits private targets: exact hostnames, ``*.suffix`` wildcards, and
  IPs/CIDRs.
* Loopback, link-local, multicast and unspecified addresses need an allowlist
  CIDR inside that range; cloud metadata addresses need an entry that names
  the metadata IP itself. Broad CIDRs never unlock them.

The returned :class:`HostDecision` carries the validated address so callers
can pin the connection to it (DNS rebinding defence).
"""

from __future__ import annotations

import ipaddress
import logging
import os
import re
import socket
from collections.abc import Callable, Iterable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
Resolver = Callable[[str], list[str]]


def _nets(*cidrs: str) -> tuple[IPNetwork, ...]:
    return tuple(ipaddress.ip_network(c) for c in cidrs)


METADATA_NETWORKS = _nets(
    "169.254.169.254/32",
    "169.254.170.2/32",
    "100.100.100.200/32",
    "168.63.129.16/32",  # Azure wire server (host metadata)
    "fd00:ec2::254/128",
)
HARD_BLOCKED_NETWORKS = _nets(
    "0.0.0.0/8",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "224.0.0.0/4",
    "255.255.255.255/32",
    "::/128",
    "::1/128",
    "fe80::/10",
    "ff00::/8",
)
NON_PUBLIC_NETWORKS = _nets(
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
    "198.18.0.0/15",
    "240.0.0.0/4",
    "fc00::/7",
    "64:ff9b::/96",
    "64:ff9b:1::/48",
    "2002::/16",
)
BLOCKED_HOSTNAMES = frozenset(
    {"metadata", "metadata.google.internal", "instance-data", "instance-data.ec2.internal"}
)
INTERNAL_SUFFIXES = (".internal", ".local", ".localhost", ".lan", ".home.arpa")
_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?(\.[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?)*$"
)


class SplunkHostNotAllowedError(ValueError):
    """Raised when a caller-supplied Splunk host is outside the operator policy."""


@dataclass(frozen=True)
class HostDecision:
    """Validated host plus the address to connect to (None: connect by name)."""

    host: str
    address: str | None = None


@dataclass(frozen=True)
class HostAllowlist:
    names: frozenset[str] = frozenset()
    suffixes: tuple[str, ...] = ()
    networks: tuple[IPNetwork, ...] = ()

    @classmethod
    def parse(cls, raw: str | None) -> HostAllowlist:
        names: set[str] = set()
        suffixes: list[str] = []
        networks: list[IPNetwork] = []
        for entry in re.split(r"[,\s]+", (raw or "").strip().lower()):
            if not entry:
                continue
            if entry == "*":
                logger.warning(
                    "SPLUNK_HOST_ALLOWLIST entry '*' is deprecated and ignored; "
                    "public hosts are allowed by default"
                )
                continue
            if entry.startswith("*."):
                suffix = entry[1:].rstrip(".")
                if _HOSTNAME_RE.match(suffix[1:]):
                    suffixes.append(suffix)
                    continue
            try:
                networks.append(ipaddress.ip_network(entry.strip("[]"), strict=False))
                continue
            except ValueError:
                # Not an IP/CIDR token; validate as a hostname below.
                pass
            name = entry.rstrip(".")
            if _HOSTNAME_RE.match(name):
                names.add(name)
            else:
                logger.warning("Ignoring invalid SPLUNK_HOST_ALLOWLIST entry")
        return cls(frozenset(names), tuple(suffixes), tuple(networks))


def normalize_host(host: object) -> str:
    """Return a canonical host string or raise for anything that is not a bare host."""
    if not isinstance(host, str):
        raise SplunkHostNotAllowedError("Splunk host must be a string")
    value = host.strip().lower()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    value = value.rstrip(".")
    if _parse_ip(value) is not None or _HOSTNAME_RE.match(value):
        return value
    raise SplunkHostNotAllowedError("Splunk host must be a bare hostname or IP address")


def _parse_ip(value: str) -> IPAddress | None:
    try:
        ip = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _containing(ip: IPAddress, nets: Iterable[IPNetwork]) -> list[IPNetwork]:
    return [n for n in nets if n.version == ip.version and ip in n]


def _narrow_entry_allows(allowlist: HostAllowlist, ip: IPAddress, ranges: list[IPNetwork]) -> bool:
    """True when an allowlist CIDR covers ``ip`` and lies inside one of ``ranges``."""
    return any(
        net.subnet_of(r)  # type: ignore[arg-type]
        for net in _containing(ip, allowlist.networks)
        for r in ranges
        if r.version == net.version
    )


def _ip_allowed(allowlist: HostAllowlist, ip: IPAddress, *, private_ok: bool) -> bool:
    metadata = _containing(ip, METADATA_NETWORKS)
    if metadata:
        return _narrow_entry_allows(allowlist, ip, metadata)
    hard = _containing(ip, HARD_BLOCKED_NETWORKS)
    if hard:
        return _narrow_entry_allows(allowlist, ip, hard)
    if _containing(ip, NON_PUBLIC_NETWORKS) or not ip.is_global:
        return private_ok or bool(_containing(ip, allowlist.networks))
    return True


def _is_internal_name(host: str) -> bool:
    if "." not in host or host in BLOCKED_HOSTNAMES or host == "localhost":
        return True
    return any(host == s[1:] or host.endswith(s) for s in INTERNAL_SUFFIXES)


def _default_resolver(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except OSError:
        return []
    return [str(info[4][0]) for info in infos]


def evaluate_host(
    host: object,
    *,
    trusted_hosts: Iterable[str | None],
    allowlist: HostAllowlist,
    resolver: Resolver = _default_resolver,
    requested_address: object | None = None,
) -> HostDecision:
    """Validate ``host`` and return it with the address to pin, else raise."""
    value = normalize_host(host)
    trusted = any(t and t.strip() and same_host(value, t) for t in trusted_hosts)
    pin = None
    if requested_address is not None:
        # The supplied address selects one DNS answer. It grants no policy exception.
        raw = normalize_host(requested_address)
        pin = _parse_ip(raw)
        if pin is None or "%" in raw or _parse_ip(value) is not None:
            raise SplunkHostNotAllowedError("A pinned target requires an IP and a DNS hostname")
    elif trusted:
        return HostDecision(value)

    denied = SplunkHostNotAllowedError(
        f"Splunk host '{value}' is not permitted: it is private, internal or unresolvable. "
        "Private Splunk hosts must be added to SPLUNK_HOST_ALLOWLIST by the operator."
    )

    ip = _parse_ip(value)
    if ip is not None:
        if _ip_allowed(allowlist, ip, private_ok=False):
            return HostDecision(value)
        raise denied

    exact = trusted or value in allowlist.names
    by_suffix = any(value.endswith(s) for s in allowlist.suffixes)
    if not (exact or by_suffix) and _is_internal_name(value):
        raise denied

    resolved = [r for r in (_parse_ip(a) for a in resolver(value)) if r is not None]
    if not resolved:
        raise denied
    private_ok = exact or by_suffix
    for r in resolved:
        if not _ip_allowed(allowlist, r, private_ok=private_ok):
            raise denied
    if pin is not None and pin not in resolved:
        raise SplunkHostNotAllowedError("Pinned address is absent from the permitted DNS answers")
    return HostDecision(value, str(pin if pin is not None else resolved[0]))


def check_host(
    host: object,
    *,
    trusted_hosts: Iterable[str | None],
    allowlist: HostAllowlist,
    resolver: Resolver = _default_resolver,
) -> str:
    """Return the normalized host if policy allows it, else raise."""
    return evaluate_host(
        host, trusted_hosts=trusted_hosts, allowlist=allowlist, resolver=resolver
    ).host


def configured_splunk_hosts() -> tuple[str | None, ...]:
    """Hosts the operator configured through the environment."""
    return (os.getenv("SPLUNK_HOST"), os.getenv("MCP_SPLUNK_HOST"))


def enforce_splunk_host_policy(
    host: object, *, requested_address: object | None = None
) -> HostDecision:
    """Validate a caller-supplied host against the environment-configured policy."""
    return evaluate_host(
        host,
        requested_address=requested_address,
        trusted_hosts=configured_splunk_hosts(),
        allowlist=HostAllowlist.parse(os.getenv("SPLUNK_HOST_ALLOWLIST")),
    )


def same_host(a: str | None, b: str | None) -> bool:
    """Case/format-insensitive host equality; invalid hosts never match."""
    if not a or not b:
        return False
    try:
        return normalize_host(a) == normalize_host(b)
    except SplunkHostNotAllowedError:
        return False
