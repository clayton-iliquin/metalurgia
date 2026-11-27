"""Critical speed of a tumbling mill (``metalurgia.calc.critical_speed_rpm``).

Card ``comminution.critical_speed``; also the v0.1 function this entry replaces.
"""

from __future__ import annotations

import json
import math
import warnings
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

import metalurgia
from metalurgia.calc import CRITICAL_SPEED_INFO, MODELS, CalcResult, critical_speed_rpm
from metalurgia.conversions import feet_to_m

diameters = st.floats(min_value=0.2, max_value=13)
fractions = st.floats(min_value=0, max_value=0.2)
sds = st.floats(min_value=0, max_value=0.1)


def _kwargs(diameter: float, fraction: float) -> dict[str, float]:
    """A mill diameter and a media diameter that is a fraction of it."""
    return {"diameter_m": diameter, "media_diameter_m": fraction * diameter}


# ------------------------------------------------------------------------------ reference
@pytest.mark.reference
class TestReference:
    def test_napier1996_worked_example_mill_speed(self) -> None:
        # NAPIER1996 section 11.3.11 (p. 270): a mill of 8 m inside the liners run at
        # 0.72 of critical speed turns at 10.77 rpm.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            nc = critical_speed_rpm(diameter_m=8.0)
        assert 0.72 * nc.value == pytest.approx(10.77, abs=0.005)
        assert (nc.model_id, nc.quantity) == ("comminution.critical_speed", "critical_speed_rpm")
        assert nc.validity.ok and nc.sd == 0.0

    def test_king2001_revolutions_per_second(self) -> None:
        # KING2001 Eq. 5.61 (p. 166) prints the same law as 0.705 revs/s and 42.3 rpm
        # over the square root of the diameter inside the liners.
        for diameter in (1.0, 4.0, 8.0):
            nc = critical_speed_rpm(diameter_m=diameter).value
            assert nc / 60 * math.sqrt(diameter) == pytest.approx(0.705, abs=0.0005)
            assert nc * math.sqrt(diameter) == pytest.approx(42.3, rel=1e-12)


# ------------------------------------------------------------------------------ invariants
@pytest.mark.invariants
class TestInvariants:
    @given(diameter=diameters, fraction=fractions, s1=sds, s2=sds)
    def test_derivatives_and_sd(
        self, diameter: float, fraction: float, s1: float, s2: float
    ) -> None:
        kwargs = _kwargs(diameter, fraction)
        result = critical_speed_rpm(**kwargs)
        assert list(result.derivatives) == ["diameter_m", "media_diameter_m"]
        for name, derivative in result.derivatives.items():
            h = 1e-6 * diameter
            up = critical_speed_rpm(**{**kwargs, name: kwargs[name] + h}).value
            down = critical_speed_rpm(**{**kwargs, name: max(kwargs[name] - h, 0.0)}).value
            step = h + min(h, kwargs[name])
            assert derivative == pytest.approx((up - down) / step, rel=1e-5)
        r = critical_speed_rpm(**kwargs, sd_diameter_m=s1, sd_media_diameter_m=s2 / 10)
        expected = math.fsum(
            (r.derivatives[k] * s) ** 2 for k, s in zip(r.derivatives, (s1, s2 / 10), strict=True)
        )
        assert r.sd**2 == pytest.approx(expected, rel=1e-9)
        assert r.value == result.value

    @given(diameter=diameters, fraction=fractions)
    def test_only_the_difference_of_the_diameters_counts(
        self, diameter: float, fraction: float
    ) -> None:
        # Nc depends on D - d alone, and four times the span halves it.
        kwargs = _kwargs(diameter, fraction)
        span = kwargs["diameter_m"] - kwargs["media_diameter_m"]
        nc = critical_speed_rpm(**kwargs).value
        assert critical_speed_rpm(diameter_m=span).value == pytest.approx(nc, rel=1e-12)
        assert critical_speed_rpm(diameter_m=4 * span).value == pytest.approx(nc / 2, rel=1e-12)

    @given(diameter=diameters, fraction=fractions, s=sds)
    def test_json_round_trip(self, diameter: float, fraction: float, s: float) -> None:
        r = critical_speed_rpm(**_kwargs(diameter, fraction), sd_diameter_m=s)
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r

    @given(diameter=diameters, fraction=fractions)
    def test_v01_function_gives_the_same_value(self, diameter: float, fraction: float) -> None:
        kwargs = _kwargs(diameter, fraction)
        with pytest.warns(DeprecationWarning, match="metalurgia.calc.critical_speed_rpm"):
            old = metalurgia.mill_critical_speed(kwargs["diameter_m"], kwargs["media_diameter_m"])
        assert critical_speed_rpm(**kwargs).value == pytest.approx(old, rel=1e-12)


