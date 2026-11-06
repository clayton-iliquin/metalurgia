"""Model-versus-balance comparison (``metalurgia.balance.compare``), card ``balance.compare``."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from metalurgia.balance import (
    Survey,
    SurveyNode,
    UnitComparison,
    compare_unit,
    fit_node_partition,
    node_partition,
    read_survey_csv,
    reconcile,
)
from metalurgia.core import Stream
from metalurgia.units.classification import (
    PlittClassifier,
    PlittCurveParams,
    SplitSummary,
    StreamPartitionFit,
    WhitenClassifier,
    WhitenParams,
)
from tests.strategies import BALANCE_ERRORS, BALANCE_SERIES, balance_feeds

EXAMPLE = "examples/surveys/cyclone_survey"
PRODUCTS = {"underflow": "cu", "overflow": "co"}


def simulated(unit: Any, feed: Stream) -> Any:
    run = unit.run(feed, warn=False)
    streams = {"cf": feed, "cu": run.product("underflow"), "co": run.product("overflow")}
    survey = Survey.from_streams(
        streams=streams,
        nodes=[SurveyNode(id="cyclone", inputs=("cf",), outputs=("cu", "co"))],
        error_model=BALANCE_ERRORS,
        fixed=("cf.solids_tph",),
    )
    return run, reconcile(survey)


@pytest.mark.invariants
class TestInvariants:
    @settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
    @given(
        feed=balance_feeds(),
        # Cut sizes inside the sieve range (850 to 106 um, then the pan) so that several
        # classes carry information on the curve.
        d50=st.floats(150, 400),
        m=st.floats(1.2, 3.5),
        rf=st.floats(0.15, 0.5),
    )
    def test_a_balanced_simulation_is_reproduced(
        self, feed: Stream, d50: float, m: float, rf: float
    ) -> None:
        unit = PlittClassifier(
            params=PlittCurveParams(d50c_um=d50, m=m, water_to_underflow_frac=rf)
        )
        run, result = simulated(unit, feed)
        summary = node_partition(result, node="cyclone", product="cu")
        assert summary.partition_frac == pytest.approx(run.partition["underflow"], abs=1e-7)
        assert summary.partition_sd is not None and np.all(summary.partition_sd >= 0)
        comparison = compare_unit(result, node="cyclone", unit=unit, products=PRODUCTS)
        assert comparison.max_abs_retained_pct <= 1e-6
        assert comparison.flagged == () and comparison.validity.ok
        fitted = fit_node_partition(result, node="cyclone", product="cu")
        assert fitted.fit.d50c_um == pytest.approx(d50, rel=1e-5)
        assert fitted.fit.sharpness == pytest.approx(m, rel=1e-5)
        assert fitted.fit.bypass_frac == pytest.approx(rf, abs=1e-6)
        assert fitted.to_params().water_to_underflow_frac == pytest.approx(rf, rel=1e-7)
        again = UnitComparison.from_dict(json.loads(json.dumps(comparison.to_dict())))
        assert again == comparison
        assert StreamPartitionFit.from_dict(json.loads(json.dumps(fitted.to_dict()))) == fitted
        assert SplitSummary.from_dict(json.loads(json.dumps(summary.to_dict()))) == summary

    def test_whiten_fit_on_a_whiten_simulation(self) -> None:
        feed = Stream(
            size_series=BALANCE_SERIES,
            solids_tph=[5, 10, 20, 30, 40, 40, 30, 60],
            water_m3h=200,
            solids_density_tm3=2.7,
        )
        unit = WhitenClassifier(
            params=WhitenParams(d50c_um=150, alpha=3, water_to_underflow_frac=0.3)
        )
        _, result = simulated(unit, feed)
        fitted = fit_node_partition(result, node="cyclone", product="cu", model="whiten")
        assert fitted.fit.model == "whiten" and fitted.fit.d50c_um == pytest.approx(150, rel=1e-5)
        params = fitted.to_params()
        assert isinstance(params, WhitenParams)
        comparison = compare_unit(
            result, node="cyclone", unit=WhitenClassifier(params=params), products=PRODUCTS
        )
        assert comparison.max_abs_retained_pct <= 1e-5


@pytest.mark.validity
class TestValidity:
    def test_a_wrong_model_is_reported_as_a_mismatch(self) -> None:
        result = reconcile(read_survey_csv(EXAMPLE))
        coarse = PlittClassifier(
            params=PlittCurveParams(d50c_um=300, m=2.2, water_to_underflow_frac=0.35)
        )
        comparison = compare_unit(result, node="cyclone", unit=coarse, products=PRODUCTS)
        assert comparison.flagged
        kinds = {i.kind for i in comparison.validity.issues}
        assert kinds == {"model_mismatch"}
        assert comparison.unit_validity.ok
        assert comparison.model_id == "classification.partition.plitt"
        assert comparison.products["underflow"].stream == "cu"

    def test_arguments_are_checked(self) -> None:
        result = reconcile(read_survey_csv(EXAMPLE))
        unit = PlittClassifier(
            params=PlittCurveParams(d50c_um=110, m=2, water_to_underflow_frac=0.3)
        )
        with pytest.raises(ValueError, match="result must be a ReconciliationResult"):
            node_partition({}, node="cyclone", product="cu")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="node 'x' is not a node"):
            node_partition(result, node="x", product="cu")
        with pytest.raises(ValueError, match="product 'cf' is not an output"):
            node_partition(result, node="cyclone", product="cf")
        with pytest.raises(ValueError, match="model must be 'plitt' or 'whiten'"):
            fit_node_partition(result, node="cyclone", product="cu", model="logistic")
        with pytest.raises(ValueError, match="unit must be a Unit"):
            compare_unit(result, node="cyclone", unit=1, products=PRODUCTS)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="alpha must be in"):
            compare_unit(result, node="cyclone", unit=unit, products=PRODUCTS, alpha=2)
        with pytest.raises(ValueError, match="products must map every product"):
            compare_unit(result, node="cyclone", unit=unit, products={"underflow": "cu"})
        with pytest.raises(ValueError, match=r"products\['overflow'\]: 'cf' is not an output"):
            compare_unit(
                result, node="cyclone", unit=unit, products={"underflow": "cu", "overflow": "cf"}
            )
        with pytest.raises(ValueError, match="products must map unit product names"):
            compare_unit(result, node="cyclone", unit=unit, products=[1])  # type: ignore[arg-type]

    def test_classes_without_feed_solids_have_no_partition(self) -> None:
        # The top class carries no feed solids: its partition is undefined (null), not a
        # number computed from rounding noise.
        feed = Stream(
            size_series=BALANCE_SERIES,
            solids_tph=[0, 10, 20, 30, 30, 20, 10, 30],
            water_m3h=150,
            solids_density_tm3=2.7,
        )
        unit = PlittClassifier(
            params=PlittCurveParams(d50c_um=200, m=2, water_to_underflow_frac=0.3)
        )
        _, result = simulated(unit, feed)
        assert result.nodes["cyclone"].size_partition_frac["cu"][0].value is None
        summary = node_partition(result, node="cyclone", product="cu")
        assert np.isnan(summary.partition_frac[0]) and summary.n_empty_classes == 1
        assert summary.to_dict()["partition_frac"][0] is None
        comparison = compare_unit(result, node="cyclone", unit=unit, products=PRODUCTS)
        first = comparison.products["underflow"].partition_frac[0]
        assert first.balanced is None and first.z is None
        json.dumps(comparison.to_dict(), allow_nan=False)
        json.dumps(result.to_dict(covariance=True), allow_nan=False)
        fitted = fit_node_partition(result, node="cyclone", product="cu")
        assert fitted.fit.n_points == BALANCE_SERIES.n_classes - 1

    def test_nodes_whose_streams_cannot_be_built(self) -> None:
        s = Survey.from_dict(
            {
                "schema_version": 1,
                "name": "flows",
                "solids_density_tm3": 2.7,
                "streams": [
                    {"id": "f", "solids_tph": {"value": 10, "sd": 1}},
                    {"id": "a", "solids_tph": {"value": 4, "sd": 1}},
                    {"id": "b", "solids_tph": {"value": 6, "sd": 1}},
                ],
                "nodes": [{"id": "n", "inputs": ["f"], "outputs": ["a", "b"]}],
            }
        )
        with pytest.raises(ValueError, match="cannot be built from the balance"):
            node_partition(reconcile(s), node="n", product="a")
