"""Tests para el modulo de conminucion (Bond / potencia de molinos).

Los valores de referencia provienen de documentacion industrial publicada:

- GMG, "Determining the Bond Efficiency of Industrial Grinding Circuits"
  (rev. 2021): ejemplos de calculo de la seccion 4.2 (circuito generico,
  rod-ball y SAG-ball) y reportes de ensayo reales de los Anexos B y C.
- Velocidad critica Nc = 42.3/sqrt(D - d): formula y ejemplo resuelto
  publicados (911metallurgist / myengineeringtools).
- Potencia Bond / Rowland-Kjos por tonelada de medios de molienda:
  Wills' Mineral Processing Technology y AMIT 135 (U. Alaska Fairbanks).
"""

import pytest

from metalurgia.comminution import (
    ball_mill_power_per_tonne_balls,
    bond_ball_mill_work_index,
    bond_mill_power,
    bond_rod_mill_work_index,
    bond_specific_energy,
    mill_critical_speed,
    operating_work_index,
    rod_mill_power_per_tonne_rods,
    specific_energy_from_power,
    wi_efficiency_ratio,
)

# Deprecated in P2a (replacements in metalurgia.calc, catalog entry comminution.bond) and
# in P2b (bond_ball_mill_work_index, catalog entry comminution.bond_test) and in P2c
# (mill_critical_speed, catalog entry comminution.critical_speed).
pytestmark = pytest.mark.filterwarnings(
    r"ignore:metalurgia\.(bond_specific_energy|bond_mill_power|specific_energy_from_power"
    r"|operating_work_index|wi_efficiency_ratio|bond_ball_mill_work_index|mill_critical_speed)"
    r" is deprecated"
    r":DeprecationWarning"
)


class TestBondSpecificEnergy:
    """GMG seccion 4.2: cada W parcial del circuito estandar de Bond."""

    def test_gmg_generic_circuit_rod_stage(self):
        # W2 = 16.1 * (10/sqrt(1000) - 10/sqrt(2500)) = 1.87 kWh/t
        assert bond_specific_energy(16.1, 2500, 1000) == pytest.approx(1.87, abs=0.005)

    def test_gmg_generic_circuit_ball_stage(self):
        # W3 = 16.1 * (10/sqrt(212) - 10/sqrt(1000)) = 5.97 kWh/t
        assert bond_specific_energy(16.1, 1000, 212) == pytest.approx(5.97, abs=0.005)

    def test_gmg_rod_ball_circuit_stages(self):
        # W1 (chancado) = 9.8 * (10/sqrt(16000) - 10/sqrt(19300)) = 0.07
        # W2 (molino de barras) = 9.5 * (10/sqrt(1000) - 10/sqrt(16000)) = 2.25
        # W3 (molino de bolas) = 9.8 * (10/sqrt(155) - 10/sqrt(1000)) = 4.77
        assert bond_specific_energy(9.8, 19300, 16000) == pytest.approx(0.07, abs=0.005)
        assert bond_specific_energy(9.5, 16000, 1000) == pytest.approx(2.25, abs=0.005)
        assert bond_specific_energy(9.8, 1000, 155) == pytest.approx(4.77, abs=0.005)

    def test_gmg_sag_ball_circuit_stages(self):
        # W1 = 16.0 * (10/sqrt(16000) - 10/sqrt(165000)) = 0.9
        # W2 = 14.5 * (10/sqrt(1000) - 10/sqrt(16000)) = 3.4
        # W3 = 13.8 * (10/sqrt(125) - 10/sqrt(1000)) = 8.0
        assert bond_specific_energy(16.0, 165000, 16000) == pytest.approx(0.9, abs=0.05)
        assert bond_specific_energy(14.5, 16000, 1000) == pytest.approx(3.4, abs=0.05)
        assert bond_specific_energy(13.8, 1000, 125) == pytest.approx(8.0, abs=0.05)

    def test_invalid_inputs(self):
        with pytest.raises(ValueError, match="work_index"):
            bond_specific_energy(0, 2500, 212)
        with pytest.raises(ValueError, match="p80"):
            bond_specific_energy(16.1, 2500, 0)
        with pytest.raises(ValueError, match="greater than p80"):
            bond_specific_energy(16.1, 212, 2500)


class TestBondMillPower:
    def test_gmg_generic_circuit_inverse(self):
        # El circuito generico GMG consume 3,150 kW para 450 t/h con
        # Wio = 14.4 kWh/t entre F80=2500 y P80=212. Con ese Wi, la
        # potencia Bond debe recuperar ~3,150 kW.
        power = bond_mill_power(14.4, 2500, 212, 450)
        assert power == pytest.approx(3150, rel=0.005)

    def test_power_equals_energy_times_tonnage(self):
        w = bond_specific_energy(12.0, 2000, 150)
        assert bond_mill_power(12.0, 2000, 150, 300) == pytest.approx(w * 300)

    def test_invalid_throughput(self):
        with pytest.raises(ValueError, match="throughput"):
            bond_mill_power(12.0, 2000, 150, 0)


