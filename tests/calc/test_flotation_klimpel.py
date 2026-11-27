"""Klimpel batch flotation kinetics (``metalurgia.calc.klimpel_recovery_pct`` and
``metalurgia.calc.fit_klimpel``).

Card ``flotation.klimpel`` (N0: WILLS2016 Eq. 12.53, p. 323, publishes the equation but
no worked example); also the v0.1 function this entry replaces.
"""

from __future__ import annotations

import json
import math
import warnings
from decimal import Decimal, localcontext
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.integrate import quad
from scipy.optimize import curve_fit

import metalurgia
from metalurgia import catalog
from metalurgia.calc import (
    KLIMPEL_INFO,
    MODELS,
    CalcResult,
    FlotationKineticsFit,
    first_order_recovery_pct,
    fit_first_order,
    fit_klimpel,
    klimpel_recovery_pct,
)

TIMES = [0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 15.0]
# A fixed noise pattern (%) added to exact model data.
NOISE = [0.6, -0.9, 0.4, -0.3, 0.8, -0.5, 0.2]
# A batch test (the example of the guides): cumulative times (min) and recoveries (%).
TEST_TIME_MIN = [0.5, 1, 2, 4, 8, 12]
TEST_RECOVERY_PCT = [28, 45, 65, 80, 86, 87.5]

times = st.floats(min_value=0, max_value=30)
rate_constants = st.floats(min_value=0.02, max_value=5)
max_recoveries = st.floats(min_value=5, max_value=100)
fit_max_recoveries = st.floats(min_value=20, max_value=99)
sds = st.floats(min_value=0, max_value=1)


def _model(r_inf: float, k: float, t: list[float]) -> list[float]:
    return [r_inf * (1 - (1 - math.exp(-k * x)) / (k * x)) if x > 0 else 0.0 for x in t]


def _exact(x: float) -> tuple[float, float]:
    """``f(x) = 1 − (1 − e^−x) / x`` and ``f'(x) = (1 − (1 + x) e^−x) / x²`` with 50
    digits (the reference of the series and closed forms of the library)."""
    with localcontext() as ctx:
        ctx.prec = 50
        d = Decimal(x)
        e = (-d).exp()
        return float(1 - (1 - e) / d), float((1 - (1 + d) * e) / (d * d))


