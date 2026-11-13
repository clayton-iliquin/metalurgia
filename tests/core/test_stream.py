"""``Stream``: data model, derived properties and operations, one class per layer.

Design: decision records 003 and 007. Oracle cases: Moly-Cop ``Utilities_Mixer``,
``Utilities_Flow Splitter`` and ``Utilities_Diluter``.
"""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from metalurgia.core import ASSAY_UNITS, Assay, SizeSeries, Stream, dilution_ratio, mix

SERIES = SizeSeries.sqrt2(top_um=1000.0, n_sieves=5)
N = SERIES.n_classes

# Subnormal masses (below 1e-308 t/h) are physically meaningless and lose precision in
# every ratio, so they are left out of the generated streams.
flows = st.floats(min_value=0.0, max_value=1e4, allow_nan=False, allow_subnormal=False)
densities = st.floats(min_value=1.2, max_value=7.5, allow_nan=False)
fractions = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


@st.composite
def streams(draw: st.DrawFn, *, assays: bool = True, solids: bool = True) -> Stream:
    """Random physical streams on SERIES with Cu (%) and Au (g/t) assays."""
    by_class = draw(st.lists(flows, min_size=N, max_size=N))
    if solids and sum(by_class) == 0:
        by_class[0] = 1.0
    stream_assays = {}
    if assays:
        stream_assays = {
            "Cu": Assay(unit="%", values=draw(st.lists(st.floats(0, 30), min_size=N, max_size=N))),
            "Au": Assay(
                unit="g/t", values=draw(st.lists(st.floats(0, 50), min_size=N, max_size=N))
            ),
        }
    return Stream(
        size_series=SERIES,
        solids_tph=by_class,
        water_m3h=draw(flows),
        solids_density_tm3=draw(densities),
        assays=stream_assays,
    )


def _feed() -> Stream:
    return Stream(
        size_series=SizeSeries(sizes_um=[1000, 500, 250]),
        solids_tph=[0.0, 30.0, 40.0, 30.0],
        water_m3h=50.0,
        solids_density_tm3=2.7,
        assays={"Cu": Assay(unit="%", values=[0.0, 0.8, 1.0, 1.4])},
    )


