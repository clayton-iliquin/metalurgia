"""Partition curves (``metalurgia.units.classification.partition``), one class per layer.

Model cards: ``docs/models/classification.partition.whiten.md`` and
``docs/models/classification.partition.plitt.md``. ``TestSplitRevalidation`` is the H2
revalidation of ``core.stream.split`` (decision record 011): the products of a
classifier are exactly ``Stream.split_by_partition`` with the classifier's partition.
"""

from __future__ import annotations

import json
import math
import warnings
from typing import Any

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from metalurgia.core import SizeSeries, Stream, mix
from metalurgia.errors import ModelRangeWarning
from metalurgia.units import UnitResult, unit_from_dict
from metalurgia.units.classification import (
    PartitionFit,
    PlittClassifier,
    PlittCurveParams,
    SplitSummary,
    StreamPartitionFit,
    WhitenClassifier,
    WhitenParams,
    actual_partition,
    class_sizes_um,
    corrected_partition,
    d50c_for_solids_density,
    fit_plitt,
    fit_plitt_from_streams,
    fit_whiten,
    fit_whiten_from_streams,
    logistic_corrected_partition,
    partition_from_streams,
    rosin_rammler_corrected_partition,
    split_summary,
    whiten_beta_star,
    whiten_corrected_partition,
)

SERIES = SizeSeries.sqrt2(top_um=1700, n_sieves=14)
N = SERIES.n_classes

d50cs = st.floats(min_value=20, max_value=400)
alphas = st.floats(min_value=0.3, max_value=12)
betas = st.floats(min_value=0, max_value=1.5)
ms = st.floats(min_value=0.5, max_value=6)
fractions = st.floats(min_value=0, max_value=1)


@st.composite
def feeds(draw: Any) -> Stream:
    # No subnormal masses: a class of 5e-324 t/h splits to 0 and has no measurable partition.
    mass = st.one_of(st.just(0.0), st.floats(min_value=1e-6, max_value=200))
    solids = draw(st.lists(mass, min_size=N, max_size=N))
    assume(sum(solids) > 1e-6)
    return Stream(
        size_series=SERIES,
        solids_tph=solids,
        water_m3h=draw(st.floats(min_value=0, max_value=500)),
        solids_density_tm3=draw(st.floats(min_value=1.5, max_value=7.5)),
    )


@st.composite
def whiten_units(draw: Any) -> WhitenClassifier:
    fines = draw(st.one_of(st.none(), fractions))
    return WhitenClassifier(
        params=WhitenParams(
            d50c_um=draw(d50cs),
            alpha=draw(alphas),
            beta=draw(betas),
            water_to_underflow_frac=draw(fractions),
            fines_bypass_frac=fines,
        )
    )


@st.composite
def plitt_units(draw: Any) -> PlittClassifier:
    fines = draw(st.floats(min_value=0, max_value=0.6))
    return PlittClassifier(
        params=PlittCurveParams(
            d50c_um=draw(d50cs),
            m=draw(ms),
            water_to_underflow_frac=draw(fractions),
            fines_bypass_frac=fines,
            coarse_bypass_frac=draw(st.floats(min_value=0, max_value=0.4)),
        )
    )


# A feed with mass in every class, wide enough to fit any cut size drawn below.
FIT_FEED = Stream.from_passing(
    size_series=SERIES,
    passing_pct=[99, 97, 93, 88, 82, 75, 67, 59, 51, 44, 37, 31, 26, 21],
    solids_tph=250,
    solids_pct=55,
    solids_density_tm3=2.7,
)


def _run_quiet(unit: Any, feed: Stream) -> UnitResult:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ModelRangeWarning)
        return unit.run(feed)


