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


def _napier13(weight: str) -> Survey:
    """NAPIER2014 Table 13.1 (p. 535): lead rougher, f -> c + t; % solids is reconciled
    as a solids-based pseudo-assay, as the book does (it notes this is a numerical
    illustration: physically % solids closes on the pulp, not on the solids split)."""
    data = {
        "PctSolids": (26.52, 63.83, 20.60),
        "Pb": (12.87, 63.52, 6.03),
        "Zn": (4.08, 6.73, 4.25),
        "SiO2": (32.20, 4.00, 33.60),
    }
    return survey(
        [
            {"id": sid, "assays": {e: {"value": v[k], weight: 1} for e, v in data.items()}}
            for k, sid in enumerate("fct")
        ],
        [{"id": "rougher", "inputs": ["f"], "outputs": ["c", "t"]}],
        elements={e: "%" for e in data},
        basis={"stream": "f", "solids_tph": 1},
    )


def _shares(result: ReconciliationResult) -> dict[str, float]:
    out: dict[str, float] = {}
    for m in result.measurements:
        out[m.element or ""] = out.get(m.element or "", 0.0) + 100 * (m.objective_share or 0.0)
    return out


@pytest.mark.reference
class TestReferenceBilinear:
    """Flows unknown, compositions measured: bilinear constraints."""

    def test_wills2016_example_3_12(self) -> None:
        # WILLS2016 Ex. 3.12 (p. 77): unit variances. Table ex 3.12a (adjusted assays, 3
        # significant figures), Table ex 3.12b (adjustment %, 2 decimals) and the split
        # 0.065 of the text (p. 83); Table 3.3 gives it to 4+ digits (next test).
        r = reconcile(wills_ex312())
        adjusted = {
            "Zn": (3.89, 52.1, 0.527),
            "Cu": (0.167, 0.660, 0.133),
            "Fe": (12.4, 14.6, 12.3),
        }
        adjustment_pct = {
            "Zn": (1.00, 0.00, -7.47),
            "Cu": (-4.64, 0.07, 4.96),
            "Fe": (-7.47, 0.38, 6.17),
        }
        for element in adjusted:
            for k, sid in enumerate("fct"):
                m = r.measurement(f"{sid}.assays.{element}")
                printed = adjusted[element][k]
                decimals = 2 - int(np.floor(np.log10(abs(printed))))
                assert m.reconciled == pytest.approx(printed, abs=0.5 * 10.0**-decimals)
                assert m.adjustment_pct == pytest.approx(adjustment_pct[element][k], abs=0.006)
        split = r.node("flot").solids_split_frac["c"]
        assert split.value == pytest.approx(0.0653, abs=5e-5)
        assert r.dof == 2 and r.global_test.passed
        # Not printed; the independent recomputation gives S = 1.405828.
        assert r.objective == pytest.approx(1.405828, abs=5e-7)

    def test_wills2016_table_3_3_metallurgical_statement(self) -> None:
        # WILLS2016 Table 3.3 (p. 83): 25 650 t of feed (a day; used here numerically as
        # t/h), concentrate 1674.1 t, Zn distribution 87.35 %, Cu 25.71 %. Both
        # printings swap the header of the distribution columns ("Cu | Zn"): 87.35 is
        # the Zn and 25.71 the Cu distribution.
        r = reconcile(wills_ex312(basis=25650.0))
        assert r.values["c.solids_tph"] == pytest.approx(1674.1, abs=0.05)
        assert r.values["t.solids_tph"] == pytest.approx(23975.9, abs=0.05)
        recovery = r.node("flot").recovery_frac
        assert 100 * (recovery["Zn"]["c"].value or 0) == pytest.approx(87.35, abs=0.005)
        assert 100 * (recovery["Cu"]["c"].value or 0) == pytest.approx(25.71, abs=0.005)

    @pytest.mark.parametrize(
        ("weight", "split", "adjusted", "sst", "sst_tol", "shares"),
        [
            (
                # NAPIER2014 Ex. 13.1 (pp. 537-538): no weights (sd = 1).
                "sd",
                11.36,
                {
                    "PctSolids": (25.96, 63.89, 21.10),
                    "Pb": (12.70, 63.54, 6.18),
                    "Zn": (4.33, 6.70, 4.03),
                    "SiO2": (31.11, 4.12, 34.57),
                },
                2.87416,
                5e-6,
                {"PctSolids": 19.7, "Pb": 1.9, "Zn": 3.9, "SiO2": 74.5},
            ),
            (
                # NAPIER2014 Ex. 13.2 (pp. 539-540): relative errors, weights 1/y**2
                # (Eq. 13.17), i.e. sd = |y|.
                "rel_sd",
                11.63,
                {
                    "PctSolids": (25.94, 64.22, 20.91),
                    "Pb": (12.77, 63.81, 6.05),
                    "Zn": (4.32, 6.65, 4.02),
                    "SiO2": (31.10, 4.00, 34.66),
                },
                0.0097,
                5e-5,
                {"PctSolids": 7.5, "Pb": 1.0, "Zn": 69.1, "SiO2": 22.4},
            ),
        ],
    )
    def test_napier2014_examples_13_1_and_13_2(
        self,
        weight: str,
        split: float,
        adjusted: dict[str, tuple[float, float, float]],
        sst: float,
        sst_tol: float,
        shares: dict[str, float],
    ) -> None:
        r = reconcile(_napier13(weight))
        got_split = 100 * (r.node("rougher").solids_split_frac["c"].value or 0)
        assert got_split == pytest.approx(split, abs=0.005)
        for element, values in adjusted.items():
            for k, sid in enumerate("fct"):
                got = r.values[f"{sid}.assays.{element}"]
                assert got == pytest.approx(values[k], abs=0.005), (element, sid)
        assert r.objective == pytest.approx(sst, abs=sst_tol)
        assert _shares(r) == pytest.approx(shares, abs=0.05)

    def test_napier2014_example_3_14_recovery_from_percent_solids(self) -> None:
        # NAPIER2014 Ex. 3.14 (p. 106): hydrocyclone % solids 55.4 (sd 1.0), underflow
        # 83.9 (0.5), overflow 32.1 (0.5): R_u = 68.1 %, quadrature error 1.89 %.
        # (The DM-cyclone part of the example is not used: it prints 40.7 %, the
        # overflow side of Eq. 3.41, and swaps the u/f and o/f error terms.)
        r = reconcile(
            survey(
                [
                    {"id": "f", "solids_pct": sd(55.4, 1.0)},
                    {"id": "u", "solids_pct": sd(83.9, 0.5)},
                    {"id": "o", "solids_pct": sd(32.1, 0.5)},
                ],
                [{"id": "cyc", "inputs": ["f"], "outputs": ["u", "o"]}],
                basis={"stream": "f", "solids_tph": 100.0},
            )
        )
        rec = r.node("cyc").solids_split_frac["u"]
        assert r.dof == 0
        assert 100 * (rec.value or 0) == pytest.approx(68.1, abs=0.05)
        assert 100 * (rec.sd or 0) == pytest.approx(1.89, abs=0.005)

    @pytest.mark.parametrize(
        ("element", "unit", "assays", "sd_pct"),
        [
            ("Cu", "%", ((0.4, 0.013), (21, 0.13), (0.15, 0.006)), 1.93),
            ("Au", "g/t", ((1, 0.035), (50, 0.92), (0.3, 0.013)), 1.67),
        ],
    )
    def test_napier2014_example_3_10_without_redundancy(
        self, element: str, unit: str, assays: tuple[tuple[float, float], ...], sd_pct: float
    ) -> None:
        # NAPIER2014 Ex. 3.10 (pp. 97-98): with nu = 0 the reconciliation is the
        # first-order propagation of Eqs 3.34-3.36: sd of the recovery 1.93 % (Cu),
        # 1.67 % (Au).
        r = reconcile(
            survey(
                [
                    {"id": sid, "assays": {element: sd(*a)}}
                    for sid, a in zip(("f", "c", "t"), assays)
                ],
                [{"id": "n", "inputs": ["f"], "outputs": ["c", "t"]}],
                elements={element: unit},
                basis={"stream": "f", "solids_tph": 1.0},
            )
        )
        rec = r.node("n").recovery_frac[element]["c"]
        assert r.dof == 0
        assert 100 * (rec.sd or 0) == pytest.approx(sd_pct, abs=0.005)

    def test_napier2014_example_3_13_yield(self) -> None:
        # NAPIER2014 Ex. 3.13 (p. 105): spiral yield from Sn, 76.7 % +/- 4.3 %.
        r = reconcile(
            survey(
                [
                    {"id": sid, "assays": {"Sn": sd(v, 0.01)}}
                    for sid, v in (("f", 0.92), ("c", 0.99), ("t", 0.69))
                ],
                [{"id": "spiral", "inputs": ["f"], "outputs": ["c", "t"]}],
                elements={"Sn": "%"},
                basis={"stream": "f", "solids_tph": 1.0},
            )
        )
        y = r.node("spiral").solids_split_frac["c"]
        assert 100 * (y.value or 0) == pytest.approx(76.7, abs=0.05)
        assert 100 * (y.sd or 0) == pytest.approx(4.3, abs=0.05)

    def test_wills2016_examples_3_17_and_3_18_water_from_percent_solids(self) -> None:
        # WILLS2016 Ex. 3.17 (p. 86): feed 30 % solids, underflow 65 %, overflow with no
        # solids: water recovery to the overflow 0.769.
        r = reconcile(
            survey(
                [
                    {"id": "f", "solids_pct": sd(30)},
                    {"id": "u", "solids_pct": sd(65)},
                    {"id": "o", "kind": "water"},
                ],
                [{"id": "n", "inputs": ["f"], "outputs": ["u", "o"]}],
                basis={"stream": "f", "solids_tph": 10.0},
            )
        )
        assert r.node("n").water_split_frac["o"].value == pytest.approx(0.769, abs=5e-4)
        # WILLS2016 Ex. 3.18 (p. 86): feed 55 %, overflow 41 %, underflow 70 %:
        # solids recovery to the underflow 0.614, water recovery 0.322.
        r = reconcile(
            survey(
                [
                    {"id": "f", "solids_pct": sd(55)},
                    {"id": "u", "solids_pct": sd(70)},
                    {"id": "o", "solids_pct": sd(41)},
                ],
                [{"id": "n", "inputs": ["f"], "outputs": ["u", "o"]}],
                basis={"stream": "f", "solids_tph": 10.0},
            )
        )
        assert r.node("n").solids_split_frac["u"].value == pytest.approx(0.614, abs=5e-4)
        assert r.node("n").water_split_frac["u"].value == pytest.approx(0.322, abs=5e-4)


