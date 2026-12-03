"""Every Splunk client path verifies TLS unless explicitly disabled."""

from unittest.mock import MagicMock, patch

import pytest

from mcp_itsi.config.settings import load_settings
from mcp_itsi.config.tls_policy import TLSVerificationPolicy
from mcp_server_for_splunk.client.splunk_client import get_splunk_config, get_splunk_service
from mcp_server_for_splunk.core.enhanced_config_extractor import EnhancedConfigExtractor
from mcp_server_for_splunk.core.utils import extract_client_config_from_headers, parse_verify_flag

ENV = {"SPLUNK_HOST": "splunk.corp", "SPLUNK_TOKEN": "t"}


def test_core_client_defaults_to_verify_true():
    with patch.dict("os.environ", ENV, clear=True):
        assert get_splunk_config(None)["verify"] is True


@pytest.mark.parametrize("raw", ["", "  ", "maybe"])
def test_core_client_unparseable_env_keeps_verify_true(raw):
    with patch.dict("os.environ", {**ENV, "SPLUNK_VERIFY_SSL": raw}, clear=True):
        assert get_splunk_config(None)["verify"] is True


def test_core_client_env_false_disables_verify():
    with patch.dict("os.environ", {**ENV, "SPLUNK_VERIFY_SSL": "false"}, clear=True):
        assert get_splunk_config(None)["verify"] is False


@pytest.mark.parametrize(
    ("header", "expected"), [("false", True), ("0", True), ("true", True), ("bogus", True)]
)
def test_header_cannot_disable_when_operator_unset(header, expected):
    client_config = extract_client_config_from_headers(
        {"X-Splunk-Host": "splunk.corp", "X-Splunk-Verify-SSL": header}
    )
    with patch.dict("os.environ", ENV, clear=True):
        assert get_splunk_config(client_config)["verify"] is expected


def test_header_unparseable_verify_flag_is_dropped():
    cfg = extract_client_config_from_headers(
        {"X-Splunk-Host": "splunk.corp", "X-Splunk-Verify-SSL": "nope"}
    )
    assert "splunk_verify_ssl" not in cfg


def test_parse_verify_flag_defaults():
    assert parse_verify_flag(None) is True
    assert parse_verify_flag("garbage") is True
    assert parse_verify_flag("off") is False
    assert parse_verify_flag(False) is False


def test_enhanced_extractor_server_default_verifies(tmp_path):
    extractor = EnhancedConfigExtractor(config_dir=str(tmp_path))
    with patch.dict("os.environ", {"SPLUNK_HOST": "splunk.corp"}, clear=True):
        assert extractor._get_server_default_config()["splunk_verify_ssl"] is True


def test_enhanced_extractor_normalize_keeps_verify_on_garbage(tmp_path):
    extractor = EnhancedConfigExtractor(config_dir=str(tmp_path))
    assert extractor._normalize_config({"verify_ssl": "nonsense"})["splunk_verify_ssl"] is True


def test_connect_handler_receives_verify_true_by_default():
    with (
        patch.dict("os.environ", ENV, clear=True),
        patch("mcp_server_for_splunk.client.splunk_client.binding.handler") as handler,
        patch("mcp_server_for_splunk.client.splunk_client.client.connect") as connect,
    ):
        connect.return_value = MagicMock()
        get_splunk_service(None)
    assert handler.call_args.kwargs["verify"] is True
    assert connect.call_args.kwargs["verify"] is True


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_itsi_settings_verify_default_true(monkeypatch, raw):
    if raw is None:
        monkeypatch.delenv("SPLUNK_VERIFY_SSL", raising=False)
    else:
        monkeypatch.setenv("SPLUNK_VERIFY_SSL", raw)
    setting = load_settings().default_splunk_verify_ssl
    assert setting is None
    assert TLSVerificationPolicy(setting).resolve(None) is True


@pytest.mark.parametrize(("raw", "expected"), [("true", True), ("0", False)])
def test_itsi_settings_verify_explicit(monkeypatch, raw, expected):
    monkeypatch.setenv("SPLUNK_VERIFY_SSL", raw)
    assert load_settings().default_splunk_verify_ssl is expected
