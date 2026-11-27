"""Bond laboratory ball mill work index test (``metalurgia.calc.bond_ball_mill_work_index``).

Card ``comminution.bond_test``; also the v0.1 function this entry replaces.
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
from metalurgia import ModelRangeWarning
from metalurgia.calc import BOND_TEST_INFO, MODELS, CalcResult, bond_ball_mill_work_index

screens = st.floats(min_value=45, max_value=600)
grams = st.floats(min_value=0.3, max_value=6)
feeds = st.floats(min_value=1000, max_value=3350)
fractions = st.floats(min_value=0.3, max_value=0.95)
sds = st.floats(min_value=0, max_value=0.5)

# NAPIER1996 Table 4.1 (p. 62): closing sieve 75 um, feed F80 2540 um, product P80 57 um;
# net grams of -75 um per revolution of the five grinding periods (column G).
TABLE_4_1: dict[str, Any] = {"closing_screen_um": 75.0, "f80_um": 2540.0, "p80_um": 57.0}
TABLE_4_1_G = (1.109, 1.062, 1.172, 1.235, 1.259)


def _quiet(**kwargs: Any) -> CalcResult:
    return bond_ball_mill_work_index(**kwargs, warn=False)


def _kwargs(screen: float, gbp: float, f80: float, frac: float) -> dict[str, float]:
    """Arguments with the product P80 below both F80 and the closing screen."""
    return {
        "closing_screen_um": screen,
        "grams_per_revolution": gbp,
        "f80_um": f80,
        "p80_um": frac * min(screen, f80),
    }


# ------------------------------------------------------------------------------ reference
@pytest.mark.reference
class TestReference:
    def test_napier1996_table_4_1(self) -> None:
        # Mean mass of -75 um per revolution 1.22 g: Bond work index 12.4 kWh per short
        # ton and 13.7 kWh per tonne, inside every range (no warning).
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            wi = bond_ball_mill_work_index(**TABLE_4_1, grams_per_revolution=1.22)
        assert wi.value == pytest.approx(13.7, abs=0.05)
        assert wi.value / 1.1023 == pytest.approx(12.4, abs=0.05)
        assert (wi.model_id, wi.quantity) == ("comminution.bond_test", "work_index_kwht")
        assert wi.validity.ok and wi.sd == 0.0

    def test_napier1996_table_4_1_grindability_from_the_last_three_periods(self) -> None:
        # Gbp is the mean of the last three periods: 1.22 g per revolution as printed.
        gbp = sum(TABLE_4_1_G[-3:]) / 3
        assert gbp == pytest.approx(1.22, abs=0.005)
        wi = bond_ball_mill_work_index(**TABLE_4_1, grams_per_revolution=gbp)
        assert wi.value == pytest.approx(13.7, abs=0.05)
        assert wi.value / 1.1023 == pytest.approx(12.4, abs=0.05)


# ------------------------------------------------------------------------------ invariants
@pytest.mark.invariants
class TestInvariants:
    @given(screen=screens, gbp=grams, f80=feeds, frac=fractions, s1=sds, s2=sds, s3=sds)
    def test_derivatives_and_sd(
        self,
        screen: float,
        gbp: float,
        f80: float,
        frac: float,
        s1: float,
        s2: float,
        s3: float,
    ) -> None:
        kwargs = _kwargs(screen, gbp, f80, frac)
        result = _quiet(**kwargs)
        assert list(result.derivatives) == ["grams_per_revolution", "f80_um", "p80_um"]
        for name, derivative in result.derivatives.items():
            h = 1e-6 * kwargs[name]
            up = _quiet(**{**kwargs, name: kwargs[name] + h}).value
            down = _quiet(**{**kwargs, name: kwargs[name] - h}).value
            assert derivative == pytest.approx((up - down) / (2 * h), rel=1e-5, abs=1e-12)
        r = _quiet(**kwargs, sd_grams_per_revolution=s1, sd_f80_um=s2 * 100, sd_p80_um=s3 * 10)
        expected = math.fsum(
            (r.derivatives[k] * s) ** 2
            for k, s in zip(r.derivatives, (s1, s2 * 100, s3 * 10), strict=True)
        )
        assert r.sd**2 == pytest.approx(expected, rel=1e-9)
        assert r.value == result.value

    @given(screen=screens, gbp=grams, f80=feeds, frac=fractions)
    def test_scaling_of_the_grindability(
        self, screen: float, gbp: float, f80: float, frac: float
    ) -> None:
        # Wi is proportional to Gbp^-0.82 and to P1^-0.23.
        kwargs = _kwargs(screen, gbp, f80, frac)
        base = _quiet(**kwargs).value
        double = _quiet(**{**kwargs, "grams_per_revolution": 2 * gbp}).value
        assert double == pytest.approx(base * 2**-0.82, rel=1e-12)

    @given(screen=screens, gbp=grams, f80=feeds, frac=fractions, s=sds)
    def test_json_round_trip(
        self, screen: float, gbp: float, f80: float, frac: float, s: float
    ) -> None:
        r = _quiet(**_kwargs(screen, gbp, f80, frac), sd_grams_per_revolution=s)
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r

    @given(screen=screens, gbp=grams, f80=feeds, frac=fractions)
    def test_v01_function_differs_only_by_its_constant(
        self, screen: float, gbp: float, f80: float, frac: float
    ) -> None:
        # The v0.1 function uses 1.1023 * 44.5 = 49.05 (GMG); the replacement the
        # printed 49.1 of NAPIER1996 Eq. 4.6: 0.1 % apart, everything else equal.
        kwargs = _kwargs(screen, gbp, f80, frac)
        with pytest.warns(DeprecationWarning, match="metalurgia.calc.bond_ball_mill_work_index"):
            old = metalurgia.bond_ball_mill_work_index(
                screen, gbp, kwargs["f80_um"], kwargs["p80_um"]
            )
        new = _quiet(**kwargs).value
        assert new / old == pytest.approx(49.1 / (1.1023 * 44.5), rel=1e-12)
        assert abs(new / old - 1) < 1e-3


# ------------------------------------------------------------------------------- validity
@pytest.mark.validity
class TestValidity:
    def test_entry_and_ranges(self) -> None:
        assert MODELS["comminution.bond_test"] is BOND_TEST_INFO
        assert BOND_TEST_INFO.maturity == "N1"
        ranges = [(r.variable, r.low, r.high, r.source) for r in BOND_TEST_INFO.ranges]
        assert ranges == [
            ("closing_screen_um", 45.0, None, "WILLS2016"),
            ("closing_screen_um", None, 600.0, "NAPIER1996"),
            ("f80_um", None, 3350.0, "NAPIER1996"),
        ]

    def test_one_warning_gathers_every_issue_and_points_at_the_caller(self) -> None:
        kwargs: dict[str, Any] = {"grams_per_revolution": 1.5, "f80_um": 5000.0, "p80_um": 30.0}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            fine = bond_ball_mill_work_index(closing_screen_um=38.0, **kwargs)
            coarse = bond_ball_mill_work_index(closing_screen_um=850.0, **kwargs)
        assert len(caught) == 2
        for warning in caught:
            assert issubclass(warning.category, ModelRangeWarning)
            assert warning.filename == __file__
            assert str(warning.message).startswith("comminution.bond_test: closing_screen_um")
        assert [(i.variable, i.source) for i in fine.validity.issues] == [
            ("closing_screen_um", "WILLS2016"),
            ("f80_um", "NAPIER1996"),
        ]
        assert [(i.variable, i.source) for i in coarse.validity.issues] == [
            ("closing_screen_um", "NAPIER1996"),
            ("f80_um", "NAPIER1996"),
        ]
        assert fine.value > coarse.value > 0

    def test_warn_false_keeps_the_report(self) -> None:
        kwargs = {**TABLE_4_1, "grams_per_revolution": 1.22, "f80_um": 4000.0}
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            quiet = bond_ball_mill_work_index(**kwargs, warn=False)
        with pytest.warns(ModelRangeWarning, match="f80_um = 4000"):
            loud = bond_ball_mill_work_index(**kwargs)
        assert quiet == loud and not quiet.validity.ok

    def test_edges_are_inside(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            low = bond_ball_mill_work_index(
                closing_screen_um=45, grams_per_revolution=1, f80_um=3350, p80_um=30
            )
            high = bond_ball_mill_work_index(
                closing_screen_um=600, grams_per_revolution=1, f80_um=3350, p80_um=450
            )
        assert low.validity.ok and high.validity.ok

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"closing_screen_um": 0}, "closing_screen_um must be > 0"),
            ({"closing_screen_um": math.inf}, "closing_screen_um must be finite"),
            ({"grams_per_revolution": -1}, "grams_per_revolution must be > 0"),
            ({"f80_um": 0}, "f80_um must be > 0"),
            ({"p80_um": 3000}, "p80_um must be smaller than f80_um"),
            ({"p80_um": 75}, "p80_um must be smaller than closing_screen_um"),
            ({"p80_um": 80}, "p80_um must be smaller than closing_screen_um"),
            ({"sd_grams_per_revolution": -0.1}, "sd_grams_per_revolution must be >= 0"),
            ({"sd_p80_um": math.nan}, "sd_p80_um must be finite"),
            ({"warn": 0}, "warn must be True or False"),
        ],
    )
    def test_impossible_inputs_raise(self, kwargs: dict[str, Any], message: str) -> None:
        valid = {**TABLE_4_1, "grams_per_revolution": 1.22}
        with pytest.raises(ValueError, match=message):
            bond_ball_mill_work_index(**{**valid, **kwargs})

    def test_the_closing_screen_takes_no_sd(self) -> None:
        with pytest.raises(TypeError):
            bond_ball_mill_work_index(  # type: ignore[call-arg]
                **TABLE_4_1, grams_per_revolution=1.22, sd_closing_screen_um=1.0
            )
