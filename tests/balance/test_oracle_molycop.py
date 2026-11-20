"""Moly-Cop oracle cases of the balance (values only; ROADMAP 4.2, docs/dev/oraculos.md).

- ``MC3-CycloBal-001`` to ``-003`` (``CycloBal_Single``): the workbook estimates the
  circulating load of a cyclone from each size class and from the % solids (two-product
  formula), takes a weighted mean, and adjusts the % retained and the reciprocal of the %
  solids at that fixed split, sharing the corrections among the streams in inverse
  proportion to per-stream weights. Here: the per-class and % solids estimates with
  :func:`two_product_split` (``balance.two_product``), and the adjusted streams with
  :func:`reconcile` (``balance.reconcile.wls``) at the same split, with sd = 1/sqrt(weight)
  for the % retained and P²/sqrt(weight) for the % solids (equal to first order).
- ``MC3-BallBal-Reverse-001`` (``BallBal_Reverse``): a consistent reverse ball-mill
  circuit; the reconciliation must return the data and the circulating load.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

from metalurgia.balance import (
    Survey,
    circulating_load,
    reconcile,
    two_product_circulating_load,
    two_product_split,
)
from tests.conftest import load_oracle_cases

CYCLOBAL = [
    c for c in load_oracle_cases("molycop", "balance.reconcile.wls") if "CycloBal" in c["id"]
]
# Rows of the workbook with a per-class estimate: sieves 13 to 19 (0-based).
CLASS_ROWS = range(13, 20)


def retained(passing: list[float]) -> list[float]:
    bounds = [100.0, *passing, 0.0]
    return [max(bounds[k] - bounds[k + 1], 0.0) for k in range(len(bounds) - 1)]


def passing_of(values: list[float]) -> np.ndarray:
    return 100.0 - np.cumsum(values)[:-1]


@pytest.mark.oracle(tool="molycop", model_id="balance.reconcile.wls")
class TestOracleReconcile:
    def test_case(self, oracle_case: dict[str, Any]) -> None:
        if "CycloBal" in oracle_case["id"]:
            self._cyclobal(oracle_case)
        else:
            self._ballbal(oracle_case)

    @staticmethod
    def _cyclobal(case: dict[str, Any]) -> None:
        i, e, tol = case["inputs"], case["expected"], case["tolerances"]
        cl = e["circulating_load"]
        feed = i["feed_solids_tph"]
        streams = []
        for sid, name in (("cf", "feed"), ("cu", "underflow"), ("co", "overflow")):
            w = i[f"{name}_weight"]
            p = i[f"{name}_solids_pct"]
            stream: dict[str, Any] = {
                "id": sid,
                "solids_pct": {"value": p, "sd": p * p / math.sqrt(w)},
                "retained_pct": [
                    {"value": r, "sd": 1.0 / math.sqrt(w)}
                    for r in retained(i[f"{name}_passing_pct"])
                ],
            }
            streams.append(stream)
        streams[0]["solids_tph"] = {"value": feed, "fixed": True}
        streams[1]["solids_tph"] = {"value": feed * cl / (1.0 + cl), "fixed": True}
        survey = Survey.from_dict(
            {
                "schema_version": 1,
                "name": case["id"],
                "solids_density_tm3": i["solids_density_tm3"],
                "sizes_um": i["sizes_um"],
                "streams": streams,
                "nodes": [{"id": "cyclone", "inputs": ["cf"], "outputs": ["cu", "co"]}],
            }
        )
        result = reconcile(survey, bounds=False)
        for sid, name in (("cf", "feed"), ("cu", "underflow"), ("co", "overflow")):
            values = result.stream(sid).retained_pct or ()
            got = passing_of([v.value or 0.0 for v in values])
            assert got == pytest.approx(e[f"{name}_passing_pct"], abs=tol["psd_abs_pct"]), sid
            pct = result.stream(sid).solids_pct
            assert pct is not None and pct.value == pytest.approx(
                e[f"{name}_solids_pct"], rel=tol["rel"]
            ), sid
        assert result.values["cu.solids_tph"] == pytest.approx(
            e["underflow_solids_tph"], rel=tol["flows_rel"]
        )
        assert result.values["co.solids_tph"] == pytest.approx(
            e["overflow_solids_tph"], rel=tol["flows_rel"]
        )
        load = circulating_load(result, recycle="cu", product="co")
        assert load.value == pytest.approx(cl, rel=tol["flows_rel"])

    @staticmethod
    def _ballbal(case: dict[str, Any]) -> None:
        i, e, tol = case["inputs"], case["expected"], case["tolerances"]
        names = {
            "ff": "fresh_feed",
            "md": "mill_discharge",
            "cf": "cyclone_feed",
            "cu": "underflow",
            "co": "overflow",
        }
        streams: list[dict[str, Any]] = []
        for sid, name in names.items():
            streams.append(
                {
                    "id": sid,
                    "solids_pct": {"value": i[f"{name}_solids_pct"], "sd": 1.0},
                    "retained_pct": retained(i[f"{name}_passing_pct"]),
                }
            )
        streams[0]["solids_tph"] = {"value": i["fresh_feed_solids_tph"], "fixed": True}
        streams += [{"id": "sump_water", "kind": "water"}, {"id": "mill_water", "kind": "water"}]
        survey = Survey.from_dict(
            {
                "schema_version": 1,
                "name": case["id"],
                "solids_density_tm3": i["solids_density_tm3"],
                "sizes_um": i["sizes_um"],
                "error_model": {"retained_pct": {"preset": "napier1996_sizing"}},
                "streams": streams,
                "nodes": [
                    {"id": "sump", "inputs": ["ff", "md", "sump_water"], "outputs": ["cf"]},
                    {"id": "cyclone", "inputs": ["cf"], "outputs": ["cu", "co"]},
                    {
                        "id": "mill",
                        "inputs": ["cu", "mill_water"],
                        "outputs": ["md"],
                        "conserve": {"sizes": False},
                    },
                ],
            }
        )
        result = reconcile(survey)
        assert result.validity.ok and result.dof > 0
        assert result.objective <= 1e-12
        for m in result.measurements:
            assert abs(m.adjustment) <= 1e-6 * max(m.sd, abs(m.measured))
        load = circulating_load(result, recycle="cu", product="co")
        assert load.value == pytest.approx(e["circulating_load"], rel=tol["flows_rel"])
        for sid, key in (("cf", "cyclone_feed"), ("co", "overflow"), ("cu", "underflow")):
            assert result.values[f"{sid}.solids_tph"] == pytest.approx(
                e[f"{key}_solids_tph"], rel=tol["flows_rel"]
            )
            values = result.stream(sid).retained_pct or ()
            got = passing_of([v.value or 0.0 for v in values])
            assert got == pytest.approx(e[f"{key}_passing_pct"], abs=tol["psd_abs_pct"]), sid
        assert result.values["sump_water.water_m3h"] > 0
        assert result.values["mill_water.water_m3h"] > 0


@pytest.mark.oracle(tool="molycop", model_id="balance.reconcile.wls")
@pytest.mark.parametrize("case", CYCLOBAL, ids=[c["id"] for c in CYCLOBAL])
def test_two_product_circulating_loads(case: dict[str, Any]) -> None:
    # balance.two_product on the CycloBal_Single cases: one circulating load per size
    # class from the cumulative % passing (split C/F, CL = s / (1 - s)), and one from the
    # reciprocal of the % solids (the same two-product formula on another component).
    i, e, tol = case["inputs"], case["expected"], case["tolerances"]
    loads = []
    for k in CLASS_ROWS:
        s = two_product_split(
            feed=i["feed_passing_pct"][k],
            concentrate=i["underflow_passing_pct"][k],
            tail=i["overflow_passing_pct"][k],
        ).value
        loads.append(s / (1.0 - s))
    assert loads == pytest.approx(e["class_circulating_load"], rel=tol["flows_rel"])
    assert float(np.mean(loads)) == pytest.approx(e["size_circulating_load"], rel=tol["flows_rel"])
    s = two_product_split(
        feed=1.0 / i["feed_solids_pct"],
        concentrate=1.0 / i["underflow_solids_pct"],
        tail=1.0 / i["overflow_solids_pct"],
    ).value
    assert s / (1.0 - s) == pytest.approx(e["solids_pct_circulating_load"], rel=tol["flows_rel"])


@pytest.mark.oracle(tool="molycop", model_id="balance.two_product")
@pytest.mark.parametrize("case", CYCLOBAL, ids=[c["id"] for c in CYCLOBAL])
def test_two_product_circulating_load_function(case: dict[str, Any]) -> None:
    # The same CycloBal_Single loads from two_product_circulating_load: per size class
    # from the cumulative % passing, and from the % solids (their dilution ratios).
    i, e, tol = case["inputs"], case["expected"], case["tolerances"]
    loads = [
        two_product_circulating_load(
            feed=i["feed_passing_pct"][k],
            underflow=i["underflow_passing_pct"][k],
            overflow=i["overflow_passing_pct"][k],
        ).value
        for k in CLASS_ROWS
    ]
    assert loads == pytest.approx(e["class_circulating_load"], rel=tol["flows_rel"])
    load = two_product_circulating_load(
        feed=i["feed_solids_pct"],
        underflow=i["underflow_solids_pct"],
        overflow=i["overflow_solids_pct"],
        quantity="percent_solids",
    ).value
    assert load == pytest.approx(e["solids_pct_circulating_load"], rel=tol["flows_rel"])
