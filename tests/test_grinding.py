"""Tests para los módulos de molienda."""

import pytest

from metalurgia.grinding import (
    direct_circuit_balance,
    reverse_circuit_balance,
    sag_circuit_balance,
)


class TestDirectCircuit:
    def test_ore_conservation(self):
        """El mineral en el overflow debe ser igual a la alimentación fresca seca."""
        result = direct_circuit_balance(
            fresh_feed=100, moisture=5, specific_gravity=2.7,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        ff_ore = result.streams["Fresh Feed"].ore_tph
        of_ore = result.streams["Cyclone Overflow"].ore_tph
        assert ff_ore == pytest.approx(of_ore, rel=1e-6)

    def test_stream_count(self):
        result = direct_circuit_balance(
            fresh_feed=100, moisture=5, specific_gravity=2.7,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        assert len(result.streams) == 8

    def test_circulating_load_positive(self):
        result = direct_circuit_balance(
            fresh_feed=100, moisture=5, specific_gravity=2.7,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        assert result.circulating_load > 0

    def test_to_dataframe(self):
        result = direct_circuit_balance(
            fresh_feed=100, moisture=5, specific_gravity=2.7,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        df = result.to_dataframe()
        assert df.shape == (7, 8)


class TestReverseCircuit:
    def test_ore_conservation(self):
        result = reverse_circuit_balance(
            fresh_feed=100, moisture=5, specific_gravity=2.7,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        ff_ore = result.streams["Fresh Feed"].ore_tph
        of_ore = result.streams["Cyclone Overflow"].ore_tph
        assert ff_ore == pytest.approx(of_ore, rel=1e-6)

    def test_mill_feed_equals_underflow(self):
        """En circuito inverso, la alimentación del molino = underflow."""
        result = reverse_circuit_balance(
            fresh_feed=100, moisture=5, specific_gravity=2.7,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        mf = result.streams["Mill Feed"]
        uf = result.streams["Cyclone Underflow"]
        assert mf.ore_tph == pytest.approx(uf.ore_tph, rel=1e-6)


class TestSagCircuit:
    def test_stream_count(self):
        result = sag_circuit_balance(
            fresh_charge=100, moisture=5, specific_gravity=2.7,
            sag_solid_discharge=70, cc_pebbles=10, moisture_pebbles=5,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        # 12 streams: Fresh Feed, Water to SAG, SAG Disch., Over Trommel,
        # Under Trommel, Mill Feed, Water to Mill, Mill Discharge,
        # Water to Discharge, Cyclone Feed, Cyclone Underflow, Cyclone Overflow
        assert len(result.streams) == 12

    def test_ore_conservation(self):
        result = sag_circuit_balance(
            fresh_charge=100, moisture=5, specific_gravity=2.7,
            sag_solid_discharge=70, cc_pebbles=10, moisture_pebbles=5,
            sol_overflow=40, sol_underflow=76, sol_feed=55, sol_discharge=75,
        )
        ff_ore = result.streams["Fresh Feed"].ore_tph
        of_ore = result.streams["Cyclone Overflow"].ore_tph
        assert ff_ore == pytest.approx(of_ore, rel=1e-6)
