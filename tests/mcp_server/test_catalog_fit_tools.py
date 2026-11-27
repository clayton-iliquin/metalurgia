"""MCP-2 tools, called in-process: the model catalog and the partition fit (record 022)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from metalurgia import catalog
from metalurgia.balance import fit_node_partition, read_survey_csv, reconcile
from metalurgia.mcp import tools
from metalurgia.units.classification import SplitSummary

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "surveys"
CSV_DIR = EXAMPLES / "cyclone_survey"
XLSX = EXAMPLES / "cyclone_survey.xlsx"
JSON = EXAMPLES / "cyclone_survey.json"


def _example() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(JSON.read_text(encoding="utf-8"))
    return data


class TestListModels:
    def test_every_entry_with_its_level_and_accuracy_count(self) -> None:
        out = tools.list_models()
        json.dumps(out, allow_nan=False)
        assert out["families"] == [
            "balance",
            "classification",
            "comminution",
            "conversions",
            "core",
            "flotation",
        ]
        assert [m["model_id"] for m in out["models"]] == [m.model_id for m in catalog.models()]
        rows = {m["model_id"]: m for m in out["models"]}
        plitt = rows["classification.hydrocyclone.plitt"]
        assert plitt["verification_level"] == "N0"
        assert plitt["n_expected_accuracy"] == 2
        assert plitt["card"] == "docs/models/classification.hydrocyclone.plitt.md"
        assert "ZHAO2023" in plitt["sources"]
        assert set(plitt) == {
            "model_id",
            "name",
            "family",
            "verification_level",
            "n_expected_accuracy",
            "sources",
            "card",
        }

    def test_one_family(self) -> None:
        out = tools.list_models(family="classification")
        assert {m["family"] for m in out["models"]} == {"classification"}
        assert len(out["models"]) == len(catalog.models(family="classification"))

    @pytest.mark.validity
    def test_unknown_family_lists_the_families(self) -> None:
        with pytest.raises(ValueError, match=r"family must be one of \['balance'"):
            tools.list_models(family="mills")


class TestGetModel:
    def test_full_entry_with_verification_level(self) -> None:
        out = tools.get_model("classification.hydrocyclone.plitt")
        json.dumps(out, allow_nan=False)
        expected = catalog.get("classification.hydrocyclone.plitt").to_dict()
        assert out["verification_level"] == expected.pop("maturity") == "N0"
        assert "maturity" not in out
        assert {k: v for k, v in out.items() if k != "verification_level"} == expected
        assert out["ranges"] and len(out["expected_accuracy"]) == 2
        assert out["expected_accuracy"][0]["source"] == "ZHAO2023"

    def test_no_reported_accuracy_is_an_empty_list(self) -> None:
        out = tools.get_model("classification.partition.whiten")
        assert out["verification_level"] == "N1"
        assert out["expected_accuracy"] == []

    @pytest.mark.validity
    def test_unknown_id_lists_the_valid_ids(self) -> None:
        with pytest.raises(ValueError, match=r"'cyclone' is not in the catalog; known: .*balance"):
            tools.get_model("cyclone")


class TestFitCyclonePartition:
    @pytest.mark.parametrize("model", ["plitt", "whiten"])
    def test_matches_the_library(self, model: str) -> None:
        result = reconcile(read_survey_csv(CSV_DIR))
        expected = fit_node_partition(result, node="cyclone", product="cu", model=model)
        out = tools.fit_cyclone_partition(path=str(XLSX), node="cyclone", product="cu", model=model)
        json.dumps(out, allow_nan=False)
        assert out["fit"] == expected.fit.to_dict()
        assert set(out["fit"]["std_errors"]) == {"d50c_um", "sharpness", "bypass_frac"}
        assert out["fit"]["at_bound"] == []
        params = expected.to_params().to_dict()
        assert out["params"] == {"class": type(expected.to_params()).__name__, **params}
        assert out["summary"]["partition_sd"] is not None
        assert len(out["summary"]["partition_frac"]) == len(expected.summary.size_um)
        assert out["summary"]["water_to_underflow_frac"] == pytest.approx(
            expected.summary.water_to_underflow_frac
        )
        curve, method, wls = out["models"]
        assert curve["model_id"] == f"classification.partition.{model}"
        assert curve["verification_level"] == catalog.get(curve["model_id"]).maturity
        assert curve["expected_accuracy"] == []
        assert method["model_id"] == "balance.compare"
        assert method["verification_level"] == "N0"
        assert wls["model_id"] == "balance.reconcile.wls"
        assert wls["verification_level"] == catalog.get("balance.reconcile.wls").maturity
        assert out["warnings"] == []
        rec = out["reconciliation"]
        assert rec["global_test"]["passed"] is False
        assert rec["validity"]["ok"] is False
        kinds = {issue["kind"] for issue in rec["validity"]["issues"]}
        assert {"inconsistent", "gross_error"} <= kinds

    def test_plitt_curve_parameters(self) -> None:
        out = tools.fit_cyclone_partition(path=str(JSON), node="cyclone", product="cu")
        assert out["params"]["class"] == "PlittCurveParams"
        assert out["params"]["d50c_um"] == pytest.approx(out["fit"]["d50c_um"])
        assert out["params"]["m"] == pytest.approx(out["fit"]["sharpness"])
        assert out["params"]["fines_bypass_frac"] == pytest.approx(out["fit"]["bypass_frac"])

    def test_fixed_bypass_and_inline_survey(self) -> None:
        out = tools.fit_cyclone_partition(
            survey=_example(), node="cyclone", product="cu", bypass_frac=0.3
        )
        assert out["fit"]["bypass_frac"] == 0.3
        assert out["fit"]["bypass_fitted"] is False
        assert "bypass_frac" not in out["fit"]["std_errors"]

    def test_feed_without_water_has_no_params(self) -> None:
        data = _example()
        for stream in data["streams"]:
            stream.pop("water_m3h", None)
            stream.pop("solids_pct", None)
        for node in data["nodes"]:
            node["conserve"] = {"water": False}
        out = tools.fit_cyclone_partition(survey=data, node="cyclone", product="cu")
        json.dumps(out, allow_nan=False)
        assert out["params"] is None
        assert "water recovery" in out["params_note"]
        assert out["summary"]["water_to_underflow_frac"] is None
        assert out["fit"]["d50c_um"] > 0


@pytest.mark.validity
class TestFineProductWarning:
    # The Whiten fit of a falling partition passes through nan trial steps, which must not
    # leak a NumPy RuntimeWarning.
    @pytest.mark.filterwarnings("error::RuntimeWarning")
    @pytest.mark.parametrize("model", ["plitt", "whiten"])
    def test_overflow_as_product(self, model: str) -> None:
        out = tools.fit_cyclone_partition(path=str(JSON), node="cyclone", product="co", model=model)
        (warning,) = out["warnings"]
        assert "the partition falls as size grows" in warning
        assert "'co' looks like the fine output" in warning

    def test_cut_size_below_finest_class_is_only_a_note(self) -> None:
        summary = SplitSummary(
            size_um=[200.0, 100.0, 50.0],
            partition_frac=[1.0, 0.9, 0.8],
            solids_to_underflow_frac=0.5,
            water_to_underflow_frac=0.3,
            n_empty_classes=0,
        )
        (note,) = tools._partition_warnings(summary, 20.0, "cu")
        assert note == "d50c is below the measured sizes, so it is extrapolated"
        assert "looks like the fine output" not in note
        assert tools._partition_warnings(summary, 60.0, "cu") == []

    def test_noisy_top_class_does_not_warn(self) -> None:
        summary = SplitSummary(
            size_um=[400.0, 200.0, 100.0, 50.0, 25.0],
            partition_frac=[0.40, 0.98, 0.9, 0.7, 0.5],
            solids_to_underflow_frac=0.5,
            water_to_underflow_frac=0.3,
            n_empty_classes=0,
        )
        assert tools._partition_warnings(summary, 60.0, "cu") == []

    def test_falling_partition_warns(self) -> None:
        summary = SplitSummary(
            size_um=[400.0, 200.0, 100.0, 50.0, 25.0],
            partition_frac=[0.02, 0.1, 0.3, 0.6, 0.7],
            solids_to_underflow_frac=0.5,
            water_to_underflow_frac=0.3,
            n_empty_classes=0,
        )
        (warning,) = tools._partition_warnings(summary, 60.0, "co")
        assert warning.startswith("the partition falls as size grows: 'co' looks like")

    def test_too_few_classes(self) -> None:
        summary = SplitSummary(
            size_um=[200.0, 100.0],
            partition_frac=[float("nan"), 0.8],
            solids_to_underflow_frac=0.5,
            water_to_underflow_frac=0.3,
            n_empty_classes=1,
        )
        assert tools._partition_warnings(summary, 20.0, "cu") == []


@pytest.mark.validity
class TestFitErrors:
    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"node": "mill", "product": "cu"}, "node 'mill' is not a node of the survey"),
            ({"node": "cyclone", "product": "cf"}, "product 'cf' is not an output of node"),
            (
                {"node": "cyclone", "product": "cu", "model": "lynch"},
                "model must be 'plitt' or 'whiten'",
            ),
            (
                {"node": "cyclone", "product": "cu", "bypass_frac": 1.5},
                r"bypass_frac must be in \[0, 1\]",
            ),
        ],
    )
    def test_messages(self, kwargs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            tools.fit_cyclone_partition(path=str(JSON), **kwargs)

    def test_exactly_one_input(self) -> None:
        with pytest.raises(ValueError, match="exactly one of survey"):
            tools.fit_cyclone_partition(node="cyclone", product="cu")

    def test_survey_without_sizing(self) -> None:
        data = _example()
        data.pop("sizes_um")
        data["error_model"].pop("retained_pct")
        for stream in data["streams"]:
            stream.pop("retained_pct", None)
        with pytest.raises(ValueError, match="node 'cyclone'"):
            tools.fit_cyclone_partition(survey=data, node="cyclone", product="cu")


def test_descriptions_explain_level_and_accuracy() -> None:
    for text in (
        tools.LIST_MODELS_DESCRIPTION,
        tools.GET_MODEL_DESCRIPTION,
        tools.FIT_PARTITION_DESCRIPTION,
    ):
        assert "verification_level" in text and "expected_accuracy" in text
        assert "not that the error is zero" in text
        assert "No model of the library is validated on plant data" in text
        assert "Use it" in text
    families = sorted({info.family for info in catalog.models()})
    assert f"keeps one family ({', '.join(families)})" in tools.LIST_MODELS_DESCRIPTION
    assert "comminution" in families
    assert "standard deviation" in tools.FIT_PARTITION_DESCRIPTION
    assert "underflow" in tools.FIT_PARTITION_DESCRIPTION
    assert "balance.reconcile.wls" in tools.FIT_PARTITION_DESCRIPTION
    assert "summary.partition_sd" in tools.FIT_PARTITION_DESCRIPTION
    assert "poorly determined" not in tools.FIT_PARTITION_DESCRIPTION