@pytest.mark.invariants
class TestInvariants:
    # ---------------------------------------------------------- derived properties
    @given(s=streams())
    def test_derived_properties_are_consistent_with_primaries(self, s: Stream) -> None:
        total = float(np.sum(s.solids_tph))
        assert s.total_solids_tph == pytest.approx(total, rel=1e-12)
        assert s.pulp_tph == pytest.approx(total + s.water_m3h, rel=1e-12)
        assert s.pulp_m3h == pytest.approx(total / s.solids_density_tm3 + s.water_m3h, rel=1e-12)
        if s.pulp_m3h > 0:
            assert s.pulp_density_tm3 == pytest.approx(s.pulp_tph / s.pulp_m3h, rel=1e-12)
            assert 1.0 - 1e-12 <= s.pulp_density_tm3 <= s.solids_density_tm3 + 1e-12
        assert 0.0 <= s.solids_pct <= 100.0
        assert 0.0 <= s.solids_vol_pct <= s.solids_pct + 1e-9
        if s.total_solids_tph > 0:
            assert s.dilution_ratio == pytest.approx(s.water_m3h / total, rel=1e-12)
            if s.water_m3h > 0 and s.solids_pct > 1e-6:  # skip vanishing (subnormal) solids
                assert s.dilution_ratio == pytest.approx(
                    dilution_ratio(solids_pct=s.solids_pct), rel=1e-9
                )

    @given(s=streams())
    def test_size_fractions_are_in_0_1_and_sum_to_1(self, s: Stream) -> None:
        frac = s.retained_frac
        assert np.all((frac >= 0) & (frac <= 1))
        assert math.fsum(frac) == pytest.approx(1.0, rel=1e-12)
        passing = s.passing_pct
        assert np.all((passing >= 0) & (passing <= 100))
        assert np.all(np.diff(passing) <= 1e-9)  # non-increasing toward finer sieves
        assert passing[0] == pytest.approx(100 * (1 - frac[0]), abs=1e-9)

    @given(s=streams())
    def test_metal_content_is_consistent_with_assays(self, s: Stream) -> None:
        for element in s.elements:
            factor = ASSAY_UNITS[s.assays[element].unit]
            assert s.metal_tph(element) == pytest.approx(
                s.assay(element) * s.total_solids_tph * factor, rel=1e-9, abs=1e-12
            )

    @given(s=streams())
    def test_json_round_trip_is_exact(self, s: Stream) -> None:
        assert Stream.from_dict(json.loads(json.dumps(s.to_dict()))) == s

    # ------------------------------------------------------------------- mixing
    @given(a=streams(), b=streams())
    def test_mixing_conserves_mass_per_class_water_and_metal(self, a: Stream, b: Stream) -> None:
        m = mix(streams=[a, b])
        assert m.solids_tph == pytest.approx(a.solids_tph + b.solids_tph, rel=1e-9)
        assert m.water_m3h == pytest.approx(a.water_m3h + b.water_m3h, rel=1e-9)
        assert m.solids_m3h == pytest.approx(a.solids_m3h + b.solids_m3h, rel=1e-9)
        for element in ("Cu", "Au"):
            assert m.metal_tph_by_class(element) == pytest.approx(
                a.metal_tph_by_class(element) + b.metal_tph_by_class(element), rel=1e-9, abs=1e-12
            )

    @given(a=streams(), b=streams())
    def test_mixing_is_commutative(self, a: Stream, b: Stream) -> None:
        assert mix(streams=[a, b]).isclose(mix(streams=[b, a]))

    @given(a=streams(), b=streams())
    def test_assay_key_order_does_not_matter(self, a: Stream, b: Stream) -> None:
        # Same assays declared in the opposite order: equal, close, and mixable either way.
        b_reordered = Stream(
            size_series=b.size_series,
            solids_tph=b.solids_tph,
            water_m3h=b.water_m3h,
            solids_density_tm3=b.solids_density_tm3,
            assays=dict(reversed(list(b.assays.items()))),
        )
        assert b_reordered.elements != b.elements
        assert b_reordered == b and b_reordered.isclose(b)
        assert mix(streams=[a, b_reordered]).isclose(mix(streams=[b, a]))

    @given(a=streams(), b=streams(), c=streams())
    def test_mixing_is_associative(self, a: Stream, b: Stream, c: Stream) -> None:
        left = mix(streams=[mix(streams=[a, b]), c])
        right = mix(streams=[a, mix(streams=[b, c])])
        flat = mix(streams=[a, b, c])
        assert left.isclose(right) and left.isclose(flat)

    # ------------------------------------------------------------------ splitting
    @given(s=streams(), f=fractions)
    def test_split_by_fraction_conserves_and_mixing_restores(self, s: Stream, f: float) -> None:
        split = s.split_by_fraction(fraction=f)
        assert split.first.solids_tph == pytest.approx(f * s.solids_tph, rel=1e-12, abs=1e-12)
        assert split.first.water_m3h + split.second.water_m3h == pytest.approx(
            s.water_m3h, rel=1e-12
        )
        assert mix(streams=[split.first, split.second]).isclose(s)

    @given(s=streams(), partition=st.lists(fractions, min_size=N, max_size=N), w=fractions)
    def test_split_by_partition_conserves_mass_and_metal_per_class(
        self, s: Stream, partition: list[float], w: float
    ) -> None:
        split = s.split_by_partition(partition_frac=partition, water_frac=w)
        assert split.first.solids_tph + split.second.solids_tph == pytest.approx(
            s.solids_tph, rel=1e-12, abs=1e-12
        )
        for element in s.elements:
            total = split.first.metal_tph_by_class(element) + split.second.metal_tph_by_class(
                element
            )
            assert total == pytest.approx(s.metal_tph_by_class(element), rel=1e-12, abs=1e-12)
            # A size split does not change the composition of a size class.
            assert split.first.assays[element] == s.assays[element]
        assert mix(streams=[split.first, split.second]).isclose(s)

    # ---------------------------------------------------------------------- water
    @given(s=streams(), extra=flows)
    def test_adding_water_changes_only_water(self, s: Stream, extra: float) -> None:
        wet = s.add_water(water_m3h=extra)
        assert np.array_equal(wet.solids_tph, s.solids_tph)
        assert wet.water_m3h == pytest.approx(s.water_m3h + extra, rel=1e-12)
        assert wet.add_water(water_m3h=-extra).isclose(s, abs_tol=1e-9)

    @given(s=streams(), pct=st.floats(min_value=0.5, max_value=100.0))
    def test_with_solids_pct_reaches_the_target(self, s: Stream, pct: float) -> None:
        assert s.with_solids_pct(solids_pct=pct).solids_pct == pytest.approx(pct, rel=1e-9)

    @given(s=streams(), ratio=st.floats(min_value=0, max_value=50))
    def test_dilution_ratio_constructors_agree(self, s: Stream, ratio: float) -> None:
        assume(s.total_solids_tph > 1e-9)  # the ratio of a subnormal mass is not defined
        kwargs = {
            "size_series": s.size_series,
            "solids_tph": s.total_solids_tph,
            "solids_density_tm3": s.solids_density_tm3,
        }
        built = Stream.from_retained(retained=s.solids_tph, dilution_ratio=ratio, **kwargs)
        assert built.water_m3h == pytest.approx(ratio * s.total_solids_tph, rel=1e-12)
        assert built.dilution_ratio == pytest.approx(ratio, rel=1e-9, abs=1e-12)
        passing = Stream.from_passing(passing_pct=s.passing_pct, dilution_ratio=ratio, **kwargs)
        assert passing.water_m3h == built.water_m3h

    @given(s=streams(), k=st.one_of(st.just(0.0), st.floats(min_value=1e-6, max_value=100.0)))
    def test_scaling_keeps_intensive_properties(self, s: Stream, k: float) -> None:
        scaled = s.scaled(factor=k)
        assert scaled.total_solids_tph == pytest.approx(k * s.total_solids_tph, rel=1e-12)
        if k > 0:
            assert scaled.solids_pct == pytest.approx(s.solids_pct, rel=1e-9)
            assert scaled.passing_pct == pytest.approx(s.passing_pct, rel=1e-9, abs=1e-9)


