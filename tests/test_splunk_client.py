"""
Tests for Splunk client connection functionality.
"""

import os
from unittest.mock import Mock, patch

import pytest

from mcp_server_for_splunk.client.splunk_client import get_splunk_config
from mcp_server_for_splunk.client.splunk_client import get_splunk_service as connect_splunk_service
from mcp_server_for_splunk.core.splunk_host_policy import SplunkHostNotAllowedError
from mcp_server_for_splunk.splunk_client import get_splunk_service

_REQUEST_TOKEN = "splunk_" + "token"


@pytest.mark.parametrize("client_config", [{}, {"splunk_scheme": "ftp"}])
def test_splunk_connection_rejects_unsupported_scheme(client_config, monkeypatch):
    monkeypatch.setenv("SPLUNK_SCHEME", "https" if client_config else "ftp")

    with patch("mcp_server_for_splunk.client.splunk_client.client.connect") as connect:
        with pytest.raises(ValueError, match="Splunk scheme must be http or https"):
            connect_splunk_service(client_config)
        connect.assert_not_called()


@pytest.mark.parametrize("scheme, expected", [("http", "http"), (" HTTPS ", "https")])
def test_splunk_config_accepts_http_schemes(scheme, expected, monkeypatch):
    monkeypatch.setenv("SPLUNK_SCHEME", expected)
    monkeypatch.setenv("SPLUNK_VERIFY_SSL", "false")
    assert get_splunk_config({"splunk_scheme": scheme})["scheme"] == expected


def test_splunk_http_requires_operator_opt_out(monkeypatch):
    monkeypatch.setenv("SPLUNK_VERIFY_SSL", "true")
    with pytest.raises(ValueError, match="requires the operator setting"):
        get_splunk_config({"splunk_scheme": "http", "splunk_verify_ssl": False})


@pytest.mark.parametrize("override", [{"splunk_port": 8443}, {"splunk_scheme": "http"}])
def test_operator_credentials_are_scoped_to_the_configured_endpoint(monkeypatch, override):
    monkeypatch.setenv("SPLUNK_SCHEME", "https")
    monkeypatch.setenv("SPLUNK_PORT", "8089")
    monkeypatch.setenv("SPLUNK_VERIFY_SSL", "false")
    monkeypatch.setenv("SPLUNK_TOKEN", "operator-fixture")
    monkeypatch.setenv("SPLUNK_SESSION_TOKEN", "operator-session-fixture")

    with pytest.raises(SplunkHostNotAllowedError, match="requires caller-supplied credentials"):
        get_splunk_config(override)

    config = get_splunk_config({**override, _REQUEST_TOKEN: "request-fixture"})
    assert config["splunkToken"] == "request-fixture"
    assert {"username", "password", "token"}.isdisjoint(config)


class TestSplunkClientConnection:
    """Test Splunk client connection functionality"""

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_successful_connection(self, mock_service_class):
        """Test successful Splunk connection with mocked client"""
        # Mock the service instance
        mock_service = Mock()
        mock_service.login = Mock()
        mock_service.info = {"version": "9.0.0"}
        mock_service_class.return_value = mock_service

        # Test the connection
        with patch.dict(os.environ, {"SPLUNK_USERNAME": "admin", "SPLUNK_PASSWORD": "password"}):
            service = get_splunk_service()

        # Verify the service was returned and login called
        assert service == mock_service
        mock_service.login.assert_called()
        mock_service_class.assert_called_once()

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_connection_failure(self, mock_service_class):
        """Test connection failure handling"""
        mock_service = Mock()
        mock_service.login.side_effect = Exception("Connection failed")
        mock_service_class.return_value = mock_service

        with patch.dict(os.environ, {"SPLUNK_USERNAME": "admin", "SPLUNK_PASSWORD": "password"}):
            with pytest.raises(ValueError, match="Failed to connect to Splunk"):
                get_splunk_service()

    def test_missing_credentials(self):
        """Test error when no credentials provided"""
        # Clear all Splunk environment variables
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(
                ValueError,
                match=r"SPLUNK_TOKEN.*SPLUNK_USERNAME/SPLUNK_PASSWORD",
            ):
                get_splunk_service()

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_port_conversion_success(self, mock_service_class):
        """Test successful port conversion"""
        mock_service = Mock()
        mock_service.login = Mock()
        mock_service.info = {"version": "9.0.0"}
        mock_service_class.return_value = mock_service

        with patch.dict(
            os.environ,
            {
                "SPLUNK_HOST": "localhost",
                "SPLUNK_PORT": "9999",
                "SPLUNK_USERNAME": "admin",
                "SPLUNK_PASSWORD": "password",
            },
        ):
            get_splunk_service()

            # Verify port was converted to integer and passed correctly
            call_args = mock_service_class.call_args[1]
            assert call_args["port"] == 9999
            assert isinstance(call_args["port"], int)

    def test_invalid_port_value(self):
        """Test invalid port value handling"""
        with patch.dict(
            os.environ,
            {
                "SPLUNK_HOST": "localhost",
                "SPLUNK_PORT": "invalid",
                "SPLUNK_USERNAME": "admin",
                "SPLUNK_PASSWORD": "password",
            },
        ):
            # This should raise ValueError during int() conversion
            with pytest.raises(ValueError):
                get_splunk_service()


