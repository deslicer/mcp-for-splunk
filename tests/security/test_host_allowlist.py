"""Caller-supplied Splunk hosts may be any public host, never internal ones."""

import logging
from pathlib import Path

import pytest

from mcp_itsi.config import host_policy as itsi_policy
from mcp_server_for_splunk.core import splunk_host_policy as core_policy

REPO = Path(__file__).resolve().parents[2]
POLICIES = pytest.mark.parametrize("policy", [core_policy, itsi_policy], ids=["core", "itsi"])
PUBLIC_V4 = "34.120.1.2"
PUBLIC_V6 = "2600:1f18::1"


def _decide(policy, host, allow="", trusted=(), resolved=()):
    return policy.evaluate_host(
        host,
        trusted_hosts=trusted,
        allowlist=policy.HostAllowlist.parse(allow),
        resolver=lambda _h: list(resolved),
    )


def _check(policy, host, allow="", trusted=(), resolved=()):
    return _decide(policy, host, allow, trusted, resolved).host


def _denied(policy, host, allow="", resolved=()):
    with pytest.raises(policy.SplunkHostNotAllowedError):
        _check(policy, host, allow=allow, resolved=resolved)


def test_itsi_copy_matches_core_policy_modules():
    pairs = [
        ("src/mcp_server_for_splunk/core/splunk_host_policy.py", "mcp_itsi/config/host_policy.py"),
        ("src/mcp_server_for_splunk/core/inbound_auth.py", "mcp_itsi/config/inbound_auth.py"),
    ]
    for core, itsi in pairs:
        assert (REPO / core).read_bytes() == (REPO / itsi).read_bytes(), f"{itsi} drifted"


@POLICIES
def test_public_host_allowed_without_allowlist_and_pinned(policy):
    decision = _decide(policy, "acme.splunkcloud.com", resolved=[PUBLIC_V4, PUBLIC_V6])
    assert decision.host == "acme.splunkcloud.com"
    assert decision.address == PUBLIC_V4


@POLICIES
@pytest.mark.parametrize("host", [PUBLIC_V4, PUBLIC_V6])
def test_public_ip_literal_allowed_without_allowlist(policy, host):
    assert _decide(policy, host) == policy.HostDecision(host, None)


PRIVATE_CLASSES = [
    "10.1.2.3",  # RFC1918
    "172.16.5.4",  # RFC1918
    "192.168.1.1",  # RFC1918
    "100.64.0.1",  # CGNAT
    "fd12:3456::1",  # IPv6 ULA
    "127.0.0.1",  # loopback
    "::1",  # loopback v6
    "169.254.10.10",  # link-local
    "fe80::1",  # link-local v6
    "169.254.169.254",  # AWS/GCP metadata
    "168.63.129.16",  # Azure wire server
    "100.100.100.200",  # Alibaba metadata
    "fd00:ec2::254",  # AWS IPv6 metadata
    "224.0.0.1",  # multicast
    "ff02::1",  # multicast v6
    "0.0.0.0",  # unspecified
    "::",  # unspecified v6
    "198.18.0.1",  # benchmark
    "240.0.0.1",  # reserved
    "::ffff:10.0.0.1",  # IPv4-mapped RFC1918
    "::ffff:127.0.0.1",  # IPv4-mapped loopback
    "::ffff:169.254.169.254",  # IPv4-mapped metadata
]


@POLICIES
@pytest.mark.parametrize("addr", PRIVATE_CLASSES)
def test_private_classes_denied_as_literal_and_resolved(policy, addr):
    _denied(policy, addr)
    _denied(policy, "rebind.example.net", resolved=[addr])
    _denied(policy, "mixed.example.net", resolved=[PUBLIC_V4, addr])


@POLICIES
@pytest.mark.parametrize("host", ["postgres", "redis", "api-gateway", "splunk"])
def test_single_label_names_denied(policy, host):
    _denied(policy, host, resolved=[PUBLIC_V4])


@POLICIES
@pytest.mark.parametrize(
    "host",
    [
        "splunk.internal",
        "metadata.google.internal",
        "printer.local",
        "foo.localhost",
        "localhost",
        "nas.lan",
        "router.home.arpa",
        "instance-data",
    ],
)
def test_internal_names_denied_even_when_resolving_public(policy, host):
    _denied(policy, host, resolved=[PUBLIC_V4])