@pytest.mark.reference
class TestReference:
    """Published worked examples (WILLS2006 Example 3.4; WILLS2016 Tables 11.1 and 11.5),
    a consistency check against WILLS2016 Example 8.1, and hand-computed cases from the
    definitions (decision 007).

    WILLS2016 = Wills, B.A., Finch, J.A. (2016), *Wills' Mineral Processing Technology*,
    8th ed. Tolerances: half a unit of the printed digit unless a test says otherwise.
    """

    # WILLS2016, Table 11.1 (pp. 254-255) and Table 11.5 (p. 262): heavy-liquid analysis of a
    # tin ore in nine density fractions (-2.55, 2.55-2.60, ... 2.85-2.90, +2.90). Feed
    # mass % and % Sn of each fraction.
    TIN_FEED_WT_PCT = [1.57, 9.22, 26.11, 19.67, 11.91, 10.92, 7.87, 2.55, 10.18]
    TIN_FEED_SN_PCT = [0.003, 0.04, 0.04, 0.04, 0.17, 0.34, 0.37, 1.30, 9.60]

    def _tin_feed(self) -> Stream:
        """The tin-ore feed as a Stream. Its nine classes are density fractions, mapped
        onto placeholder size classes (eight dummy sieves): the per-class split arithmetic
        does not depend on what the classes mean, only on their masses and assays."""
        return Stream(
            size_series=SizeSeries.geometric(top_um=1000.0, ratio=2.0, n_sieves=8),
            solids_tph=self.TIN_FEED_WT_PCT,
            water_m3h=0.0,
            solids_density_tm3=2.7,
            assays={"Sn": Assay(unit="%", values=self.TIN_FEED_SN_PCT)},
        )

    def test_wills2016_table_11_5_dense_medium_partition(self) -> None:
        """WILLS2016, Table 11.5, p. 262 (= WILLS2006, Table 11.5, p. 263): the tin-ore
        feed separated with a published partition curve (Ep 0.07 at a cut density of
        2.75), class by class, the assay of each fraction being the same in sinks and
        floats.

        The products are a prediction from the partition values, not a back-calculation,
        so this is an independent check of ``split_by_partition`` with assays. Printed:
        sinks 40.26 % of the feed at 2.65 % Sn with 95.29 % of the Sn; floats 59.74 % at
        0.09 % Sn. The table has three small internal inconsistencies that move its totals
        by 0.01-0.02: sinks of the 2.85-2.90 fraction printed 2.32 (2.55 × 0.905 = 2.308),
        Sn distribution of the +2.90 sinks printed 87.31 (it must equal the feed's 87.34),
        and Sn distribution of the -2.55 floats printed 0.04 (the feed shows 0.004). Hence
        ±0.02 on masses and ±0.03 on distributions.
        """
        feed = self._tin_feed()
        partition_pct = [0.0, 6.0, 13.5, 27.0, 44.0, 63.0, 79.5, 90.5, 100.0]
        split = feed.split_by_partition(
            partition_frac=[p / 100 for p in partition_pct], water_frac=0.0
        )
        sinks, floats = split.first, split.second
        assert feed.assay("Sn") == pytest.approx(1.12, abs=0.005)
        assert sinks.total_solids_tph == pytest.approx(40.26, abs=0.02)
        assert sinks.assay("Sn") == pytest.approx(2.65, abs=0.005)
        recovery = 100 * sinks.metal_tph("Sn") / feed.metal_tph("Sn")
        assert recovery == pytest.approx(95.29, abs=0.03)
        assert 100 - recovery == pytest.approx(4.71, abs=0.03)
        assert floats.total_solids_tph == pytest.approx(59.74, abs=0.02)
        assert floats.assay("Sn") == pytest.approx(0.09, abs=0.005)

    def test_wills2016_table_11_1_ideal_cut(self) -> None:
        """WILLS2016, Table 11.1 (p. 255) and the ideal-cut figures in the text (p. 254),
        pp. 254-255: the same feed with an ideal
        cut at 2.75 (every fraction from 2.75 up sinks).

        Printed: sinks yield 31.52 %, Sn recovery 96.22 %, floats 0.062 % Sn and sinks
        3.41 % Sn. The exact sinks grade is 3.416 (the book's own route,
        96.22 × 1.12 / 31.52, also gives 3.42), so 3.41 is a truncation: the test asserts
        3.416 within 0.01, which covers it.
        """
        feed = self._tin_feed()
        split = feed.split_by_partition(partition_frac=[0, 0, 0, 0, 0, 1, 1, 1, 1], water_frac=0.0)
        sinks, floats = split.first, split.second
        assert sinks.total_solids_tph == pytest.approx(31.52, abs=0.005)
        recovery = 100 * sinks.metal_tph("Sn") / feed.metal_tph("Sn")
        assert recovery == pytest.approx(96.22, abs=0.005)
        assert floats.assay("Sn") == pytest.approx(0.062, abs=0.0005)
        assert sinks.assay("Sn") == pytest.approx(3.416, abs=0.01)

    def test_wills2016_example_8_1_screen(self) -> None:
        """WILLS2016, Example 8.1, p. 182: a 25.4 mm screen with 85 % efficiency (recovery
        of the -25.4 mm material to the underflow) on a feed with 50 % finer than 25.4 mm
        and 25 % finer than 12.7 mm, all the -12.7 mm material reporting to the
        underflow.

        The partition to the underflow (0 for +25.4 mm, 0.70 for -25.4+12.7 mm, 1 for
        -12.7 mm) follows from those givens (0.85 × 50 = 42.5 of which 25 is -12.7 mm).
        Printed: 58.8 % of the underflow is finer than 12.7 mm. Because the 0.70 is derived
        from the same givens as the printed answer, this is a consistency check of
        ``split_by_partition``, not an independent reference; Table 11.5 is the reference.
        """
        feed = Stream.from_retained(
            size_series=SizeSeries(sizes_um=[25_400, 12_700]),
            retained=[50, 25, 25],
            solids_tph=100.0,
            water_m3h=0.0,
            solids_density_tm3=2.7,
        )
        underflow = feed.split_by_partition(partition_frac=[0, 0.70, 1.0], water_frac=0.0).first
        assert underflow.total_solids_tph == pytest.approx(42.5, rel=1e-12)
        assert underflow.passing_pct[1] == pytest.approx(58.8, abs=0.05)

    def test_feed_properties(self) -> None:
        feed = _feed()
        assert feed.total_solids_tph == 100.0
        assert feed.solids_pct == pytest.approx(200 / 3)
        assert feed.pulp_m3h == pytest.approx(100 / 2.7 + 50)
        assert feed.passing_pct.tolist() == pytest.approx([100.0, 70.0, 30.0])
        # Global Cu: (30*0.8 + 40*1.0 + 30*1.4) / 100 = 1.06 %; metal: 1.06 t/h.
        assert feed.assay("Cu") == pytest.approx(1.06)
        assert feed.metal_tph("Cu") == pytest.approx(1.06)
        assert feed.solids_concentration_gpl == pytest.approx(1000 * 100 / (100 / 2.7 + 50))

    def test_wills2006_example_3_4(self) -> None:
        """WILLS2006 (Wills & Napier-Munn, 7th ed., 2006), Example 3.4, pp. 53-54
        (= WILLS2016, Example 3.7, p. 61, unchanged): 2.73 t/h
        of solids at 40 % mixed with 1.82 t/h at 55 % (inputs exactly as printed in the
        example; the 1.82 t/h carried over from Example 3.2 is itself inconsistent with
        that example, see tests/core/test_pulp.py).

        Printed: 4.10 and 1.49 t/h of water, 10.14 t/h of slurry, 44.9 % solids. The
        exact water of stream 1 is 4.095, a half-way case for the printed 4.10, so its
        tolerance is 0.006. The printed 10.14 t/h of slurry adds the rounded terms (exact
        10.134), so that check asserts 10.134 within 0.01, which covers 10.14.
        """
        series = SizeSeries(sizes_um=[1.0])

        def stream(solids_tph: float, pct: float) -> Stream:
            return Stream.from_retained(
                size_series=series,
                retained=[1, 0],
                solids_tph=solids_tph,
                solids_pct=pct,
                solids_density_tm3=3.0,
            )

        one, two = stream(2.73, 40), stream(1.82, 55)
        assert one.water_m3h == pytest.approx(4.10, abs=0.006)
        assert two.water_m3h == pytest.approx(1.49, abs=0.005)
        mixed = mix(streams=[one, two])
        assert mixed.pulp_tph == pytest.approx(10.134, abs=0.01)  # printed 10.14
        assert mixed.total_solids_tph == pytest.approx(4.55, abs=0.005)
        assert mixed.solids_pct == pytest.approx(44.9, abs=0.05)

    @pytest.mark.parametrize(
        ("solids_tph", "rho_s", "pct", "water", "pulp_m3h", "pulp_tol", "where"),
        [
            # WILLS2006, Example 3.3, p. 53: 750 t/h of water, 935.2 m³/h of pulp.
            (500.0, 2.7, 40.0, 750.0, 935.2, 0.05, "Ex. 3.3"),
            # WILLS2006, Example 3.7, p. 68: 91.7 m³/h of water, 108.7 m³/h of pulp (the
            # printed pulp adds rounded terms; exact 108.78, hence 0.1).
            (49.4, 2.9, 35.0, 91.7, 108.7, 0.1, "Ex. 3.7"),
        ],
    )
    def test_wills2006_water_to_reach_percent_solids(
        self,
        solids_tph: float,
        rho_s: float,
        pct: float,
        water: float,
        pulp_m3h: float,
        pulp_tol: float,
        where: str,
    ) -> None:
        """WILLS2006 (Wills & Napier-Munn, 7th ed., 2006), Examples 3.3 (p. 53) and 3.7
        (p. 68): water needed to bring dry solids to a percent solids, via
        ``with_solids_pct`` (model ``core.stream.water``). Water tolerance: half a unit of
        the printed digit (750 → 0.5, 91.7 → 0.05).
        """
        dry = Stream(
            size_series=SizeSeries(sizes_um=[1.0]),
            solids_tph=[solids_tph, 0],
            water_m3h=0.0,
            solids_density_tm3=rho_s,
        )
        wet = dry.with_solids_pct(solids_pct=pct)
        water_tol = 0.5 if water >= 100 else 0.05
        assert wet.water_m3h == pytest.approx(water, abs=water_tol), where
        assert wet.pulp_m3h == pytest.approx(pulp_m3h, abs=pulp_tol), where
        assert dry.add_water(water_m3h=wet.water_m3h) == wet

    def test_mixing_densities_conserves_solids_volume(self) -> None:
        # 100 t/h of 2.7 t/m³ (37.04 m³/h) + 50 t/h of 4.5 t/m³ (11.11 m³/h):
        # 150 t/h in 48.15 m³/h of solids, i.e. 3.115 t/m³.
        series = SizeSeries(sizes_um=[100])
        a = Stream(size_series=series, solids_tph=[50, 50], water_m3h=0, solids_density_tm3=2.7)
        b = Stream(size_series=series, solids_tph=[25, 25], water_m3h=0, solids_density_tm3=4.5)
        m = mix(streams=[a, b])
        assert m.solids_density_tm3 == pytest.approx(150 / (100 / 2.7 + 50 / 4.5), rel=1e-12)
        assert m.solids_m3h == pytest.approx(a.solids_m3h + b.solids_m3h, rel=1e-12)

    def test_gold_metal_flow_in_g_per_t(self) -> None:
        s = Stream(
            size_series=SizeSeries(sizes_um=[100]),
            solids_tph=[600, 400],
            water_m3h=0,
            solids_density_tm3=2.7,
            assays={"Au": Assay(unit="g/t", values=[2.0, 1.0])},
        )
        assert s.assay("Au") == pytest.approx(1.6)  # g/t
        assert s.metal_tph("Au") == pytest.approx(1600e-6)  # 1600 g/h

    def test_mixing_a_water_stream_without_assays(self) -> None:
        feed = _feed()
        water = Stream(
            size_series=feed.size_series,
            solids_tph=[0, 0, 0, 0],
            water_m3h=25,
            solids_density_tm3=1.0,
        )
        m = mix(streams=[feed, water])
        assert m.solids_density_tm3 == pytest.approx(2.7)
        assert m.water_m3h == 75.0
        assert m.assays["Cu"] == feed.assays["Cu"]

    def test_zero_mass_class_takes_the_mean_assay(self) -> None:
        series = SizeSeries(sizes_um=[100])
        a = Stream(
            size_series=series,
            solids_tph=[0, 1],
            water_m3h=0,
            solids_density_tm3=2.7,
            assays={"Cu": Assay(unit="%", values=[1.0, 2.0])},
        )
        b = Stream(
            size_series=series,
            solids_tph=[0, 3],
            water_m3h=0,
            solids_density_tm3=2.7,
            assays={"Cu": Assay(unit="%", values=[3.0, 4.0])},
        )
        assert mix(streams=[a, b]).assays["Cu"].values.tolist() == [2.0, 3.5]

    def test_gaudin_schuhmann_fit_leaves_out_the_100_percent_sieves(self) -> None:
        # Two sieves at 100 % passing: the stream fit ignores them (model card), the v0.1
        # wrapper includes them, so the slopes differ; without them the fit is exact.
        from metalurgia.granulometry import GranulometricCurve, fit_gaudin_schumann

        sizes = [4000.0, 2000.0, 1000.0, 500.0, 250.0]
        passing = [100.0, 100.0, 100 * 0.5**0.8, 100 * 0.25**0.8, 100 * 0.125**0.8]
        s = Stream.from_passing(
            size_series=SizeSeries(sizes_um=sizes),
            passing_pct=passing,
            solids_tph=10,
            water_m3h=5,
            solids_density_tm3=2.7,
        )
        fit = s.fit_gaudin_schuhmann()
        assert fit.n_points == 3
        assert (fit.k_um, fit.m) == (pytest.approx(2000.0), pytest.approx(0.8))
        legacy = fit_gaudin_schumann(GranulometricCurve(sizes, passing))
        assert legacy.m < 0.8 - 0.05

    def test_constructors_agree(self) -> None:
        series = SizeSeries(sizes_um=[1000, 500, 250])
        by_passing = Stream.from_passing(
            size_series=series,
            passing_pct=[100, 70, 30],
            solids_tph=100,
            solids_pct=200 / 3,
            solids_density_tm3=2.7,
        )
        by_retained = Stream.from_retained(
            size_series=series,
            retained=[0, 3, 4, 3],
            solids_tph=100,
            water_m3h=50,
            solids_density_tm3=2.7,
        )
        assert by_passing.isclose(by_retained)


