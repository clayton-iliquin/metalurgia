"""Flotation bank recovery and bank volume (``metalurgia.calc.bank_recovery_pct`` and
``metalurgia.calc.bank_volume_m3``).

Cards ``flotation.bank`` and ``flotation.cell_volume``; also the v0.1 function the first
entry replaces.
"""

from __future__ import annotations

import json
import math
import warnings
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

import metalurgia
from metalurgia import catalog
from metalurgia.calc import (
    BANK_INFO,
    CELL_VOLUME_INFO,
    MODELS,
    CalcResult,
    bank_recovery_pct,
    bank_volume_m3,
    first_order_recovery_pct,
)

rate_constants = st.floats(min_value=0.02, max_value=5)
residence_times = st.floats(min_value=0.1, max_value=30)
cells = st.integers(min_value=1, max_value=20)
sds = st.floats(min_value=0, max_value=1)

EXAMPLE_12_2 = {
    "throughput_tph": 24000 / 24,
    "residence_time_min": 5 * 2.5,
    "gas_holdup_pct": 15.0,
    "solids_pct": 35.0,
    "solids_density_tm3": 3.0,
}
volume_kwargs = st.fixed_dictionaries(
    {
        "throughput_tph": st.floats(min_value=10, max_value=5000),
        "residence_time_min": st.floats(min_value=1, max_value=60),
        "gas_holdup_pct": st.floats(min_value=0, max_value=40),
        "solids_pct": st.floats(min_value=10, max_value=60),
        "solids_density_tm3": st.floats(min_value=1.5, max_value=7),
    }
)


def _check_derivatives(
    function: Callable[..., CalcResult], kwargs: dict[str, float], upper: dict[str, float]
) -> None:
    result = function(**kwargs)
    for name, derivative in result.derivatives.items():
        h = 1e-6 * max(abs(kwargs[name]), 1.0)
        up = {**kwargs, name: min(kwargs[name] + h, upper.get(name, math.inf))}
        down = {**kwargs, name: max(kwargs[name] - h, 0.0)}
        slope = (function(**up).value - function(**down).value) / (up[name] - down[name])
        assert derivative == pytest.approx(slope, rel=1e-5, abs=1e-7), name


# ------------------------------------------------------------------------------ reference
@pytest.mark.reference
class TestReference:
    def test_wills2016_table_12_6_fully_mixed(self) -> None:
        # WILLS2016 Table 12.6 (p. 307), fully mixed (Eq. 12.28, p. 298, which is
        # Eq. 12.46, p. 308, with N = 1): kA 1 and kB 0.1 1/min at 9 min give RA 0.90,
        # RB 0.47 and SE 0.43.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            a = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=9.0)
            b = bank_recovery_pct(rate_constant_per_min=0.1, residence_time_min=9.0)
        assert a.value / 100 == pytest.approx(0.90, abs=0.005)
        assert b.value / 100 == pytest.approx(0.47, abs=0.005)
        assert (a.value - b.value) / 100 == pytest.approx(0.43, abs=0.005)
        assert (a.model_id, a.quantity) == ("flotation.bank", "recovery_pct")
        assert a.validity.ok and a.sd == 0.0

    def test_wills2016_example_12_2(self) -> None:
        # WILLS2016 Example 12.2 (p. 324): 24,000 t/d at 35 % solids, solids density 3,
        # 5 min x 2.5 and 15 % gas holdup give P 2.19 m3/t and N Veff 537 m3; with seven
        # cells, Veff 77 m3.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            v = bank_volume_m3(**EXAMPLE_12_2)
        assert v.value == pytest.approx(537, abs=0.5)
        assert v.value / 7 == pytest.approx(77, abs=0.5)
        pulp = 1 / 3 + 100 / 35 - 1
        assert pulp == pytest.approx(2.19, abs=0.005)
        assert v.derivatives["residence_time_min"] * 60 == pytest.approx(
            1000 * pulp / 0.85, rel=1e-12
        )
        assert (v.model_id, v.quantity) == ("flotation.cell_volume", "bank_volume_m3")
        assert v.validity.ok and v.sd == 0.0


