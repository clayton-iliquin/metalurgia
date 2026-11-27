"""Tests para el modulo de cinetica de flotacion.

Los valores de referencia provienen de documentacion publicada:

- Ecuaciones de los modelos: Garcia-Zuniga (1935) de primer orden y
  Klimpel (1984) con distribucion rectangular de constantes, segun
  Physicochem. Probl. Miner. Process. 57(6), 2021, 80-94 (ecs. 2 y 3).
- Parametros ajustados publicados en la Tabla 5 del mismo articulo
  (flotacion de electrum): primer orden Rmax=81.98%, k=0.759 1/min;
  Klimpel Rmax=87.73%, k=1.725 1/min. Se usan en modo round-trip:
  datos exactos generados con esos parametros deben recuperarlos.
- Banco de celdas en serie (tanks-in-series): R = k*tau/(1+k*tau) para
  una celda perfectamente mezclada; con k*tau = 4, pasar de 1 a 4
  celdas en serie aumenta la recuperacion de 80% a 93.75% ("casi 15%",
  ScienceDirect Topics, Flotation Kinetics overview).
"""

import numpy as np
import pytest

from metalurgia.flotation import bank_recovery, fit_garcia_zuniga, fit_klimpel

# Deprecated in P3a (replacement metalurgia.calc.fit_first_order, catalog entry
# flotation.first_order), P3b (bank_recovery, replacement
# metalurgia.calc.bank_recovery_pct, catalog entry flotation.bank) and P3c (fit_klimpel,
# replacement metalurgia.calc.fit_klimpel, catalog entry flotation.klimpel).
pytestmark = pytest.mark.filterwarnings(
    r"ignore:metalurgia\.fit_garcia_zuniga is deprecated:DeprecationWarning",
    r"ignore:metalurgia\.fit_klimpel is deprecated:DeprecationWarning",
    r"ignore:metalurgia\.bank_recovery is deprecated:DeprecationWarning",
)

# Tiempos acumulados tipicos de un ensayo batch (min)
TIMES = [0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 15.0]


def _gz_curve(r_max, k, times):
    t = np.array(times)
    return (r_max * (1.0 - np.exp(-k * t))).tolist()


def _klimpel_curve(r_max, k, times):
    t = np.array(times)
    return (r_max * (1.0 - (1.0 - np.exp(-k * t)) / (k * t))).tolist()


class TestFitGarciaZuniga:
    def test_published_parameters_round_trip(self):
        # PPMP 57(6) 2021, Tabla 5 (primer orden): Rmax=81.98, k=0.759.
        # Datos exactos del modelo con esos parametros deben recuperarlos.
        recoveries = _gz_curve(81.98, 0.759, TIMES)
        result = fit_garcia_zuniga(TIMES, recoveries)
        assert result.r_max == pytest.approx(81.98, rel=1e-3)
        assert result.k == pytest.approx(0.759, rel=1e-3)
        assert result.r_squared == pytest.approx(1.0, abs=1e-6)

    def test_63_2_percent_property(self):
        # Propiedad clasica de primer orden: en t = 1/k la recuperacion
        # es Rmax*(1 - 1/e) = 63.2% de Rmax.
        recoveries = _gz_curve(90.0, 1.5, TIMES)
        result = fit_garcia_zuniga(TIMES, recoveries)
        assert result.recovery_at(1.0 / result.k) == pytest.approx(
            result.r_max * (1.0 - np.exp(-1.0)), rel=1e-9
        )

    def test_r_max_clamped_to_100(self):
        # Datos de tiempos cortos cuya extrapolacion sugiere Rmax > 100:
        # el ajuste debe respetar el limite fisico de 100%.
        times = [0.5, 1.0, 1.5, 2.0]
        recoveries = _gz_curve(110.0, 0.3, times)  # todas < 50%
        recoveries = [min(r, 100.0) for r in recoveries]
        result = fit_garcia_zuniga(times, recoveries)
        assert result.r_max <= 100.0

    def test_model_name(self):
        recoveries = _gz_curve(80.0, 1.0, TIMES)
        result = fit_garcia_zuniga(TIMES, recoveries)
        assert "Garcia-Zuniga" in result.model

    def test_invalid_inputs(self):
        with pytest.raises(ValueError, match="At least 3"):
            fit_garcia_zuniga([1, 2], [10, 20])
        with pytest.raises(ValueError, match="same length"):
            fit_garcia_zuniga([1, 2, 3], [10, 20])
        with pytest.raises(ValueError, match="positive"):
            fit_garcia_zuniga([0, 1, 2], [0, 10, 20])
        with pytest.raises(ValueError, match="strictly increasing"):
            fit_garcia_zuniga([1, 3, 2], [10, 20, 30])
        with pytest.raises(ValueError, match="between 0 and 100"):
            fit_garcia_zuniga([1, 2, 3], [10, 20, 130])