def _molycop_feed(i: dict[str, Any], prefix: str = "") -> Stream:
    return Stream.from_passing(
        size_series=SizeSeries(sizes_um=i["sizes_um"]),
        passing_pct=i[f"{prefix}passing_pct"],
        solids_tph=i[f"{prefix}solids_tph"],
        solids_pct=i[f"{prefix}solids_pct"],
        solids_density_tm3=i["solids_density_tm3"],
    )


def _check_p80(stream: Stream, expected: float, rel: float) -> None:
    if expected == 0.0:
        # Moly-Cop writes 0 when no pair of sieves strictly brackets 80 % (here a sieve
        # sits exactly at 80 %); the library returns that sieve (model card).
        assert 80.0 in stream.passing_pct.round(12).tolist()
        assert stream.p80_um in stream.size_series.sizes_um
        return
    assert stream.p80_um == pytest.approx(expected, rel=rel)


@pytest.mark.oracle(tool="molycop", model_id="core.stream.mix")
class TestOracleMixer:
    """``Utilities_Mixer.xlsx``: two slurries of the same ore."""

    def test_mix(self, oracle_case: dict[str, Any]) -> None:
        i, e, tol = oracle_case["inputs"], oracle_case["expected"], oracle_case["tolerances"]
        one, two = _molycop_feed(i, "input1_"), _molycop_feed(i, "input2_")
        rel = tol["flows_rel"]
        assert one.water_m3h == pytest.approx(e["input1_water_m3h"], rel=rel, abs=1e-9)
        assert two.water_m3h == pytest.approx(e["input2_water_m3h"], rel=rel, abs=1e-9)
        out = mix(streams=[one, two])
        assert out.total_solids_tph == pytest.approx(e["solids_tph"], rel=rel)
        assert out.water_m3h == pytest.approx(e["water_m3h"], rel=rel)
        assert out.pulp_tph == pytest.approx(e["pulp_tph"], rel=rel)
        assert out.pulp_m3h == pytest.approx(e["pulp_m3h"], rel=rel)
        assert out.pulp_density_tm3 == pytest.approx(e["pulp_density_tm3"], rel=rel)
        assert out.solids_vol_pct == pytest.approx(e["solids_vol_pct"], rel=rel)
        assert out.solids_pct == pytest.approx(e["solids_pct"], rel=rel)
        assert out.passing_pct.tolist() == pytest.approx(e["passing_pct"], abs=tol["psd_abs_pct"])
        _check_p80(one, e["input1_p80_um"], tol["p80_rel"])
        _check_p80(two, e["input2_p80_um"], tol["p80_rel"])
        _check_p80(out, e["p80_um"], tol["p80_rel"])


