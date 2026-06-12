"""Tests para el módulo de conversiones."""

import pytest

from metalurgia.conversions import density_to_solids, mill_charge_level, solids_to_density


class TestSolidsToDensity:
    def test_typical_values(self):
        # Con SG=2.7 y 65% sólidos, la densidad debe ser ~1.75
        density = solids_to_density(2.7, 65)
        assert 1.6 < density < 1.8

    def test_zero_solids_returns_water_density(self):
        assert solids_to_density(2.7, 0) == pytest.approx(1.0)

    def test_100_percent_solids(self):
        assert solids_to_density(2.7, 100) == pytest.approx(2.7)


class TestDensityToSolids:
    def test_roundtrip(self):
        """solids_to_density y density_to_solids deben ser inversas."""
        sg = 2.7
        for pct in [20, 40, 60, 80]:
            density = solids_to_density(sg, pct)
            recovered = density_to_solids(sg, density)
            assert recovered == pytest.approx(pct, rel=1e-6)

    def test_water_density_gives_zero_solids(self):
        assert density_to_solids(2.7, 1.0) == pytest.approx(0.0)


class TestMillChargeLevel:
    def test_known_value(self):
        # height/diameter = 0.5 => (1.13 - 1.26*0.5)*100 = 50.0
        assert mill_charge_level(1.0, 2.0) == pytest.approx(50.0)

    def test_full_mill(self):
        # height = 0 => (1.13 - 0)*100 = 113.0
        assert mill_charge_level(0.0, 2.0) == pytest.approx(113.0)