# --------------------------------------------------------------------------------- oracle
@pytest.mark.oracle(tool="molycop", model_id="comminution.critical_speed")
class TestOracle:
    """Moly-Cop mill sheets (values only; ROADMAP 4.2).

    Each sheet gives the mill speed in rpm from the effective diameter in ft and the
    speed in % of critical: ``Bond_Mill Sizing`` (``-001``, 26.0 ft), ``Bond_Op. Work
    Index`` (``-002``, 23.3 ft), ``Mill Power_Ball Mills`` (``-003``, 8.9 ft) and
    ``BallParam_Batch`` (``-004``, a 1.5 ft laboratory mill). The sheets use 76.6 rpm
    ft^0.5, the 42.3 rpm m^0.5 of the sources rounded: 0.024 % apart.
    """

    def test_case(self, oracle_case: dict[str, Any]) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        nc = critical_speed_rpm(diameter_m=feet_to_m(feet=i["diameter_ft"]))
        rpm = nc.value * i["speed_pct_critical"] / 100
        assert rpm == pytest.approx(e["mill_speed_rpm"], rel=oracle_case["tolerances"]["rel"])
        # The difference is the rounding of the constant, the same in every case.
        assert rpm / e["mill_speed_rpm"] == pytest.approx(42.3 / math.sqrt(0.3048) / 76.6)
        assert nc.validity.ok


# ------------------------------------------------------------------------------- validity
@pytest.mark.validity
class TestValidity:
    def test_entry_has_no_ranges(self) -> None:
        assert MODELS["comminution.critical_speed"] is CRITICAL_SPEED_INFO
        assert CRITICAL_SPEED_INFO.maturity == "N2"
        assert CRITICAL_SPEED_INFO.ranges == ()
        assert CRITICAL_SPEED_INFO.api == ("metalurgia.calc.critical_speed_rpm",)

    @pytest.mark.parametrize("diameter", [0.05, 0.3, 12.0, 40.0])
    def test_never_warns(self, diameter: float) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            loud = critical_speed_rpm(diameter_m=diameter, media_diameter_m=diameter / 2)
            quiet = critical_speed_rpm(
                diameter_m=diameter, media_diameter_m=diameter / 2, warn=False
            )
        assert loud == quiet and loud.validity.ok

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"diameter_m": 0}, "diameter_m must be > 0"),
            ({"diameter_m": -4.5}, "diameter_m must be > 0"),
            ({"diameter_m": math.inf}, "diameter_m must be finite"),
            ({"media_diameter_m": -0.01}, "media_diameter_m must be >= 0"),
            ({"media_diameter_m": 4.5}, "media_diameter_m must be smaller than diameter_m"),
            ({"media_diameter_m": 5.0}, "media_diameter_m must be smaller than diameter_m"),
            ({"sd_diameter_m": -0.1}, "sd_diameter_m must be >= 0"),
            ({"sd_media_diameter_m": math.nan}, "sd_media_diameter_m must be finite"),
            ({"warn": 1}, "warn must be True or False"),
        ],
    )
    def test_impossible_inputs_raise(self, kwargs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            critical_speed_rpm(**{"diameter_m": 4.5, **kwargs})
