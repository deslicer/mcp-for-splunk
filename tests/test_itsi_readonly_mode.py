"""ITSI mutating tools are opt-in via MCP_ITSI_ENABLE_WRITES."""

import pytest
from fastmcp import FastMCP

from mcp_itsi.config.settings import ITSIServerSettings, load_settings
from mcp_itsi.plugin import setup
from mcp_itsi.server import build_server
from mcp_itsi.tools import all_tools, enabled_tools, is_write_tool

# Reviewed read-only tools. A new tool must be classified here or use a write verb.
READ_ONLY_TOOLS = {
    "itsi_count_services",
    "itsi_get_aggregation_policy",
    "itsi_get_alias_list",
    "itsi_get_correlation_search",
    "itsi_get_deep_dive",
    "itsi_get_entity",
    "itsi_get_entity_type",
    "itsi_get_glass_table",
    "itsi_get_home_view",
    "itsi_get_kpi_base_search",
    "itsi_get_kpi_threshold_template",
    "itsi_get_maintenance_window",
    "itsi_get_notable_event",
    "itsi_get_object_schema",
    "itsi_get_service",
    "itsi_get_service_template",
    "itsi_get_supported_object_types",
    "itsi_get_team",
    "itsi_list_aggregation_policies",
    "itsi_list_correlation_searches",
    "itsi_list_deep_dives",
    "itsi_list_docs",
    "itsi_list_entities",
    "itsi_list_entity_types",
    "itsi_list_glass_tables",
    "itsi_list_home_views",
    "itsi_list_kpi_base_searches",
    "itsi_list_kpi_threshold_templates",
    "itsi_list_maintenance_windows",
    "itsi_list_notable_events",
    "itsi_list_object_schemas",
    "itsi_list_service_templates",
    "itsi_list_services",
    "itsi_list_teams",
    "itsi_read_doc",
    "itsi_search_docs",
    "itsi_validate_object_payload",
}
WRITE_SAMPLES = {
    "itsi_create_service",
    "itsi_delete_entity",
    "itsi_update_correlation_search",
    "itsi_acknowledge_notable_event",
    "itsi_close_notable_event",
    "itsi_templatize_service",
}


def test_every_tool_is_classified():
    names = {t.METADATA.name for t in all_tools()}
    read_only = {t.METADATA.name for t in all_tools() if not is_write_tool(t)}
    assert read_only == READ_ONLY_TOOLS
    assert WRITE_SAMPLES <= names - read_only


def test_enabled_tools_filters_writes():
    assert {t.METADATA.name for t in enabled_tools(enable_writes=False)} == READ_ONLY_TOOLS
    assert len(enabled_tools(enable_writes=True)) == len(all_tools())


@pytest.mark.parametrize(("raw", "expected"), [(None, False), ("", False), ("true", True)])
def test_settings_enable_writes_env(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("MCP_ITSI_ENABLE_WRITES", raising=False)
    else:
        monkeypatch.setenv("MCP_ITSI_ENABLE_WRITES", raw)
    assert load_settings().enable_writes is expected


async def _tool_names(mcp: FastMCP) -> set[str]:
    return {t.name for t in await mcp.list_tools()}


@pytest.mark.asyncio
async def test_standalone_server_is_read_only_by_default():
    mcp, _ = build_server(settings=ITSIServerSettings())
    names = await _tool_names(mcp)
    assert "itsi_list_services" in names
    assert not names & WRITE_SAMPLES


@pytest.mark.asyncio
async def test_standalone_server_registers_writes_when_enabled():
    mcp, _ = build_server(settings=ITSIServerSettings(enable_writes=True))
    assert WRITE_SAMPLES <= await _tool_names(mcp)


@pytest.mark.asyncio
async def test_plugin_is_read_only_by_default(monkeypatch):
    monkeypatch.delenv("MCP_ITSI_ENABLE_WRITES", raising=False)
    host = FastMCP(name="host")
    setup(host)
    names = await _tool_names(host)
    assert "itsi_list_services" in names
    assert not names & WRITE_SAMPLES