@pytest.mark.invariants
class TestInvariants:
    @given(d50=d50cs, alpha=alphas, beta=betas)
    def test_whiten_cut_is_at_d50c(self, d50: float, alpha: float, beta: float) -> None:
        c = whiten_corrected_partition(size_um=[d50], d50c_um=d50, alpha=alpha, beta=beta)
        assert c[0] == pytest.approx(0.5, abs=1e-9)

    @given(d50=d50cs, alpha=alphas)
    def test_whiten_without_hook_is_monotonic_in_0_1(self, d50: float, alpha: float) -> None:
        sizes = np.geomspace(0.1, 10_000, 200)
        c = whiten_corrected_partition(size_um=sizes, d50c_um=d50, alpha=alpha)
        assert np.all((c >= -1e-12) & (c <= 1 + 1e-12))
        assert np.all(np.diff(c) >= -1e-12)

    @given(d50=d50cs, m=ms)
    def test_rosin_rammler_is_monotonic_with_cut_at_d50c(self, d50: float, m: float) -> None:
        sizes = np.geomspace(0.1, 10_000, 200)
        c = rosin_rammler_corrected_partition(size_um=sizes, d50c_um=d50, m=m)
        assert np.all((c >= 0) & (c <= 1)) and np.all(np.diff(c) >= 0)
        assert rosin_rammler_corrected_partition(size_um=d50, d50c_um=d50, m=m)[0] == (
            pytest.approx(0.5, abs=1e-12)
        )

    @given(
        c=st.lists(fractions, min_size=1, max_size=20),
        bf=st.floats(min_value=0, max_value=0.6),
        bc=st.floats(min_value=0, max_value=0.39),
    )
    def test_bypass_and_kelsall_correction_are_inverse(
        self, c: list[float], bf: float, bc: float
    ) -> None:
        p = actual_partition(corrected=c, fines_bypass_frac=bf, coarse_bypass_frac=bc)
        assert np.all((p >= bf - 1e-12) & (p <= 1 - bc + 1e-12))
        back = corrected_partition(actual=p, fines_bypass_frac=bf, coarse_bypass_frac=bc)
        assert back == pytest.approx(c, abs=1e-9)

    @given(unit=st.one_of(whiten_units(), plitt_units()), feed=feeds())
    def test_classifier_conserves_mass_and_water_per_class(self, unit: Any, feed: Stream) -> None:
        result = _run_quiet(unit, feed)
        under, over = result.product("underflow"), result.product("overflow")
        assert mix(streams=[under, over]).isclose(feed)
        total = result.partition["underflow"] + result.partition["overflow"]
        assert total == pytest.approx(np.ones(N), abs=1e-12)
        assert np.all((result.partition["underflow"] >= 0) & (result.partition["underflow"] <= 1))
        rf = result.quantities["water_to_underflow_frac"]
        assert under.water_m3h == pytest.approx(rf * feed.water_m3h, rel=1e-12, abs=1e-12)

    @given(unit=st.one_of(whiten_units(), plitt_units()), feed=feeds())
    def test_result_and_unit_round_trip_through_json(self, unit: Any, feed: Stream) -> None:
        result = _run_quiet(unit, feed)
        assert UnitResult.from_dict(json.loads(json.dumps(result.to_dict()))) == result
        assert unit_from_dict(json.loads(json.dumps(unit.to_dict()))) == unit

    @given(d50=st.floats(min_value=20, max_value=200), alpha=st.floats(1, 8), b=fractions)
    def test_fit_whiten_recovers_exact_data(self, d50: float, alpha: float, b: float) -> None:
        assume(b < 0.8)
        sizes = np.geomspace(d50 / 6, d50 * 4, 12)
        c = whiten_corrected_partition(size_um=sizes, d50c_um=d50, alpha=alpha)
        p = actual_partition(corrected=c, fines_bypass_frac=b)
        fit = fit_whiten(size_um=sizes, partition_frac=p)
        assert fit.d50c_um == pytest.approx(d50, rel=1e-5)
        assert fit.sharpness == pytest.approx(alpha, rel=1e-4)
        assert fit.bypass_frac == pytest.approx(b, abs=1e-6)
        assert fit.sse < 1e-14

    @given(d50=st.floats(min_value=20, max_value=200), m=st.floats(1, 4), b=fractions)
    def test_fit_plitt_recovers_exact_data(self, d50: float, m: float, b: float) -> None:
        assume(b < 0.8)
        sizes = np.geomspace(d50 / 6, d50 * 4, 12)
        c = rosin_rammler_corrected_partition(size_um=sizes, d50c_um=d50, m=m)
        p = actual_partition(corrected=c, fines_bypass_frac=b)
        for method, bypass in (("nonlinear", None), ("linearized", b)):
            fit = fit_plitt(size_um=sizes, partition_frac=p, bypass_frac=bypass, method=method)
            assert fit.d50c_um == pytest.approx(d50, rel=1e-5), method
            assert fit.sharpness == pytest.approx(m, rel=1e-5), method
            assert fit.bypass_frac == pytest.approx(b, abs=1e-6), method


@pytest.mark.invariants
class TestStreamHelpers:
    """Stream-level helpers (decision 016): summary, fit from streams and ``to_params``."""

    @given(unit=st.one_of(whiten_units(), plitt_units()), feed=feeds())
    def test_split_summary_matches_the_unit(self, unit: Any, feed: Stream) -> None:
        result = _run_quiet(unit, feed)
        under, over = result.product("underflow"), result.product("overflow")
        summary = split_summary(feed=feed, underflow=under, overflow=over)
        has_feed = feed.solids_tph > 0
        assert summary.n_empty_classes == int(np.count_nonzero(~has_feed))
        assert np.all(np.isnan(summary.partition_frac[~has_feed]))
        assert summary.partition_frac[has_feed] == pytest.approx(
            result.partition["underflow"][has_feed]
        )
        assert summary.closure_rel is not None and summary.closure_rel <= 1e-9
        assert summary.solids_to_underflow_frac == pytest.approx(
            result.quantities["solids_to_underflow_frac"], rel=1e-12
        )
        if feed.water_m3h > 1e-9:  # a subnormal water flow splits to 0
            rf = result.quantities["water_to_underflow_frac"]
            assert summary.water_to_underflow_frac == pytest.approx(rf, rel=1e-12, abs=1e-15)
        elif feed.water_m3h == 0:
            assert math.isnan(summary.water_to_underflow_frac)
        assert SplitSummary.from_dict(json.loads(json.dumps(summary.to_dict()))) == summary

    @given(
        d50=st.floats(min_value=40, max_value=300),
        m=st.floats(min_value=1, max_value=4),
        rf=st.floats(min_value=0.05, max_value=0.6),
    )
    def test_plitt_fit_to_params_reproduces_the_unit(self, d50: float, m: float, rf: float) -> None:
        unit = PlittClassifier(
            params=PlittCurveParams(d50c_um=d50, m=m, water_to_underflow_frac=rf)
        )
        result = _run_quiet(unit, FIT_FEED)
        fitted = fit_plitt_from_streams(feed=FIT_FEED, underflow=result.product("underflow"))
        params = fitted.to_params()
        assert params.water_to_underflow_frac == pytest.approx(rf, rel=1e-14)
        again = _run_quiet(PlittClassifier(params=params), FIT_FEED)
        for name in ("underflow", "overflow"):
            assert again.product(name).isclose(result.product(name), rel_tol=1e-6, abs_tol=1e-9)
        assert again.partition["underflow"] == pytest.approx(
            result.partition["underflow"], abs=1e-6
        )
        assert StreamPartitionFit.from_dict(json.loads(json.dumps(fitted.to_dict()))) == fitted

    @given(
        d50=st.floats(min_value=40, max_value=300),
        alpha=st.floats(min_value=1, max_value=6),
        rf=st.floats(min_value=0.05, max_value=0.6),
    )
    def test_whiten_fit_to_params_reproduces_the_unit(
        self, d50: float, alpha: float, rf: float
    ) -> None:
        unit = WhitenClassifier(
            params=WhitenParams(d50c_um=d50, alpha=alpha, water_to_underflow_frac=rf)
        )
        result = _run_quiet(unit, FIT_FEED)
        fitted = fit_whiten_from_streams(feed=FIT_FEED, underflow=result.product("underflow"))
        params = fitted.to_params()
        assert params.water_to_underflow_frac == pytest.approx(rf, rel=1e-14)
        again = _run_quiet(WhitenClassifier(params=params), FIT_FEED)
        for name in ("underflow", "overflow"):
            assert again.product(name).isclose(result.product(name), rel_tol=1e-6, abs_tol=1e-9)
        assert again.partition["underflow"] == pytest.approx(
            result.partition["underflow"], abs=1e-6
        )


