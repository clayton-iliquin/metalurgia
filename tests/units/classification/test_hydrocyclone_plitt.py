"""Plitt hydrocyclone (``classification.hydrocyclone.plitt``), one class per layer.

Model card: ``docs/models/classification.hydrocyclone.plitt.md``. No published worked
example of the model has been found, so there is no reference class (the card says so).
The Moly-Cop workbook implements a different correlation set (CIMM); its cases check the
part of the model the two share: water bypass from the flow split, and the products.
"""

from __future__ import annotations

import json
import math
import warnings
from dataclasses import replace
from typing import Any

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from metalurgia.core import SizeSeries, Stream, mix
from metalurgia.errors import ModelRangeWarning
from metalurgia.units import UnitResult, unit_from_dict
from metalurgia.units.classification import (
    PlittClassifier,
    PlittCurveParams,
    PlittHydrocyclone,
    PlittHydrocycloneParams,
    class_sizes_um,
    rosin_rammler_corrected_partition,
    water_recovery_from_flow_split,
)

SERIES = SizeSeries.sqrt2(top_um=850, n_sieves=10)
BASE = PlittHydrocycloneParams(
    diameter_m=0.381,
    inlet_diameter_m=0.1,
    vortex_finder_diameter_m=0.13,
    apex_diameter_m=0.07,
    free_vortex_height_m=1.2,
    n_cyclones=2,
)
FEED = Stream.from_passing(
    size_series=SERIES,
    passing_pct=[97, 90, 80, 68, 56, 46, 37, 30, 24, 19],
    solids_tph=150,
    solids_pct=55,
    solids_density_tm3=2.7,
)


def _run(params: PlittHydrocycloneParams, feed: Stream = FEED) -> UnitResult:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ModelRangeWarning)
        return PlittHydrocyclone(params=params).run(feed)


@st.composite
def cyclones(draw: Any) -> PlittHydrocycloneParams:
    dc = draw(st.floats(min_value=0.1, max_value=0.8))
    return PlittHydrocycloneParams(
        diameter_m=dc,
        inlet_diameter_m=dc * draw(st.floats(min_value=0.15, max_value=0.35)),
        vortex_finder_diameter_m=dc * draw(st.floats(min_value=0.2, max_value=0.45)),
        apex_diameter_m=dc * draw(st.floats(min_value=0.1, max_value=0.4)),
        free_vortex_height_m=dc * draw(st.floats(min_value=1.5, max_value=4.0)),
        n_cyclones=draw(st.integers(min_value=1, max_value=12)),
    )


@st.composite
def feeds(draw: Any) -> Stream:
    n = SERIES.n_classes
    mass = st.one_of(st.just(0.0), st.floats(min_value=1e-3, max_value=100))
    solids = draw(st.lists(mass, min_size=n, max_size=n))
    assume(sum(solids) > 1.0)
    total = sum(solids)
    return Stream(
        size_series=SERIES,
        solids_tph=solids,
        water_m3h=total * draw(st.floats(min_value=0.3, max_value=4.0)),
        solids_density_tm3=draw(st.floats(min_value=1.5, max_value=5.0)),
    )