@pytest.mark.oracle(tool="molycop", model_id="core.stream.split")
class TestOracleSplitter:
    """``Utilities_Flow Splitter.xlsx``: split by a fixed fraction."""

    def test_split(self, oracle_case: dict[str, Any]) -> None:
        i, e, tol = oracle_case["inputs"], oracle_case["expected"], oracle_case["tolerances"]
        feed = _molycop_feed(i)
        rel = tol["flows_rel"]
        assert feed.water_m3h == pytest.approx(e["feed_water_m3h"], rel=rel)
        split = feed.split_by_fraction(fraction=i["fraction_to_output1"])
        for name, product in (("output1", split.first), ("output2", split.second)):
            assert product.total_solids_tph == pytest.approx(e[f"{name}_solids_tph"], rel=rel)
            assert product.water_m3h == pytest.approx(e[f"{name}_water_m3h"], rel=rel)
            assert product.pulp_tph == pytest.approx(e[f"{name}_pulp_tph"], rel=rel)
            assert product.pulp_m3h == pytest.approx(e[f"{name}_pulp_m3h"], rel=rel)
            if product.pulp_m3h == 0:
                # Empty output: Moly-Cop writes 0 for density, % solids by volume and
                # copies the feed distribution; the library reports water density, 0 %
                # and refuses a size distribution without solids (model card).
                assert e[f"{name}_pulp_density_tm3"] == 0.0
                assert product.pulp_density_tm3 == 1.0 and product.solids_vol_pct == 0.0
                with pytest.raises(ValueError, match="no solids"):
                    product.passing_pct
                continue
            assert product.pulp_density_tm3 == pytest.approx(e[f"{name}_pulp_density_tm3"], rel=rel)
            assert product.solids_vol_pct == pytest.approx(e[f"{name}_solids_vol_pct"], rel=rel)
            assert product.solids_pct == pytest.approx(e[f"{name}_solids_pct"], rel=rel)
            assert product.passing_pct.tolist() == pytest.approx(
                e[f"{name}_passing_pct"], abs=tol["psd_abs_pct"]
            )
            _check_p80(product, e["p80_um"], tol["p80_rel"])