# ------------------------------------------------------------------------------ invariants
@pytest.mark.invariants
class TestInvariants:
    @given(t=times, k=rate_constants, r_inf=max_recoveries, s1=sds, s2=sds, s3=sds)
    def test_derivatives_and_sd(
        self, t: float, k: float, r_inf: float, s1: float, s2: float, s3: float
    ) -> None:
        kwargs = {"time_min": t, "rate_constant_per_min": k, "max_recovery_pct": r_inf}
        result = klimpel_recovery_pct(**kwargs)
        assert list(result.derivatives) == ["time_min", "rate_constant_per_min", "max_recovery_pct"]
        for name, derivative in result.derivatives.items():
            h = 1e-6 * max(kwargs[name], 1.0)
            up = {**kwargs, name: kwargs[name] + h}
            down = {**kwargs, name: kwargs[name] - h}
            if name == "max_recovery_pct":
                up[name] = min(up[name], 100.0)
            if name == "time_min":
                down[name] = max(down[name], 0.0)
            step = up[name] - down[name]
            slope = (klimpel_recovery_pct(**up).value - klimpel_recovery_pct(**down).value) / step
            assert derivative == pytest.approx(slope, rel=1e-5, abs=1e-7)
        r = klimpel_recovery_pct(
            **kwargs, sd_time_min=s1, sd_rate_constant_per_min=s2 / 10, sd_max_recovery_pct=s3
        )
        expected = math.fsum(
            (r.derivatives[n] * s) ** 2
            for n, s in zip(r.derivatives, (s1, s2 / 10, s3), strict=True)
        )
        assert r.sd**2 == pytest.approx(expected, rel=1e-9)
        assert r.value == result.value
        assert (r.model_id, r.quantity) == ("flotation.klimpel", "recovery_pct")

    @pytest.mark.parametrize("x", [*np.logspace(-12, 3, 61), 0.0999999, 0.1, 0.1000001])
    def test_shape_and_slope_keep_their_digits(self, x: float) -> None:
        # The series below K t = 0.1 and the closed forms above it against 50 digits.
        shape, slope = _exact(float(x))
        r = klimpel_recovery_pct(time_min=float(x), rate_constant_per_min=1.0)
        assert r.value / 100 == pytest.approx(shape, rel=1e-14)
        assert r.derivatives["time_min"] / 100 == pytest.approx(slope, rel=1e-13, abs=1e-300)

    @given(k=rate_constants, r_inf=max_recoveries)
    def test_limits_in_time(self, k: float, r_inf: float) -> None:
        # t = 0: no recovery, and the initial rate is R∞ K / 2 (half that of a first-order
        # model with the same K).
        zero = klimpel_recovery_pct(time_min=0, rate_constant_per_min=k, max_recovery_pct=r_inf)
        assert zero.value == 0.0
        assert zero.derivatives["time_min"] == pytest.approx(r_inf * k / 2, rel=1e-15)
        t = 1e-7 / k
        early = klimpel_recovery_pct(time_min=t, rate_constant_per_min=k, max_recovery_pct=r_inf)
        assert early.value == pytest.approx(r_inf * k * t / 2, rel=1e-6)
        # t → ∞: R → R∞ as R∞ (1 − 1 / (K t)).
        t = 1e6 / k
        late = klimpel_recovery_pct(time_min=t, rate_constant_per_min=k, max_recovery_pct=r_inf)
        assert r_inf - late.value == pytest.approx(r_inf / (k * t), rel=1e-6)
        assert late.derivatives["time_min"] == pytest.approx(r_inf / (k * t * t), rel=1e-6)

    @settings(deadline=None)
    @given(t=st.floats(min_value=0.01, max_value=30), k=rate_constants, r_inf=max_recoveries)
    def test_is_first_order_averaged_over_a_rectangular_distribution(
        self, t: float, k: float, r_inf: float
    ) -> None:
        # Eq. 12.53 is Eq. 12.51 averaged over rate constants spread evenly in [0, K].
        def first_order(rate: float) -> float:
            return r_inf * -math.expm1(-rate * t)

        mean = quad(first_order, 0.0, k, epsabs=0.0, epsrel=1e-13)[0] / k
        r = klimpel_recovery_pct(time_min=t, rate_constant_per_min=k, max_recovery_pct=r_inf)
        assert r.value == pytest.approx(mean, rel=1e-10)
        # Jensen: the average of a concave function lies below its value at the mean K/2.
        half = first_order_recovery_pct(
            time_min=t, rate_constant_per_min=k / 2, max_recovery_pct=r_inf
        )
        assert r.value <= half.value * (1 + 1e-12)

    @given(t=times, k=rate_constants, r_inf=max_recoveries)
    def test_recovery_rises_with_time_towards_the_maximum(
        self, t: float, k: float, r_inf: float
    ) -> None:
        r = klimpel_recovery_pct(time_min=t, rate_constant_per_min=k, max_recovery_pct=r_inf)
        later = klimpel_recovery_pct(
            time_min=t + 1, rate_constant_per_min=k, max_recovery_pct=r_inf
        )
        assert 0.0 <= r.value <= later.value <= r_inf
        twice = klimpel_recovery_pct(
            time_min=2 * t, rate_constant_per_min=k, max_recovery_pct=r_inf
        )
        faster = klimpel_recovery_pct(
            time_min=t, rate_constant_per_min=2 * k, max_recovery_pct=r_inf
        )
        assert faster.value == pytest.approx(twice.value, rel=1e-12, abs=1e-12)

    @given(t=times, k=rate_constants, s=sds)
    def test_json_round_trip(self, t: float, k: float, s: float) -> None:
        r = klimpel_recovery_pct(time_min=t, rate_constant_per_min=k, sd_time_min=s)
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r

    @settings(deadline=None)
    @given(k=rate_constants, r_inf=fit_max_recoveries)
    def test_fit_recovers_known_parameters(self, k: float, r_inf: float) -> None:
        fit = fit_klimpel(time_min=TIMES, recovery_pct=_model(r_inf, k, TIMES))
        assert fit.model == "klimpel"
        assert fit.rate_constant_per_min == pytest.approx(k, rel=1e-6)
        assert fit.max_recovery_pct == pytest.approx(r_inf, rel=1e-6)
        assert fit.sse == pytest.approx(0.0, abs=1e-12)
        assert fit.at_bound == ()
        assert fit.recovery_pct(time_min=3.0) == pytest.approx(
            klimpel_recovery_pct(
                time_min=3.0, rate_constant_per_min=k, max_recovery_pct=r_inf
            ).value,
            rel=1e-6,
        )

    @settings(deadline=None)
    @given(k=st.floats(min_value=0.2, max_value=4), r_inf=st.floats(min_value=40, max_value=95))
    def test_fit_is_the_least_squares_minimum(self, k: float, r_inf: float) -> None:
        data = [r + e for r, e in zip(_model(r_inf, k, TIMES), NOISE, strict=True)]
        fit = fit_klimpel(time_min=TIMES, recovery_pct=data)
        best = np.array([fit.max_recovery_pct, fit.rate_constant_per_min])
        for step in ([0.01, 0], [-0.01, 0], [0, 1e-4], [0, -1e-4]):
            r_try, k_try = best + step
            sse = float(np.sum((np.array(_model(r_try, k_try, TIMES)) - data) ** 2))
            assert sse >= fit.sse - 1e-12
        assert set(fit.std_errors) == {"max_recovery_pct", "rate_constant_per_min"}
        assert all(e > 0 for e in fit.std_errors.values())

    def test_standard_errors_are_the_linearised_estimate(self) -> None:
        # s² (JᵀJ)⁻¹ (NAPIER2014 Ex. 6.10 and Excel Hint 6.4, pp. 274-275), as computed
        # independently by scipy's curve_fit.
        def model(t: Any, r_inf: float, k: float) -> Any:
            return r_inf * (1 - (1 - np.exp(-k * t)) / (k * t))

        popt, pcov = curve_fit(
            model, np.array(TEST_TIME_MIN, dtype=float), np.array(TEST_RECOVERY_PCT), p0=[90, 1]
        )
        fit = fit_klimpel(time_min=TEST_TIME_MIN, recovery_pct=TEST_RECOVERY_PCT)
        assert [fit.max_recovery_pct, fit.rate_constant_per_min] == pytest.approx(popt, rel=1e-6)
        errors = [fit.std_errors["max_recovery_pct"], fit.std_errors["rate_constant_per_min"]]
        assert errors == pytest.approx(np.sqrt(np.diag(pcov)), rel=1e-4)
        assert fit.residual_std == pytest.approx(math.sqrt(fit.sse / 4), rel=1e-12)

    def test_maximum_recovery_on_its_bound_is_reported(self) -> None:
        # Data that ask for R∞ above 100 %: R∞ ends at 100 % with no standard error.
        data = [min(r, 100.0) for r in _model(104.0, 2.0, TIMES)]
        fit = fit_klimpel(time_min=TIMES, recovery_pct=data)
        assert fit.at_bound == ("max_recovery_pct",)
        assert fit.max_recovery_pct == 100.0
        assert list(fit.std_errors) == ["rate_constant_per_min"]

    def test_order_replicates_and_zero_time_do_not_matter(self) -> None:
        fit = fit_klimpel(time_min=TEST_TIME_MIN, recovery_pct=TEST_RECOVERY_PCT)
        shuffled = fit_klimpel(time_min=TEST_TIME_MIN[::-1], recovery_pct=TEST_RECOVERY_PCT[::-1])
        assert shuffled.max_recovery_pct == pytest.approx(fit.max_recovery_pct, rel=1e-8)
        assert shuffled.rate_constant_per_min == pytest.approx(fit.rate_constant_per_min, rel=1e-7)
        twice = fit_klimpel(time_min=TEST_TIME_MIN * 2, recovery_pct=TEST_RECOVERY_PCT * 2)
        assert twice.rate_constant_per_min == pytest.approx(fit.rate_constant_per_min, rel=1e-7)
        assert twice.n_points == 12 and twice.sse == pytest.approx(2 * fit.sse, rel=1e-9)
        with_zero = fit_klimpel(time_min=[0, *TEST_TIME_MIN], recovery_pct=[0, *TEST_RECOVERY_PCT])
        assert with_zero.max_recovery_pct == pytest.approx(fit.max_recovery_pct, rel=1e-8)

    def test_klimpel_k_is_not_the_first_order_k(self) -> None:
        # The same test fitted by both models: K is the maximum of the distribution, so it
        # lies above the first-order k (here about twice), and R∞ is higher.
        klimpel = fit_klimpel(time_min=TEST_TIME_MIN, recovery_pct=TEST_RECOVERY_PCT)
        first = fit_first_order(time_min=TEST_TIME_MIN, recovery_pct=TEST_RECOVERY_PCT)
        assert klimpel.rate_constant_per_min > 1.5 * first.rate_constant_per_min
        assert klimpel.max_recovery_pct > first.max_recovery_pct

    def test_fit_json_round_trip(self) -> None:
        fit = fit_klimpel(time_min=TEST_TIME_MIN, recovery_pct=TEST_RECOVERY_PCT)
        data = json.loads(json.dumps(fit.to_dict(), allow_nan=False))
        assert data["model"] == "klimpel"
        back = FlotationKineticsFit.from_dict(data)
        assert back == fit
        assert back.recovery_pct(time_min=5.0) == fit.recovery_pct(time_min=5.0)

    @settings(deadline=None)
    @given(k=st.floats(min_value=0.2, max_value=4), r_inf=st.floats(min_value=40, max_value=95))
    def test_v01_function_gives_the_same_fit(self, k: float, r_inf: float) -> None:
        data = [r + e for r, e in zip(_model(r_inf, k, TIMES), NOISE, strict=True)]
        with pytest.warns(DeprecationWarning, match="metalurgia.calc.fit_klimpel"):
            old = metalurgia.fit_klimpel(TIMES, data)
        new = fit_klimpel(time_min=TIMES, recovery_pct=data)
        assert new.max_recovery_pct == pytest.approx(old.r_max, rel=1e-6)
        assert new.rate_constant_per_min == pytest.approx(old.k, rel=1e-6)
        assert new.recovery_pct(time_min=3.0) == pytest.approx(old.recovery_at(3.0), rel=1e-6)

    def test_v01_clamp_is_the_bound_of_the_replacement(self) -> None:
        # The v0.1 function clamps Rmax to 100 % without saying so; the replacement gives
        # the same values and lists the bound.
        data = [min(r, 100.0) for r in _model(104.0, 2.0, TIMES)]
        with pytest.warns(DeprecationWarning, match="metalurgia.calc.fit_klimpel"):
            old = metalurgia.fit_klimpel(TIMES, data)
        new = fit_klimpel(time_min=TIMES, recovery_pct=data)
        assert old.r_max == new.max_recovery_pct == 100.0
        assert new.rate_constant_per_min == pytest.approx(old.k, rel=1e-6)
        assert new.at_bound == ("max_recovery_pct",)