@pytest.mark.invariants
class TestInvariants:
    @given(params=cyclones(), feed=feeds())
    def test_conserves_mass_and_products_are_the_partition_split(
        self, params: PlittHydrocycloneParams, feed: Stream
    ) -> None:
        result = _run(params, feed)
        under, over = result.product("underflow"), result.product("overflow")
        assert mix(streams=[under, over]).isclose(feed)
        split = feed.split_by_partition(
            partition_frac=result.partition["underflow"],
            water_frac=result.quantities["water_to_underflow_frac"],
        )
        assert (under, over) == (split.first, split.second)
        assert 0 <= result.quantities["water_to_underflow_frac"] <= 1
        assert UnitResult.from_dict(json.loads(json.dumps(result.to_dict()))) == result

    @given(params=cyclones())
    def test_unit_round_trips_through_json(self, params: PlittHydrocycloneParams) -> None:
        unit = PlittHydrocyclone(params=params)
        assert unit_from_dict(json.loads(json.dumps(unit.to_dict()))) == unit

    @given(k=st.floats(min_value=0.2, max_value=5))
    def test_calibration_factors_scale_their_correlation(self, k: float) -> None:
        q0 = _run(BASE).quantities
        assert _run(replace(BASE, f1=k)).quantities["d50c_um"] == pytest.approx(
            k * q0["d50c_um"], rel=1e-12
        )
        assert _run(replace(BASE, f2=k)).quantities["m"] == pytest.approx(k * q0["m"], rel=1e-12)
        # F3 scales the pressure, which enters the flow split as P^-0.24 (Eq. 12.39).
        q3 = _run(replace(BASE, f3=k)).quantities
        assert q3["pressure_kpa"] == pytest.approx(k * q0["pressure_kpa"], rel=1e-12)
        assert q3["flow_split"] == pytest.approx(q0["flow_split"] * k**-0.24, rel=1e-12)
        q4 = _run(replace(BASE, f4=k)).quantities
        assert q4["flow_split"] == pytest.approx(k * q0["flow_split"], rel=1e-12)

    @given(n=st.integers(min_value=1, max_value=6))
    def test_more_cyclones_lower_the_pressure_as_q_to_the_1_8(self, n: int) -> None:
        one = _run(replace(BASE, n_cyclones=1)).quantities
        many = _run(replace(BASE, n_cyclones=n)).quantities
        assert many["feed_m3h_per_cyclone"] == pytest.approx(one["feed_m3h_per_cyclone"] / n)
        assert many["pressure_kpa"] == pytest.approx(one["pressure_kpa"] * n**-1.8, rel=1e-12)
        assert many["d50c_um"] == pytest.approx(one["d50c_um"] * n**0.45, rel=1e-12)

    def test_design_trends(self) -> None:
        """Plitt's exponents: a larger vortex finder coarsens the cut; a larger apex
        raises the flow split and fines the cut (NAPIER1996 Eqs 12.36 and 12.39)."""
        q0 = _run(BASE).quantities
        bigger_vortex = _run(replace(BASE, vortex_finder_diameter_m=0.15)).quantities
        bigger_apex = _run(replace(BASE, apex_diameter_m=0.09)).quantities
        assert bigger_vortex["d50c_um"] > q0["d50c_um"]
        assert bigger_apex["flow_split"] > q0["flow_split"]
        assert bigger_apex["d50c_um"] < q0["d50c_um"]
        assert bigger_apex["water_to_underflow_frac"] > q0["water_to_underflow_frac"]


@pytest.mark.oracle(tool="molycop", model_id="classification.hydrocyclone.plitt")
class TestOracle:
    """Moly-Cop Tools 3.0 ``CycloSim_Single.xlsx`` with the fines bypass equal to the
    water bypass and no coarse bypass (edited copies).

    Checked: the water bypass from the workbook's flow split, feed solids volume
    fraction and corrected curve (KING2001 Eq. 4.167, the step the library's model
    uses), and the products. Not checked: pressure, d50c, flow split and m, which the
    workbook computes with CIMM correlations that differ from Plitt's (model card).
    The workbook's corrected curve uses 0.693 for ln 2; the test passes the equivalent
    d50c, as in ``test_partition.TestOracle``.
    """

    def test_case(self, oracle_case: dict[str, Any], check_cyclosim_products: Any) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        assert i["fines_to_water_bypass_ratio"] == 1.0 and i["coarse_bypass_frac"] == 0.0
        feed = Stream.from_passing(
            size_series=SizeSeries(sizes_um=i["sizes_um"]),
            passing_pct=i["feed_passing_pct"],
            solids_tph=i["solids_tph"],
            water_m3h=i["water_m3h"],
            solids_density_tm3=i["solids_density_tm3"],
        )
        assert feed.solids_vol_pct / 100 == pytest.approx(i["feed_solids_vol_frac"], rel=rel)
        d50c = i["d50c_um"] * (math.log(2) / 0.693) ** (1 / i["m"])
        corrected = rosin_rammler_corrected_partition(
            size_um=class_sizes_um(feed.size_series), d50c_um=d50c, m=i["m"]
        )
        rf = water_recovery_from_flow_split(
            flow_split=i["flow_split"],
            feed_solids_vol_frac=i["feed_solids_vol_frac"],
            corrected_recovery_frac=float(np.dot(corrected, feed.retained_frac)),
        )
        assert rf == pytest.approx(e["water_bypass_frac"], rel=rel)
        unit = PlittClassifier(
            params=PlittCurveParams(d50c_um=d50c, m=i["m"], water_to_underflow_frac=rf)
        )
        check_cyclosim_products(unit.run(feed), e, rel)