class TestSpecificEnergyFromPower:
    def test_gmg_equation_1(self):
        # GMG 4.2.1: W = 3,150 kW / 450 t/h = 7.0 kWh/t
        assert specific_energy_from_power(3150, 450) == pytest.approx(7.0)

    def test_invalid(self):
        with pytest.raises(ValueError, match="power_kw"):
            specific_energy_from_power(0, 450)
        with pytest.raises(ValueError, match="throughput"):
            specific_energy_from_power(3150, 0)


class TestOperatingWorkIndex:
    def test_gmg_generic_circuit(self):
        # GMG 4.2.1: WioACT = 7.0 / (10/sqrt(212) - 10/sqrt(2500)) = 14.4
        wio = operating_work_index(3150, 450, 2500, 212)
        assert wio == pytest.approx(14.4, abs=0.05)

    def test_gmg_rod_ball_circuit(self):
        # GMG 4.2.2 (1): W = 8.56 kWh/t, F80=19,300, P80=155 -> Wio = 11.7
        wio = operating_work_index(856, 100, 19300, 155)
        assert wio == pytest.approx(11.7, abs=0.05)

    def test_gmg_sag_ball_circuit(self):
        # GMG 4.2.2 (2): W = 14.6 kWh/t, F80=165,000, P80=125 -> Wio = 16.8
        wio = operating_work_index(1460, 100, 165000, 125)
        assert wio == pytest.approx(16.8, abs=0.05)


class TestWiEfficiencyRatio:
    def test_gmg_rod_ball_circuit(self):
        # GMG 4.2.2 (1): WiSTD=9.70, WioACT=11.7 -> ratio = 0.83 (83%)
        assert wi_efficiency_ratio(9.70, 11.7) == pytest.approx(0.83, abs=0.005)

    def test_ratio_of_one_means_standard(self):
        assert wi_efficiency_ratio(14.4, 14.4) == pytest.approx(1.0)

    def test_invalid(self):
        with pytest.raises(ValueError, match="wi_standard"):
            wi_efficiency_ratio(0, 11.7)
        with pytest.raises(ValueError, match="wi_operating"):
            wi_efficiency_ratio(9.7, 0)


class TestBondBallMillWorkIndex:
    def test_gmg_annex_c_real_test_report(self):
        # GMG Anexo C (reporte de ensayo real): P100=106 um, gpr=1.825,
        # F80=2,946 um, P80=80 um -> WiBM = 11.0 kWh/t (base metrica)
        wi = bond_ball_mill_work_index(p100=106, gpr=1.825, f80=2946, p80=80)
        assert wi == pytest.approx(11.0, abs=0.05)

    def test_short_ton_basis(self):
        # El mismo reporte indica 10.0 kWh/sht: WiBM metrico / 1.1023
        wi = bond_ball_mill_work_index(p100=106, gpr=1.825, f80=2946, p80=80)
        assert wi / 1.1023 == pytest.approx(10.0, abs=0.05)

    def test_invalid(self):
        with pytest.raises(ValueError, match="p100"):
            bond_ball_mill_work_index(0, 1.825, 2946, 80)
        with pytest.raises(ValueError, match="gpr"):
            bond_ball_mill_work_index(106, 0, 2946, 80)
        with pytest.raises(ValueError, match="greater than p80"):
            bond_ball_mill_work_index(106, 1.825, 80, 2946)


class TestBondRodMillWorkIndex:
    def test_gmg_annex_b_real_test_report(self):
        # GMG Anexo B (reporte de ensayo real): P100=1,180 um, gpr=8.865,
        # F80=10,645 um, P80=906 um -> WiRM = 14.6 kWh/t (base metrica)
        wi = bond_rod_mill_work_index(p100=1180, gpr=8.865, f80=10645, p80=906)
        assert wi == pytest.approx(14.6, abs=0.05)

    def test_short_ton_basis(self):
        # El mismo reporte indica 13.2 kWh/sht
        wi = bond_rod_mill_work_index(p100=1180, gpr=8.865, f80=10645, p80=906)
        assert wi / 1.1023 == pytest.approx(13.2, abs=0.05)