# ------------------------------------------------------------------------------ invariants
@pytest.mark.invariants
class TestBankInvariants:
    @given(k=rate_constants, t=residence_times, n=cells, s1=sds, s2=sds)
    def test_derivatives_and_sd(self, k: float, t: float, n: int, s1: float, s2: float) -> None:
        kwargs = {"rate_constant_per_min": k, "residence_time_min": t}

        def recovery(**values: float) -> CalcResult:
            return bank_recovery_pct(**values, n_cells=n)

        _check_derivatives(recovery, kwargs, {})
        r = bank_recovery_pct(
            **kwargs, n_cells=n, sd_rate_constant_per_min=s1 / 10, sd_residence_time_min=s2
        )
        assert list(r.derivatives) == ["rate_constant_per_min", "residence_time_min"]
        expected = math.fsum(
            (r.derivatives[name] * s) ** 2 for name, s in zip(r.derivatives, (s1 / 10, s2))
        )
        assert r.sd**2 == pytest.approx(expected, rel=1e-9)
        assert r.sd**2 == pytest.approx(math.fsum(r.variance_terms.values()), rel=1e-12)

    @given(k=rate_constants, t=residence_times, n=cells)
    def test_equal_cells_compose_eqs_12_28_and_12_45(self, k: float, t: float, n: int) -> None:
        # Eq. 12.46 is Eq. 12.45 with the cell recovery of Eq. 12.28 at tau = T / N.
        cell = k * (t / n) / (1 + k * (t / n))
        bank = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=t, n_cells=n)
        assert bank.value == pytest.approx(100 * (1 - (1 - cell) ** n), rel=1e-9, abs=1e-9)

    @given(k=rate_constants, t=residence_times, n=cells)
    def test_more_cells_recover_more_up_to_plug_flow(self, k: float, t: float, n: int) -> None:
        r = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=t, n_cells=n)
        more = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=t, n_cells=n + 1)
        plug = first_order_recovery_pct(time_min=t, rate_constant_per_min=k)
        assert 0.0 < r.value <= more.value <= plug.value + 1e-9
        many = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=t, n_cells=10**6)
        assert many.value == pytest.approx(plug.value, rel=1e-4, abs=1e-6)

    @given(k=rate_constants, t=residence_times, n=cells)
    def test_only_k_times_t_matters(self, k: float, t: float, n: int) -> None:
        a = bank_recovery_pct(rate_constant_per_min=2 * k, residence_time_min=t, n_cells=n)
        b = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=2 * t, n_cells=n)
        assert a.value == pytest.approx(b.value, rel=1e-12, abs=1e-12)

    def test_zero_time_and_known_values(self) -> None:
        zero = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=0.0, n_cells=3)
        assert zero.value == 0.0 and zero.derivatives["rate_constant_per_min"] == 0.0
        four = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0, n_cells=4)
        assert four.value == pytest.approx(93.75, rel=1e-12)
        assert bank_recovery_pct(
            rate_constant_per_min=1.0, residence_time_min=4.0, n_cells=np.int64(4)
        ).value == pytest.approx(93.75, rel=1e-12)

    @given(k=rate_constants, t=residence_times, n=cells, s=sds)
    def test_json_round_trip(self, k: float, t: float, n: int, s: float) -> None:
        r = bank_recovery_pct(
            rate_constant_per_min=k, residence_time_min=t, n_cells=n, sd_residence_time_min=s
        )
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r

    @given(k=rate_constants, t=residence_times, n=cells)
    def test_v01_function_gives_the_same_recovery(self, k: float, t: float, n: int) -> None:
        with pytest.warns(DeprecationWarning, match="metalurgia.calc.bank_recovery_pct"):
            legacy = metalurgia.bank_recovery(k, t, n)
        new = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=t, n_cells=n)
        assert new.value == pytest.approx(legacy, rel=1e-9, abs=1e-9)


@pytest.mark.invariants
class TestVolumeInvariants:
    @given(kwargs=volume_kwargs, s=sds)
    def test_derivatives_and_sd(self, kwargs: dict[str, float], s: float) -> None:
        _check_derivatives(bank_volume_m3, kwargs, {"solids_pct": 100.0})
        sd = {f"sd_{name}": s * (i + 1) / 10 for i, name in enumerate(kwargs)}
        r = bank_volume_m3(**kwargs, **sd)
        assert list(r.derivatives) == list(EXAMPLE_12_2)
        expected = math.fsum((r.derivatives[n] * sd[f"sd_{n}"]) ** 2 for n in r.derivatives)
        assert r.sd**2 == pytest.approx(expected, rel=1e-9)

    @given(kwargs=volume_kwargs)
    def test_proportional_to_throughput_and_time(self, kwargs: dict[str, float]) -> None:
        base = bank_volume_m3(**kwargs).value
        double_f = {**kwargs, "throughput_tph": 2 * kwargs["throughput_tph"]}
        double_t = {**kwargs, "residence_time_min": 2 * kwargs["residence_time_min"]}
        assert bank_volume_m3(**double_f).value == pytest.approx(2 * base, rel=1e-12)
        assert bank_volume_m3(**double_t).value == pytest.approx(2 * base, rel=1e-12)

    def test_pulp_of_unit_density_without_gas(self) -> None:
        # With no gas and solids of density 1 t/m3, P = 100 / Cw (m3 of pulp per t).
        v = bank_volume_m3(
            throughput_tph=60,
            residence_time_min=1,
            gas_holdup_pct=0,
            solids_pct=25,
            solids_density_tm3=1,
        )
        assert v.value == pytest.approx(4.0, rel=1e-12)

    @given(kwargs=volume_kwargs, s=sds)
    def test_json_round_trip(self, kwargs: dict[str, float], s: float) -> None:
        r = bank_volume_m3(**kwargs, sd_gas_holdup_pct=s)
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r