@pytest.mark.oracle(tool="molycop", model_id="core.stream.water")
class TestOracleDiluter:
    """``Utilities_Diluter.xlsx``: water added (or removed) to reach a percent solids."""

    def test_dilute(self, oracle_case: dict[str, Any]) -> None:
        i, e, tol = oracle_case["inputs"], oracle_case["expected"], oracle_case["tolerances"]
        feed = Stream.from_passing(
            size_series=SizeSeries(sizes_um=i["sizes_um"]),
            passing_pct=i["passing_pct"],
            solids_tph=i["solids_tph"],
            solids_pct=i["feed_solids_pct"],
            solids_density_tm3=i["solids_density_tm3"],
        )
        rel = tol["flows_rel"]
        assert feed.water_m3h == pytest.approx(e["feed_water_m3h"], rel=rel)
        out = feed.with_solids_pct(solids_pct=i["target_solids_pct"])
        assert out.water_m3h - feed.water_m3h == pytest.approx(e["dilution_water_m3h"], rel=rel)
        assert feed.add_water(water_m3h=e["dilution_water_m3h"]).isclose(out, abs_tol=1e-9)
        assert out.water_m3h == pytest.approx(e["water_m3h"], rel=rel, abs=1e-9)
        assert out.pulp_tph == pytest.approx(e["pulp_tph"], rel=rel)
        assert out.pulp_m3h == pytest.approx(e["pulp_m3h"], rel=rel)
        assert out.pulp_density_tm3 == pytest.approx(e["pulp_density_tm3"], rel=rel)
        assert out.solids_vol_pct == pytest.approx(e["solids_vol_pct"], rel=rel)
        _check_p80(out, e["p80_um"], tol["p80_rel"])