@POLICIES
def test_unresolvable_name_denied(policy):
    _denied(policy, "nx.example.com", resolved=[])


@POLICIES
def test_allowlist_cidr_unlocks_private_targets(policy):
    allow = "10.20.0.0/16"
    assert _check(policy, "10.20.3.4", allow=allow) == "10.20.3.4"
    assert _check(policy, "splunk.corp.example", allow=allow, resolved=["10.20.1.1"])
    _denied(policy, "10.21.0.1", allow=allow)
    _denied(policy, "splunk.corp.example", allow=allow, resolved=["10.20.1.1", "10.99.0.1"])


@POLICIES
def test_allowlist_names_unlock_internal_names(policy):
    allow = "splunk, *.corp.internal"
    assert _check(policy, "splunk", allow=allow, resolved=["172.18.0.5"]) == "splunk"
    assert _check(policy, "idx1.corp.internal", allow=allow, resolved=["10.0.0.9"])
    _denied(policy, "idx1.other.internal", allow=allow, resolved=["10.0.0.9"])
    _denied(policy, "corp.internal.evil.io", allow=allow, resolved=["10.0.0.9"])


@POLICIES
def test_exact_allowlist_name_does_not_unlock_loopback_or_metadata(policy):
    _denied(policy, "splunk.corp", allow="splunk.corp", resolved=["127.0.0.1"])
    _denied(policy, "splunk.corp", allow="splunk.corp", resolved=["169.254.169.254"])
    _denied(policy, "splunk.corp", allow="splunk.corp", resolved=["168.63.129.16"])


@POLICIES
def test_suffix_entry_does_not_unlock_loopback_or_metadata(policy):
    allow = "*.corp.internal"
    _denied(policy, "idx1.corp.internal", allow=allow, resolved=["127.0.0.1"])
    _denied(policy, "idx1.corp.internal", allow=allow, resolved=["169.254.169.254"])


@POLICIES
@pytest.mark.parametrize("addr", ["169.254.169.254", "100.100.100.200", "fd00:ec2::254"])
def test_metadata_blocked_under_broad_cidrs(policy, addr):
    allow = "0.0.0.0/0, ::/0, 169.254.0.0/16, 100.64.0.0/10, fd00::/8"
    _denied(policy, addr, allow=allow)
    _denied(policy, "rebind.example.net", allow=allow, resolved=[addr])


@POLICIES
def test_metadata_and_loopback_unlock_only_with_narrow_entries(policy):
    assert _check(policy, "169.254.169.254", allow="169.254.169.254/32")
    assert _check(policy, "127.0.0.1", allow="127.0.0.0/8")
    _denied(policy, "127.0.0.1", allow="0.0.0.0/0")
    _denied(policy, "localhost", allow="localhost", resolved=["127.0.0.1"])
    assert _check(policy, "splunk.lab", allow="127.0.0.0/8", resolved=["127.0.0.1"])
    meta = "metadata.google.internal"
    _denied(policy, meta, allow=meta, resolved=["169.254.169.254"])


@POLICIES
def test_wildcard_entry_is_deprecated_noop(policy, caplog):
    with caplog.at_level(logging.WARNING):
        allowlist = policy.HostAllowlist.parse("*")
    assert allowlist == policy.HostAllowlist()
    assert "deprecated" in caplog.text
    _denied(policy, "10.0.0.1", allow="*")


@POLICIES
def test_trusted_env_host_always_allowed_without_resolution(policy):
    assert _decide(policy, "SO1", trusted=("so1",)) == policy.HostDecision("so1", None)
    assert _check(policy, "127.0.0.1", trusted=("127.0.0.1",)) == "127.0.0.1"


@POLICIES
@pytest.mark.parametrize(
    "host", ["evil.com/path", "user@evil.com", "https://evil.com", "evil.com:8089", "", "a b", 5]
)
def test_non_bare_hosts_rejected(policy, host):
    _denied(policy, host, resolved=[PUBLIC_V4])
