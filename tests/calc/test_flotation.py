"""First-order batch flotation kinetics (``metalurgia.calc.first_order_recovery_pct`` and
``metalurgia.calc.fit_first_order``).

Card ``flotation.first_order``; also the v0.1 function this entry replaces.
"""

from __future__ import annotations

import json
import math
import warnings
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.optimize import curve_fit

import metalurgia
from metalurgia.calc import (
    FIRST_ORDER_INFO,
    MODELS,
    CalcResult,
    FlotationKineticsFit,
    first_order_recovery_pct,
    fit_first_order,
)

# WILLS2016 Appendix VI (p. 488): cumulative recovery of galena in a batch test.
APPVI_TIME_MIN = [0.5, 1, 1.5, 2, 4, 6.5, 10, 14, 20]
APPVI_RECOVERY_PCT = [37.25, 59.28, 74.38, 82.77, 95.53, 96.85, 97.47, 97.96, 98.29]
TIMES = [0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 15.0]
# A fixed noise pattern (%) added to exact model data.
NOISE = [0.6, -0.9, 0.4, -0.3, 0.8, -0.5, 0.2]

times = st.floats(min_value=0, max_value=30)
rate_constants = st.floats(min_value=0.02, max_value=5)
max_recoveries = st.floats(min_value=5, max_value=100)
fit_max_recoveries = st.floats(min_value=20, max_value=99)
sds = st.floats(min_value=0, max_value=1)


def _model(r_inf: float, k: float, t: list[float]) -> list[float]:
    return [r_inf * (1 - math.exp(-k * x)) for x in t]


# ------------------------------------------------------------------------------ reference
@pytest.mark.reference
class TestReference:
    def test_wills2016_table_12_6_plug_flow(self) -> None:
        # WILLS2016 Table 12.6 (p. 307), plug flow: kA 1 and kB 0.1 1/min; at 2.3 min
        # RA 0.90, RB 0.21 and SE 0.69 (R∞ = 100 %, Eq. 12.27).
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            a = first_order_recovery_pct(time_min=2.3, rate_constant_per_min=1.0)
            b = first_order_recovery_pct(time_min=2.3, rate_constant_per_min=0.1)
        assert a.value / 100 == pytest.approx(0.90, abs=0.005)
        assert b.value / 100 == pytest.approx(0.21, abs=0.005)
        assert (a.value - b.value) / 100 == pytest.approx(0.69, abs=0.005)
        # The printed 2.3 min is the time to 90 % of A.
        assert -math.log(1 - 0.90) / 1.0 == pytest.approx(2.3, abs=0.05)
        assert (a.model_id, a.quantity) == ("flotation.first_order", "recovery_pct")
        assert a.validity.ok and a.sd == 0.0

    def test_wills2016_appendix_vi_fit(self) -> None:
        # WILLS2016 p. 323: the best-fit parameters of Eq. 12.51 to the data of Appendix
        # VI (p. 488) are R∞ 97.62 % and k 0.95 1/min. The library fits by unweighted
        # least squares: k 0.95 as printed and R∞ 97.70 %, whose SSE is lower than that
        # of the printed pair (the objective of the book's Solver run is not stated).
        # With k held at the printed 0.95, the least-squares R∞ is 97.64 %: the printed
        # pair lies on the valley of the SSE (R∞-k correlation −0.55), so a rounded k or
        # a Solver run stopped early explains 97.62.
        fit = fit_first_order(time_min=APPVI_TIME_MIN, recovery_pct=APPVI_RECOVERY_PCT)
        assert fit.rate_constant_per_min == pytest.approx(0.95, abs=0.005)
        assert fit.max_recovery_pct == pytest.approx(97.70, abs=0.005)
        assert abs(fit.max_recovery_pct - 97.62) < 0.1
        assert fit.at_bound == () and fit.n_points == 9
        printed = np.array(_model(97.62, 0.95, APPVI_TIME_MIN)) - APPVI_RECOVERY_PCT
        assert fit.sse < float(np.sum(printed**2))
        shape = np.array(_model(1.0, 0.95, APPVI_TIME_MIN))
        r_inf_at_printed_k = float(np.dot(APPVI_RECOVERY_PCT, shape) / np.dot(shape, shape))
        assert r_inf_at_printed_k == pytest.approx(97.64, abs=0.005)

    def test_standard_errors_are_the_linearised_estimate(self) -> None:
        # s² (JᵀJ)⁻¹, the estimate of NAPIER2014 Ex. 6.10 and Excel Hint 6.4 (pp. 274-275),
        # as computed independently by scipy's curve_fit.
        def model(t: Any, r_inf: float, k: float) -> Any:
            return r_inf * (1 - np.exp(-k * t))

        popt, pcov = curve_fit(
            model, np.array(APPVI_TIME_MIN), np.array(APPVI_RECOVERY_PCT), p0=[90, 1]
        )
        fit = fit_first_order(time_min=APPVI_TIME_MIN, recovery_pct=APPVI_RECOVERY_PCT)
        assert [fit.max_recovery_pct, fit.rate_constant_per_min] == pytest.approx(popt, rel=1e-6)
        errors = [fit.std_errors["max_recovery_pct"], fit.std_errors["rate_constant_per_min"]]
        assert errors == pytest.approx(np.sqrt(np.diag(pcov)), rel=1e-4)
        assert fit.residual_std == pytest.approx(math.sqrt(fit.sse / 7), rel=1e-12)


