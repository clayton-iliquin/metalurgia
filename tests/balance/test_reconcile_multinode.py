"""Multi-node reference cases of ``balance.reconcile.wls`` (NARASIMHAN2000, CROWE1983).

Book numbers only, cited by example, equation and printed page. Sign convention: the
library and NARASIMHAN2000 (Eq. 7-11) use ``adjustment = measured − reconciled``;
CROWE1983 prints ``a = x̂ − x̃`` (Eq. 6), so its adjustments are compared with the sign
flipped (the test statistics are absolute values either way).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest
from scipy.stats import chi2, norm

from metalurgia.balance import ReconciliationResult, Survey, analyze_survey, reconcile
from metalurgia.balance._network import Network
from metalurgia.balance._wls import Solver

# NARASIMHAN2000 Figure 1-2 (p. 12), Eqs 1-7a-d: splitter, heat exchanger, valve, mixer.
FIG_1_2 = [
    {"id": "SPL", "inputs": ["s1"], "outputs": ["s2", "s3"]},
    {"id": "HX", "inputs": ["s2"], "outputs": ["s4"]},
    {"id": "VAL", "inputs": ["s3"], "outputs": ["s5"]},
    {"id": "MIX", "inputs": ["s4", "s5"], "outputs": ["s6"]},
]
# Table 1-1 (p. 13) and Example 1-3 (stream 2 biased by +4, p. 18).
TABLE_1_1 = [101.91, 64.45, 34.65, 64.2, 36.44, 98.88]
EX_1_3 = [101.91, 68.45, 34.65, 64.2, 36.44, 98.88]


def flows_survey(
    values: list[float | None], nodes: list[dict[str, Any]], *, ids: list[str] | None = None
) -> Survey:
    ids = ids or [f"s{k + 1}" for k in range(len(values))]
    streams = []
    for sid, v in zip(ids, values):
        stream: dict[str, Any] = {"id": sid}
        if v is not None:
            stream["solids_tph"] = {"value": v, "sd": 1.0}
        streams.append(stream)
    return Survey.from_dict(
        {
            "schema_version": 1,
            "name": "flows",
            "solids_density_tm3": 2.7,
            "streams": streams,
            "nodes": nodes,
        }
    )


def flows(result: ReconciliationResult, n: int = 6) -> list[float | None]:
    return [result.values[f"s{k + 1}.solids_tph"] for k in range(n)]


def keep(values: list[float], measured: list[int]) -> list[float | None]:
    return [v if k + 1 in measured else None for k, v in enumerate(values)]


@pytest.mark.reference
class TestNarasimhanChapter1:
    def test_example_1_1_all_measured(self) -> None:
        # NARASIMHAN2000 Ex. 1-1, Table 1-1 (pp. 11-14): equal weights.
        r = reconcile(flows_survey(TABLE_1_1, FIG_1_2))
        printed = [100.22, 64.50, 35.72, 64.50, 35.72, 100.22]
        assert flows(r) == pytest.approx(printed, abs=0.005)
        assert r.dof == 4

    @pytest.mark.parametrize(
        ("measured", "printed", "dof", "unobservable", "redundant"),
        [
            # Case 1: 3 and 4 unmeasured (Eqs 1-12a,b).
            ([1, 2, 5, 6], [100.49, 64.25, 36.24, 64.25, 36.24, 100.49], 2, [], [1, 2, 5, 6]),
            # Case 2: only 1 and 2 measured: everything observable, nothing redundant.
            ([1, 2], [101.91, 64.45, 37.46, 64.45, 37.46, 101.91], 0, [], []),
            # Case 3: 1 and 6 measured (Eq. 1-15): 2-5 lie on a cycle of unmeasured
            # streams and are unobservable (p. 72). Printed 100.39 for the exact 100.395.
            ([1, 6], [100.39, None, None, None, None, 100.39], 1, [2, 3, 4, 5], [1, 6]),
        ],
    )
    def test_example_1_2_unmeasured_flows(
        self,
        measured: list[int],
        printed: list[float | None],
        dof: int,
        unobservable: list[int],
        redundant: list[int],
    ) -> None:
        # NARASIMHAN2000 Ex. 1-2, Table 1-2 (pp. 14-17).
        r = reconcile(flows_survey(keep(TABLE_1_1, measured), FIG_1_2))
        for got, want in zip(flows(r), printed):
            if want is None:
                assert got is None
            else:
                assert got is not None and abs(got - want) <= 0.005 + 1e-9
        assert r.dof == dof
        assert sorted(r.unobservable) == [f"s{k}.solids_tph" for k in unobservable]
        assert sorted(int(m.stream[1:]) for m in r.measurements if m.redundant) == redundant
        if unobservable:
            issue = next(i for i in r.validity.issues if i.kind == "unobservable")
            assert issue.value == len(unobservable)

    def test_example_1_3_bias_and_its_removal(self) -> None:
        # NARASIMHAN2000 Ex. 1-3, Tables 1-3 and 1-4 (pp. 18-19): stream 2 biased by +4.
        r = reconcile(flows_survey(EX_1_3, FIG_1_2))
        assert flows(r) == pytest.approx([100.89, 65.83, 35.05, 65.83, 35.05, 100.89], abs=0.005)
        adjustments = [r.measurement(f"s{k}.solids_tph").adjustment for k in range(1, 7)]
        assert adjustments == pytest.approx([1.02, 2.62, -0.40, -1.63, 1.39, -2.01], abs=0.005)
        for m in r.measurements:  # sd of every adjustment: sqrt(sd^2 - sd(x_hat)^2)
            assert math.sqrt(m.sd**2 - m.reconciled_sd**2) == pytest.approx(0.8165, abs=5e-5)
        flagged_2sigma = [k for k, a in enumerate(adjustments, 1) if abs(a) > 2 * 0.8165]
        assert flagged_2sigma == [2, 4, 6]
        # Stream 2 eliminated (treated as unmeasured).
        r2 = reconcile(flows_survey(keep(EX_1_3, [1, 3, 4, 5, 6]), FIG_1_2))
        assert flows(r2) == pytest.approx(
            [100.23, 64.53, 35.71, 64.53, 35.71, 100.23], abs=0.005 + 1e-9
        )


@pytest.mark.reference
class TestNarasimhanChapter7:
    def test_examples_7_1_to_7_3_global_and_measurement_tests(self) -> None:
        # NARASIMHAN2000 Ex. 7-1 (global test, Eqs 7-2-7-4, p. 178), Ex. 7-3
        # (measurement test, Eqs 7-11-7-14, p. 183; Šidák, Eq. 7-7, with n = 6
        # measurement tests, p. 184). gamma 16.674, nu 4, chi2 critical 9.488.
        r = reconcile(flows_survey(EX_1_3, FIG_1_2))
        test = r.global_test
        assert test.dof == 4 and test.statistic == pytest.approx(16.674, abs=5e-4)
        assert test.critical == pytest.approx(9.488, abs=5e-4) and not test.passed
        assert test.critical == pytest.approx(chi2.ppf(0.95, 4), rel=1e-12)
        assert r.objective == pytest.approx(test.statistic, rel=1e-10)
        # Covariance of the adjustments W = Sigma - Cov(x_hat) (sigma = 1).
        keys = [f"s{k}.solids_tph" for k in range(1, 7)]
        index = [r.covariance.keys.index(k) for k in keys]
        w = np.eye(6) - r.covariance.matrix[np.ix_(index, index)]
        printed_w = np.array(
            [
                [0.6667, -0.1667, -0.1667, -0.1667, -0.1667, -0.3333],
                [-0.1667, 0.6667, 0.1667, -0.3333, 0.1667, -0.1667],
                [-0.1667, 0.1667, 0.6667, 0.1667, -0.3333, -0.1667],
                [-0.1667, -0.3333, 0.1667, 0.6667, 0.1667, -0.1667],
                [-0.1667, 0.1667, -0.3333, 0.1667, 0.6667, -0.1667],
                [-0.3333, -0.1667, -0.1667, -0.1667, -0.1667, 0.6667],
            ]
        )
        assert w == pytest.approx(printed_w, abs=5e-5)
        z = [r.measurement(k).test_statistic for k in keys]
        assert z == pytest.approx([1.2533, 3.2047, 0.4940, 2.0004, 1.6983, 2.4577], abs=5e-5)
        assert [k for k, v in enumerate(z, 1) if (v or 0) > norm.ppf(0.975)] == [2, 4, 6]
        # With the Šidák correction only stream 2 is flagged. The book prints the
        # critical value 2.6315; the exact one is 2.6310.
        flagged = [m.stream for m in r.measurements if m.flagged]
        assert flagged == ["s2"]
        (issue,) = [i for i in r.validity.issues if i.kind == "gross_error"]
        assert issue.variable == "s2.solids_tph"
        exact = norm.ppf(1 - (1 - 0.95 ** (1 / 6)) / 2)
        assert issue.high == pytest.approx(exact, rel=1e-12)
        assert issue.high == pytest.approx(2.6315, abs=2e-3)
        (inconsistent,) = [i for i in r.validity.issues if i.kind == "inconsistent"]
        assert inconsistent.value == pytest.approx(16.674, abs=5e-4)


@pytest.mark.reference
class TestNarasimhanChapter3Projection:
    def test_examples_3_1_and_3_2_projection_and_classification(self) -> None:
        # NARASIMHAN2000 Ex. 3-1 and 3-2 (pp. 68-71), case 3 of Ex. 1-2: rank of A_u is
        # 3, the reduced constraint Q2^T A_x is [0.5, -0.5] (sign free), nu = 1, all
        # unmeasured flows unobservable, 1 and 6 redundant. The printed R (entry 2,4)
        # and R_u = [0.3333, 0.3333, 1] are misprints (R_u = [1, -1, 1]); the
        # classification is not affected, and only the classification is asserted.
        survey = flows_survey(keep(TABLE_1_1, [1, 6]), FIG_1_2)
        net = Network(survey)
        solver = Solver(net)
        fixed = dict(net.fixed_value)
        lin, _ = solver.linearize(solver.initialize(fixed), fixed)
        assert lin.rank_b == 3 and lin.dof == 1
        # The reduced row is defined up to scale; normalised it is [0.5, -0.5]/0.7071.
        assert np.abs(lin.v_nu[:, 0]) == pytest.approx([math.sqrt(0.5)] * 2, abs=1e-12)
        assert lin.v_nu[0, 0] == pytest.approx(-lin.v_nu[1, 0], abs=1e-12)
        assert not lin.observable.any()
        analysis = analyze_survey(survey)
        assert analysis.redundant == ("s1.solids_tph", "s6.solids_tph")
        assert len(analysis.unobservable) == 4


CROWE_SERIES = [
    {"id": "u1", "inputs": ["s1"], "outputs": ["s2"]},
    {"id": "u2", "inputs": ["s2"], "outputs": ["s3"]},
    {"id": "u3", "inputs": ["s3"], "outputs": ["s4"]},
]
CROWE_X = [98.5, 101.0, 96.5, 95.5]


@pytest.mark.reference
class TestCrowe1983:
    def test_example_2_units_in_series(self) -> None:
        # CROWE1983 Ex. 2, Table 2 (pp. 886-887): three units in series, Sigma = I.
        # Printed a = x_hat - x is -0.62, -3.12, 1.38, 2.38; |z| 0.72, 3.61, 1.59, 2.74
        # (computed by the paper from the rounded adjustments: +-0.01); chi2 17.7 (nu 3).
        r = reconcile(flows_survey(CROWE_X, CROWE_SERIES))
        # Exact 97.875, printed 97.88: inclusive half unit.
        assert flows(r, 4) == pytest.approx([97.88] * 4, abs=0.005 + 1e-9)
        adjustments = [r.measurement(f"s{k}.solids_tph").adjustment for k in range(1, 5)]
        assert adjustments == pytest.approx([0.62, 3.12, -1.38, -2.38], abs=0.005 + 1e-9)
        z = [r.measurement(f"s{k}.solids_tph").test_statistic for k in range(1, 5)]
        assert z == pytest.approx([0.72, 3.61, 1.59, 2.74], abs=0.01)
        assert r.dof == 3 and r.global_test.statistic == pytest.approx(17.7, abs=0.05)

    def test_example_2_stream_2_deleted(self) -> None:
        # Same example, x2 treated as unmeasured: chi2 4.67 (nu 2), x_hat 96.83.
        r = reconcile(flows_survey([98.5, None, 96.5, 95.5], CROWE_SERIES))
        assert r.dof == 2 and r.global_test.statistic == pytest.approx(4.67, abs=0.005)
        assert flows(r, 4) == pytest.approx([96.83] * 4, abs=0.005)

    def test_example_2_leak_at_unit_2(self) -> None:
        # Same example, an unknown leak at unit 2 modelled as an unmeasured outlet:
        # chi2 3.63 (nu 2), x_hat 99.75, 99.75, 96.0, 96.0 and a leak of 3.75.
        nodes = [dict(n) for n in CROWE_SERIES]
        nodes[1] = {"id": "u2", "inputs": ["s2"], "outputs": ["s3", "leak"]}
        r = reconcile(flows_survey([*CROWE_X, None], nodes, ids=["s1", "s2", "s3", "s4", "leak"]))
        assert r.dof == 2 and r.global_test.statistic == pytest.approx(3.63, abs=0.005)
        assert flows(r, 4) == pytest.approx([99.75, 99.75, 96.0, 96.0], abs=0.005)
        assert r.values["leak.solids_tph"] == pytest.approx(3.75, abs=0.005)


# NARASIMHAN2000 Ex. 4-5, Table 4-7 (pp. 102-113): the Smith and Ichiyen (1973) copper-
# zinc flotation circuit of CROWE1986 Figure 2 (p. 621). Nodes: unit cells (1 -> 2, 5),
# Cu flotation (2 -> 3, 8), Zn flotation (3 -> 4, 7), junction (5, 8 -> 6). The measured
# assays below are those of CROWE1986 Table 2 (p. 621; NARASIMHAN2000 Table 4-6 prints
# reconciled values in its "measured" Cu row, an erratum), with the sd of 6.56 % stated
# there.
SMITH_ICHIYEN_NODES = [
    {"id": "cells", "inputs": ["s1"], "outputs": ["s2", "s5"]},
    {"id": "cu_flot", "inputs": ["s2"], "outputs": ["s3", "s8"]},
    {"id": "zn_flot", "inputs": ["s3"], "outputs": ["s4", "s7"]},
    {"id": "junction", "inputs": ["s5", "s8"], "outputs": ["s6"]},
]
SMITH_CU = [1.93, 0.45, 0.13, 0.09, 19.86, 21.44, 0.51]
SMITH_ZN = [3.81, 4.72, 5.36, 0.41, 7.09, 4.95, 52.1]


def smith_ichiyen() -> Survey:
    """Assays in %, sd 6.56 % of each measured value (CROWE1986 p. 621), frozen at the
    measured value; stream 8 not sampled; feed solids 1 (relative flows)."""
    streams: list[dict[str, Any]] = [
        {
            "id": f"s{k + 1}",
            "assays": {
                "Cu": {"value": cu, "rel_sd": 0.0656},
                "Zn": {"value": zn, "rel_sd": 0.0656},
            },
        }
        for k, (cu, zn) in enumerate(zip(SMITH_CU, SMITH_ZN))
    ]
    streams.append({"id": "s8"})
    return Survey.from_dict(
        {
            "schema_version": 1,
            "name": "smith-ichiyen",
            "solids_density_tm3": 3.0,
            "elements": {"Cu": "%", "Zn": "%"},
            "basis": {"stream": "s1", "solids_tph": 1.0},
            "streams": streams,
            "nodes": SMITH_ICHIYEN_NODES,
        }
    )


def _half_unit(printed: float) -> float:
    text = f"{printed:.6g}"
    decimals = len(text.split(".")[1]) if "." in text else 0
    return 0.5 * 10.0**-decimals + 1e-12


@pytest.mark.reference
class TestSmithIchiyen:
    def test_narasimhan_table_4_7_unbounded(self) -> None:
        # Simpson rows of Table 4-7: the exact weighted least-squares optimum.
        r = reconcile(smith_ichiyen(), bounds=False)
        printed_f = [1, 0.9246, 0.9160, 0.8424, 0.0754, 0.0840, 0.0736, 0.0087]
        printed_cu = [1.9189, 0.4505, 0.1258, 0.0918, 19.932, 21.462, 0.515, 34.773]
        printed_zn = [4.5575, 4.3564, 4.5278, 0.4097, 7.0231, 4.8803, 51.657, -13.77]
        assert flows(r, 8) == pytest.approx(printed_f, abs=5e-5)
        for k in range(8):
            cu, zn = r.values[f"s{k + 1}.assays.Cu"], r.values[f"s{k + 1}.assays.Zn"]
            assert cu == pytest.approx(printed_cu[k], abs=_half_unit(printed_cu[k])), k + 1
            assert zn == pytest.approx(printed_zn[k], abs=_half_unit(printed_zn[k])), k + 1
        assert r.dof == 3
        # Computed, not printed (regression): objective 16.3752, Zn1 test 3.92.
        assert r.objective == pytest.approx(16.3752, abs=5e-5)
        assert r.measurement("s1.assays.Zn").test_statistic == pytest.approx(3.92, abs=5e-3)
        assert not r.global_test.passed
        assert not any(i.kind == "clipped" for i in r.validity.issues)

    def test_bounds_hold_the_negative_assay_at_zero(self) -> None:
        # With bounds (the default) the unmeasured Zn of stream 8 (-13.77 % unbounded)
        # is held at 0 and reported; NARASIMHAN2000 Table 5-1 (p. 133) shows the same
        # bound going active with a bounded solver (not reproduced: weights unstated).
        r = reconcile(smith_ichiyen())
        clipped = [i for i in r.validity.issues if i.kind == "clipped"]
        assert [i.variable for i in clipped][:1] == ["s8.assays.Zn"]
        assert clipped[0].value == pytest.approx(-13.77, abs=0.01) and clipped[0].low == 0
        assert r.values["s8.assays.Zn"] == 0.0
        assert r.solver.active_bounds[0]["key"] == "s8.assays.Zn"
        assert all(v is None or v >= 0 for k, v in r.values.items() if ".assays." in k)

    def test_bounds_must_be_boolean(self) -> None:
        with pytest.raises(ValueError, match="bounds must be True or False"):
            reconcile(smith_ichiyen(), bounds=1)  # type: ignore[arg-type]
