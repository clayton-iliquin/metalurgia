"""Slurry conversions (``solids_to_density`` / ``density_to_solids``), one class per layer.

These are the H0 example tests of each layer (ROADMAP 6.1). They target the v0.1 slurry
functions because ``Stream`` does not exist yet; in H1 the slurry properties move to
``metalurgia.core`` and these tests move with them. The ``docs`` layer of this module is
the doctest in each function's docstring (collected by ``--doctest-modules``).
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from metalurgia.conversions import density_to_solids, solids_to_density

# Specific gravities of real ores and minerals: from light coal/silicates to galena.
specific_gravities = st.floats(min_value=1.05, max_value=7.6, allow_nan=False)
percent_solids = st.floats(min_value=0.0, max_value=100.0, allow_nan=False)


@pytest.mark.invariants
class TestInvariants:
    @given(sg=specific_gravities, pct=percent_solids)
    def test_round_trip_solids_density_solids(self, sg: float, pct: float) -> None:
        density = solids_to_density(sg, pct)
        assert density_to_solids(sg, density) == pytest.approx(pct, abs=1e-9)

    @given(sg=specific_gravities, pct=percent_solids)
    def test_pulp_density_between_water_and_solids(self, sg: float, pct: float) -> None:
        # A mixture of water (1 t/m³) and solids (sg t/m³) cannot be lighter than water
        # nor heavier than the dry solids.
        density = solids_to_density(sg, pct)
        assert 1.0 - 1e-12 <= density <= sg + 1e-12

    @given(sg=specific_gravities, low=percent_solids, high=percent_solids)
    def test_density_increases_with_solids(self, sg: float, low: float, high: float) -> None:
        low, high = sorted((low, high))
        assert solids_to_density(sg, low) <= solids_to_density(sg, high) + 1e-12


@pytest.mark.reference
class TestReference:
    """Definition-based check, NOT a literature reference.

    No published worked example could be verified when this test was written (the
    candidate, Wills & Finch (2016) chapter 3 density-can example, is pending
    verification; see docs/references.md, WILLS2016). The expected values are built
    from the definitions of pulp density (total mass / total volume) and percent solids
    (solids mass / pulp mass) in exact rational arithmetic, independently of the
    harmonic-mean formula used by the functions. The case is deliberately different
    from the Moly-Cop base case used by TestOracle. To be replaced by a published worked
    example in H1.
    """

    # 1000 t of dry solids of specific gravity 3.2 mixed with 600 m³ (= 600 t) of water.
    SOLIDS_T = Fraction(1000)
    WATER_T = Fraction(600)
    SG = Fraction(32, 10)

    def _expected(self) -> tuple[float, float]:
        pulp_t = self.SOLIDS_T + self.WATER_T
        pulp_m3 = self.SOLIDS_T / self.SG + self.WATER_T
        return float(pulp_t / pulp_m3), float(100 * self.SOLIDS_T / pulp_t)

    def test_density_from_definition(self) -> None:
        density, pct = self._expected()  # 1600/912.5 = 1.75342... t/m³ at 62.5 % solids
        assert solids_to_density(float(self.SG), pct) == pytest.approx(density, rel=1e-12)

    def test_solids_from_definition(self) -> None:
        density, pct = self._expected()
        assert density_to_solids(float(self.SG), density) == pytest.approx(pct, rel=1e-12)


@pytest.mark.oracle(tool="molycop", model_id="conversions.slurry")
class TestOracle:
    """Moly-Cop Tools 3.0 ``Utilities_Slurries.xlsx``, sheet *Intensive Properties*."""

    def test_solids_pct_given_pulp_density(self, oracle_case: dict[str, Any]) -> None:
        inputs, expected = oracle_case["inputs"], oracle_case["expected"]
        result = density_to_solids(inputs["solids_density_tm3"], inputs["pulp_density_tm3"])
        assert result == pytest.approx(
            expected["solids_pct_given_pulp_density"], rel=oracle_case["tolerances"]["rel"]
        )

    def test_pulp_density_given_solids_pct(self, oracle_case: dict[str, Any]) -> None:
        inputs, expected = oracle_case["inputs"], oracle_case["expected"]
        result = solids_to_density(inputs["solids_density_tm3"], inputs["solids_pct"])
        assert result == pytest.approx(
            expected["pulp_density_tm3_given_solids_pct"], rel=oracle_case["tolerances"]["rel"]
        )


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize("sg", [0.0, -2.7])
    def test_solids_to_density_rejects_non_positive_sg(self, sg: float) -> None:
        with pytest.raises(ValueError, match="specific_gravity"):
            solids_to_density(sg, 50.0)

    @pytest.mark.parametrize("pct", [-0.1, 100.1])
    def test_solids_to_density_rejects_percent_outside_0_100(self, pct: float) -> None:
        with pytest.raises(ValueError, match="percent_solids"):
            solids_to_density(2.7, pct)

    @pytest.mark.parametrize("sg", [1.0, 0.5])
    def test_density_to_solids_rejects_sg_not_above_water(self, sg: float) -> None:
        # With sg <= 1 the solids are not denser than water: the inversion is undefined.
        with pytest.raises(ValueError, match="specific_gravity"):
            density_to_solids(sg, 1.2)

    @pytest.mark.parametrize("density", [0.0, -1.0])
    def test_density_to_solids_rejects_non_positive_density(self, density: float) -> None:
        with pytest.raises(ValueError, match="pulp_density"):
            density_to_solids(2.7, density)

    @pytest.mark.xfail(
        strict=True,
        reason="v0.1 gap: pulp_density outside [1, specific_gravity] is not rejected and "
        "yields percent solids outside [0, 100]; to be fixed when ported to core in H1",
    )
    @pytest.mark.parametrize("density", [0.9, 3.0])
    def test_density_to_solids_rejects_impossible_pulp_density(self, density: float) -> None:
        with pytest.raises(ValueError, match="pulp_density"):
            density_to_solids(2.7, density)
