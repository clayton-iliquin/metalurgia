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
            fresh_feed=100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        ff_ore = result.streams["Fresh Feed"].ore_tph
        of_ore = result.streams["Cyclone Overflow"].ore_tph
        assert ff_ore == pytest.approx(of_ore, rel=1e-6)

    def test_stream_count(self):
        result = direct_circuit_balance(
            fresh_feed=100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        assert len(result.streams) == 8

    def test_circulating_load_positive(self):
        result = direct_circuit_balance(
            fresh_feed=100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        assert result.circulating_load > 0

    def test_to_dataframe(self):
        result = direct_circuit_balance(
            fresh_feed=100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        df = result.to_dataframe()
        assert df.shape == (7, 8)


class TestReverseCircuit:
    def test_ore_conservation(self):
        result = reverse_circuit_balance(
            fresh_feed=100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        ff_ore = result.streams["Fresh Feed"].ore_tph
        of_ore = result.streams["Cyclone Overflow"].ore_tph
        assert ff_ore == pytest.approx(of_ore, rel=1e-6)

    def test_mill_feed_equals_underflow(self):
        """En circuito inverso, la alimentación del molino = underflow."""
        result = reverse_circuit_balance(
            fresh_feed=100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        mf = result.streams["Mill Feed"]
        uf = result.streams["Cyclone Underflow"]
        assert mf.ore_tph == pytest.approx(uf.ore_tph, rel=1e-6)


def _direct(**overrides):
    kwargs = dict(
        fresh_feed=100,
        moisture=5,
        specific_gravity=2.7,
        sol_overflow=40,
        sol_underflow=76,
        sol_feed=55,
        sol_discharge=75,
    )
    kwargs.update(overrides)
    return direct_circuit_balance(**kwargs)


def _sag(**overrides):
    kwargs = dict(
        fresh_charge=100,
        moisture=5,
        specific_gravity=2.7,
        sag_solid_discharge=70,
        cc_pebbles=10,
        moisture_pebbles=5,
        sol_overflow=40,
        sol_underflow=76,
        sol_feed=55,
        sol_discharge=75,
    )
    kwargs.update(overrides)
    return sag_circuit_balance(**kwargs)


class TestKeywordOnlyArguments:
    """Las funciones de balance rechazan argumentos posicionales (excepto el primero):
    los % de sólidos son fáciles de transponer y un par intercambiado daría
    un balance plausible pero incorrecto."""

    def test_direct_rejects_positional(self):
        with pytest.raises(TypeError):
            direct_circuit_balance(100, 5, 2.7, 40, 76, 55, 75)

    def test_reverse_rejects_positional(self):
        with pytest.raises(TypeError):
            reverse_circuit_balance(100, 5, 2.7, 40, 76, 55, 75)

    def test_sag_rejects_positional(self):
        with pytest.raises(TypeError):
            sag_circuit_balance(100, 5, 2.7, 70, 10, 5, 40, 76, 55, 75)

    def test_first_argument_may_be_positional(self):
        result = direct_circuit_balance(
            100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        assert result.circulating_load > 0


class TestInputValidation:
    def test_negative_fresh_feed(self):
        with pytest.raises(ValueError, match="fresh_feed"):
            _direct(fresh_feed=-10)

    def test_moisture_out_of_range(self):
        with pytest.raises(ValueError, match="moisture"):
            _direct(moisture=100)
        with pytest.raises(ValueError, match="moisture"):
            _direct(moisture=-1)

    def test_negative_specific_gravity(self):
        with pytest.raises(ValueError, match="specific_gravity"):
            _direct(specific_gravity=0)

    def test_sol_discharge_out_of_range(self):
        with pytest.raises(ValueError, match="sol_discharge"):
            _direct(sol_discharge=0)
        with pytest.raises(ValueError, match="sol_discharge"):
            _direct(sol_discharge=101)

    def test_sag_invalid_pebbles(self):
        with pytest.raises(ValueError, match="cc_pebbles"):
            _sag(cc_pebbles=-1)
        with pytest.raises(ValueError, match="moisture_pebbles"):
            _sag(moisture_pebbles=100)
        with pytest.raises(ValueError, match="sag_solid_discharge"):
            _sag(sag_solid_discharge=0)
        with pytest.raises(ValueError, match="fresh_charge"):
            _sag(fresh_charge=0)


class TestWaterConsistency:
    """% de sólidos físicamente inconsistentes deben lanzar ValueError,
    no producir flujos de agua negativos en silencio."""

    def test_discharge_drier_than_mill_feed(self):
        # sol_discharge=90 exige QUITAR agua del molino (imposible)
        with pytest.raises(ValueError, match="Water to Mill"):
            _direct(sol_discharge=90)

    def test_discharge_more_dilute_than_cyclone_feed(self):
        # sol_discharge=40 (muy diluida) exige agua negativa hacia el ciclón
        with pytest.raises(ValueError, match="Water to Discharge"):
            _direct(sol_discharge=40)

    def test_sag_pebbles_wetter_than_sag_discharge(self):
        # Pebbles muy húmedos y descarga SAG muy seca: agua bajo trommel < 0
        with pytest.raises(ValueError, match="Under Trommel"):
            _sag(sag_solid_discharge=99, cc_pebbles=100, moisture_pebbles=50)


class TestWaterClosure:
    """El agua que entra al circuito (alimentación + adiciones) debe ser
    igual al agua que sale (overflow del ciclón). Un balance que no cierra
    en agua está físicamente mal aunque conserve el mineral."""

    def test_direct_circuit_water_closes(self):
        result = _direct()
        s = result.streams
        water_in = (
            s["Fresh Feed"].water_m3h
            + s["Water to Mill"].water_m3h
            + s["Water to Discharge"].water_m3h
        )
        assert water_in == pytest.approx(s["Cyclone Overflow"].water_m3h, rel=1e-9)

    def test_reverse_circuit_water_closes(self):
        result = reverse_circuit_balance(
            100,
            moisture=5,
            specific_gravity=2.7,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        s = result.streams
        water_in = (
            s["Fresh Feed"].water_m3h
            + s["Water to Mill"].water_m3h
            + s["Water to Discharge"].water_m3h
        )
        assert water_in == pytest.approx(s["Cyclone Overflow"].water_m3h, rel=1e-9)

    def test_sag_circuit_water_closes(self):
        # Los pebbles son recirculación interna (entran y salen del trommel),
        # así que no cuentan ni como entrada ni como salida del sistema.
        result = _sag()
        s = result.streams
        water_in = (
            s["Fresh Feed"].water_m3h
            + s["Water to SAG"].water_m3h
            + s["Water to Mill"].water_m3h
            + s["Water to Discharge"].water_m3h
        )
        assert water_in == pytest.approx(s["Cyclone Overflow"].water_m3h, rel=1e-9)

    def test_cyclone_feed_reproduces_input_solids(self):
        """El % de sólidos implícito del feed al ciclón (mineral/pulpa) debe
        reproducir el sol_feed de entrada: verifica que el método de
        dilución para la carga circulante es autoconsistente."""
        for result in (_direct(), _sag()):
            cf = result.streams["Cyclone Feed"]
            implied = cf.ore_tph / cf.slurry_tph * 100
            assert implied == pytest.approx(55.0, rel=1e-9)


class TestSagCircuit:
    def test_stream_count(self):
        result = sag_circuit_balance(
            fresh_charge=100,
            moisture=5,
            specific_gravity=2.7,
            sag_solid_discharge=70,
            cc_pebbles=10,
            moisture_pebbles=5,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        # 12 streams: Fresh Feed, Water to SAG, SAG Disch., Over Trommel,
        # Under Trommel, Mill Feed, Water to Mill, Mill Discharge,
        # Water to Discharge, Cyclone Feed, Cyclone Underflow, Cyclone Overflow
        assert len(result.streams) == 12

    def test_ore_conservation(self):
        result = sag_circuit_balance(
            fresh_charge=100,
            moisture=5,
            specific_gravity=2.7,
            sag_solid_discharge=70,
            cc_pebbles=10,
            moisture_pebbles=5,
            sol_overflow=40,
            sol_underflow=76,
            sol_feed=55,
            sol_discharge=75,
        )
        ff_ore = result.streams["Fresh Feed"].ore_tph
        of_ore = result.streams["Cyclone Overflow"].ore_tph
        assert ff_ore == pytest.approx(of_ore, rel=1e-6)