# ------------------------------------------------------------------------------ invariants
@pytest.mark.invariants
class TestInvariants:
    @given(t=times, k=rate_constants, r_inf=max_recoveries, s1=sds, s2=sds, s3=sds)
    def test_derivatives_and_sd(
        self, t: float, k: float, r_inf: float, s1: float, s2: float, s3: float
    ) -> None:
        kwargs = {"time_min": t, "rate_constant_per_min": k, "max_recovery_pct": r_inf}
        result = first_order_recovery_pct(**kwargs)
        assert list(result.derivatives) == ["time_min", "rate_constant_per_min", "max_recovery_pct"]
        for name, derivative in result.derivatives.items():
            h = 1e-6 * max(kwargs[name], 1.0)
            up = {**kwargs, name: kwargs[name] + h}
            down = {**kwargs, name: kwargs[name] - h}
            if name == "max_recovery_pct":
                up[name], down[name] = min(up[name], 100.0), down[name]
            if name == "time_min":
                down[name] = max(down[name], 0.0)
            step = up[name] - down[name]
            slope = (
                first_order_recovery_pct(**up).value - first_order_recovery_pct(**down).value
            ) / step
            assert derivative == pytest.approx(slope, rel=1e-5, abs=1e-7)
        r = first_order_recovery_pct(
            **kwargs, sd_time_min=s1, sd_rate_constant_per_min=s2 / 10, sd_max_recovery_pct=s3
        )
        expected = math.fsum(
            (r.derivatives[n] * s) ** 2
            for n, s in zip(r.derivatives, (s1, s2 / 10, s3), strict=True)
        )
        assert r.sd**2 == pytest.approx(expected, rel=1e-9)
        assert r.value == result.value

    @given(t=times, k=rate_constants, r_inf=max_recoveries)
    def test_recovery_rises_with_time_towards_the_maximum(
        self, t: float, k: float, r_inf: float
    ) -> None:
        r = first_order_recovery_pct(time_min=t, rate_constant_per_min=k, max_recovery_pct=r_inf)
        later = first_order_recovery_pct(
            time_min=t + 1, rate_constant_per_min=k, max_recovery_pct=r_inf
        )
        assert 0.0 <= r.value <= later.value <= r_inf
        # Doubling k is the same as doubling t.
        twice = first_order_recovery_pct(
            time_min=2 * t, rate_constant_per_min=k, max_recovery_pct=r_inf
        )
        faster = first_order_recovery_pct(
            time_min=t, rate_constant_per_min=2 * k, max_recovery_pct=r_inf
        )
        assert faster.value == pytest.approx(twice.value, rel=1e-12, abs=1e-12)
        assert first_order_recovery_pct(time_min=0, rate_constant_per_min=k).value == 0.0

    @given(t=times, k=rate_constants, s=sds)
    def test_json_round_trip(self, t: float, k: float, s: float) -> None:
        r = first_order_recovery_pct(time_min=t, rate_constant_per_min=k, sd_time_min=s)
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r

    @settings(deadline=None)
    @given(k=rate_constants, r_inf=fit_max_recoveries)
    def test_fit_recovers_exact_model_data(self, k: float, r_inf: float) -> None:
        fit = fit_first_order(time_min=TIMES, recovery_pct=_model(r_inf, k, TIMES))
        assert fit.rate_constant_per_min == pytest.approx(k, rel=1e-6)
        assert fit.max_recovery_pct == pytest.approx(r_inf, rel=1e-6)
        assert fit.sse == pytest.approx(0.0, abs=1e-12)
        assert fit.at_bound == ()
        assert fit.recovery_pct(time_min=3.0) == pytest.approx(
            first_order_recovery_pct(
                time_min=3.0, rate_constant_per_min=k, max_recovery_pct=r_inf
            ).value,
            rel=1e-6,
        )

    @settings(deadline=None)
    @given(k=st.floats(min_value=0.1, max_value=2), r_inf=st.floats(min_value=40, max_value=95))
    def test_fit_is_the_least_squares_minimum(self, k: float, r_inf: float) -> None:
        data = [r + e for r, e in zip(_model(r_inf, k, TIMES), NOISE, strict=True)]
        fit = fit_first_order(time_min=TIMES, recovery_pct=data)
        best = np.array([fit.max_recovery_pct, fit.rate_constant_per_min])
        for step in ([0.01, 0], [-0.01, 0], [0, 1e-4], [0, -1e-4]):
            r_try, k_try = best + step
            sse = float(np.sum((np.array(_model(r_try, k_try, TIMES)) - data) ** 2))
            assert sse >= fit.sse - 1e-12
        assert set(fit.std_errors) == {"max_recovery_pct", "rate_constant_per_min"}
        assert all(e > 0 for e in fit.std_errors.values())

    def test_maximum_recovery_on_its_bound_is_reported(self) -> None:
        # Data that ask for R∞ above 100 %: R∞ ends at 100 %, has no standard error,
        # and k is the simple first-order fit (Eq. 12.26).
        data = _model(103.0, 0.8, TIMES)
        data = [min(r, 100.0) for r in data]
        fit = fit_first_order(time_min=TIMES, recovery_pct=data)
        assert fit.at_bound == ("max_recovery_pct",)
        assert fit.max_recovery_pct == 100.0
        assert list(fit.std_errors) == ["rate_constant_per_min"]
        exact = fit_first_order(time_min=[1, 2, 4], recovery_pct=_model(100.0, 0.5, [1, 2, 4]))
        assert exact.rate_constant_per_min == pytest.approx(0.5, rel=1e-6)
        assert exact.max_recovery_pct == pytest.approx(100.0, rel=1e-9)

    def test_order_and_replicates_do_not_matter(self) -> None:
        fit = fit_first_order(time_min=APPVI_TIME_MIN, recovery_pct=APPVI_RECOVERY_PCT)
        shuffled = fit_first_order(
            time_min=APPVI_TIME_MIN[::-1], recovery_pct=APPVI_RECOVERY_PCT[::-1]
        )
        assert shuffled.max_recovery_pct == pytest.approx(fit.max_recovery_pct, rel=1e-9)
        assert shuffled.rate_constant_per_min == pytest.approx(fit.rate_constant_per_min, rel=1e-9)
        twice = fit_first_order(time_min=APPVI_TIME_MIN * 2, recovery_pct=APPVI_RECOVERY_PCT * 2)
        assert twice.rate_constant_per_min == pytest.approx(fit.rate_constant_per_min, rel=1e-9)
        assert twice.n_points == 18 and twice.sse == pytest.approx(2 * fit.sse, rel=1e-9)
        with_zero = fit_first_order(
            time_min=[0, *APPVI_TIME_MIN], recovery_pct=[0, *APPVI_RECOVERY_PCT]
        )
        assert with_zero.max_recovery_pct == pytest.approx(fit.max_recovery_pct, rel=1e-9)

    def test_fit_json_round_trip(self) -> None:
        fit = fit_first_order(time_min=APPVI_TIME_MIN, recovery_pct=APPVI_RECOVERY_PCT)
        data = json.loads(json.dumps(fit.to_dict(), allow_nan=False))
        assert FlotationKineticsFit.from_dict(data) == fit
        bound = fit_first_order(time_min=[1, 2, 4], recovery_pct=[39.4, 63.2, 86.5])
        assert FlotationKineticsFit.from_dict(bound.to_dict()) == bound

    @settings(deadline=None)
    @given(k=st.floats(min_value=0.1, max_value=2), r_inf=st.floats(min_value=40, max_value=95))
    def test_v01_function_gives_the_same_fit(self, k: float, r_inf: float) -> None:
        data = [r + e for r, e in zip(_model(r_inf, k, TIMES), NOISE, strict=True)]
        with pytest.warns(DeprecationWarning, match="metalurgia.calc.fit_first_order"):
            old = metalurgia.fit_garcia_zuniga(TIMES, data)
        new = fit_first_order(time_min=TIMES, recovery_pct=data)
        assert new.max_recovery_pct == pytest.approx(old.r_max, rel=1e-6)
        assert new.rate_constant_per_min == pytest.approx(old.k, rel=1e-6)


