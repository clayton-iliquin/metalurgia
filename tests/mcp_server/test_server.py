"""The MCP server (``metalurgia.mcp.server``) through the SDK client (records 018, 022)."""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from metalurgia._optional import install_hint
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
    ("list_models", {"family": "classification"}),
    ("get_model", {"model_id": "classification.hydrocyclone.plitt"}),
    ("get_model", {"model_id": "cyclone"}),
    ("fit_cyclone_partition", {"path": str(XLSX), "node": "cyclone", "product": "cu"}),
    (
        "fit_cyclone_partition",
        {"path": str(XLSX), "node": "cyclone", "product": "cf", "model": "whiten"},
    ),
]

TOOLS = {
    "reconcile_survey",
    "analyze_survey",
    "survey_format",
    "list_models",
    "get_model",
    "fit_cyclone_partition",
}


def _check(out: dict[str, Any]) -> None:
    assert set(out["tools"]) == TOOLS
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
    fit_schema = out["tools"]["fit_cyclone_partition"].input_schema
    assert set(fit_schema["properties"]) == {
        "survey",
        "path",
        "node",
        "product",
        "model",
        "bypass_frac",
    }
    assert set(fit_schema["required"]) == {"node", "product"}
    assert "not that the error is zero" in out["tools"]["get_model"].description
    fmt, analysis, result, bad, empty, *mcp2 = out["results"]
    _check_mcp2(*mcp2)
    assert not fmt.is_error and fmt.structured_content["json"]["schema_version"] == 1
    assert not analysis.is_error and analysis.structured_content["dof"] == 15
    assert not result.is_error
    body = result.structured_content
    assert body["dof"] == 15 and "covariance" not in body
    assert json.loads(result.content[0].text)["dof"] == 15
    assert bad.is_error and "survey is missing keys" in bad.content[0].text
    assert empty.is_error and "exactly one of survey" in empty.content[0].text


def _check_mcp2(listed: Any, entry: Any, unknown: Any, fit: Any, bad_product: Any) -> None:
    assert not listed.is_error
    rows = {m["model_id"]: m for m in listed.structured_content["models"]}
    assert rows["classification.partition.plitt"]["verification_level"] == "N2"
    assert rows["classification.hydrocyclone.plitt"]["n_expected_accuracy"] == 2
    assert not entry.is_error and len(entry.structured_content["expected_accuracy"]) == 2
    assert unknown.is_error and "classification.partition.plitt" in unknown.content[0].text
    assert not fit.is_error
    body = fit.structured_content
    assert body["params"]["class"] == "PlittCurveParams"
    assert body["fit"]["d50c_um"] == pytest.approx(108.0774, rel=1e-4)
    assert [m["model_id"] for m in body["models"]] == [
        "classification.partition.plitt",
        "balance.compare",
        "balance.reconcile.wls",
    ]
    assert body["warnings"] == []
    assert body["reconciliation"]["validity"]["ok"] is False
    assert bad_product.is_error and "is not an output of node" in bad_product.content[0].text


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
    with pytest.raises(ImportError, match=re.escape(install_hint("mcp"))):
        mcp_server.build_server()
