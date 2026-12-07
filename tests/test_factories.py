from fastmcp import FastMCP
from starlette.applications import Starlette

from mcp_server_for_splunk.server import get_mcp


def test_get_mcp_returns_fastmcp():
    server = get_mcp()
    assert isinstance(server, FastMCP)


def test_create_root_app_returns_starlette_app(loopback_http_app):
    mcp = get_mcp()
    app = loopback_http_app(mcp)
    assert app is not None
    assert isinstance(app, Starlette)