@pytest.mark.validity
class TestValidity:
    def test_diameter_outside_the_database_range_warns(self) -> None:
        big = replace(
            BASE,
            diameter_m=0.66,
            inlet_diameter_m=0.235,
            vortex_finder_diameter_m=0.19,
            apex_diameter_m=0.15,
            free_vortex_height_m=1.9,
        )
        with pytest.warns(ModelRangeWarning, match="diameter_m = 0.66"):
            result = PlittHydrocyclone(params=big).run(FEED)
        issues = {issue.variable: issue for issue in result.validity.issues}
        issue = issues["diameter_m"]
        assert (issue.low, issue.high, issue.source) == (0.031, 0.508, "ZHAO2023")
        assert issue.kind == "range"
        assert issues["inlet_to_diameter_ratio"].value == pytest.approx(0.235 / 0.66)

    @pytest.mark.parametrize(
        "change, variable",
        [
            ({"inlet_diameter_m": 0.13}, "inlet_to_diameter_ratio"),
            ({"vortex_finder_diameter_m": 0.03}, "vortex_finder_to_diameter_ratio"),
            ({"apex_diameter_m": 0.2}, "apex_to_diameter_ratio"),
            ({"free_vortex_height_m": 2.5}, "free_vortex_height_to_diameter_ratio"),
            ({"f3": 3.0}, "pressure_kpa"),
        ],
    )
    def test_each_declared_range_is_checked(self, change: dict[str, Any], variable: str) -> None:
        result = _run(replace(BASE, **change))
        assert variable in {issue.variable for issue in result.validity.issues}

    def test_dense_feed_is_flagged(self) -> None:
        dense = FEED.with_solids_pct(solids_pct=78)  # about 57 % solids by volume
        result = _run(BASE, dense)
        assert "feed_solids_vol_frac" in {issue.variable for issue in result.validity.issues}

    def test_in_range_does_not_warn(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert PlittHydrocyclone(params=BASE).run(FEED).validity.ok

    def test_flow_split_too_small_is_clipped_and_reported(self) -> None:
        with pytest.warns(ModelRangeWarning, match="cannot carry the classified solids"):
            result = PlittHydrocyclone(params=replace(BASE, f4=0.01)).run(FEED)
        assert result.quantities["water_to_underflow_frac"] == 0.0
        assert result.validity.issues[0].variable == "water_to_underflow_frac"
        assert result.validity.issues[0].kind == "clipped"

    @pytest.mark.parametrize(
        "change, name",
        [
            ({"diameter_m": 0}, "diameter_m"),
            ({"f3": -1}, "f3"),
            ({"n_cyclones": 0}, "n_cyclones"),
            ({"n_cyclones": 2.5}, "n_cyclones"),
            ({"vortex_finder_diameter_m": 0.5}, "vortex_finder_diameter_m"),
            ({"apex_diameter_m": 0.5}, "apex_diameter_m"),
        ],
    )
    def test_params_name_the_bad_argument(self, change: dict[str, Any], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            replace(BASE, **change)

    def test_integral_float_cyclone_count_is_accepted(self) -> None:
        data = PlittHydrocyclone(params=BASE).to_dict()
        data["params"]["n_cyclones"] = 2.0
        unit = unit_from_dict(json.loads(json.dumps(data)))
        assert unit.params.n_cyclones == 2 and isinstance(unit.params.n_cyclones, int)
        direct = replace(BASE, n_cyclones=3.0)  # type: ignore[arg-type]
        assert direct.n_cyclones == 3 and isinstance(direct.n_cyclones, int)
        assert unit == PlittHydrocyclone(params=BASE)

    def test_feed_requirements(self) -> None:
        unit = PlittHydrocyclone(params=BASE)
        with pytest.raises(ValueError, match="solids and water"):
            unit.run(FEED.with_water(water_m3h=0))
        light = Stream(
            size_series=SERIES,
            solids_tph=FEED.solids_tph,
            water_m3h=100,
            solids_density_tm3=0.9,
        )
        with pytest.raises(ValueError, match="exceed 1"):
            unit.run(light)

    @pytest.mark.parametrize(
        "kwargs, name",
        [
            (
                {"flow_split": -1, "feed_solids_vol_frac": 0.2, "corrected_recovery_frac": 0.5},
                "flow_split",
            ),
            (
                {"flow_split": 1, "feed_solids_vol_frac": 1.0, "corrected_recovery_frac": 0.5},
                "feed_solids",
            ),
            (
                {"flow_split": 1, "feed_solids_vol_frac": 0.2, "corrected_recovery_frac": 2},
                "corrected",
            ),
        ],
    )
    def test_water_recovery_inputs(self, kwargs: dict[str, Any], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            water_recovery_from_flow_split(**kwargs)

    def test_water_recovery_limits(self) -> None:
        # No solids classified: the water recovery is the volume recovery Rv = S/(1+S).
        rf = water_recovery_from_flow_split(
            flow_split=0.5, feed_solids_vol_frac=0.3, corrected_recovery_frac=0.0
        )
        assert rf == pytest.approx(1 / 3)
        everything = water_recovery_from_flow_split(
            flow_split=math.inf, feed_solids_vol_frac=0.3, corrected_recovery_frac=0.5
        )
        assert everything == pytest.approx(1.0)