# ------------------------------------------------------------------------------- validity
@pytest.mark.validity
class TestValidity:
    def test_entry_has_no_ranges(self) -> None:
        assert MODELS["flotation.first_order"] is FIRST_ORDER_INFO
        assert FIRST_ORDER_INFO.maturity == "N1"
        assert FIRST_ORDER_INFO.family == "flotation"
        assert FIRST_ORDER_INFO.ranges == ()
        assert FIRST_ORDER_INFO.api == (
            "metalurgia.calc.first_order_recovery_pct",
            "metalurgia.calc.fit_first_order",
            "metalurgia.calc.FlotationKineticsFit",
        )

    @pytest.mark.parametrize("t", [0.0, 0.01, 60.0, 1e4])
    def test_never_warns(self, t: float) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            loud = first_order_recovery_pct(time_min=t, rate_constant_per_min=50)
            quiet = first_order_recovery_pct(time_min=t, rate_constant_per_min=50, warn=False)
        assert loud == quiet and loud.validity.ok

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"time_min": -1}, "time_min must be >= 0"),
            ({"time_min": math.nan}, "time_min must be finite"),
            ({"rate_constant_per_min": 0}, "rate_constant_per_min must be > 0"),
            ({"rate_constant_per_min": "1"}, "rate_constant_per_min must be a number"),
            ({"max_recovery_pct": 100.5}, r"max_recovery_pct must be in \[0, 100\]"),
            ({"max_recovery_pct": -1}, r"max_recovery_pct must be in \[0, 100\]"),
            ({"sd_time_min": -0.1}, "sd_time_min must be >= 0"),
            ({"sd_rate_constant_per_min": math.inf}, "sd_rate_constant_per_min must be finite"),
            ({"sd_max_recovery_pct": -1}, "sd_max_recovery_pct must be >= 0"),
            ({"warn": 1}, "warn must be True or False"),
        ],
    )
    def test_impossible_inputs_raise(self, kwargs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            first_order_recovery_pct(**{"time_min": 2.0, "rate_constant_per_min": 1.0, **kwargs})

    @pytest.mark.parametrize(
        ("t", "r", "message"),
        [
            ("1 2 3", [1, 2, 3], "time_min must be a sequence of numbers"),
            ([1, 2, 3], [10, 20], "recovery_pct must have 3 values"),
            ([1, 2], [10, 20], "time_min needs at least 3 points"),
            ([1, 2, math.nan], [10, 20, 30], "time_min must hold finite numbers"),
            ([-1, 1, 2], [0, 10, 20], "time_min must be >= 0 at every point"),
            ([0, 2, 2], [0, 10, 11], "time_min needs at least 2 different positive times"),
            ([1, 2, 3], [10, 20, 101], r"recovery_pct must be in \[0, 100\]"),
            ([1, 2, 3], [0, 0, 0], "recovery_pct must have a positive value"),
        ],
    )
    def test_impossible_fit_inputs_raise(self, t: Any, r: Any, message: str) -> None:
        with pytest.raises(ValueError, match=message):
            fit_first_order(time_min=t, recovery_pct=r)

    def test_recovery_of_the_fit_rejects_negative_time(self) -> None:
        fit = fit_first_order(time_min=APPVI_TIME_MIN, recovery_pct=APPVI_RECOVERY_PCT)
        with pytest.raises(ValueError, match="time_min must be >= 0"):
            fit.recovery_pct(time_min=-1)

    def test_flat_data_are_fitted(self) -> None:
        # Every point at the same recovery (floated before the first time): R∞ is that
        # recovery and any large k fits; the fit returns finite values, no error.
        fit = fit_first_order(time_min=[1, 2, 3, 4], recovery_pct=[50, 50, 50, 50])
        assert fit.max_recovery_pct == pytest.approx(50.0, rel=1e-6)
        assert fit.rate_constant_per_min > 10 and fit.sse == pytest.approx(0.0, abs=1e-9)
        assert all(math.isfinite(e) for e in fit.std_errors.values())

    @pytest.mark.parametrize(
        ("change", "message"),
        [
            ({"model": "second_order"}, "model must be one of"),
            ({"std_errors": [1.0]}, "std_errors must be a mapping"),
            ({"at_bound": "max_recovery_pct"}, "at_bound must be a list"),
            ({"n_points": 9.0}, "n_points must be an integer"),
            ({"n_points": True}, "n_points must be an integer"),
            ({"sse": None}, "sse must be a number"),
            ({"std_errors": {"rate_constant_per_min": math.nan}}, "must be finite"),
            ({"extra": 1}, "flotation kinetics fit has unknown keys"),
        ],
    )
    def test_from_dict_checks(self, change: dict[str, Any], message: str) -> None:
        data = fit_first_order(time_min=APPVI_TIME_MIN, recovery_pct=APPVI_RECOVERY_PCT).to_dict()
        with pytest.raises(ValueError, match=message):
            FlotationKineticsFit.from_dict({**data, **change})
