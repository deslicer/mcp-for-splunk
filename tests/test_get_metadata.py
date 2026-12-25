import json
from io import BytesIO
from unittest.mock import Mock, call

import pytest
from fastmcp import Context

from mcp_server_for_splunk.tools.metadata.get_metadata import GetMetadata


@pytest.mark.parametrize(
    ("earliest_time", "latest_time"),
    [
        ("-24h@h", "now"),
        ("@d-2h", "+1d@d"),
        ("1767225600", "1767229200.5"),
        ("2026-01-01T00:00:00Z", "2026-01-01T01:00:00+00:00"),
        ("01/01/2026:00:00:00", "01/01/2026:01:00:00"),
    ],
)
async def test_sourcetype_time_bounds_are_search_job_parameters(
    earliest_time: str, latest_time: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = GetMetadata("get_metadata", "Retrieve metadata")
    service = Mock()
    service.jobs.oneshot.side_effect = [
        BytesIO(json.dumps({"result": {"count": "4"}}).encode()),
        BytesIO(json.dumps({"result": {"sourcetype": "example"}}).encode()),
    ]
    monkeypatch.setattr(tool, "check_splunk_available", Mock(return_value=(True, service, "")))

    result = await tool.execute(
        Mock(spec=Context),
        index="main",
        field="sourcetype",
        earliest_time=earliest_time,
        latest_time=latest_time,
        limit=1,
        offset=1,
    )

    search_options = {
        "output_mode": "json",
        "earliest_time": earliest_time,
        "latest_time": latest_time,
    }
    assert service.jobs.oneshot.call_args_list == [
        call("| tstats count where index=main by sourcetype | stats count", **search_options),
        call(
            "| tstats count where index=main by sourcetype | sort sourcetype "
            "| streamstats count as row | where row > 1 | head 1 | fields sourcetype",
            **search_options,
        ),
    ]
    assert result["status"] == "success"
    assert result["values"] == ["example"]
    assert result["total_available"] == 4
    assert result["next_offset"] == 2


@pytest.mark.parametrize(("earliest_time", "latest_time"), [("", "now"), ("-24h@h", " \t")])
async def test_sourcetype_rejects_missing_time_bounds(
    earliest_time: str, latest_time: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = GetMetadata("get_metadata", "Retrieve metadata")
    check_splunk = Mock(return_value=(False, None, "Splunk is unavailable"))
    monkeypatch.setattr(tool, "check_splunk_available", check_splunk)

    result = await tool.execute(
        Mock(spec=Context),
        index="main",
        field="sourcetype",
        earliest_time=earliest_time,
        latest_time=latest_time,
    )

    assert result["status"] == "error"
    assert "earliest_time and latest_time" in result["error"]
    check_splunk.assert_not_called()