@pytest.mark.invariants
class TestSplitRevalidation:
    """``core.stream.split`` revalidated with the partition-curve models (record 011).

    The underflow and overflow of a classifier are, exactly (``==``), the two products
    of ``Stream.split_by_partition`` applied with the partition the unit exposes and its
    water recovery to underflow.
    """

    @given(unit=st.one_of(whiten_units(), plitt_units()), feed=feeds())
    def test_products_are_split_by_partition(self, unit: Any, feed: Stream) -> None:
        result = _run_quiet(unit, feed)
        split = feed.split_by_partition(
            partition_frac=result.partition["underflow"],
            water_frac=result.quantities["water_to_underflow_frac"],
        )
        assert result.product("underflow") == split.first
        assert result.product("overflow") == split.second
        measured = partition_from_streams(feed=feed, underflow=split.first)
        has_feed = feed.solids_tph > 0
        assert measured[has_feed] == pytest.approx(result.partition["underflow"][has_feed])


@pytest.mark.reference
class TestReference:
    """Published worked examples (ROADMAP 6.4 tolerances unless the test says why).

    NAPIER2014 = Napier-Munn, T.J. (2014), *Statistical Methods for Mineral Engineers*;
    KING2001 = King, R.P. (2001), *Modeling and Simulation of Mineral Processing
    Systems*; WILLS2016 = Wills & Finch (2016), 8th ed.; WILLS2006 = Wills &
    Napier-Munn (2006), 7th ed. Only the numbers of the examples are transcribed.
    """

    # NAPIER2014 Ex. 6.9 (p. 272): hydrocyclone efficiency to underflow (%) by size.
    EX69_SIZE_UM = [115.1, 97.7, 82.2, 68.7, 57.8, 48.8, 41.4, 34.9, 28.3, 22.4, 14.1]
    EX69_EFF_PCT = [100.0, 99.2, 98.4, 97.6, 93.6, 84.1, 67.8, 44.0, 28.3, 21.6, 20.8]
    EX69_PRED_PCT = [100.00, 99.99, 99.91, 99.24, 95.85, 85.11, 65.30, 44.65, 29.59, 22.67, 18.97]
    # NAPIER2014 Ex. 6.14 (p. 286): corrected efficiency (fraction) of a fine cyclone.
    EX614_SIZE_UM = [52.2, 36.9, 26.1, 18.8, 13.3, 9.3, 6.5, 4.6]
    EX614_EFF = [0.998, 0.98, 0.82, 0.63, 0.27, 0.18, 0.07, 0.04]
    EX614_PRED = [1.000, 0.984, 0.844, 0.580, 0.323, 0.157, 0.074, 0.034]

    @staticmethod
    def _size_rounding_bound(f: Any, sizes: list[float], half_unit: float) -> np.ndarray:
        """Half a unit of the printed digit plus the effect of the 0.05 µm size rounding.

        The sizes of NAPIER2014 Ex. 6.9 and 6.14 are printed to 0.1 µm and the book's
        spreadsheet used the unrounded sizes: at the steep part of the curve a 0.05 µm
        change moves the efficiency by up to 0.16 % (Ex. 6.9) or 0.002 (Ex. 6.14).
        """
        d = np.asarray(sizes)
        slope = (f(d + 1e-4) - f(d - 1e-4)) / 2e-4
        return half_unit + np.abs(slope) * 0.05

    def test_napier2014_example_6_9_whiten_curve(self) -> None:
        """NAPIER2014 Ex. 6.9 (p. 272): Whiten curve with Kelsall bypass at the printed
        parameters (Rf 0.1766, d50c 39.366 µm, alpha 6.2732) against the printed
        predicted efficiencies, within the size-rounding bound above.
        """

        def predicted(d: Any) -> Any:
            c = whiten_corrected_partition(size_um=d, d50c_um=39.366, alpha=6.2732)
            return 100 * actual_partition(corrected=c, fines_bypass_frac=0.1766)

        got = predicted(np.array(self.EX69_SIZE_UM))
        bound = self._size_rounding_bound(predicted, self.EX69_SIZE_UM, 0.005)
        assert np.all(np.abs(got - self.EX69_PRED_PCT) <= bound)

    def test_napier2014_examples_6_9_and_6_10_whiten_fit(self) -> None:
        """NAPIER2014 Ex. 6.9 (Solver) and 6.10 (Minitab, p. 275): fitted Rf 0.1766
        (SE 0.016756), alpha 6.2732 (SE 0.46645), d50c 39.3664 µm (SE 0.501816); SST
        24.551.

        The book fitted unrounded data; the printed sizes are rounded to 0.1 µm and the
        efficiencies to 0.1 %, so a fit on the printed data cannot repeat the printed
        estimates to the last digit (SST 23.96 instead of 24.55). Monte Carlo with
        uniform rounding errors (in the model card) moves the fitted parameters by at
        most 0.08 standard error at the 95th percentile (sizes 0.07, efficiencies 0.03);
        the test requires each parameter within 0.1 standard error of the printed one and
        the standard errors within 5 % of Minitab's.
        """
        fit = fit_whiten(
            size_um=self.EX69_SIZE_UM, partition_frac=np.array(self.EX69_EFF_PCT) / 100
        )
        printed = {"bypass_frac": (0.1766, 0.016756), "sharpness": (6.2732, 0.46645)}
        printed["d50c_um"] = (39.3664, 0.501816)
        for name, (value, se) in printed.items():
            assert abs(getattr(fit, name) - value) < 0.1 * se, name
            assert fit.std_errors[name] == pytest.approx(se, rel=0.05), name
        assert 1e4 * fit.sse == pytest.approx(24.551, rel=0.05)
        assert fit.n_points == 11 and fit.bypass_fitted

    def test_napier2014_example_6_14_plitt_curve_and_fits(self) -> None:
        """NAPIER2014 Ex. 6.14 (pp. 285-286): Reid-Plitt corrected curve.

        Printed: linear regression of Eq. 6.19, slope m 2.1585244 (SE 0.07265037) and
        intercept -6.173562 (SE 0.207773814), so d50c 17.48 µm; Solver fit d50c 17.017 µm
        (SE 0.436), m 2.306 (SE 0.172), SST 0.00652; predicted efficiencies at the Solver
        parameters.

        Two rounding causes separate a fit on the printed data from the printed
        estimates: the efficiencies, printed to 2 decimals (0.998 to 3), dominate, and
        the sizes, printed to 0.1 µm, add less. Monte Carlo with uniform rounding errors
        (model card), 95th percentile: for the non-linear fit, 0.18 standard error from
        the efficiencies, 0.07 from the sizes and 0.19 from both; for the linearised fit,
        whose ln ln transform amplifies the rounding near 0 and 1, 0.55 (slope) and 0.60
        (intercept) standard error, almost all from the efficiencies. The test requires
        both fits within 0.25 standard error of the printed estimates: justified by the
        rounding for the non-linear fit, stricter than the rounding justifies for the
        linearised one (observed: 0.06 and 0.07 standard error).
        """

        def predicted(d: Any) -> Any:
            return rosin_rammler_corrected_partition(size_um=d, d50c_um=17.017, m=2.306)

        got = predicted(np.array(self.EX614_SIZE_UM))
        bound = self._size_rounding_bound(predicted, self.EX614_SIZE_UM, 0.0005)
        assert np.all(np.abs(got - self.EX614_PRED) <= bound)

        nls = fit_plitt(size_um=self.EX614_SIZE_UM, partition_frac=self.EX614_EFF, bypass_frac=0)
        assert abs(nls.d50c_um - 17.017) < 0.25 * 0.436
        assert abs(nls.sharpness - 2.306) < 0.25 * 0.172
        assert nls.std_errors["d50c_um"] == pytest.approx(0.436, rel=0.05)
        assert nls.std_errors["sharpness"] == pytest.approx(0.172, rel=0.05)
        assert nls.sse == pytest.approx(0.00652, rel=0.05)

        lin = fit_plitt(
            size_um=self.EX614_SIZE_UM,
            partition_frac=self.EX614_EFF,
            bypass_frac=0,
            method="linearized",
        )
        assert abs(lin.sharpness - 2.1585244) < 0.25 * 0.07265037
        intercept = -lin.sharpness * math.log(lin.d50c_um)
        assert abs(intercept - (-6.173562)) < 0.25 * 0.207773814
        assert lin.d50c_um == pytest.approx(17.48, abs=0.05)
        assert lin.std_errors["sharpness"] == pytest.approx(0.07265037, rel=0.05)

    def test_king2001_example_4_5_density_and_bypass(self) -> None:
        """KING2001 Illustrative Ex. 4.5 (pp. 120-121): quartz (2670 kg/m³), d50c 16.5 µm,
        SI 0.72, logistic corrected curve; magnetite (5010 kg/m³), 18.5 % of the water
        to underflow.

        Printed: d50c 10.65 µm (Stokes) and 6.87 µm (turbulent); lambda 6.689; partition
        of 10 µm particles 0.5079; recovery to overflow 49.2 %. The book evaluates the
        partition with lambda 6.686 (a slip for its own 6.689) and the rounded d50c;
        with the exact values it is 0.5082, asserted here, and the recovery to overflow
        still rounds to 49.2 %.
        """
        stokes = d50c_for_solids_density(
            d50c_um=16.5, solids_density_tm3=2.67, new_solids_density_tm3=5.01
        )
        turbulent = d50c_for_solids_density(
            d50c_um=16.5, solids_density_tm3=2.67, new_solids_density_tm3=5.01, exponent=1.0
        )
        assert stokes == pytest.approx(10.65, abs=0.005)
        assert turbulent == pytest.approx(6.87, abs=0.005)
        lam = -math.log(9) / math.log(0.72)  # KING2001 Eq. 4.160
        assert lam == pytest.approx(6.689, abs=0.0005)
        c = logistic_corrected_partition(size_um=10, d50c_um=stokes, sharpness=lam)
        p = actual_partition(corrected=c, fines_bypass_frac=0.185)[0]
        assert p == pytest.approx(0.5082, abs=0.00005)
        assert 100 * (1 - p) == pytest.approx(49.2, abs=0.05)

    def test_wills2016_example_9_2_kelsall_correction(self) -> None:
        """WILLS2016 Ex. 9.2 (pp. 206-207): actual partition S (%) by size and the
        corrected partition C with a bypass Rf = 0.32.

        Printed C: 98.3, 93.6, 92.1, 77.6, 62.2, 46.9, 40.9, 16.0, 6.2, -2.2. The book
        corrects unrounded S, so the correction of the printed (rounded) S may differ by
        0.05/0.68 + 0.05 = 0.12 points; tolerance 0.125.
        """
        s = np.array([98.9, 95.7, 94.6, 84.8, 74.3, 63.9, 59.8, 42.9, 36.2, 30.5])
        printed = [98.3, 93.6, 92.1, 77.6, 62.2, 46.9, 40.9, 16.0, 6.2, -2.2]
        got = 100 * corrected_partition(actual=s / 100, fines_bypass_frac=0.32)
        assert got == pytest.approx(printed, abs=0.125)

    def test_wills2006_table_9_1_partition_from_products(self) -> None:
        """WILLS2006 ch. 9, Table 9.1 (p. 216) and Eq. 9.15 (p. 215): partition curve
        from the underflow and overflow of a cyclone with U/F = 0.652, dilution ratios
        0.57 (feed) and 0.34 (underflow).

        Columns 4 and 5 (wt % of feed in the underflow and overflow) are the two product
        streams per 100 t/h of feed; printed partition (column 8): 100.0, 100.0, 88.6,
        60.8, 50.0, 44.3, 41.3, 37.2; printed water recovery to underflow R = 0.39.
        """
        series = SizeSeries(sizes_um=[1168, 589, 295, 208, 147, 104, 74])
        under_t = [9.6, 14.2, 16.3, 4.8, 4.1, 3.1, 1.9, 11.2]
        over_t = [0.0, 0.0, 2.1, 3.1, 4.1, 3.9, 2.7, 18.9]
        under = Stream(
            size_series=series,
            solids_tph=under_t,
            water_m3h=0.34 * 65.2,
            solids_density_tm3=2.7,
        )
        over = Stream(
            size_series=series, solids_tph=over_t, water_m3h=1.00 * 34.8, solids_density_tm3=2.7
        )
        feed = mix(streams=[under, over])
        partition = 100 * partition_from_streams(feed=feed, underflow=under)
        printed = [100.0, 100.0, 88.6, 60.8, 50.0, 44.3, 41.3, 37.2]
        assert partition == pytest.approx(printed, abs=0.05)
        # Eq. 9.15 with the book's figures: water to underflow / water in the feed.
        assert under.water_m3h / (0.57 * 100) == pytest.approx(0.39, abs=0.005)


