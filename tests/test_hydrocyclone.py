"""Tests para el módulo de hidrociclón."""

import pytest

from metalurgia.hydrocyclone import circulating_load, hydrocyclone_balance


# The v0.1 function is deprecated (record 024); these legacy tests still cover it.
@pytest.mark.filterwarnings("ignore:metalurgia.circulating_load is deprecated:DeprecationWarning")
class TestCirculatingLoad:
    def test_typical_values(self):
        # OF=40%, UF=76%, Feed=55%
        cc = circulating_load(40, 76, 55)
        assert cc > 0

    def test_equal_feed_and_overflow(self):
        # Si OF == Feed, cc = 0
        cc = circulating_load(50, 76, 50)
        assert cc == pytest.approx(0.0)


class TestHydrocycloneBalance:
    def test_mass_conservation(self):
        """El mineral del feed debe ser igual a OF + UF."""
        result = hydrocyclone_balance(
            feed_tph=100,
            specific_gravity=2.7,
            sol_feed=55,
            sol_underflow=76,
            sol_overflow=40,
        )
        assert result.feed.ore_tph == pytest.approx(
            result.overflow.ore_tph + result.underflow.ore_tph, rel=1e-6
        )

    def test_water_conservation(self):
        result = hydrocyclone_balance(
            feed_tph=100,
            specific_gravity=2.7,
            sol_feed=55,
            sol_underflow=76,
            sol_overflow=40,
        )
        assert result.feed.water_m3h == pytest.approx(
            result.overflow.water_m3h + result.underflow.water_m3h, rel=1e-6
        )

    def test_rejects_positional_args(self):
        # Solo feed_tph puede ser posicional: los % de sólidos transpuestos
        # darían un balance plausible pero incorrecto.
        with pytest.raises(TypeError):
            hydrocyclone_balance(100, 2.7, 55, 76, 40)

    def test_invalid_feed_tph(self):
        with pytest.raises(ValueError, match="feed_tph"):
            hydrocyclone_balance(
                0,
                specific_gravity=2.7,
                sol_feed=55,
                sol_underflow=76,
                sol_overflow=40,
            )

    def test_invalid_specific_gravity(self):
        with pytest.raises(ValueError, match="specific_gravity"):
            hydrocyclone_balance(
                100,
                specific_gravity=0,
                sol_feed=55,
                sol_underflow=76,
                sol_overflow=40,
            )

    def test_to_dataframe_shape(self):
        result = hydrocyclone_balance(
            feed_tph=100,
            specific_gravity=2.7,
            sol_feed=55,
            sol_underflow=76,
            sol_overflow=40,
        )
        df = result.to_dataframe()
        assert df.shape == (7, 3)
        assert list(df.columns) == ["Feed", "OverFlow", "UnderFlow"]