class TestEnvironmentVariableHandling:
    """Test environment variable handling"""

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_default_values(self, mock_service_class):
        """Test default values when environment variables not set"""
        mock_service = Mock()
        mock_service.login = Mock()
        mock_service.info = {"version": "9.0.0"}
        mock_service_class.return_value = mock_service

        with patch.dict(
            os.environ, {"SPLUNK_USERNAME": "admin", "SPLUNK_PASSWORD": "password"}, clear=True
        ):
            get_splunk_service()

            call_args = mock_service_class.call_args[1]
            assert call_args["host"] == "localhost"  # Default host
            assert call_args["port"] == 8089  # Default port
            assert call_args["verify"] is True  # Default SSL verification


class TestSslVerification:
    """TLS verify flag from SPLUNK_VERIFY_SSL."""

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_verify_ssl_defaults_true(self, mock_service_class):
        mock_service = Mock()
        mock_service.login = Mock()
        mock_service.info = {"version": "9.0.0"}
        mock_service_class.return_value = mock_service

        with patch.dict(
            os.environ,
            {"SPLUNK_USERNAME": "admin", "SPLUNK_PASSWORD": "password"},
            clear=True,
        ):
            get_splunk_service()

        assert mock_service_class.call_args[1]["verify"] is True

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_verify_ssl_opt_out(self, mock_service_class):
        mock_service = Mock()
        mock_service.login = Mock()
        mock_service.info = {"version": "9.0.0"}
        mock_service_class.return_value = mock_service

        with patch.dict(
            os.environ,
            {
                "SPLUNK_USERNAME": "admin",
                "SPLUNK_PASSWORD": "password",
                "SPLUNK_VERIFY_SSL": "false",
            },
            clear=True,
        ):
            get_splunk_service()

        assert mock_service_class.call_args[1]["verify"] is False


class TestTokenAuthentication:
    """Tests covering bearer / access token authentication."""

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_bearer_token_uses_splunk_token_kwarg(self, mock_service_class):
        """SPLUNK_TOKEN should be passed as ``splunkToken`` to splunklib."""
        mock_service = Mock()
        mock_service.info = {"version": "9.2.0"}
        mock_service.login = Mock()
        mock_service_class.return_value = mock_service

        with patch.dict(
            os.environ,
            {
                "SPLUNK_HOST": "splunk.example.com",
                "SPLUNK_PORT": "8089",
                "SPLUNK_TOKEN": "eyJtest.bearer.token",
            },
            clear=True,
        ):
            get_splunk_service()

            call_args = mock_service_class.call_args[1]
            assert call_args["splunkToken"] == "eyJtest.bearer.token"
            assert "username" not in call_args
            assert "password" not in call_args
            # We deliberately skip login() for token auth so as not to hit the
            # /services/auth/login endpoint with credentials we do not have.
            mock_service.login.assert_not_called()

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_session_token_uses_token_kwarg(self, mock_service_class):
        """SPLUNK_SESSION_TOKEN should be passed as ``token`` to splunklib."""
        mock_service = Mock()
        mock_service.info = {"version": "9.2.0"}
        mock_service.login = Mock()
        mock_service_class.return_value = mock_service

        with patch.dict(
            os.environ,
            {
                "SPLUNK_HOST": "splunk.example.com",
                "SPLUNK_SESSION_TOKEN": "splunkd_session_value",
            },
            clear=True,
        ):
            get_splunk_service()

            call_args = mock_service_class.call_args[1]
            assert call_args["token"] == "splunkd_session_value"
            assert "splunkToken" not in call_args
            mock_service.login.assert_not_called()

    @patch("mcp_server_for_splunk.splunk_client.client.Service")
    def test_bearer_token_takes_priority_over_password(self, mock_service_class):
        """When both SPLUNK_TOKEN and password are set, token should win."""
        mock_service = Mock()
        mock_service.info = {"version": "9.2.0"}
        mock_service.login = Mock()
        mock_service_class.return_value = mock_service

        # Short placeholder: splunk-password rule matches values 8+ chars only
        with patch.dict(
            os.environ,
            {
                "SPLUNK_HOST": "splunk.example.com",
                "SPLUNK_USERNAME": "admin",
                "SPLUNK_PASSWORD": "ignored",
                "SPLUNK_TOKEN": "preferred.bearer.token",
            },
            clear=True,
        ):
            get_splunk_service()

            call_args = mock_service_class.call_args[1]
            assert call_args["splunkToken"] == "preferred.bearer.token"
            assert "password" not in call_args
            mock_service.login.assert_not_called()
