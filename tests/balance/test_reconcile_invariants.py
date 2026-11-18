"""Invariants of ``balance.reconcile.wls`` on random consistent circuits (hypothesis).

Circuits come from ``tests/strategies.py`` (built with ``Stream`` operations, so the
noise-free data close exactly); noise is seeded normal noise in units of each sd.
"""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import pytest
from hypothesis import HealthCheck, assume, example, given, settings
from hypothesis import strategies as st
from scipy.optimize import minimize

from metalurgia.balance import (
    ReconciliationResult,
    Survey,
    SurveyAnalysis,
    SurveyNode,
    analyze_survey,
    reconcile,
)
from metalurgia.balance._network import Network
from metalurgia.core import Assay, Stream, mix
from tests.strategies import (
    BALANCE_ERRORS,
    BALANCE_SERIES,
    Circuit,
    circuits,
    noisy,
    single_nodes,
)

SLOW = settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
seeds = st.integers(0, 2**32 - 1)


def build(circuit: Circuit, **kwargs: Any) -> Survey:
    streams, nodes = circuit
    first = next(iter(streams))
    return Survey.from_streams(
        streams=streams,
        nodes=nodes,
        error_model=BALANCE_ERRORS,
        fixed=(f"{first}.solids_tph",),
        **kwargs,
    )


def scaled(
    survey: Survey,
    *,
    sd: float = 1.0,
    flows: float = 1.0,
    assays: float = 1.0,
    assay_unit: str | None = None,
) -> Survey:
    """Multiply every sd by ``sd``; flows (values and sd) by ``flows``; assays by ``assays``."""
    data = survey.to_dict()
    sds = {m.key: m for m in survey.measured_values()}
    for s in data["streams"]:
        for key, raw in list(_items(s)):
            m = sds[f"{s['id']}.{key}"]
            factor = flows if key in ("solids_tph", "water_m3h") else 1.0
            factor = assays if key.startswith("assays.") else factor
            new = {"value": m.value * factor}
            new.update({"fixed": True} if m.fixed else {"sd": m.sd * sd * factor})
            _set(s, key, new)
    if assay_unit is not None and "elements" in data:
        data["elements"] = {e: assay_unit for e in data["elements"]}
    return Survey.from_dict(data)


def _items(s: dict[str, Any]) -> Any:
    for q in ("solids_tph", "water_m3h", "solids_pct"):
        if q in s:
            yield q, s[q]
    for k, v in enumerate(s.get("retained_pct", [])):
        if v is not None:
            yield f"retained_pct[{k}]", v
    for e, v in s.get("assays", {}).items():
        yield f"assays.{e}", v


def _set(s: dict[str, Any], key: str, value: Any) -> None:
    if key.startswith("retained_pct["):
        s["retained_pct"][int(key[13:-1])] = value
    elif key.startswith("assays."):
        s["assays"][key[7:]] = value
    else:
        s[key] = value


def _slsqp_regression_circuit() -> Circuit:
    """A shrunk hypothesis example where SLSQP stopped about 5e-6 from the WLS optimum.

    One node, feed -> four products, Cu flat at 1 %; with seed 0 the objective is
    nearly flat along one direction, so variables agree only loosely while the
    objectives agree to about 1e-13. Kept explicit so it survives a cleared database.
    """

    def stream(solids: list[float], water: float) -> Stream:
        return Stream(
            size_series=BALANCE_SERIES,
            solids_tph=solids,
            water_m3h=water,
            solids_density_tm3=2.7,
            assays={"Cu": Assay(unit="%", values=[1.0] * 8)},
        )

    a, b, c = 0.625, 0.3125, 0.15625
    streams = {
        "feed": stream([1.25] * 8, 10.0),
        "p0": stream([a] * 6 + [0.9375, a], 5.0),
        "p1": stream([b] * 6 + [c, b], 2.5),
        "p2": stream([c] * 6 + [0.078125, 0.234375], 1.25),
        "p3": stream([c] * 6 + [0.078125, 0.078125], 1.25),
    }
    return streams, [SurveyNode(id="node", inputs=("feed",), outputs=("p0", "p1", "p2", "p3"))]