class TestMillCriticalSpeed:
    def test_documented_example(self):
        # Ejemplo publicado: D=0.5 m, bolas d=0.04 m ->
        # Nc = 42.3/sqrt(0.46) ~= 62.4 rpm
        assert mill_critical_speed(0.5, 0.04) == pytest.approx(62.4, abs=0.1)

    def test_media_diameter_negligible(self):
        # La forma simplificada omite d: Nc = 42.3/sqrt(D)
        assert mill_critical_speed(4.0) == pytest.approx(42.3 / 2.0)

    def test_larger_mill_slower(self):
        assert mill_critical_speed(6.0) < mill_critical_speed(3.0)

    def test_invalid(self):
        with pytest.raises(ValueError, match="diameter"):
            mill_critical_speed(0)
        with pytest.raises(ValueError, match="media_diameter"):
            mill_critical_speed(0.5, -0.1)
        with pytest.raises(ValueError, match="smaller than"):
            mill_critical_speed(0.5, 0.5)


class TestBallMillPowerPerTonne:
    def test_hand_computed_value(self):
        # D=3.5 m, J=0.40, Cs=0.77:
        # 15.6 * 3.5^0.3 * 0.77 * (1 - 0.937*0.40) * (1 - 0.1/2^(9-7.7))
        d_term = 3.5**0.3
        speed_term = 1.0 - 0.1 / 2 ** (9.0 - 7.7)
        expected = 15.6 * d_term * 0.77 * (1.0 - 0.3748) * speed_term
        result = ball_mill_power_per_tonne_balls(3.5, 0.40, 0.77)
        assert result == pytest.approx(expected, rel=1e-9)

    def test_equivalent_rowland_kjos_form(self):
        # La forma Rowland-Kjos 4.879*D^0.3*(3.2-3J)*Cs*(...) es
        # algebraicamente equivalente (4.879*3.2 = 15.61; 3/3.2 = 0.9375)
        for j in (0.30, 0.35, 0.40, 0.45):
            for cs in (0.68, 0.72, 0.76):
                wills = ball_mill_power_per_tonne_balls(4.0, j, cs)
                rowland = 4.879 * 4.0**0.3 * (3.2 - 3 * j) * cs * (1 - 0.1 / 2 ** (9 - 10 * cs))
                assert wills == pytest.approx(rowland, rel=0.005)

    def test_power_increases_with_diameter(self):
        small = ball_mill_power_per_tonne_balls(3.0, 0.35, 0.72)
        large = ball_mill_power_per_tonne_balls(5.0, 0.35, 0.72)
        assert large > small

    def test_typical_range(self):
        # Para molinos industriales tipicos, la potencia especifica
        # ronda 9-13 kW por tonelada de bolas
        kw_t = ball_mill_power_per_tonne_balls(4.5, 0.35, 0.72)
        assert 8.0 < kw_t < 14.0

    def test_invalid(self):
        with pytest.raises(ValueError, match="charge_fraction"):
            ball_mill_power_per_tonne_balls(3.5, 1.2, 0.72)
        with pytest.raises(ValueError, match="fraction_critical"):
            ball_mill_power_per_tonne_balls(3.5, 0.35, 1.5)


class TestRodMillPowerPerTonne:
    def test_hand_computed_value(self):
        # AMIT 135 leccion 8: PM/MR = 1.752 * D^(1/3) * (6.3 - 5.4*J) * Cs
        # D=3.0 m, J=0.35, Cs=0.65
        expected = 1.752 * 3.0 ** (1 / 3) * (6.3 - 5.4 * 0.35) * 0.65
        result = rod_mill_power_per_tonne_rods(3.0, 0.35, 0.65)
        assert result == pytest.approx(expected, rel=1e-9)

    def test_power_increases_with_diameter(self):
        assert rod_mill_power_per_tonne_rods(4.0, 0.35, 0.65) > (
            rod_mill_power_per_tonne_rods(2.5, 0.35, 0.65)
        )

    def test_invalid(self):
        with pytest.raises(ValueError, match="diameter"):
            rod_mill_power_per_tonne_rods(0, 0.35, 0.65)


class TestIntegrationWithGranulometry:
    def test_f80_p80_from_curves_feed_bond_energy(self):
        """Flujo tipico: F80/P80 desde curvas granulometricas -> energia Bond."""
        from metalurgia import GranulometricCurve

        feed = GranulometricCurve(
            [9500, 4750, 2000, 850, 425, 212],
            [99.0, 95.0, 78.0, 55.0, 38.0, 22.0],
        )
        product = GranulometricCurve(
            [850, 425, 212, 106, 75, 53],
            [99.0, 92.0, 80.0, 55.0, 42.0, 30.0],
        )
        w = bond_specific_energy(12.0, feed.d80(), product.d80())
        assert w > 0
        # el producto es mas fino que la alimentacion
        assert product.d80() < feed.d80()
