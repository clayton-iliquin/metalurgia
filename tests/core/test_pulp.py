"""Pulp properties (``metalurgia.core.pulp``), one class per layer.

Model card: ``docs/models/core.pulp.md``. Migrated from the H0 example
``tests/test_conversions_slurry.py`` (the v0.1 wrappers are tested in
``tests/test_conversions.py``). The ``docs`` layer is the doctest of each function.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from metalurgia.core import SizeSeries, Stream
from metalurgia.core.pulp import (
    WATER_DENSITY_TM3,
    dilution_ratio,
    pulp_density_tm3,
    solids_concentration_gpl,
    solids_pct_from_concentration_gpl,
    solids_pct_from_pulp_density,
    solids_pct_from_vol_pct,
    solids_vol_pct,
)

# Densities of real ores and minerals: from light coal/silicates to galena.
solids_densities = st.floats(min_value=1.05, max_value=7.6, allow_nan=False)
percents = st.floats(min_value=0.0, max_value=100.0, allow_nan=False)


@pytest.mark.invariants
class TestInvariants:
    @given(rho_s=solids_densities, pct=percents)
    def test_round_trip_weight_density_weight(self, rho_s: float, pct: float) -> None:
        rho_p = pulp_density_tm3(solids_pct=pct, solids_density_tm3=rho_s)
        back = solids_pct_from_pulp_density(pulp_density_tm3=rho_p, solids_density_tm3=rho_s)
        assert back == pytest.approx(pct, abs=1e-9)

    @given(rho_s=solids_densities, pct=percents)
    def test_round_trip_weight_volume_weight(self, rho_s: float, pct: float) -> None:
        phi = solids_vol_pct(solids_pct=pct, solids_density_tm3=rho_s)
        back = solids_pct_from_vol_pct(solids_vol_pct=phi, solids_density_tm3=rho_s)
        assert back == pytest.approx(pct, abs=1e-9)

    @given(rho_s=solids_densities, pct=percents)
    def test_round_trip_weight_concentration_weight(self, rho_s: float, pct: float) -> None:
        gpl = solids_concentration_gpl(solids_pct=pct, solids_density_tm3=rho_s)
        back = solids_pct_from_concentration_gpl(
            solids_concentration_gpl=gpl, solids_density_tm3=rho_s
        )
        assert back == pytest.approx(pct, abs=1e-9)

    @given(pct=st.floats(min_value=0.01, max_value=100.0))
    def test_dilution_ratio_matches_the_definition(self, pct: float) -> None:
        # Water mass per unit mass of solids: (100 - P) / P, and back to P.
        ratio = dilution_ratio(solids_pct=pct)
        assert ratio >= 0
        assert 100.0 / (1.0 + ratio) == pytest.approx(pct, rel=1e-12)

    @given(rho_s=solids_densities, pct=percents)
    def test_pulp_density_between_water_and_solids(self, rho_s: float, pct: float) -> None:
        # A mixture of water and solids is neither lighter than water nor heavier than
        # the dry solids.
        rho_p = pulp_density_tm3(solids_pct=pct, solids_density_tm3=rho_s)
        assert WATER_DENSITY_TM3 - 1e-12 <= rho_p <= rho_s + 1e-12

    @given(rho_s=solids_densities, pct=percents)
    def test_volume_percent_below_weight_percent(self, rho_s: float, pct: float) -> None:
        # Solids denser than water occupy a smaller share of the volume than of the mass.
        assert solids_vol_pct(solids_pct=pct, solids_density_tm3=rho_s) <= pct + 1e-9

    @given(rho_s=solids_densities, low=percents, high=percents)
    def test_density_increases_with_solids(self, rho_s: float, low: float, high: float) -> None:
        low, high = sorted((low, high))
        assert pulp_density_tm3(solids_pct=low, solids_density_tm3=rho_s) <= (
            pulp_density_tm3(solids_pct=high, solids_density_tm3=rho_s) + 1e-12
        )


@pytest.mark.reference
class TestReference:
    """Published worked examples, plus one check built from the definitions.

    Sources (docs/references.md): WILLS2016 = Wills, B.A., Finch, J.A. (2016), 8th ed.;
    NAPIER2014 = Napier-Munn, T.J. (2014), *Statistical Methods for Mineral Engineers*;
    WILLS2006 = Wills, B.A., Napier-Munn, T.J. (2006),
    *Wills' Mineral Processing Technology*, 7th ed., Butterworth-Heinemann; NAPIER1996 =
    Napier-Munn, T.J. et al. (1996), *Mineral Comminution Circuits*, JKMRC. Tolerances
    are half a unit of the last printed digit (ROADMAP 6.4) unless a test says otherwise.
    Where the book's printed figure is inconsistent with its own equation or rounding,
    the test asserts the first-principles value and the docstring says why. Densities
    printed in kg/m³ are entered in t/m³ (divided by 1000).

    The definition-based tests at the end build the expected values in exact rational
    arithmetic from the definitions of pulp density, percent solids, volume percent and
    concentration, independently of the formulas of the module.
    """

    # 1000 t of dry solids of density 3.2 t/m³ mixed with 600 m³ (= 600 t) of water.
    SOLIDS_T = Fraction(1000)
    WATER_T = Fraction(600)
    RHO_S = Fraction(32, 10)

    def _expected(self) -> dict[str, float]:
        pulp_t = self.SOLIDS_T + self.WATER_T
        solids_m3 = self.SOLIDS_T / self.RHO_S
        pulp_m3 = solids_m3 + self.WATER_T
        return {
            "rho_p": float(pulp_t / pulp_m3),  # 1600 / 912.5 = 1.75342… t/m³
            "pct": float(100 * self.SOLIDS_T / pulp_t),  # 62.5 %
            "vol_pct": float(100 * solids_m3 / pulp_m3),  # 34.2465… %
            "gpl": float(1000 * self.SOLIDS_T / pulp_m3),  # 1095.89… g/L
        }

    @staticmethod
    def _stream(
        *,
        solids_tph: float,
        solids_density_tm3: float,
        water_m3h: float | None = None,
        solids_pct: float | None = None,
    ) -> Stream:
        """A one-class stream: the size distribution plays no role in these examples."""
        return Stream.from_retained(
            size_series=SizeSeries(sizes_um=[1.0]),
            retained=[1.0, 0.0],
            solids_tph=solids_tph,
            solids_density_tm3=solids_density_tm3,
            water_m3h=water_m3h,
            solids_pct=solids_pct,
        )

    def test_wills2006_example_3_1(self) -> None:
        """WILLS2006, Example 3.1, pp. 52-53 (= WILLS2016, Example 3.4, p. 61): density can
        of 1 L filled in 7 s, pulp at
        1400 kg/m³, quartz at 2650 kg/m³.

        Printed: 45.9 % solids, 0.51 m³/h, 330.5 kg/h of quartz. The exact mass flow is
        330.39 kg/h; the printed 330.5 multiplies the unrounded flow by the rounded 45.9 %,
        so the test asserts 330.39 with a tolerance (0.15 kg/h) that also covers it.
        """
        pct = solids_pct_from_pulp_density(pulp_density_tm3=1.4, solids_density_tm3=2.65)
        assert pct == pytest.approx(45.9, abs=0.05)
        pulp_m3h = 1e-3 / 7.0 * 3600.0  # 1 L in 7 s
        assert pulp_m3h == pytest.approx(0.51, abs=0.005)
        solids_kgh = 1000.0 * pulp_m3h * 1.4 * pct / 100.0
        assert solids_kgh == pytest.approx(330.39, abs=0.15)
        stream = self._stream(
            solids_tph=solids_kgh / 1000.0, solids_density_tm3=2.65, solids_pct=pct
        )
        assert stream.pulp_m3h == pytest.approx(pulp_m3h, rel=1e-12)
        assert stream.pulp_density_tm3 == pytest.approx(1.4, rel=1e-12)

    def test_wills2006_example_3_2(self) -> None:
        """WILLS2006, Example 3.2, p. 53 (= WILLS2016, Example 3.5, p. 61): two streams of
        5.0 m³/h at 40 % and 3.4 m³/h at
        55 % solids, solids at 3000 kg/m³.

        Printed: 1364 and 1579 kg/m³, 2.73 t/h for stream 1, 1.82 t/h for stream 2 and
        4.55 t/h in total. The stream-2 figure is inconsistent with the book's own Eq. 3.8
        (3.4 × 3000 × (1579 − 1000) / 2000 = 2953 kg/h), so the test asserts 2.95 t/h, and
        the total is not checked. A later printing of the 8th edition (WILLS2016, Example
        3.5) corrects stream 2 to 2.95 t/h and the total to 5.68 t/h; another printing of
        the same edition still carries the 7th-edition figures.
        """
        rho_1 = pulp_density_tm3(solids_pct=40, solids_density_tm3=3.0)
        rho_2 = pulp_density_tm3(solids_pct=55, solids_density_tm3=3.0)
        assert rho_1 == pytest.approx(1.364, abs=0.0005)
        assert rho_2 == pytest.approx(1.579, abs=0.0005)
        assert 5.0 * rho_1 * 0.40 == pytest.approx(2.73, abs=0.005)
        assert 3.4 * rho_2 * 0.55 == pytest.approx(2.95, abs=0.005)

    def test_wills2006_example_3_3(self) -> None:
        """WILLS2006, Example 3.3, p. 53 (= WILLS2016, Example 3.6, p. 61, where the
        typo below is corrected): 500 t/h of solids (2700 kg/m³) at 40 % solids,
        5 min conditioning.

        Printed: 185.2 m³/h of solids, 750 t/h of water, 935.2 m³/h of pulp, a 77.9 m³
        tank. The book's sum line shows "750 + 182.2"; the addend is a typo for 185.2 (the
        printed total 935.2 is right).
        """
        stream = self._stream(solids_tph=500, solids_density_tm3=2.7, solids_pct=40)
        assert stream.dilution_ratio == pytest.approx(1.5, rel=1e-12)
        assert stream.solids_m3h == pytest.approx(185.2, abs=0.05)
        assert stream.water_m3h == pytest.approx(750, abs=0.5)
        assert stream.pulp_m3h == pytest.approx(935.2, abs=0.05)
        assert stream.pulp_m3h * 5 / 60 == pytest.approx(77.9, abs=0.05)

    def test_wills2006_example_3_7(self) -> None:
        """WILLS2006, Example 3.7 (second part), p. 68: 49.4 t/h of solids (2900 kg/m³)
        at 35 % solids.

        Printed: 17.0 m³/h of solids, 91.7 m³/h of water, 108.7 m³/h of pulp. The pulp
        figure is the sum of the two rounded terms (exact 108.78), so its tolerance is
        0.1 m³/h.
        """
        stream = self._stream(solids_tph=49.4, solids_density_tm3=2.9, solids_pct=35)
        assert stream.solids_m3h == pytest.approx(17.0, abs=0.05)
        assert stream.water_m3h == pytest.approx(91.7, abs=0.05)
        assert stream.pulp_m3h == pytest.approx(108.7, abs=0.1)

    def test_wills2006_example_3_8(self) -> None:
        """WILLS2006, Example 3.8, p. 69: dilution ratios at 30, 50 and 15 % solids.

        Printed: 2.33, 1.00 and 5.67 (Eq. 3.11).
        """
        for pct, printed in ((30, 2.33), (50, 1.00), (15, 5.67)):
            assert dilution_ratio(solids_pct=pct) == pytest.approx(printed, abs=0.005)
            stream = self._stream(solids_tph=20, solids_density_tm3=2.7, solids_pct=pct)
            assert stream.dilution_ratio == pytest.approx(printed, abs=0.005)

    def test_wills2006_example_3_9(self) -> None:
        """WILLS2006, Example 3.9, p. 69: quartz (2650 kg/m³); pulp densities 1130 (feed),
        1280 (underflow) and 1040 kg/m³ (overflow); a 2 L underflow sample taken in 3.1 s.

        Printed: 18.5, 35.1 and 6.2 % solids; dilution ratios 4.4, 1.8 and 15.1;
        underflow 2.32 m³/h carrying 1.04 t/h of solids. The overflow ratio follows from
        the rounded 6.2 % (exact 15.19), so the test asserts 15.19 with a tolerance of 0.1
        that also covers the printed 15.1.
        """
        densities = {"feed": 1.130, "underflow": 1.280, "overflow": 1.040}
        pct = {
            name: solids_pct_from_pulp_density(pulp_density_tm3=rho, solids_density_tm3=2.65)
            for name, rho in densities.items()
        }
        assert pct["feed"] == pytest.approx(18.5, abs=0.05)
        assert pct["underflow"] == pytest.approx(35.1, abs=0.05)
        assert pct["overflow"] == pytest.approx(6.2, abs=0.05)
        assert dilution_ratio(solids_pct=pct["feed"]) == pytest.approx(4.4, abs=0.05)
        assert dilution_ratio(solids_pct=pct["underflow"]) == pytest.approx(1.8, abs=0.05)
        assert dilution_ratio(solids_pct=pct["overflow"]) == pytest.approx(15.19, abs=0.1)
        underflow_m3h = 2e-3 / 3.1 * 3600.0
        assert underflow_m3h == pytest.approx(2.32, abs=0.005)
        solids_tph = underflow_m3h * 1.280 * pct["underflow"] / 100.0
        assert solids_tph == pytest.approx(1.04, abs=0.005)
        stream = self._stream(
            solids_tph=solids_tph, solids_density_tm3=2.65, solids_pct=pct["underflow"]
        )
        assert stream.pulp_m3h == pytest.approx(underflow_m3h, rel=1e-12)

    def test_wills2006_chapter_9_page_215(self) -> None:
        """WILLS2006, chapter 9, text example on p. 215 (leading to Table 9.1): quartz
        (2700 kg/m³); pulp densities 1670 (feed), 1890 (underflow), 1460 kg/m³ (overflow).

        Printed: 63.7 % feed solids; dilution ratios 0.57, 0.34 and 1.00; underflow mass
        split 0.652 from the water balance. The split uses the two-decimal ratios; the
        unrounded ratios give 0.649, so the test asserts 0.649 with a tolerance (0.004)
        that also covers the printed 0.652.
        """
        ratios = {}
        for name, rho, printed in (
            ("feed", 1.670, 0.57),
            ("underflow", 1.890, 0.34),
            ("overflow", 1.460, 1.00),
        ):
            pct = solids_pct_from_pulp_density(pulp_density_tm3=rho, solids_density_tm3=2.7)
            if name == "feed":
                assert pct == pytest.approx(63.7, abs=0.05)
            ratios[name] = self._stream(
                solids_tph=1.0, solids_density_tm3=2.7, solids_pct=pct
            ).dilution_ratio
            assert ratios[name] == pytest.approx(printed, abs=0.005)
        # Water balance F*Rf = U*Ru + (F − U)*Ro  =>  U/F = (Ro − Rf) / (Ro − Ru).
        split = (ratios["overflow"] - ratios["feed"]) / (ratios["overflow"] - ratios["underflow"])
        assert split == pytest.approx(0.649, abs=0.004)

    def test_wills2006_chapter_9_page_218(self) -> None:
        """WILLS2006, chapter 9, cyclone-sizing text example on p. 218: 201.5 t/h of new
        feed, 300 % circulating load, ore of specific gravity 3.7, cyclone feed at 50 %
        solids.

        Printed: 806 t/h to the cyclones, slurry density 1.574 kg/L, 1024 m³/h, 21.3 %
        solids by volume.
        """
        feed_tph = 201.5 * (1 + 300 / 100)
        assert feed_tph == pytest.approx(806, abs=0.5)
        assert pulp_density_tm3(solids_pct=50, solids_density_tm3=3.7) == pytest.approx(
            1.574, abs=0.0005
        )
        assert solids_vol_pct(solids_pct=50, solids_density_tm3=3.7) == pytest.approx(
            21.3, abs=0.05
        )
        stream = self._stream(solids_tph=feed_tph, solids_density_tm3=3.7, solids_pct=50)
        assert stream.pulp_m3h == pytest.approx(1024, abs=0.5)
        assert stream.solids_vol_pct == pytest.approx(21.3, abs=0.05)

    def test_wills2016_example_3_17(self) -> None:
        """WILLS2016 (Wills & Finch, 8th ed., 2016), Example 3.17, p. 86: thickener fed at
        30 % solids, underflow at 65 % solids, no solids to the overflow.

        Printed: water recovery to the overflow 0.769.
        """
        dry = self._stream(solids_tph=100, solids_density_tm3=2.7, water_m3h=0)
        feed = dry.with_solids_pct(solids_pct=30)
        underflow = dry.with_solids_pct(solids_pct=65)
        recovery = 1 - underflow.water_m3h / feed.water_m3h
        assert recovery == pytest.approx(0.769, abs=0.0005)

    def test_wills2016_example_3_18(self) -> None:
        """WILLS2016, Example 3.18, p. 86: cyclone feed at 55 %, overflow at 41 % and
        underflow at 70 % solids.

        Printed: dilution ratios 0.818, 1.439 and 0.429; solids split to the underflow
        0.614; water split to the underflow 0.322. The solids split from the exact ratios
        is 0.6144 (the printed 0.614; the three-decimal ratios would give 0.615).
        Splitting a 55 % feed with those splits gives products at 70 % and 41 % solids
        (a consistency check of the water handling of ``split_by_partition``).
        """
        f, o, u = (dilution_ratio(solids_pct=p) for p in (55, 41, 70))
        assert (f, o, u) == (
            pytest.approx(0.818, abs=0.0005),
            pytest.approx(1.439, abs=0.0005),
            pytest.approx(0.429, abs=0.0005),
        )
        solids_split = (f - o) / (u - o)
        water_split = solids_split * u / f
        assert solids_split == pytest.approx(0.614, abs=0.0005)
        assert water_split == pytest.approx(0.322, abs=0.0005)
        feed = self._stream(solids_tph=100, solids_density_tm3=2.7, solids_pct=55)
        split = feed.split_by_partition(
            partition_frac=[solids_split, solids_split], water_frac=water_split
        )
        assert split.first.solids_pct == pytest.approx(70, rel=1e-12)
        assert split.second.solids_pct == pytest.approx(41, rel=1e-12)

    def test_wills2016_example_9_4(self) -> None:
        """WILLS2016, Example 9.4, p. 216 (problem statement): 28 % solids by volume of
        solids of specific gravity 3.1, quoted as 55 % solids by weight (integer, ±0.5).
        """
        pct = solids_pct_from_vol_pct(solids_vol_pct=28, solids_density_tm3=3.1)
        assert pct == pytest.approx(55, abs=0.5)

    def test_wills2016_example_12_2(self) -> None:
        """WILLS2016, Example 12.2, p. 324: flotation feed at 35 % solids, ore specific
        gravity 3. Printed: 2.19 m³ of pulp per tonne of solids.
        """
        stream = self._stream(solids_tph=1000, solids_density_tm3=3.0, solids_pct=35)
        assert stream.pulp_m3h / stream.total_solids_tph == pytest.approx(2.19, abs=0.005)

    def test_napier2014_example_3_9_marcy_scale(self) -> None:
        """NAPIER2014 (Napier-Munn, *Statistical Methods for Mineral Engineers*, JKMRC,
        2014), Example 3.9, pp. 96-97: a Marcy-scale pulp density of 1.15 for solids of
        relative density 3.0. Printed: 19.6 % solids by weight.
        """
        pct = solids_pct_from_pulp_density(pulp_density_tm3=1.15, solids_density_tm3=3.0)
        assert pct == pytest.approx(19.6, abs=0.05)

    def test_napier1996_table_5_5(self) -> None:
        """NAPIER1996, Table 5.5, p. 126: cyclone streams (solids and water in t/h).

        Printed: feed of 340 t/h at 49 % solids carries 354 t/h of water; balanced feed
        340/298, overflow 142/195 and underflow 198/103 t/h (solids/water) give 53.3, 42.1
        and 65.8 % solids. The solids density does not enter these figures (2.7 is used).
        """
        measured = self._stream(solids_tph=340, solids_density_tm3=2.7, solids_pct=49)
        assert measured.water_m3h == pytest.approx(354, abs=0.5)
        for solids, water, printed in ((340, 298, 53.3), (142, 195, 42.1), (198, 103, 65.8)):
            stream = self._stream(solids_tph=solids, solids_density_tm3=2.7, water_m3h=water)
            assert stream.solids_pct == pytest.approx(printed, abs=0.05)

    def test_density_from_definition(self) -> None:
        e = self._expected()
        assert pulp_density_tm3(solids_pct=e["pct"], solids_density_tm3=3.2) == pytest.approx(
            e["rho_p"], rel=1e-12
        )

    def test_solids_from_definition(self) -> None:
        e = self._expected()
        got = solids_pct_from_pulp_density(pulp_density_tm3=e["rho_p"], solids_density_tm3=3.2)
        assert got == pytest.approx(e["pct"], rel=1e-12)

    def test_volume_and_concentration_from_definition(self) -> None:
        e = self._expected()
        assert solids_vol_pct(solids_pct=e["pct"], solids_density_tm3=3.2) == pytest.approx(
            e["vol_pct"], rel=1e-12
        )
        assert solids_concentration_gpl(
            solids_pct=e["pct"], solids_density_tm3=3.2
        ) == pytest.approx(e["gpl"], rel=1e-12)


@pytest.mark.oracle(tool="molycop", model_id="core.pulp")
class TestOracle:
    """Moly-Cop Tools 3.0 ``Utilities_Slurries.xlsx`` (intensive and extensive sheets)."""

    def test_case(self, oracle_case: dict[str, Any]) -> None:
        if "solids_t" in oracle_case["inputs"]:
            self._check_extensive(oracle_case)
        else:
            self._check_intensive(oracle_case)

    def _check_intensive(self, oracle_case: dict[str, Any]) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        rho_s = i["solids_density_tm3"]
        by_density = solids_pct_from_pulp_density(
            pulp_density_tm3=i["pulp_density_tm3"], solids_density_tm3=rho_s
        )
        by_volume = solids_pct_from_vol_pct(
            solids_vol_pct=i["solids_vol_pct"], solids_density_tm3=rho_s
        )
        by_gpl = solids_pct_from_concentration_gpl(
            solids_concentration_gpl=i["solids_concentration_gpl"], solids_density_tm3=rho_s
        )
        given = {
            "pulp_density": by_density,
            "vol_pct": by_volume,
            "solids_pct": i["solids_pct"],
            "gpl": by_gpl,
        }
        for key, pct in given.items():
            got = {
                "pulp_density_tm3": pulp_density_tm3(solids_pct=pct, solids_density_tm3=rho_s),
                "solids_vol_pct": solids_vol_pct(solids_pct=pct, solids_density_tm3=rho_s),
                "solids_pct": pct,
                "solids_gpl": solids_concentration_gpl(solids_pct=pct, solids_density_tm3=rho_s),
            }
            for quantity, value in got.items():
                name = f"{quantity}_given_{key}"
                if name in e:
                    assert value == pytest.approx(e[name], rel=rel), name

    def _check_extensive(self, oracle_case: dict[str, Any]) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        # A batch of solids_t tonnes and water_m3 m³ behaves as one hour of a stream.
        stream = Stream(
            size_series=SizeSeries(sizes_um=[1.0]),
            solids_tph=[i["solids_t"], 0.0],
            water_m3h=i["water_m3"],
            solids_density_tm3=i["solids_density_tm3"],
        )
        assert stream.pulp_tph == pytest.approx(e["pulp_t"], rel=rel)
        assert stream.pulp_m3h == pytest.approx(e["pulp_m3"], rel=rel)
        assert stream.pulp_density_tm3 == pytest.approx(e["pulp_density_tm3"], rel=rel)
        assert stream.solids_vol_pct == pytest.approx(e["solids_vol_pct"], rel=rel)
        assert stream.solids_pct == pytest.approx(e["solids_pct"], rel=rel)


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize("pct", [0.0, -1.0, 100.5, float("nan")])
    def test_dilution_ratio_rejects_percent_outside_0_100(self, pct: float) -> None:
        with pytest.raises(ValueError, match="solids_pct"):
            dilution_ratio(solids_pct=pct)

    @pytest.mark.parametrize("rho_s", [0.0, -2.7])
    def test_rejects_non_positive_solids_density(self, rho_s: float) -> None:
        with pytest.raises(ValueError, match="solids_density_tm3"):
            pulp_density_tm3(solids_pct=50, solids_density_tm3=rho_s)

    @pytest.mark.parametrize("pct", [-0.1, 100.1, float("nan")])
    def test_rejects_percent_outside_0_100(self, pct: float) -> None:
        with pytest.raises(ValueError, match="solids_pct"):
            pulp_density_tm3(solids_pct=pct, solids_density_tm3=2.7)

    @pytest.mark.parametrize("rho_s", [1.0, 0.5])
    def test_inversion_rejects_solids_not_denser_than_water(self, rho_s: float) -> None:
        with pytest.raises(ValueError, match="solids_density_tm3"):
            solids_pct_from_pulp_density(pulp_density_tm3=1.2, solids_density_tm3=rho_s)

    @pytest.mark.parametrize("rho_p", [0.0, 0.9, 2.71, 3.0])
    def test_rejects_pulp_density_outside_water_and_solids(self, rho_p: float) -> None:
        # The v0.1 gap (strict xfail in H0): a pulp lighter than water or heavier than
        # the dry solids would give percent solids outside [0, 100].
        with pytest.raises(ValueError, match="pulp_density_tm3"):
            solids_pct_from_pulp_density(pulp_density_tm3=rho_p, solids_density_tm3=2.7)

    def test_accepts_the_bounds(self) -> None:
        assert solids_pct_from_pulp_density(pulp_density_tm3=1.0, solids_density_tm3=2.7) == 0.0
        assert solids_pct_from_pulp_density(
            pulp_density_tm3=2.7, solids_density_tm3=2.7
        ) == pytest.approx(100.0)

    @pytest.mark.parametrize("phi", [-1.0, 101.0])
    def test_rejects_volume_percent_outside_0_100(self, phi: float) -> None:
        with pytest.raises(ValueError, match="solids_vol_pct"):
            solids_pct_from_vol_pct(solids_vol_pct=phi, solids_density_tm3=2.7)

    @pytest.mark.parametrize("gpl", [-1.0, 2701.0])
    def test_rejects_concentration_outside_0_and_solids_density(self, gpl: float) -> None:
        with pytest.raises(ValueError, match="solids_concentration_gpl"):
            solids_pct_from_concentration_gpl(solids_concentration_gpl=gpl, solids_density_tm3=2.7)

    @pytest.mark.parametrize("value", ["1.5", True, None])
    def test_rejects_non_numbers(self, value: Any) -> None:
        with pytest.raises(ValueError, match="pulp_density_tm3"):
            solids_pct_from_pulp_density(pulp_density_tm3=value, solids_density_tm3=2.7)