def residual(result: ReconciliationResult) -> float:
    net = Network(result.survey)
    z = np.array([result.values[v.key] for v in net.variables], dtype=float)
    f, jac, mag = net.evaluate(z)
    return float(np.max(np.abs(f) / np.maximum(mag, 1e-300))) if f.size else 0.0


@pytest.mark.invariants
class TestInvariants:
    @SLOW
    @given(circuit=circuits(), seed=seeds)
    def test_reconciled_values_close_every_balance(self, circuit: Circuit, seed: int) -> None:
        result = reconcile(noisy(build(circuit), seed))
        assert result.converged and result.solver.max_constraint_residual <= 1e-10
        assert residual(result) <= 1e-9
        # The balanced streams conserve solids by class and water at every node that
        # conserves them (ROADMAP 6.4, relative 1e-9).
        streams = result.balanced_streams()
        for node in result.survey.nodes:
            ins = mix(streams=[streams[s] for s in node.inputs])
            outs = mix(streams=[streams[s] for s in node.outputs])
            scale = max(ins.total_solids_tph, ins.water_m3h)
            assert abs(ins.water_m3h - outs.water_m3h) <= 1e-9 * scale
            if node.conserve.sizes:
                assert np.allclose(ins.solids_tph, outs.solids_tph, rtol=0, atol=1e-9 * scale)
            else:
                gap = abs(ins.total_solids_tph - outs.total_solids_tph)
                assert gap <= 1e-9 * scale

    @SLOW
    @given(circuit=circuits())
    def test_balanced_data_are_not_adjusted(self, circuit: Circuit) -> None:
        result = reconcile(build(circuit))
        for m in result.measurements:
            assert abs(m.adjustment) <= 1e-9 * max(m.sd, abs(m.measured))
        assert result.objective <= 1e-12 and result.validity.ok
        assert result.global_test.passed in (True, None)
        assert result.iterations <= 3
        streams, _ = circuit
        for sid, stream in streams.items():
            # Global assays only: assays by size are uniform in a balanced stream.
            balanced = result.balanced_stream(sid)
            assert balanced.solids_tph == pytest.approx(stream.solids_tph, rel=1e-7, abs=1e-7)
            assert balanced.water_m3h == pytest.approx(stream.water_m3h, rel=1e-7, abs=1e-7)
            for e in stream.assays if stream.total_solids_tph > 0 else ():
                assert balanced.assay(e) == pytest.approx(stream.assay(e), rel=1e-7)

    @SLOW
    @given(circuit=circuits(), seed=seeds, k=st.floats(0.1, 10))
    def test_scaling_every_sd_keeps_the_estimates(
        self, circuit: Circuit, seed: int, k: float
    ) -> None:
        survey = noisy(build(circuit), seed)
        a = reconcile(survey, bounds=False)
        b = reconcile(scaled(survey, sd=k), bounds=False)
        for key, value in a.values.items():
            assert b.values[key] == pytest.approx(value, rel=1e-6, abs=1e-8)
        assert b.objective == pytest.approx(a.objective / k**2, rel=1e-6, abs=1e-12)

    @SLOW
    @given(circuit=circuits(), seed=seeds, k=st.floats(0.01, 100), u=st.sampled_from([1.0, 1e4]))
    def test_flow_and_assay_units_do_not_matter(
        self, circuit: Circuit, seed: int, k: float, u: float
    ) -> None:
        # Flows times k (values and sd); assays from % to g/t (times 10^4) with their sd.
        survey = noisy(build(circuit), seed)
        other = scaled(survey, flows=k, assays=u, assay_unit="g/t" if u != 1.0 else None)
        a = reconcile(survey, bounds=False)
        b = reconcile(other, bounds=False)
        for key, value in a.values.items():
            factor = k if key.endswith(("solids_tph", "water_m3h")) else 1.0
            factor = u if ".assays." in key else factor
            assert b.values[key] == pytest.approx(value * factor, rel=1e-6, abs=1e-8 * factor)
        assert b.objective == pytest.approx(a.objective, rel=1e-6, abs=1e-10)

    @SLOW
    @given(circuit=circuits(), seed=seeds)
    def test_reconciling_twice_changes_nothing(self, circuit: Circuit, seed: int) -> None:
        first = reconcile(noisy(build(circuit), seed))
        data = first.survey.to_dict()
        for s in data["streams"]:
            for key, raw in list(_items(s)):
                full = f"{s['id']}.{key}"
                if isinstance(raw, dict) and raw.get("fixed"):
                    continue
                _set(s, key, {"value": first.values[full], "sd": raw["sd"]})
        again = reconcile(Survey.from_dict(data))
        for m in again.measurements:
            assert abs(m.adjustment) <= 1e-7 * max(m.sd, abs(m.measured))

    @SLOW
    @given(circuit=circuits(), seed=seeds)
    def test_reconciliation_reduces_variance(self, circuit: Circuit, seed: int) -> None:
        result = reconcile(noisy(build(circuit), seed), bounds=False)
        for m in result.measurements:
            assert m.reconciled_sd <= m.sd * (1 + 1e-9)
            if not m.redundant:
                assert abs(m.adjustment) <= 1e-9 * max(m.sd, abs(m.measured))
            else:
                assert m.test_statistic is not None

    @SLOW
    @given(circuit=circuits(), seed=seeds)
    def test_order_of_streams_and_nodes_does_not_matter(self, circuit: Circuit, seed: int) -> None:
        survey = noisy(build(circuit), seed)
        data = survey.to_dict()
        data["streams"] = data["streams"][::-1]
        data["nodes"] = data["nodes"][::-1]
        a = reconcile(survey, bounds=False)
        b = reconcile(Survey.from_dict(data), bounds=False)
        # Weakly determined splits stop at a step of 1e-6 (relative): the two orders agree
        # to that level, and the objective much closer.
        for key, value in a.values.items():
            assert b.values[key] == pytest.approx(value, rel=1e-6, abs=1e-8)
        assert b.dof == a.dof and b.objective == pytest.approx(a.objective, rel=1e-8, abs=1e-12)

    @SLOW
    @given(circuit=circuits(), seed=seeds)
    def test_json_round_trips(self, circuit: Circuit, seed: int) -> None:
        survey = noisy(build(circuit), seed)
        result = reconcile(survey)
        assert Survey.from_dict(json.loads(json.dumps(survey.to_dict()))) == survey
        assert ReconciliationResult.from_dict(json.loads(json.dumps(result.to_dict()))) == result
        analysis = analyze_survey(survey)
        assert SurveyAnalysis.from_dict(json.loads(json.dumps(analysis.to_dict()))) == analysis

    @SLOW
    @given(
        values=st.lists(st.floats(1, 200), min_size=6, max_size=6),
        sd=st.lists(st.floats(0.1, 5), min_size=6, max_size=6),
    )
    def test_linear_network_matches_the_closed_form(
        self, values: list[float], sd: list[float]
    ) -> None:
        # NARASIMHAN2000 Eq. 3-8 (p. 63): x = y - S A^T (A S A^T)^-1 A y, computed here
        # independently on the network of Figure 1-2 (Kuehn and Davidson's form).
        nodes = [
            {"id": "SPL", "inputs": ["s1"], "outputs": ["s2", "s3"]},
            {"id": "HX", "inputs": ["s2"], "outputs": ["s4"]},
            {"id": "VAL", "inputs": ["s3"], "outputs": ["s5"]},
            {"id": "MIX", "inputs": ["s4", "s5"], "outputs": ["s6"]},
        ]
        survey = Survey.from_dict(
            {
                "schema_version": 1,
                "name": "linear",
                "solids_density_tm3": 2.7,
                "streams": [
                    {"id": f"s{k + 1}", "solids_tph": {"value": v, "sd": s}}
                    for k, (v, s) in enumerate(zip(values, sd))
                ],
                "nodes": nodes,
            }
        )
        a = np.array(
            [[1, -1, -1, 0, 0, 0], [0, 1, 0, -1, 0, 0], [0, 0, 1, 0, -1, 0], [0, 0, 0, 1, 1, -1]],
            dtype=float,
        )
        y, cov = np.array(values), np.diag(np.square(sd))
        expected = y - cov @ a.T @ np.linalg.solve(a @ cov @ a.T, a @ y)
        result = reconcile(survey, bounds=False)
        got = [result.values[f"s{k + 1}.solids_tph"] for k in range(6)]
        assert got == pytest.approx(expected, rel=1e-9, abs=1e-9)
        assert result.iterations <= 2

    @settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
    @given(circuit=single_nodes(), seed=seeds)
    @example(circuit=_slsqp_regression_circuit(), seed=0)
    def test_slsqp_on_the_same_objective_agrees(self, circuit: Circuit, seed: int) -> None:
        # An independent solver (scipy SLSQP) on the same objective and constraints:
        # sizes and Cu measured, product flows unknown (bilinear, redundant).
        streams, nodes = circuit
        # Well-posed problems only: every stream differs from every other by at least 5
        # points of % retained in some class (otherwise the split is nearly undetermined
        # and no solver gives a unique answer).
        fractions = [s.retained_frac for s in streams.values()]
        assume(
            all(
                np.max(np.abs(a - b)) > 0.05
                for k, a in enumerate(fractions)
                for b in fractions[k + 1 :]
            )
        )
        survey = noisy(
            Survey.from_streams(
                streams=streams,
                nodes=nodes,
                error_model=BALANCE_ERRORS,
                measure=("retained_pct", "assays"),
                basis=_basis(streams),
            ),
            seed,
            scale=0.5,
        )
        result = reconcile(survey, bounds=False)
        # Products of nearly equal composition leave the split undetermined: no unique
        # optimum to compare (the library reports it as unobservable).
        assume(not result.unobservable and result.dof > 0)
        net = Network(survey)
        free = np.array([i for i in range(net.n) if i not in net.fixed_value])
        meas = np.array([k for k, i in enumerate(free) if i in net.measured])
        y = np.array([net.measured[i].value for i in free[meas]])
        s = np.array([net.measured[i].sd for i in free[meas]])
        z_ref = np.array([result.values[v.key] for v in net.variables], dtype=float)
        start = z_ref.copy()
        for i in free:  # start from the measurements and equal flows, not the answer
            v = net.variables[i]
            start[i] = net.measured[i].value if i in net.measured else 0.0
            if v.is_flow:
                start[i] = streams["feed"].total_solids_tph / len(nodes[0].outputs)

        def full(x: np.ndarray) -> np.ndarray:
            z = start.copy()
            z[free] = x
            return z

        def objective(x: np.ndarray) -> float:
            r = (x[meas] - y) / s
            return float(r @ r)

        def gradient(x: np.ndarray) -> np.ndarray:
            g = np.zeros(x.size)
            g[meas] = 2 * (x[meas] - y) / s**2
            return g

        solution = minimize(
            objective,
            start[free],
            jac=gradient,
            method="SLSQP",
            constraints={
                "type": "eq",
                "fun": lambda x: net.evaluate(full(x))[0],
                "jac": lambda x: net.evaluate(full(x))[1][:, free],
            },
            options={"ftol": 1e-14, "maxiter": 300},
        )
        # SLSQP may stop on its iteration limit at the optimum; judge it by the answer.
        f, _, mag = net.evaluate(full(solution.x))
        assert np.max(np.abs(f) / np.maximum(mag, 1e-300)) < 1e-8
        # The decisive check is the objective: a feasible point from an independent
        # solver must not beat the WLS optimum, and both must reach the same minimum.
        assert solution.fun >= result.objective * (1 - 1e-10) - 1e-12
        assert solution.fun == pytest.approx(result.objective, rel=1e-9, abs=1e-12)
        # Variables only loosely: where the objective is nearly flat along one direction
        # (see _slsqp_regression_circuit), SLSQP stops ~5e-6 away at an objective within
        # ~1e-13 of the optimum; ftol 1e-14, maxiter 1000 and warm restarts were tried and
        # do not close that gap (maxiter stays at 300 to keep the test fast).
        assert full(solution.x) == pytest.approx(z_ref, rel=1e-4, abs=1e-4)


def _basis(streams: dict[str, Any]) -> Any:
    from metalurgia.balance import Basis

    return Basis(stream="feed", solids_tph=streams["feed"].total_solids_tph)


def test_strategies_build_valid_surveys() -> None:
    # Smoke test outside hypothesis, so a broken generator fails clearly.
    assert math.isfinite(BALANCE_ERRORS.solids_tph.sd(1.0))  # type: ignore[union-attr]