# ------------------------------------------------------------------------------- validity
@pytest.mark.validity
class TestValidity:
    def test_entries(self) -> None:
        assert MODELS["flotation.bank"] is BANK_INFO
        assert MODELS["flotation.cell_volume"] is CELL_VOLUME_INFO
        for info in (BANK_INFO, CELL_VOLUME_INFO):
            assert info.ranges == () and info.maturity == "N1"
            assert info.sources == ("WILLS2016", "NAPIER2014")
        assert BANK_INFO.api == ("metalurgia.calc.bank_recovery_pct",)
        assert CELL_VOLUME_INFO.api == ("metalurgia.calc.bank_volume_m3",)
        assert catalog.DEPRECATED["metalurgia.bank_recovery"] == (
            "metalurgia.calc.bank_recovery_pct"
        )

    @given(k=st.floats(min_value=1e-3, max_value=100), t=st.floats(min_value=0, max_value=1e3))
    def test_never_warns(self, k: float, t: float) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            r = bank_recovery_pct(rate_constant_per_min=k, residence_time_min=t, n_cells=5)
            v = bank_volume_m3(**{**EXAMPLE_12_2, "residence_time_min": t + 1})
        assert r.validity.ok and v.validity.ok

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"rate_constant_per_min": 0}, "rate_constant_per_min must be > 0"),
            ({"rate_constant_per_min": math.nan}, "rate_constant_per_min must be finite"),
            ({"residence_time_min": -1}, "residence_time_min must be >= 0"),
            ({"n_cells": 0}, "n_cells must be >= 1"),
            ({"n_cells": 2.0}, "n_cells must be an integer"),
            ({"n_cells": True}, "n_cells must be an integer"),
            ({"n_cells": "3"}, "n_cells must be an integer"),
            ({"sd_residence_time_min": -0.1}, "sd_residence_time_min must be >= 0"),
            ({"warn": 1}, "warn must be True or False"),
        ],
    )
    def test_impossible_bank_inputs_raise(self, kwargs: dict[str, Any], message: str) -> None:
        base: dict[str, Any] = {"rate_constant_per_min": 1.0, "residence_time_min": 4.0}
        with pytest.raises(ValueError, match=f"^{message}"):
            bank_recovery_pct(**{**base, **kwargs})

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"throughput_tph": 0}, "throughput_tph must be > 0"),
            ({"residence_time_min": 0}, "residence_time_min must be > 0"),
            ({"gas_holdup_pct": -1}, r"gas_holdup_pct must be in \[0, 100\)"),
            ({"gas_holdup_pct": 100}, r"gas_holdup_pct must be in \[0, 100\)"),
            ({"gas_holdup_pct": math.inf}, "gas_holdup_pct must be finite"),
            ({"solids_pct": 0}, r"solids_pct must be in \(0, 100\]"),
            ({"solids_pct": 100.5}, r"solids_pct must be in \(0, 100\]"),
            ({"solids_density_tm3": 0}, "solids_density_tm3 must be > 0"),
            ({"sd_solids_pct": -1}, "sd_solids_pct must be >= 0"),
            ({"warn": None}, "warn must be True or False"),
        ],
    )
    def test_impossible_volume_inputs_raise(self, kwargs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=f"^{message}"):
            bank_volume_m3(**{**EXAMPLE_12_2, **kwargs})

    def test_all_solids_is_accepted(self) -> None:
        v = bank_volume_m3(**{**EXAMPLE_12_2, "solids_pct": 100})
        assert v.value == pytest.approx(1000 * 12.5 / 0.85 / 3 / 60, rel=1e-12)
