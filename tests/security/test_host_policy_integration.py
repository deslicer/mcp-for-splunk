"""Host policy wiring: credential scoping, DNS pinning and TLS precedence."""

import socket
from unittest.mock import MagicMock, patch

import pytest

from mcp_itsi.client.http_client import ITSIClient
from mcp_itsi.config import host_policy as itsi_policy
from mcp_itsi.config.endpoint_url import SplunkEndpointUrl as ItsiEndpointUrl
from mcp_itsi.config.headers import extract_request_config
from mcp_itsi.config.settings import ITSIServerSettings
from mcp_server_for_splunk.client import pinned_handler as pinned_mod
from mcp_server_for_splunk.client import splunk_client
from mcp_server_for_splunk.client.endpoint_url import SplunkEndpointUrl
from mcp_server_for_splunk.client.splunk_client import PINNED_ADDRESS_KEY, get_splunk_config
from mcp_server_for_splunk.core import splunk_host_policy as core_policy
from mcp_server_for_splunk.core.base import BaseTool

_PW = "pass" + "word"
_TOKEN_KEY = "splunk_" + "token"
PUBLIC_V4 = "34.120.1.2"


@pytest.fixture
def resolve_public(monkeypatch):
    infos = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_V4, 0))]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: infos)


def test_get_splunk_config_rejects_private_header_host():
    with patch.dict("os.environ", {"SPLUNK_HOST": "splunk.corp"}, clear=True):
        with pytest.raises(core_policy.SplunkHostNotAllowedError):
            get_splunk_config({"splunk_host": "169.254.169.254", _TOKEN_KEY: "t"})


def test_get_splunk_config_public_host_pins_resolved_address(resolve_public):
    with patch.dict("os.environ", {"SPLUNK_HOST": "splunk.corp"}, clear=True):
        cfg = get_splunk_config({"splunk_host": "acme.splunkcloud.com", _TOKEN_KEY: "t"})
    assert cfg["host"] == "acme.splunkcloud.com"
    assert cfg[PINNED_ADDRESS_KEY] == PUBLIC_V4
    assert cfg["splunkToken"] == "t"


def test_foreign_host_without_caller_credentials_rejected(resolve_public):
    env = {
        "SPLUNK_HOST": "splunk.corp",
        "SPLUNK_USERNAME": "svc",
        "SPLUNK_PASSWORD": "server-secret",
        "SPLUNK_TOKEN": "server-bearer",
    }
    with patch.dict("os.environ", env, clear=True):
        with pytest.raises(core_policy.SplunkHostNotAllowedError, match="caller-supplied"):
            get_splunk_config({"splunk_host": "other.example.com"})
        with pytest.raises(core_policy.SplunkHostNotAllowedError):
            get_splunk_config({"splunk_host": "other.example.com", "splunk_username": "u"})


def test_foreign_host_never_receives_env_credentials(resolve_public):
    env = {"SPLUNK_HOST": "splunk.corp", "SPLUNK_USERNAME": "svc", "SPLUNK_PASSWORD": "s"}
    with patch.dict("os.environ", env, clear=True):
        cfg = get_splunk_config({"splunk_host": "other.example.com", _TOKEN_KEY: "caller"})
    assert cfg["splunkToken"] == "caller"
    assert "username" not in cfg and _PW not in cfg


def test_get_splunk_config_keeps_env_credentials_for_env_host():
    env = {"SPLUNK_HOST": "splunk.corp", "SPLUNK_USERNAME": "svc", "SPLUNK_PASSWORD": "s"}
    with patch.dict("os.environ", env, clear=True):
        cfg = get_splunk_config({"splunk_host": "SPLUNK.corp"})
    assert cfg["username"] == "svc"
    assert cfg[_PW] == "s"
    assert PINNED_ADDRESS_KEY not in cfg


def test_get_splunk_config_without_header_host_uses_env():
    env = {"SPLUNK_HOST": "splunk.corp", "SPLUNK_PASSWORD": "s"}
    with patch.dict("os.environ", env, clear=True):
        cfg = get_splunk_config({_TOKEN_KEY: "client-token"})
    assert cfg["host"] == "splunk.corp"
    assert cfg["splunkToken"] == "client-token"


