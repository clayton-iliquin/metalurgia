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
    """Definition-based check, NOT a published worked example.

    No published worked example could be verified for H1. The candidate, Wills & Finch
    (2016), Example 3.5 (two slurry streams given by volumetric flow and % solids), was
    only found paraphrased in a secondary web source without the book's printed answer,
    so it is not used (see docs/references.md, WILLS2016, pending verification). The
    expected values are built from the definitions of pulp density (total mass / total
    volume), percent solids (solids mass / pulp mass), volume percent (solids volume /
    pulp volume) and concentration (solids mass / pulp volume), in exact rational
    arithmetic, independently of the harmonic-mean formulas of the module.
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
