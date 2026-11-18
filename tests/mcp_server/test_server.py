"""The MCP server (``metalurgia.mcp.server``) through the SDK client (decision 018)."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from metalurgia.mcp import server as mcp_server

pytest.importorskip("mcp", reason="needs the optional extra metalurgia[mcp]")

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "surveys"
XLSX = EXAMPLES / "cyclone_survey.xlsx"


async def _session(target: Any, calls: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    from mcp import Client

    async with Client(target) as client:
        listed = await client.list_tools()
        results = [await client.call_tool(name, args) for name, args in calls]
    return {"tools": {t.name: t for t in listed.tools}, "results": results}


CALLS = [
    ("survey_format", {}),
    ("analyze_survey", {"path": str(XLSX)}),
    ("reconcile_survey", {"path": str(XLSX)}),
    ("reconcile_survey", {"survey": {"schema_version": 2}}),
    ("analyze_survey", {}),
]


def _check(out: dict[str, Any]) -> None:
    assert set(out["tools"]) == {"reconcile_survey", "analyze_survey", "survey_format"}
    schema = out["tools"]["reconcile_survey"].input_schema
    assert set(schema["properties"]) == {
        "survey",
        "path",
        "alpha",
        "bounds",
        "include_covariance",
    }
    assert "poorly_determined" in out["tools"]["reconcile_survey"].description
    for tool in out["tools"].values():
        hints = tool.annotations
        assert hints.read_only_hint and hints.idempotent_hint
        assert hints.open_world_hint is False
    fmt, analysis, result, bad, empty = out["results"]
    assert not fmt.is_error and fmt.structured_content["json"]["schema_version"] == 1
    assert not analysis.is_error and analysis.structured_content["dof"] == 15
    assert not result.is_error
    body = result.structured_content
    assert body["dof"] == 15 and "covariance" not in body
    assert json.loads(result.content[0].text)["dof"] == 15
    assert bad.is_error and "survey is missing keys" in bad.content[0].text
    assert empty.is_error and "exactly one of survey" in empty.content[0].text


def test_in_process() -> None:
    _check(asyncio.run(_session(mcp_server.build_server(), CALLS)))


def test_stdio_round_trip() -> None:
    from mcp import StdioServerParameters

    params = StdioServerParameters(command=sys.executable, args=["-m", "metalurgia.mcp"])
    _check(asyncio.run(_session(params, CALLS)))


def test_console_script_is_declared() -> None:
    from importlib.metadata import entry_points

    scripts = {e.name: e.value for e in entry_points(group="console_scripts")}
    assert scripts.get("metalurgia-mcp") == "metalurgia.mcp.server:main"


@pytest.mark.validity
def test_missing_sdk_names_the_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "mcp.server.mcpserver", None)
    with pytest.raises(ImportError, match=r"metalurgia\[mcp\]"):
        mcp_server.build_server()
