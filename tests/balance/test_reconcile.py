"""Survey reconciliation (``metalurgia.balance.reconcile``), card ``balance.reconcile.wls``.

One class per layer. The reference tests cite the book, page and example; the
tolerance is half a unit of the last printed digit unless the test says otherwise.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pytest

from metalurgia.balance import (
    ReconciliationResult,
    Survey,
    SurveyAnalysis,
    analyze_survey,
    circulating_load,
    reconcile,
)
from metalurgia.errors import ConvergenceError


def survey(streams: list[dict[str, Any]], nodes: list[dict[str, Any]], **extra: Any) -> Survey:
    data = {"schema_version": 1, "name": "test", "solids_density_tm3": 2.7, **extra}
    data["streams"], data["nodes"] = streams, nodes
    return Survey.from_dict(data)


def sd(value: float, s: float = 1.0) -> dict[str, float]:
    return {"value": value, "sd": s}


# WILLS2016 Table ex 3.9 (p. 71): Zn plant, assays in %, used by Ex. 3.8-3.12 and Table 3.3.
WILLS_ASSAYS = {
    "f": {"Zn": 3.93, "Cu": 0.16, "Fe": 11.57},
    "c": {"Zn": 52.07, "Cu": 0.66, "Fe": 14.67},
    "t": {"Zn": 0.49, "Cu": 0.14, "Fe": 13.09},
}


def wills_ex312(basis: float = 1.0) -> Survey:
    """WILLS2016 Ex. 3.12: one node, three assays per stream, unit variances."""
    return survey(
        [
            {"id": sid, "assays": {e: sd(v) for e, v in a.items()}}
            for sid, a in WILLS_ASSAYS.items()
        ],
        [{"id": "flot", "inputs": ["f"], "outputs": ["c", "t"]}],
        elements={"Zn": "%", "Cu": "%", "Fe": "%"},
        basis={"stream": "f", "solids_tph": basis},
    )


def _ex314(metals: tuple[str, ...]) -> Survey:
    """WILLS2016 Ex. 3.14 (p. 82): node A splits the feed in two; node B splits A's
    second product in three. Feed flow measured, every assay measured. The book gives
    no numbers, so a consistent set is built here."""
    flows = {"f": 100.0, "a1": 30.0, "a2": 70.0, "b1": 10.0, "b2": 25.0, "b3": 35.0}
    assays = {
        "Cu": {"a1": 0.5, "b1": 4.0, "b2": 1.0, "b3": 0.2},
        "Zn": {"a1": 2.0, "b1": 1.0, "b2": 6.0, "b3": 0.5},
    }
    for table in assays.values():
        table["a2"] = sum(flows[k] * table[k] for k in ("b1", "b2", "b3")) / flows["a2"]
        table["f"] = (flows["a1"] * table["a1"] + flows["a2"] * table["a2"]) / flows["f"]
    streams = [
        {"id": sid, "assays": {e: sd(assays[e][sid], 0.05) for e in metals}} for sid in flows
    ]
    streams[0]["solids_tph"] = sd(100.0, 1.0)
    return survey(
        streams,
        [
            {"id": "A", "inputs": ["f"], "outputs": ["a1", "a2"]},
            {"id": "B", "inputs": ["a2"], "outputs": ["b1", "b2", "b3"]},
        ],
        elements={e: "%" for e in metals},
    )


@pytest.mark.reference
class TestReferenceLinear:
    """Flows only, or no redundancy: the solution is linear in the data."""

    @pytest.mark.parametrize(("m1", "m2", "m3"), [(10.0, 20.0, 33.0), (51.3, 17.9, 62.0)])
    def test_napier2014_section_3_9_3_three_meters(self, m1: float, m2: float, m3: float) -> None:
        # NAPIER2014 §3.9.3 (pp. 107-109): meters M1 and M2 on F1 and F2, M3 on
        # Q = F1 + F2, equal variances: F1 = (2 M1 + M3 - M2)/3, F2 = (2 M2 + M3 - M1)/3,
        # Q = (2 M3 + M1 + M2)/3 and var(Q) = (2/3) sigma² (symbolic: exact).
        s = 0.7
        r = reconcile(
            survey(
                [
                    {"id": "f1", "solids_tph": sd(m1, s)},
                    {"id": "f2", "solids_tph": sd(m2, s)},
                    {"id": "q", "solids_tph": sd(m3, s)},
                ],
                [{"id": "join", "inputs": ["f1", "f2"], "outputs": ["q"]}],
            )
        )
        assert r.values["f1.solids_tph"] == pytest.approx((2 * m1 + m3 - m2) / 3, rel=1e-12)
        assert r.values["f2.solids_tph"] == pytest.approx((2 * m2 + m3 - m1) / 3, rel=1e-12)
        assert r.values["q.solids_tph"] == pytest.approx((2 * m3 + m1 + m2) / 3, rel=1e-12)
        q = r.measurement("q.solids_tph")
        assert q.reconciled_sd**2 == pytest.approx(2 / 3 * s**2, rel=1e-12)
        assert r.dof == 1 and r.iterations <= 2

    def test_napier2014_example_3_6_flow_by_difference(self) -> None:
        # NAPIER2014 Ex. 3.6 (p. 92): F = 170 m3/h with sd 1 %, U = 40 m3/h with sd 4;
        # O = F - U = 130, var(O) = 18.89, sd 4.3 (flows treated numerically as t/h).
        r = reconcile(
            survey(
                [
                    {"id": "f", "solids_tph": {"value": 170, "rel_sd": 0.01}},
                    {"id": "o"},
                    {"id": "u", "solids_tph": sd(40, 4)},
                ],
                [{"id": "n", "inputs": ["f"], "outputs": ["o", "u"]}],
            )
        )
        (o,) = [e for e in r.estimates if e.key == "o.solids_tph"]
        assert r.dof == 0 and not r.global_test.applicable
        assert o.value == pytest.approx(130.0)
        assert o.sd is not None and o.sd**2 == pytest.approx(18.89, abs=0.005)
        assert o.sd == pytest.approx(4.3, abs=0.05)
        assert all(m.adjustment == 0 and not m.redundant for m in r.measurements)

    @pytest.mark.parametrize(
        ("metals", "dof", "observable", "unobservable", "redundant"),
        [
            # Case 1, one metal: 4 equations, 5 unknowns. Node A flows estimable (two
            # products), node B products not estimable, no assay redundant.
            (("Cu",), 0, {"a1", "a2"}, {"b1", "b2", "b3"}, set()),
            # Case 2, two metals: 6 equations, 5 unknowns. Node A assays redundant, node
            # B flows estimable (three products) but its assays not redundant.
            (("Cu", "Zn"), 1, {"a1", "a2", "b1", "b2", "b3"}, set(), {"f", "a1", "a2"}),
        ],
    )
    def test_wills2016_example_3_14_estimability_and_redundancy(
        self,
        metals: tuple[str, ...],
        dof: int,
        observable: set[str],
        unobservable: set[str],
        redundant: set[str],
    ) -> None:
        # WILLS2016 Ex. 3.14 (p. 82), §3.6.8.
        analysis = analyze_survey(_ex314(metals))
        flows = lambda keys: {k.split(".")[0] for k in keys if k.endswith("solids_tph")}  # noqa: E731
        assays = lambda keys: {k.split(".")[0] for k in keys if ".assays." in k}  # noqa: E731
        assert analysis.dof == dof
        assert flows(analysis.observable) == observable
        assert flows(analysis.unobservable) == unobservable
        assert assays(analysis.redundant) == redundant
        assert analysis.constraints == {"solids": 2, **{m: 2 for m in metals}}
        again = SurveyAnalysis.from_dict(json.loads(json.dumps(analysis.to_dict())))
        assert again == analysis


@pytest.mark.validity
class TestValidityBasics:
    def test_arguments_are_checked(self) -> None:
        s = _ex314(("Cu",))
        with pytest.raises(ValueError, match="survey must be a Survey"):
            reconcile(s.to_dict())  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="survey must be a Survey"):
            analyze_survey(1)  # type: ignore[arg-type]
        for alpha in (0, 1, "x"):
            with pytest.raises(ValueError, match="alpha"):
                reconcile(s, alpha=alpha)  # type: ignore[arg-type]
        for bad in (0, 1.5, True):
            with pytest.raises(ValueError, match="max_iterations"):
                reconcile(s, max_iterations=bad)  # type: ignore[arg-type]

    def test_unobservable_quantities_are_null_and_reported(self) -> None:
        r = reconcile(_ex314(("Cu",)))
        assert set(r.unobservable) == {f"{b}.solids_tph" for b in ("b1", "b2", "b3")}
        (issue,) = [i for i in r.validity.issues if i.kind == "unobservable"]
        assert issue.variable == "unobservable_count" and issue.value == 3
        b1 = r.stream("b1")
        assert b1.solids_tph.value is None and not b1.complete
        assert r.stream("a1").complete and r.stream("a1").solids_tph.value == pytest.approx(30)
        assert r.node("B").solids_split_frac["b1"].value is None
        with pytest.raises(ValueError, match="is not a measured value"):
            r.measurement("b1.solids_tph")
        with pytest.raises(ValueError, match="stream_id: the survey has no sizes"):
            r.balanced_stream("a1")

    def test_result_round_trips_through_json(self) -> None:
        r = reconcile(_ex314(("Cu", "Zn")))
        text = json.dumps(r.to_dict())
        again = ReconciliationResult.from_dict(json.loads(text))
        assert again == r
        assert again.to_dict() == r.to_dict()
        light = ReconciliationResult.from_dict(json.loads(json.dumps(r.to_dict(covariance=False))))
        assert light.values == r.values
        assert circulating_load(light, recycle="b1", product="b2").sd is None
        assert circulating_load(r, recycle="b1", product="b2").sd is not None

    def test_infeasible_problem_does_not_converge(self) -> None:
        # The bilinear Ex. 3.12 needs several linearizations; one is not enough.
        with pytest.raises(ConvergenceError, match="reconcile did not converge"):
            reconcile(wills_ex312(), max_iterations=1)

    def test_circulating_load_checks(self) -> None:
        r = reconcile(_ex314(("Cu", "Zn")))
        with pytest.raises(ValueError, match="recycle 'x' is not a stream"):
            circulating_load(r, recycle="x", product="b1")
        with pytest.raises(ValueError, match="result must be a ReconciliationResult"):
            circulating_load({}, recycle="b1", product="b2")  # type: ignore[arg-type]
        cl = circulating_load(r, recycle="a2", product="a1")
        assert cl.value == pytest.approx(70 / 30, rel=1e-9) and np.isfinite(cl.sd or np.nan)