# ------------------------------------------------------------------------------- validity
@pytest.mark.validity
class TestValidity:
    def test_entry(self) -> None:
        assert MODELS["flotation.klimpel"] is KLIMPEL_INFO
        assert catalog.get("flotation.klimpel") is KLIMPEL_INFO
        assert KLIMPEL_INFO.maturity == "N0"
        assert KLIMPEL_INFO.family == "flotation"
        assert KLIMPEL_INFO.ranges == ()
        assert KLIMPEL_INFO.api == (
            "metalurgia.calc.klimpel_recovery_pct",
            "metalurgia.calc.fit_klimpel",
        )
        assert catalog.DEPRECATED["metalurgia.fit_klimpel"] == "metalurgia.calc.fit_klimpel"
        assert "metalurgia.fit_klimpel" not in catalog.LEGACY_UNCATALOGUED

    @pytest.mark.parametrize("t", [0.0, 0.01, 60.0, 1e4])
    def test_never_warns(self, t: float) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            loud = klimpel_recovery_pct(time_min=t, rate_constant_per_min=50)
            quiet = klimpel_recovery_pct(time_min=t, rate_constant_per_min=50, warn=False)
            huge = klimpel_recovery_pct(time_min=1e300, rate_constant_per_min=1e10)
        assert loud == quiet and loud.validity.ok
        assert huge.value == 100.0 and huge.derivatives["time_min"] == 0.0

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"time_min": -1}, "time_min must be >= 0"),
            ({"time_min": math.inf}, "time_min must be finite"),
            ({"rate_constant_per_min": 0}, "rate_constant_per_min must be > 0"),
            ({"max_recovery_pct": 100.5}, r"max_recovery_pct must be in \[0, 100\]"),
            ({"sd_rate_constant_per_min": -1}, "sd_rate_constant_per_min must be >= 0"),
            ({"warn": None}, "warn must be True or False"),
        ],
    )
    def test_impossible_inputs_raise(self, kwargs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            klimpel_recovery_pct(**{"time_min": 2.0, "rate_constant_per_min": 1.0, **kwargs})

    @pytest.mark.parametrize(
        ("t", "r", "message"),
        [
            ([1, 2], [10, 20], "time_min needs at least 3 points"),
            ([0, 2, 2], [0, 10, 11], "time_min needs at least 2 different positive times"),
            ([1, 2, 3], [10, 20, -1], r"recovery_pct must be in \[0, 100\]"),
            ([1, 2, 3], [0, 0, 0], "recovery_pct must have a positive value"),
        ],
    )
    def test_impossible_fit_inputs_raise(self, t: Any, r: Any, message: str) -> None:
        with pytest.raises(ValueError, match=message):
            fit_klimpel(time_min=t, recovery_pct=r)

    def test_flat_data_are_fitted(self) -> None:
        # Every point at the same recovery: R∞ is that recovery and K grows without
        # limit; the fit returns finite values, no error.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            fit = fit_klimpel(time_min=[1, 2, 3, 4], recovery_pct=[50, 50, 50, 50])
        assert fit.max_recovery_pct == pytest.approx(50.0, rel=1e-4)
        assert fit.rate_constant_per_min > 100
        assert math.isfinite(fit.sse) and all(math.isfinite(e) for e in fit.std_errors.values())