@pytest.mark.validity
class TestValidity:
    def _kwargs(self, **overrides: Any) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "size_series": SizeSeries(sizes_um=[100]),
            "solids_tph": [1.0, 2.0],
            "water_m3h": 1.0,
            "solids_density_tm3": 2.7,
        }
        kwargs.update(overrides)
        return kwargs

    @pytest.mark.parametrize(
        ("overrides", "name"),
        [
            ({"size_series": [100]}, "size_series"),
            ({"solids_tph": [1.0]}, "solids_tph"),
            ({"solids_tph": [1.0, -2.0]}, "solids_tph"),
            ({"solids_tph": [1.0, float("nan")]}, "solids_tph"),
            ({"water_m3h": -1.0}, "water_m3h"),
            ({"water_m3h": float("inf")}, "water_m3h"),
            ({"solids_density_tm3": 0.0}, "solids_density_tm3"),
            ({"assays": [1]}, "assays"),
            ({"assays": {"": Assay(unit="%", values=[1, 1])}}, "assays"),
            ({"assays": {"Cu": [1, 1]}}, "assays"),
            ({"assays": {"Cu": Assay(unit="%", values=[1, 1, 1])}}, "assays"),
        ],
    )
    def test_constructor_names_the_bad_argument(self, overrides: dict[str, Any], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            Stream(**self._kwargs(**overrides))

    @pytest.mark.parametrize(
        ("unit", "values"), [("kg", [1.0]), ("%", [-1.0]), ("%", [101.0]), ("g/t", [2e6])]
    )
    def test_assay_validation(self, unit: str, values: list[float]) -> None:
        with pytest.raises(ValueError, match="unit|values"):
            Assay(unit=unit, values=values)

    def test_requires_keywords(self) -> None:
        with pytest.raises(TypeError):
            Stream(SizeSeries(sizes_um=[100]), [1, 2], 1.0, 2.7)  # type: ignore[misc]

    def test_is_immutable(self) -> None:
        s = Stream(**self._kwargs())
        with pytest.raises(AttributeError):
            s.water_m3h = 2.0  # type: ignore[misc]
        with pytest.raises(ValueError):
            s.solids_tph[0] = 5.0
        source = np.array([1.0, 2.0])
        t = Stream(**self._kwargs(solids_tph=source))
        source[0] = 99.0
        assert t.solids_tph[0] == 1.0
        with pytest.raises(TypeError):
            t.assays["Cu"] = Assay(unit="%", values=[1, 1])  # type: ignore[index]
        # The read-only flag cannot be switched back on the stored arrays.
        assay = Assay(unit="%", values=[1.0, 2.0])
        for array in (t.solids_tph, assay.values, t.retained_frac, t.passing_pct):
            with pytest.raises(ValueError):
                array.flags.writeable = True
            with pytest.raises(ValueError):
                array[0] = 0.0

    def test_no_solids_derived_properties_are_refused(self) -> None:
        s = Stream(**self._kwargs(solids_tph=[0, 0], assays={"Cu": Assay(unit="%", values=[1, 1])}))
        assert s.solids_pct == 0.0
        for attribute in ("retained_frac", "passing_pct", "p80_um", "dilution_ratio"):
            with pytest.raises(ValueError, match="no solids"):
                getattr(s, attribute)
        with pytest.raises(ValueError, match="no solids"):
            s.assay("Cu")
        with pytest.raises(ValueError, match="no solids"):
            s.with_solids_pct(solids_pct=50)

    def test_empty_stream_conventions(self) -> None:
        s = Stream(**self._kwargs(solids_tph=[0, 0], water_m3h=0))
        assert (s.pulp_density_tm3, s.solids_vol_pct, s.solids_concentration_gpl) == (1.0, 0, 0)

    def test_unknown_element(self) -> None:
        with pytest.raises(ValueError, match="not assayed"):
            Stream(**self._kwargs()).assay("Zn")

    def test_p80_outside_the_series(self) -> None:
        s = Stream(**self._kwargs(solids_tph=[5.0, 1.0]))  # 83 % on the only sieve
        with pytest.raises(ValueError, match="extend the size series"):
            s.p80_um

    @pytest.mark.parametrize(
        ("call", "name"),
        [
            (lambda s: s.split_by_fraction(fraction=1.5), "fraction"),
            (
                lambda s: s.split_by_partition(partition_frac=[0.5], water_frac=0.5),
                "partition_frac",
            ),
            (
                lambda s: s.split_by_partition(partition_frac=[0.5, 2], water_frac=0.5),
                "partition_frac",
            ),
            (
                lambda s: s.split_by_partition(partition_frac=[0.5, 0.5], water_frac=-1),
                "water_frac",
            ),
            (lambda s: s.add_water(water_m3h=-2.0), "water_m3h"),
            (lambda s: s.with_water(water_m3h=-2.0), "water_m3h"),
            (lambda s: s.with_solids_pct(solids_pct=0), "solids_pct"),
            (lambda s: s.scaled(factor=-1), "factor"),
        ],
    )
    def test_operations_name_the_bad_argument(self, call: Any, name: str) -> None:
        with pytest.raises(ValueError, match=name):
            call(Stream(**self._kwargs()))

    def test_mix_rejects_empty_and_different_series(self) -> None:
        with pytest.raises(ValueError, match="streams"):
            mix(streams=[])
        with pytest.raises(ValueError, match="streams"):
            mix(streams=[1])  # type: ignore[list-item]
        a = Stream(**self._kwargs())
        b = Stream(**self._kwargs(size_series=SizeSeries(sizes_um=[200])))
        with pytest.raises(ValueError, match="size_series"):
            mix(streams=[a, b])

    def test_mix_of_water_streams_does_not_depend_on_order(self) -> None:
        series = SizeSeries(sizes_um=[100])
        plain = Stream(size_series=series, solids_tph=[0, 0], water_m3h=5, solids_density_tm3=2.7)
        with_cu = Stream(
            size_series=series,
            solids_tph=[0, 0],
            water_m3h=3,
            solids_density_tm3=3.0,
            assays={"Cu": Assay(unit="%", values=[1, 2])},
        )
        forward, backward = mix(streams=[plain, with_cu]), mix(streams=[with_cu, plain])
        assert forward == backward and forward.elements == ("Cu",)
        # Without solids, the density is the unweighted harmonic mean of the densities.
        assert forward.solids_density_tm3 == pytest.approx(2 / (1 / 2.7 + 1 / 3.0))
        assert forward.water_m3h == 8.0

    def test_water_stream_assays_that_do_not_match_are_ignored(self) -> None:
        feed = Stream(**self._kwargs(assays={"Cu": Assay(unit="%", values=[1, 2])}))
        water = Stream(
            **self._kwargs(solids_tph=[0, 0], assays={"Zn": Assay(unit="%", values=[5, 5])})
        )
        forward, backward = mix(streams=[feed, water]), mix(streams=[water, feed])
        assert forward == backward
        assert forward.elements == ("Cu",) and forward.assays["Cu"] == feed.assays["Cu"]

    def test_mix_rejects_incompatible_assays(self) -> None:
        a = Stream(**self._kwargs(assays={"Cu": Assay(unit="%", values=[1, 1])}))
        b = Stream(**self._kwargs(assays={"Cu": Assay(unit="ppm", values=[1, 1])}))
        c = Stream(**self._kwargs())
        for other in (b, c):
            with pytest.raises(ValueError, match="assays"):
                mix(streams=[a, other])

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"water_m3h": 1, "solids_pct": 50}, "exactly one"),
            ({"solids_pct": 50, "dilution_ratio": 1}, "exactly one"),
            ({}, "water_m3h, solids_pct or dilution_ratio: give exactly one"),
            ({"solids_pct": 0}, "solids_pct"),
            ({"dilution_ratio": -1}, "dilution_ratio must be >= 0"),
        ],
    )
    def test_constructors_need_one_water_spec(self, kwargs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            Stream.from_retained(
                size_series=SizeSeries(sizes_um=[100]),
                retained=[1, 1],
                solids_tph=1,
                solids_density_tm3=2.7,
                **kwargs,
            )

    @pytest.mark.parametrize("passing", [[50, 70], [120, 50], [-1, -2]])
    def test_from_passing_rejects_impossible_curves(self, passing: list[float]) -> None:
        with pytest.raises(ValueError, match="passing_pct"):
            Stream.from_passing(
                size_series=SizeSeries(sizes_um=[100, 50]),
                passing_pct=passing,
                solids_tph=1,
                water_m3h=1,
                solids_density_tm3=2.7,
            )

    @pytest.mark.parametrize("retained", [[0, 0], [1, -1], [1]])
    def test_from_retained_rejects_impossible_weights(self, retained: list[float]) -> None:
        with pytest.raises(ValueError, match="retained"):
            Stream.from_retained(
                size_series=SizeSeries(sizes_um=[100]),
                retained=retained,
                solids_tph=1,
                water_m3h=1,
                solids_density_tm3=2.7,
            )

    @pytest.mark.parametrize(
        ("mutate", "message"),
        [
            (lambda d: d.pop("water_m3h"), "missing keys"),
            (lambda d: d.update(extra=1), "unknown keys"),
            (lambda d: d.update(assays=[]), "assays"),
            (lambda d: d["assays"].update(Cu={"unit": "%"}), "missing keys"),
            (lambda d: d.update(solids_tph=[1, -1]), "solids_tph"),
        ],
    )
    def test_from_dict_rejects_bad_payloads(self, mutate: Any, message: str) -> None:
        data = Stream(**self._kwargs()).to_dict()
        mutate(data)
        with pytest.raises(ValueError, match=message):
            Stream.from_dict(data)

    def test_isclose_detects_density_and_unit_differences(self) -> None:
        s = Stream(**self._kwargs(assays={"Cu": Assay(unit="g/t", values=[1, 2])}))
        denser = Stream(
            **self._kwargs(solids_density_tm3=2.8, assays={"Cu": Assay(unit="g/t", values=[1, 2])})
        )
        in_ppm = Stream(**self._kwargs(assays={"Cu": Assay(unit="ppm", values=[1, 2])}))
        richer = Stream(**self._kwargs(assays={"Cu": Assay(unit="g/t", values=[1, 3])}))
        other_element = Stream(**self._kwargs(assays={"Au": Assay(unit="g/t", values=[1, 2])}))
        for other in (denser, in_ppm, richer, other_element):
            assert not s.isclose(other)

    @pytest.mark.parametrize(
        ("passing", "method"),
        [
            ([100, 40, 40, 0], "fit_rosin_rammler"),
            ([100, 40, 40, 0], "fit_gaudin_schuhmann"),
            ([100, 100, 100, 0], "fit_rosin_rammler"),
        ],
    )
    def test_degenerate_fits_are_refused(self, passing: list[float], method: str) -> None:
        s = Stream.from_passing(
            size_series=SizeSeries(sizes_um=[2000, 1000, 500, 250]),
            passing_pct=passing,
            solids_tph=1,
            water_m3h=1,
            solids_density_tm3=2.7,
        )
        with pytest.raises(ValueError, match="^passing_pct"):
            getattr(s, method)()

    def test_equality_semantics(self) -> None:
        s = Stream(**self._kwargs())
        assert s == Stream.from_dict(s.to_dict())
        assert s != s.add_water(water_m3h=1e-9)
        assert s.isclose(s.add_water(water_m3h=1e-9), abs_tol=1e-6)
        assert (s == "stream") is False
        assert not s.isclose(Stream(**self._kwargs(size_series=SizeSeries(sizes_um=[50]))))
        with pytest.raises(ValueError, match="other"):
            s.isclose("stream")  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            hash(s)
        assert "solids=3 t/h" in repr(s)