@pytest.mark.parametrize(
    ("env_value", "header", "expected"),
    [
        ("true", "false", True),  # operator pinned on: header cannot disable
        (None, "false", True),  # unset: verify always; header cannot disable
        (None, None, True),  # unset: default verify
        ("false", "true", True),  # lab opt-out: header may re-enable
        ("false", None, False),
    ],
)
def test_core_verify_precedence(env_value, header, expected):
    env = {"SPLUNK_HOST": "splunk.corp"}
    if env_value is not None:
        env["SPLUNK_VERIFY_SSL"] = env_value
    client_cfg = {_TOKEN_KEY: "t"}
    if header is not None:
        client_cfg["splunk_verify_ssl"] = header
    with patch.dict("os.environ", env, clear=True):
        assert get_splunk_config(client_cfg)["verify"] is expected


def test_connect_uses_pinned_handler_and_strips_marker(monkeypatch):
    captured = {}

    def fake_connect(**kwargs):
        captured.update(kwargs)
        return MagicMock()

    monkeypatch.setattr(splunk_client.client, "connect", fake_connect)
    monkeypatch.setattr(splunk_client, "_enable_cookie_forwarding", lambda _s: None)
    cfg = {"host": "acme.splunkcloud.com", "port": 8089, "verify": True}
    splunk_client._connect_with_retry({**cfg, PINNED_ADDRESS_KEY: PUBLIC_V4}, "bearer_token")
    assert PINNED_ADDRESS_KEY not in captured
    assert captured["handler"].__qualname__.startswith("pinned_handler")


def test_pinned_handler_dials_validated_ip_but_keeps_hostname(monkeypatch):
    dialed = []

    def fake_create_connection(address, *args, **kwargs):
        dialed.append(address)
        raise ConnectionRefusedError("stop")

    monkeypatch.setattr(pinned_mod.socket, "create_connection", fake_create_connection)
    handler = pinned_mod.pinned_handler(
        pinned_host="acme.splunkcloud.com", pinned_address=PUBLIC_V4, timeout=1, verify=True
    )
    with pytest.raises(ConnectionRefusedError):
        handler("https://acme.splunkcloud.com:8089/services", {"headers": []})
    assert dialed == [(PUBLIC_V4, 8089)]


def test_pinned_handler_fails_closed_on_host_mismatch(monkeypatch):
    dialed = []

    def fake_create_connection(address, *args, **kwargs):
        dialed.append(address)
        raise AssertionError("DNS dial must not run on mismatch")

    monkeypatch.setattr(pinned_mod.socket, "create_connection", fake_create_connection)
    handler = pinned_mod.pinned_handler(
        pinned_host="acme.splunkcloud.com", pinned_address=PUBLIC_V4, timeout=1, verify=True
    )
    with pytest.raises(ValueError, match="does not match pinned_host"):
        handler("https://other.example:8089/services", {"headers": []})
    assert dialed == []


class _Probe(BaseTool):
    async def execute(self, ctx, **kwargs):  # pragma: no cover - not exercised
        return {}


@pytest.mark.asyncio
async def test_base_tool_does_not_fall_back_to_server_connection_on_policy_error():
    tool = _Probe("probe", "probe")
    with patch.dict("os.environ", {"SPLUNK_HOST": "splunk.corp"}, clear=True):
        with pytest.raises(core_policy.SplunkHostNotAllowedError):
            await tool.get_splunk_service(
                MagicMock(), tool_level_config={"splunk_host": "127.0.0.1", _TOKEN_KEY: "t"}
            )


def _itsi_settings(**kw):
    base = {
        "default_splunk_host": "splunk.corp",
        "default_splunk_username": "svc",
        "default_splunk_password": "server-secret",
    }
    return ITSIServerSettings(**{**base, **kw})


def test_itsi_rejects_metadata_header_host():
    with pytest.raises(itsi_policy.SplunkHostNotAllowedError):
        extract_request_config(
            {"X-Splunk-Host": "169.254.169.254", "X-Splunk-Token": "t"}, _itsi_settings()
        )


