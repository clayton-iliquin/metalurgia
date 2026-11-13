"""Robustness of ``balance.reconcile.wls`` on surveys with undetermined parts.

Regression cases found by review fuzzing (synthetic, in
``tests/data/regression/balance_review_surveys.json``): consistent recycle circuits
that were wrongly refused as contradictory, a circuit with identical size
distributions everywhere, and a start with numerically zero flows. Plus the layout of
two nodes in series whose second outputs are not sampled, where unobservable variables
used to drift without bound.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from metalurgia.balance import Survey, reconcile
from metalurgia.errors import ConvergenceError
from tests.strategies import BALANCE_ERRORS, Circuit, noisy, series_nodes

SNAPSHOT = "balance_review_surveys.json"


def sd(value: float, s: float) -> dict[str, float]:
    return {"value": float(value), "sd": float(s)}


def series_survey(rng: np.random.Generator) -> Survey:
    """Two nodes in series (f -> a + b, b -> c + d); a, c and d not sampled."""
    n = 4
    feed = rng.dirichlet(np.ones(n)) * 100
    cu = rng.uniform(0.3, 2, n)
    a = feed * rng.uniform(0.1, 0.9, n)
    b = feed - a

    def rel(x: np.ndarray) -> list[dict[str, float]]:
        return [sd(v, 0.5) for v in 100 * x / x.sum()]

    def grade(m: np.ndarray) -> float:
        return float((m * cu).sum() / m.sum())

    return Survey.from_dict(
        {
            "schema_version": 1,
            "name": "series",
            "solids_density_tm3": 2.7,
            "sizes_um": [500, 250, 125],
            "elements": {"Cu": "%"},
            "streams": [
                {
                    "id": "f",
                    "solids_tph": sd(100, 2),
                    "water_m3h": sd(80, 2),
                    "retained_pct": rel(feed),
                    "assays": {"Cu": sd(grade(feed), 0.02)},
                },
                {"id": "a"},
                {
                    "id": "b",
                    "solids_tph": sd(b.sum(), 2),
                    "water_m3h": sd(40, 2),
                    "retained_pct": rel(b),
                    "assays": {"Cu": sd(grade(b), 0.02)},
                },
                {"id": "c"},
                {"id": "d"},
            ],
            "nodes": [
                {"id": "first", "inputs": ["f"], "outputs": ["a", "b"]},
                {"id": "second", "inputs": ["b"], "outputs": ["c", "d"]},
            ],
        }
    )


@pytest.mark.regression
class TestRegression:
    @pytest.mark.parametrize(
        "name", ["fp_0", "fp_1", "fp_2", "fp_3", "fp_4", "fp_5", "fp_6", "ce_1"]
    )
    @pytest.mark.parametrize("bounds", [True, False])
    def test_review_surveys_reconcile(
        self, regression_snapshot: Any, name: str, bounds: bool
    ) -> None:
        survey = Survey.from_dict(regression_snapshot(SNAPSHOT)[name])
        result = reconcile(survey, bounds=bounds)
        assert result.converged and result.solver.max_constraint_residual <= 1e-10
        if name == "fp_0":
            # Consistent circuit with fixed ff, cf and uf solids; md and of not measured.
            assert result.values["md.solids_tph"] == pytest.approx(
                result.values["uf.solids_tph"], rel=1e-9
            )
            assert set(result.unobservable) == {"md.water_m3h", "sw.water_m3h", "mw.water_m3h"}
        if name == "fp_6":
            # Every stream has the same size distribution: the flows are undetermined,
            # and the noise-free data are not adjusted.
            assert "md.solids_tph" in result.unobservable
            assert result.objective <= 1e-12
        if name == "slow_0":
            # A noisy circuit whose bilinear iteration converges slowly (about 70 steps).
            assert result.iterations > 50
        if name == "loop_drift":
            # No size distribution inside the recycle loop: the circulating solids follow
            # a direction the data do not fix and are reported as unobservable.
            assert {"md.solids_tph", "cf.solids_tph", "uf.solids_tph"} <= set(result.unobservable)
        if name == "ce_1":
            # Used to start from numerically zero flows in b, c and d (and then iterate on
            # ratios of round-off); the start now keeps unmeasured flows off zero.
            for sid in ("b", "c", "d"):
                assert (result.values[f"{sid}.solids_tph"] or 0.0) > 0


@pytest.mark.invariants
class TestInvariants:
    @pytest.mark.parametrize("seed", range(20))
    def test_series_with_unsampled_outputs_converges(self, seed: int) -> None:
        result = reconcile(series_survey(np.random.default_rng(seed)))
        assert result.solver.max_constraint_residual <= 1e-10
        assert {"c.solids_tph", "d.solids_tph"} <= set(result.unobservable)
        assert result.values["a.solids_tph"] is not None

    @settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
    @given(circuit=series_nodes(), seed=st.integers(0, 2**32 - 1))
    def test_series_circuits_with_unsampled_second_outputs(
        self, circuit: Circuit, seed: int
    ) -> None:
        streams, nodes = circuit
        survey = Survey.from_streams(
            streams=streams, nodes=nodes, error_model=BALANCE_ERRORS, fixed=("feed.solids_tph",)
        )
        data = survey.to_dict()
        for s in data["streams"]:
            if s["id"] in ("c", "d"):
                for key in list(s):
                    if key not in ("id", "kind"):
                        del s[key]
        result = reconcile(noisy(Survey.from_dict(data), seed))
        assert result.solver.max_constraint_residual <= 1e-10


@pytest.mark.validity
class TestValidity:
    def test_convergence_error_names_the_undetermined_quantities(self) -> None:
        with pytest.raises(ConvergenceError, match="quantities are not determined by the data"):
            reconcile(series_survey(np.random.default_rng(0)), max_iterations=1)