class TestFitKlimpel:
    def test_published_parameters_round_trip(self):
        # PPMP 57(6) 2021, Tabla 5 (Klimpel): Rmax=87.73, k=1.725.
        recoveries = _klimpel_curve(87.73, 1.725, TIMES)
        result = fit_klimpel(TIMES, recoveries)
        assert result.r_max == pytest.approx(87.73, rel=1e-3)
        assert result.k == pytest.approx(1.725, rel=1e-3)
        assert result.r_squared == pytest.approx(1.0, abs=1e-6)

    def test_hand_computed_model_value(self):
        # R(2) = 87.73 * (1 - (1 - e^(-3.45)) / 3.45) con k=1.725
        kt = 1.725 * 2.0
        expected = 87.73 * (1.0 - (1.0 - np.exp(-kt)) / kt)
        recoveries = _klimpel_curve(87.73, 1.725, TIMES)
        result = fit_klimpel(TIMES, recoveries)
        assert result.recovery_at(2.0) == pytest.approx(expected, rel=1e-3)

    def test_klimpel_approaches_r_max(self):
        # A tiempo prolongado la recuperacion tiende a Rmax
        recoveries = _klimpel_curve(85.0, 2.0, TIMES)
        result = fit_klimpel(TIMES, recoveries)
        assert result.recovery_at(1000.0) == pytest.approx(result.r_max, rel=0.01)

    def test_model_name(self):
        recoveries = _klimpel_curve(85.0, 2.0, TIMES)
        result = fit_klimpel(TIMES, recoveries)
        assert result.model == "Klimpel"


class TestKineticsResult:
    def test_recovery_at_zero_is_zero(self):
        recoveries = _gz_curve(80.0, 1.0, TIMES)
        gz = fit_garcia_zuniga(TIMES, recoveries)
        assert gz.recovery_at(0.0) == 0.0
        kl = fit_klimpel(TIMES, _klimpel_curve(80.0, 1.0, TIMES))
        assert kl.recovery_at(0.0) == 0.0

    def test_recovery_monotonically_increasing(self):
        recoveries = _gz_curve(80.0, 1.0, TIMES)
        result = fit_garcia_zuniga(TIMES, recoveries)
        values = [result.recovery_at(t) for t in (0.5, 1, 2, 5, 10, 30)]
        assert values == sorted(values)

    def test_negative_time_raises(self):
        result = fit_garcia_zuniga(TIMES, _gz_curve(80.0, 1.0, TIMES))
        with pytest.raises(ValueError, match="time"):
            result.recovery_at(-1.0)

    def test_to_dataframe(self):
        result = fit_garcia_zuniga(TIMES, _gz_curve(80.0, 1.0, TIMES))
        df = result.to_dataframe()
        assert list(df.columns) == ["Time (min)", "% Recovery (fitted)"]
        assert df.shape == (len(TIMES), 2)


class TestBankRecovery:
    def test_documented_single_cell(self):
        # Celda unica perfectamente mezclada: R = k*tau/(1+k*tau).
        # Con k*tau = 4: R = 4/5 = 80%.
        assert bank_recovery(k=1.0, residence_time=4.0) == pytest.approx(80.0)

    def test_documented_four_cells_in_series(self):
        # Ejemplo documentado: con k*tau = 4, pasar de 1 a 4 celdas en
        # serie eleva la recuperacion a 1 - (1+1)^-4 = 93.75%
        # (un aumento de "casi 15%").
        r4 = bank_recovery(k=1.0, residence_time=4.0, n_cells=4)
        assert r4 == pytest.approx(93.75)
        r1 = bank_recovery(k=1.0, residence_time=4.0, n_cells=1)
        assert r4 - r1 == pytest.approx(13.75)

    def test_plug_flow_limit(self):
        # Con N -> infinito el banco tiende al limite de flujo piston:
        # R = 1 - exp(-k*tau) = 98.17% para k*tau = 4
        r = bank_recovery(k=1.0, residence_time=4.0, n_cells=1000)
        assert r == pytest.approx(100.0 * (1.0 - np.exp(-4.0)), abs=0.05)

    def test_monotonic_in_cells(self):
        recs = [bank_recovery(0.8, 5.0, n) for n in (1, 2, 4, 8)]
        assert recs == sorted(recs)

    def test_invalid_inputs(self):
        with pytest.raises(ValueError, match="k must be"):
            bank_recovery(0, 4.0)
        with pytest.raises(ValueError, match="residence_time"):
            bank_recovery(1.0, 0)
        with pytest.raises(ValueError, match="n_cells"):
            bank_recovery(1.0, 4.0, 0)


class TestIntegration:
    def test_lab_kinetics_to_plant_bank(self):
        """Flujo tipico: ajustar k del ensayo batch -> dimensionar banco."""
        recoveries = _gz_curve(88.0, 1.2, TIMES)
        lab = fit_garcia_zuniga(TIMES, recoveries)
        # Con la k de laboratorio, recuperacion de un banco de 6 celdas
        # y 10 min de residencia total (sin factor de escalamiento)
        plant = bank_recovery(lab.k, residence_time=10.0, n_cells=6)
        assert 0 < plant < 100
        assert plant > bank_recovery(lab.k, residence_time=10.0, n_cells=1)