def test_itsi_foreign_host_without_caller_credentials_rejected(resolve_public):
    with pytest.raises(ValueError, match="No Splunk credentials"):
        extract_request_config({"X-Splunk-Host": "other.example.com"}, _itsi_settings())


def test_itsi_env_host_header_keeps_server_credentials():
    cfg = extract_request_config({"X-Splunk-Host": "splunk.corp"}, _itsi_settings())
    assert cfg.splunk_username == "svc"
    assert cfg.connect_address is None


def test_itsi_ipv6_base_url_is_bracketed():
    settings = _itsi_settings(splunk_host_allowlist="2001:db8::/32")
    cfg = extract_request_config(
        {"X-Splunk-Host": "[2001:db8::5]", "X-Splunk-Token": "t"}, settings
    )
    assert cfg.base_url == "https://[2001:db8::5]:8089"


@pytest.mark.asyncio
async def test_itsi_client_pins_ip_with_hostname_sni(resolve_public):
    cfg = extract_request_config(
        {"X-Splunk-Host": "acme.splunkcloud.com", "X-Splunk-Token": "t"}, _itsi_settings()
    )
    assert cfg.connect_address == PUBLIC_V4
    seen = {}

    async def fake_request(self, method, url, **kwargs):
        seen["base"] = str(self.base_url)
        seen["host"] = self.headers.get("Host")
        seen["ext"] = kwargs.get("extensions")
        return MagicMock(status_code=200)

    with patch("httpx.AsyncClient.request", fake_request):
        async with ITSIClient(cfg) as client:
            await client.request("GET", "/itoa_interface/service")
    assert seen["base"].startswith(f"https://{PUBLIC_V4}:8089")
    assert seen["host"] == "acme.splunkcloud.com:8089"
    assert seen["ext"] == {"sni_hostname": "acme.splunkcloud.com"}


_SMUGGLED_SCHEME = "http://x:80/p#"
_OPERATOR_TOKEN = "operator-fixture-secret"


def test_smuggled_scheme_opens_no_socket_and_omits_operator_credential():
    env = {
        "SPLUNK_HOST": "splunk.example.com",
        "SPLUNK_SCHEME": "https",
        "SPLUNK_TOKEN": _OPERATOR_TOKEN,
        "SPLUNK_USERNAME": "operator",
        "SPLUNK_PASSWORD": "operator-password-fixture",
        "SPLUNK_VERIFY_SSL": "true",
    }
    with patch.dict("os.environ", env, clear=True):
        with patch("socket.socket") as opened, patch("socket.create_connection") as dialed:
            with patch("mcp_server_for_splunk.client.splunk_client.client.connect") as connect:
                with pytest.raises(ValueError, match="http or https") as raised:
                    splunk_client.get_splunk_service(
                        {"splunk_scheme": _SMUGGLED_SCHEME, _TOKEN_KEY: "caller-fixture"}
                    )
    opened.assert_not_called()
    dialed.assert_not_called()
    connect.assert_not_called()
    assert _OPERATOR_TOKEN not in str(raised.value)
    assert "operator-password-fixture" not in str(raised.value)
    assert _OPERATOR_TOKEN not in str(connect.call_args_list)


def test_itsi_smuggled_scheme_does_not_keep_operator_credentials():
    settings = _itsi_settings(
        default_splunk_token=_OPERATOR_TOKEN,
        default_splunk_session_token="operator-session-fixture",
    )
    with patch("socket.socket") as opened, patch("socket.create_connection") as dialed:
        with pytest.raises(ValueError, match="http or https") as raised:
            extract_request_config(
                {"X-Splunk-Scheme": _SMUGGLED_SCHEME, "X-Splunk-Token": "caller-fixture"},
                settings,
            )
    opened.assert_not_called()
    dialed.assert_not_called()
    assert _OPERATOR_TOKEN not in str(raised.value)
    assert "server-secret" not in str(raised.value)


def test_endpoint_url_refuses_a_host_that_parses_to_another_origin():
    for build in (SplunkEndpointUrl, ItsiEndpointUrl):
        with pytest.raises(ValueError, match="does not match"):
            build("https", "user@splunk.example.com", 443)
        assert build("https", "2001:db8::5", 443).value == "https://[2001:db8::5]:443"