@pytest.mark.reference
class TestReferenceLoose:
    def test_napier1996_tables_5_4_to_5_6_cyclone_survey(self) -> None:
        # NAPIER1996 Tables 5.4-5.5 (pp. 125-126), raw cyclone survey, balanced with the
        # "Whiten" sizing errors of Table 5.6 (p. 127) and the feed (340 t/h) taken as
        # exact. The sd of the % solids is not printed: 1 % absolute is assumed here.
        # Loose check, not counted for N1: the balanced U/F lands near JKMBal's 0.58
        # (198/340), not at the raw 0.30 (from % solids) or about 0.63 (from sizes).
        r = reconcile(
            survey(
                [
                    {
                        "id": "f",
                        "solids_tph": {"value": 340, "fixed": True},
                        "solids_pct": sd(49),
                        "retained_pct": [10.1, 12.4, 15.5, 16.2, 7.8, 4.9, 33.1],
                    },
                    {
                        "id": "o",
                        "solids_pct": sd(44),
                        "retained_pct": [1.8, 4.5, 11.0, 11.2, 3.9, 7.9, 59.7],
                    },
                    {
                        "id": "u",
                        "solids_pct": sd(67),
                        "retained_pct": [21.7, 19.1, 16.8, 11.9, 4.8, 3.7, 22.0],
                    },
                ],
                [{"id": "cyc", "inputs": ["f"], "outputs": ["u", "o"]}],
                sizes_um=[212, 150, 106, 75, 53, 38],
                error_model={"retained_pct": {"preset": "napier1996_sizing"}},
            )
        )
        assert r.node("cyc").solids_split_frac["u"].value == pytest.approx(0.58, abs=0.03)
        # JKMBal's balanced % solids: 53.3, 42.1, 65.8 (Table 5.5).
        for sid, printed in (("f", 53.3), ("o", 42.1), ("u", 65.8)):
            assert r.values[f"{sid}.solids_pct"] == pytest.approx(printed, abs=1.0)
        # The raw data are inconsistent with these errors (Table 5.4 discussion).
        assert not r.global_test.passed