@pytest.mark.oracle(tool="molycop", model_id="classification.partition.plitt")
class TestOracle:
    """Moly-Cop Tools 3.0 ``CycloSim_Single.xlsx``: the workbook's partition curve.

    The workbook computes d50c, m and the bypasses with its own correlations; the case
    gives them as inputs and the library's Plitt curve must reproduce the products.

    The workbook writes the corrected curve with the rounded constant 0.693 (as printed
    in KING2001 Eq. 4.149 and WILLS2016 Eq. 9.18a) instead of ln 2 (NAPIER1996
    Eq. 12.5), so its nominal d50c is not exactly the 50 % point. Its curve is the
    library's with ``d50c * (ln 2 / 0.693)^(1/m)``; the test passes that equivalent cut
    size (model card, "Differences from reference software").
    """

    def test_case(self, oracle_case: dict[str, Any], check_cyclosim_products: Any) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        feed = Stream.from_passing(
            size_series=SizeSeries(sizes_um=i["sizes_um"]),
            passing_pct=i["feed_passing_pct"],
            solids_tph=i["solids_tph"],
            water_m3h=i["water_m3h"],
            solids_density_tm3=i["solids_density_tm3"],
        )
        d50c = i["d50c_um"] * (math.log(2) / 0.693) ** (1 / i["m"])
        unit = PlittClassifier(
            params=PlittCurveParams(
                d50c_um=d50c,
                m=i["m"],
                water_to_underflow_frac=i["water_bypass_frac"],
                fines_bypass_frac=i["fines_bypass_frac"],
                coarse_bypass_frac=i["coarse_bypass_frac"],
            )
        )
        check_cyclosim_products(unit.run(feed), e, rel)


