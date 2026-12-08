"""Tests for BaseTool.check_splunk_available header-based config resolution."""

import errno
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastmcp import Context

from mcp_server_for_splunk.client.splunk_client import format_degraded_splunk_message
from mcp_server_for_splunk.core.base import BaseTool, SplunkContext


class _TestTool(BaseTool):
    """Minimal concrete tool for testing BaseTool helpers."""

    async def execute(self, ctx: Context, *args, **kwargs):
        return {"status": "success"}


@pytest.fixture
def tool():
    return _TestTool("test", "test tool")


@pytest.fixture
def ctx():
    mock_ctx = MagicMock(spec=Context)
    mock_request = MagicMock()
    mock_request.state.client_config = None
    mock_ctx.request_context.request = mock_request
    mock_ctx.request_context.lifespan_context = SplunkContext(
        service=None,
        is_connected=False,
        client_config={},
    )
    return mock_ctx


class TestCheckSplunkAvailable:
    """Verify check_splunk_available resolves header-based client config."""

    @patch("mcp_server_for_splunk.client.splunk_client.get_splunk_service")
    @patch("mcp_server_for_splunk.core.base.get_http_headers")
    def test_uses_http_headers_when_request_state_empty(
        self, mock_get_http_headers, mock_get_splunk_service, tool, ctx
    ):
        """Header config should be used when request.state has no client_config."""
        mock_get_http_headers.return_value = {
            "X-Splunk-Host": "splunk.example.com",
            "X-Splunk-Port": "8089",
            "X-Splunk-Token": "test-token",
        }
        mock_service = MagicMock()
        mock_get_splunk_service.return_value = mock_service

        is_available, service, error = tool.check_splunk_available(ctx)

        assert is_available is True
        assert service is mock_service
        assert error == ""
        mock_get_splunk_service.assert_called_once_with(
            {
                "splunk_host": "splunk.example.com",
                "splunk_port": 8089,
                "splunk_token": "test-token",
            }
        )

    @patch("mcp_server_for_splunk.client.splunk_client.get_splunk_service")
    @patch("mcp_server_for_splunk.core.base.get_http_headers")
    def test_prefers_request_state_over_headers(
        self, mock_get_http_headers, mock_get_splunk_service, tool, ctx
    ):
        """Request state client_config takes priority over HTTP headers."""
        ctx.request_context.request.state.client_config = {
            "splunk_host": "state.example.com",
            "splunk_port": 8089,
        }
        mock_get_http_headers.return_value = {
            "X-Splunk-Host": "header.example.com",
            "X-Splunk-Port": "8089",
        }
        mock_service = MagicMock()
        mock_get_splunk_service.return_value = mock_service

        is_available, service, error = tool.check_splunk_available(ctx)

        assert is_available is True
        assert service is mock_service
        assert error == ""
        mock_get_splunk_service.assert_called_once_with(
            {
                "splunk_host": "state.example.com",
                "splunk_port": 8089,
            }
        )

    @patch("mcp_server_for_splunk.client.splunk_client.get_splunk_service")
    @patch("mcp_server_for_splunk.core.base.get_http_headers")
    def test_falls_back_to_degraded_mode_when_no_client_config(
        self, mock_get_http_headers, mock_get_splunk_service, tool, ctx
    ):
        """Without client config, degraded lifespan connection is reported unavailable."""
        mock_get_http_headers.return_value = {}

        is_available, service, error = tool.check_splunk_available(ctx)

        assert is_available is False
        assert service is None
        assert "degraded mode" in error
        mock_get_splunk_service.assert_not_called()

    @patch("mcp_server_for_splunk.client.splunk_client.get_splunk_service")
    @patch("mcp_server_for_splunk.core.base.get_http_headers")
    def test_does_not_use_lifespan_when_header_connection_fails(
        self, mock_get_http_headers, mock_get_splunk_service, tool, ctx
    ):
        """A failed request connection does not select the startup service."""
        mock_get_http_headers.return_value = {
            "X-Splunk-Host": "bad.example.com",
            "X-Splunk-Port": "8089",
        }
        mock_get_splunk_service.side_effect = Exception("connection refused")

        lifespan_service = MagicMock()
        ctx.request_context.lifespan_context = SplunkContext(
            service=lifespan_service,
            is_connected=True,
            client_config={},
        )

        result = tool.check_splunk_availability(ctx)

        assert result.available is False
        assert result.service is None
        assert result.error_code == "connection_failed"

    @patch("mcp_server_for_splunk.client.splunk_client.get_splunk_service")
    @patch("mcp_server_for_splunk.core.base.get_http_headers")
    def test_includes_connect_cause_when_headers_and_lifespan_fail(
        self, mock_get_http_headers, mock_get_splunk_service, tool, ctx
    ):
        """Degraded message keeps the phrase and surfaces the connect errno."""
        mock_get_http_headers.return_value = {
            "X-Splunk-Host": "bad.example.com",
            "X-Splunk-Port": "8089",
        }
        mock_get_splunk_service.side_effect = OSError(errno.ENETUNREACH, "Network is unreachable")

        is_available, service, error = tool.check_splunk_available(ctx)

        assert is_available is False
        assert service is None
        assert "degraded mode" in error
        assert "Network is unreachable" in error
        assert "IPv6" in error


def test_format_degraded_splunk_message_without_cause():
    assert "degraded mode" in format_degraded_splunk_message()
    assert "Cause:" not in format_degraded_splunk_message()


@pytest.mark.asyncio
@pytest.mark.parametrize("from_tool", [True, False], ids=["tool-override", "client-config"])
async def test_failed_requested_connection_does_not_open_another(tool, ctx, monkeypatch, from_tool):
    requested_config = {"splunk_host": "requested.example.test"}
    get_client_config = AsyncMock(return_value={"splunk_host": "session.example.test"})
    if not from_tool:
        get_client_config.return_value = requested_config
    monkeypatch.setattr(tool, "get_client_config_from_context", get_client_config)
    with (
        patch(
            "mcp_server_for_splunk.client.splunk_client.get_splunk_service",
            side_effect=ConnectionRefusedError("connection refused"),
        ) as connect,
        patch.object(tool, "check_splunk_available") as startup,
        pytest.raises(ConnectionRefusedError),
    ):
        await tool.get_splunk_service(ctx, requested_config if from_tool else None)

    connect.assert_called_once_with(requested_config)
    startup.assert_not_called()


@pytest.mark.asyncio
async def test_uses_startup_connection_without_a_requested_config(tool, ctx, monkeypatch):
    monkeypatch.setattr(tool, "get_client_config_from_context", AsyncMock(return_value=None))
    monkeypatch.setattr(tool, "_resolve_client_config_sync", lambda _ctx: None)
    startup_service = MagicMock()
    ctx.request_context.lifespan_context = SplunkContext(startup_service, True)

    assert await tool.get_splunk_service(ctx) is startup_service