@pytest.mark.validity
class TestValidity:
    def test_class_sizes_follow_the_convention(self) -> None:
        sizes = class_sizes_um(SizeSeries(sizes_um=[25400, 19050, 38]))
        expected = [25400 * 2**0.25, math.sqrt(25400 * 19050), math.sqrt(19050 * 38), 19.0]
        assert sizes.tolist() == pytest.approx(expected)

    def test_beta_star(self) -> None:
        assert whiten_beta_star(alpha=3, beta=0) == 1.0
        bs = whiten_beta_star(alpha=2, beta=0.5)
        c = whiten_corrected_partition(size_um=[1.0], d50c_um=1.0, alpha=2, beta=0.5)
        assert bs > 1 and c[0] == pytest.approx(0.5, abs=1e-12)
        # Large exponents do not overflow.
        assert whiten_corrected_partition(size_um=[1e6], d50c_um=1, alpha=900)[0] == 1.0

    def test_fish_hook_truncation_warns(self) -> None:
        unit = WhitenClassifier(
            params=WhitenParams(d50c_um=100, alpha=2, beta=3, water_to_underflow_frac=0.05)
        )
        feed = Stream(
            size_series=SERIES, solids_tph=[1.0] * N, water_m3h=10, solids_density_tm3=2.7
        )
        with pytest.warns(ModelRangeWarning, match="truncated at 1"):
            result = unit.run(feed)
        assert result.validity.issues[0].variable == "beta"
        assert result.validity.issues[0].kind == "clipped"
        assert result.partition["underflow"].min() == 0.0

    def test_jk_211_separate_fines_split(self) -> None:
        params = WhitenParams(
            d50c_um=100, alpha=3, water_to_underflow_frac=0.4, fines_bypass_frac=0.2
        )
        feed = Stream(
            size_series=SERIES, solids_tph=[1.0] * N, water_m3h=10, solids_density_tm3=2.7
        )
        result = WhitenClassifier(params=params).run(feed)
        assert result.quantities["fines_bypass_frac"] == 0.2
        assert result.product("underflow").water_m3h == pytest.approx(4.0)
        corrected = result.curves["corrected_underflow_frac"][-1]
        assert result.partition["underflow"][-1] == pytest.approx(0.2 + 0.8 * corrected)

    def test_empty_feed_has_no_solids_split(self) -> None:
        feed = Stream(
            size_series=SERIES, solids_tph=[0.0] * N, water_m3h=10, solids_density_tm3=2.7
        )
        unit = PlittClassifier(
            params=PlittCurveParams(d50c_um=50, m=2, water_to_underflow_frac=0.3)
        )
        result = unit.run(feed)
        assert "solids_to_underflow_frac" not in result.quantities
        assert result.product("underflow").water_m3h == pytest.approx(3.0)

    @pytest.mark.parametrize(
        "kwargs, name",
        [
            ({"d50c_um": 0, "alpha": 2, "water_to_underflow_frac": 0.3}, "d50c_um"),
            ({"d50c_um": 50, "alpha": 0, "water_to_underflow_frac": 0.3}, "alpha"),
            ({"d50c_um": 50, "alpha": 2, "beta": -1, "water_to_underflow_frac": 0.3}, "beta"),
            ({"d50c_um": 50, "alpha": 2, "water_to_underflow_frac": 1.3}, "water_to_underflow"),
            (
                {"d50c_um": 50, "alpha": 2, "water_to_underflow_frac": 0.3, "fines_bypass_frac": 2},
                "fines_bypass_frac",
            ),
        ],
    )
    def test_whiten_params_name_the_bad_argument(self, kwargs: dict[str, Any], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            WhitenParams(**kwargs)

    @pytest.mark.parametrize(
        "kwargs, name",
        [
            ({"d50c_um": 50, "m": 0, "water_to_underflow_frac": 0.3}, "m must"),
            (
                {"d50c_um": 50, "m": 2, "water_to_underflow_frac": 0.6, "coarse_bypass_frac": 0.5},
                "fines_bypass_frac \\+ coarse_bypass_frac",
            ),
        ],
    )
    def test_plitt_params_name_the_bad_argument(self, kwargs: dict[str, Any], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            PlittCurveParams(**kwargs)

    def test_function_inputs_are_checked(self) -> None:
        with pytest.raises(ValueError, match="size_um"):
            rosin_rammler_corrected_partition(size_um=[-1], d50c_um=50, m=2)
        with pytest.raises(ValueError, match="sharpness"):
            logistic_corrected_partition(size_um=[1], d50c_um=50, sharpness=0)
        with pytest.raises(ValueError, match="must be < 1"):
            corrected_partition(actual=[0.5], fines_bypass_frac=0.6, coarse_bypass_frac=0.4)
        with pytest.raises(ValueError, match="must exceed liquid_density_tm3"):
            d50c_for_solids_density(d50c_um=10, solids_density_tm3=0.9, new_solids_density_tm3=3)

    def test_partition_from_streams_checks(self) -> None:
        feed = Stream(size_series=SERIES, solids_tph=[1.0] * N, water_m3h=1, solids_density_tm3=2.7)
        other = Stream(
            size_series=SizeSeries(sizes_um=[10]),
            solids_tph=[1, 1],
            water_m3h=1,
            solids_density_tm3=2.7,
        )
        with pytest.raises(ValueError, match="size_series"):
            partition_from_streams(feed=feed, underflow=other)
        with pytest.raises(ValueError, match="more solids than the feed"):
            partition_from_streams(feed=feed, underflow=feed.scaled(factor=2))
        with pytest.raises(ValueError, match="Stream objects"):
            partition_from_streams(feed=feed, underflow=None)  # type: ignore[arg-type]
        empty = Stream(
            size_series=SERIES,
            solids_tph=[0.0] + [1.0] * (N - 1),
            water_m3h=1,
            solids_density_tm3=2.7,
        )
        assert math.isnan(partition_from_streams(feed=empty, underflow=empty)[0])

    def test_fit_inputs_are_checked(self) -> None:
        sizes = [10, 20, 40, 80]
        with pytest.raises(ValueError, match="one value per size"):
            fit_plitt(size_um=sizes, partition_frac=[0.1, 0.2])
        with pytest.raises(ValueError, match="not percent"):
            fit_whiten(size_um=sizes, partition_frac=[10, 20, 50, 90])
        with pytest.raises(ValueError, match="more than 3 finite points"):
            fit_whiten(size_um=sizes[:3], partition_frac=[0.2, 0.5, 0.9])
        with pytest.raises(ValueError, match="bypass_frac must be given"):
            fit_plitt(size_um=sizes, partition_frac=[0.1, 0.3, 0.6, 0.9], method="linearized")
        with pytest.raises(ValueError, match="method must be"):
            fit_plitt(size_um=sizes, partition_frac=[0.1, 0.3, 0.6, 0.9], method="x")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="at least 3 points"):
            fit_plitt(
                size_um=sizes,
                partition_frac=[0.0, 0.0, 1.0, 1.0],
                bypass_frac=0,
                method="linearized",
            )
        with pytest.raises(ValueError, match="> 0 at every fitted point"):
            fit_plitt(size_um=[0, 20, 40, 80], partition_frac=[0.1, 0.3, 0.6, 0.9])
        with pytest.raises(ValueError, match="sequence of numbers"):
            fit_plitt(size_um=sizes, partition_frac="abcd")  # type: ignore[arg-type]

    def test_fitted_bypass_stays_in_its_domain(self) -> None:
        """WILLS2016 Ex. 9.2 actual partition (8 classes with a printed mean size) and a
        free bypass: the unconstrained Plitt optimum is a bypass of -0.0034. The bounded
        fit stops at 0, lists it in ``at_bound`` and gives no standard error for it."""
        sizes = [498, 352, 249, 176, 125, 88, 63, 44]
        s = np.array([95.7, 94.6, 84.8, 74.3, 63.9, 59.8, 42.9, 36.2]) / 100
        fit = fit_plitt(size_um=sizes, partition_frac=s)
        assert fit.bypass_frac == pytest.approx(0.0, abs=1e-12)
        assert fit.at_bound == ("bypass_frac",)
        assert set(fit.std_errors) == {"d50c_um", "sharpness"}
        assert json.loads(json.dumps(fit.to_dict()))["at_bound"] == ["bypass_frac"]
        whiten = fit_whiten(size_um=sizes, partition_frac=s)
        assert 0.0 < whiten.bypass_frac < 1.0 and whiten.at_bound == ()

    @pytest.mark.filterwarnings("error::RuntimeWarning")
    def test_whiten_fit_to_a_falling_partition_does_not_warn(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The partition of a cyclone overflow (the fine output given as the product)
        falls with size, so the fit drives the sharpness toward 0, where Eq. 12.11 is 0/0
        in floating point. The optimiser rejects those trial steps (their residuals are
        nan) and NumPy does not warn about them.

        The fit is ill-posed, so where it ends is platform-dependent floating point (a
        sharpness near 0 on one platform, a huge d50c and sharpness on another). Only
        platform-robust facts are checked: the fit returns, its sse is finite and no worse
        than at the starting point (trf accepts only steps that reduce the cost)."""
        from metalurgia.units.classification import partition as module

        sizes = [1403.3, 992.0, 701.5, 496.0, 350.7, 248.3, 175.3, 123.6, 87.7, 62.0, 43.9, 18.5]
        p = [0, 0.001, 0, 0, 0, 0.007, 0.114, 0.214, 0.463, 0.558, 0.59, 0.659]
        real = module.least_squares
        captured: dict[str, Any] = {}

        def spy(fun: Any, x0: Any, **kwargs: Any) -> Any:
            captured["residuals"] = fun
            captured["x0"] = np.array(x0, dtype=float)
            return real(fun, x0, **kwargs)

        monkeypatch.setattr(module, "least_squares", spy)
        fit = fit_whiten(size_um=sizes, partition_frac=p)
        start_sse = float(np.sum(captured["residuals"](captured["x0"]) ** 2))
        assert math.isfinite(fit.sse)
        assert fit.sse <= start_sse
        # Sharpness e^-41 (about 1.6e-18): every residual is nan, without a warning.
        residuals = captured["residuals"](np.array([math.log(100.0), -41.0, 0.2]))
        assert np.all(np.isnan(residuals))

    def test_fit_convergence_failure_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from types import SimpleNamespace

        from metalurgia.errors import ConvergenceError
        from metalurgia.units.classification import partition as module

        def failing(fun: Any, x0: Any, **kwargs: Any) -> Any:
            return SimpleNamespace(success=False, nfev=7, fun=fun(x0), message="stalled")

        monkeypatch.setattr(module, "least_squares", failing)
        with pytest.raises(ConvergenceError, match="fit_plitt did not converge"):
            fit_plitt(size_um=[10, 20, 40, 80], partition_frac=[0.1, 0.3, 0.7, 0.95])

    def test_singular_jacobian_gives_no_standard_errors(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from metalurgia.units.classification import partition as module

        def singular(matrix: Any) -> Any:
            raise np.linalg.LinAlgError("singular matrix")

        monkeypatch.setattr(module.np.linalg, "inv", singular)
        fit = fit_plitt(size_um=[10, 20, 40, 80], partition_frac=[0.1, 0.3, 0.7, 0.95])
        assert fit.std_errors == {}
        assert json.loads(json.dumps(fit.to_dict()))["std_errors"] == {}

    def test_split_summary_checks(self) -> None:
        s = SizeSeries(sizes_um=[100])
        feed = Stream(size_series=s, solids_tph=[40, 60], water_m3h=50, solids_density_tm3=2.7)
        under = Stream(size_series=s, solids_tph=[36, 12], water_m3h=10, solids_density_tm3=2.7)
        over = Stream(size_series=s, solids_tph=[4, 48], water_m3h=40, solids_density_tm3=2.7)
        assert split_summary(feed=feed, underflow=under, overflow=over).closure_rel == 0.0
        with pytest.raises(ValueError, match="overflow: feed, underflow and overflow do not"):
            split_summary(feed=feed, underflow=under, overflow=over.scaled(factor=1.1))
        with pytest.raises(ValueError, match="overflow must be a Stream"):
            split_summary(feed=feed, underflow=under, overflow=1)  # type: ignore[arg-type]
        other = Stream(
            size_series=SizeSeries(sizes_um=[50]),
            solids_tph=[1, 1],
            water_m3h=1,
            solids_density_tm3=2.7,
        )
        with pytest.raises(ValueError, match="overflow must share"):
            split_summary(feed=feed, underflow=under, overflow=other)
        with pytest.raises(ValueError, match="more water"):
            split_summary(feed=feed, underflow=under.with_water(water_m3h=60))
        empty = feed.scaled(factor=0.0)
        with pytest.raises(ValueError, match="feed has no solids"):
            split_summary(feed=empty, underflow=empty)

    def test_dry_feed_needs_an_explicit_water_recovery(self) -> None:
        series = SizeSeries.sqrt2(top_um=600, n_sieves=8)
        feed = Stream.from_passing(
            size_series=series,
            passing_pct=[95, 85, 72, 60, 48, 38, 30, 23],
            solids_tph=100,
            water_m3h=0,
            solids_density_tm3=2.7,
        )
        unit = PlittClassifier(
            params=PlittCurveParams(
                d50c_um=150, m=2, fines_bypass_frac=0.2, water_to_underflow_frac=0.3
            )
        )
        fitted = fit_plitt_from_streams(feed=feed, underflow=unit.run(feed).product("underflow"))
        summary = fitted.summary
        assert math.isnan(summary.water_to_underflow_frac)
        assert summary.to_dict()["water_to_underflow_frac"] is None
        with pytest.raises(ValueError, match="water_to_underflow_frac must be given"):
            fitted.to_params()
        params = fitted.to_params(water_to_underflow_frac=0.25)
        assert isinstance(params, PlittCurveParams)
        assert params.fines_bypass_frac == pytest.approx(0.2, abs=1e-6)
        assert params.coarse_bypass_frac == 0.0
        with pytest.raises(ValueError, match="water_to_underflow_frac"):
            fitted.fit.to_params(water_to_underflow_frac=1.5)

    def test_whiten_fit_maps_to_jk_211_params(self) -> None:
        sizes = [10, 20, 40, 80, 160, 320]
        p = actual_partition(
            corrected=whiten_corrected_partition(size_um=sizes, d50c_um=45, alpha=3, beta=0.2),
            fines_bypass_frac=0.25,
        )
        params = fit_whiten(size_um=sizes, partition_frac=p, beta=0.2).to_params(
            water_to_underflow_frac=0.4
        )
        assert isinstance(params, WhitenParams)
        assert (round(params.d50c_um, 6), round(params.alpha, 6), params.beta) == (45.0, 3.0, 0.2)
        assert params.fines_bypass_frac == pytest.approx(0.25, abs=1e-9)
        assert params.water_to_underflow_frac == 0.4

    def test_partition_fit_round_trip_and_checks(self) -> None:
        fit = fit_plitt(size_um=[10, 20, 40, 80, 160], partition_frac=[0.1, 0.3, 0.6, 0.9, 1.0])
        assert PartitionFit.from_dict(json.loads(json.dumps(fit.to_dict()))) == fit
        good = fit.to_dict()
        for key, value, message in [
            ("model", "logistic", "model must be"),
            ("std_errors", [1], "std_errors must be a mapping"),
            ("at_bound", "bypass_frac", "at_bound must be a list"),
            ("n_points", True, "n_points must be an integer"),
            ("bypass_fitted", 1, "bypass_fitted must be true or false"),
            ("d50c_um", "x", "d50c_um must be a number"),
        ]:
            with pytest.raises(ValueError, match=message):
                PartitionFit.from_dict({**good, key: value})
        with pytest.raises(ValueError, match="unknown keys"):
            PartitionFit.from_dict({**good, "extra": 1})

    def test_split_summary_from_dict_checks(self) -> None:
        s = SizeSeries(sizes_um=[100])
        feed = Stream(size_series=s, solids_tph=[0, 60], water_m3h=50, solids_density_tm3=2.7)
        under = Stream(size_series=s, solids_tph=[0, 12], water_m3h=10, solids_density_tm3=2.7)
        good = split_summary(feed=feed, underflow=under).to_dict()
        assert good["partition_frac"] == [None, 0.2]
        with_sd = {**good, "partition_sd": [None, 0.01], "closure_rel": 0.0}
        back = SplitSummary.from_dict(with_sd)
        assert back.partition_sd is not None and back.partition_sd[1] == 0.01
        assert back != SplitSummary.from_dict(good) and back == SplitSummary.from_dict(with_sd)
        for key, value, message in [
            ("partition_frac", "x", "partition_frac must be a list"),
            ("partition_frac", [0.1], "one value per size class"),
            ("partition_sd", [0.1], "partition_sd must have one value"),
            ("n_empty_classes", "1", "n_empty_classes must be an integer"),
            ("closure_rel", "x", "closure_rel must be a number"),
        ]:
            with pytest.raises(ValueError, match=message):
                SplitSummary.from_dict({**good, key: value})
        assert (SplitSummary.from_dict(good) == 1) is False

    def test_fit_skips_nan_and_serialises(self) -> None:
        sizes = [5, 10, 20, 40, 80, 160]
        p = list(
            actual_partition(
                corrected=whiten_corrected_partition(size_um=sizes, d50c_um=30, alpha=2, beta=0.3),
                fines_bypass_frac=0.2,
            )
        )
        p[0] = float("nan")
        fit = fit_whiten(size_um=sizes, partition_frac=p, beta=0.3, bypass_frac=0.2)
        assert fit.n_points == 5 and not fit.bypass_fitted
        assert fit.d50c_um == pytest.approx(30, rel=1e-6)
        assert json.loads(json.dumps(fit.to_dict()))["model"] == "whiten"
