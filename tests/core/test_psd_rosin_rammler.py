"""Rosin-Rammler distribution and fit (``core.psd.rosin_rammler``), one class per layer.

Model card: ``docs/models/core.psd.rosin_rammler.md``. Physics checks migrated from the
v0.1 ``tests/test_granulometry.py`` (``TestRosinRammler``, ``TestModelDSize``).
"""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from metalurgia.core import SizeSeries, Stream
from metalurgia.core.psd import (
    RosinRammlerFit,
    fit_rosin_rammler,
    passing_size_um,
    rosin_rammler_passing_pct,
)
from metalurgia.errors import ConvergenceError

SIZES = np.array([38, 53, 75, 106, 150, 212, 300, 425, 600, 850], dtype=float)
k_values = st.floats(min_value=10.0, max_value=1e5)
n_values = st.floats(min_value=0.3, max_value=3.0)


# NAPIER1996, Table A3.2 (p. 384): crusher product. The size column is headed "µm" in the
# book but holds millimetres (Figure A3.6 is plotted in mm); here converted to µm.
CRUSHER_SIZES_UM = [25400, 19000, 13200, 9500, 6700, 3350, 2360, 1700, 1180]
CRUSHER_RETAINED_PCT = [0.5, 5.1, 19.3, 19.9, 18.2, 15.1, 4.5, 3.2, 3.0, 11.2]


def crusher_stream() -> Stream:
    return Stream.from_retained(
        size_series=SizeSeries(sizes_um=CRUSHER_SIZES_UM),
        retained=CRUSHER_RETAINED_PCT,
        solids_tph=1.0,
        water_m3h=0.0,
        solids_density_tm3=2.7,
    )


def _rr(x: Any, k: float, n: float) -> Any:
    return 100.0 * (1.0 - np.exp(-((x / k) ** n)))


def molycop_mid_sizes(sizes: list[float]) -> np.ndarray:
    """Moly-Cop pairs the passing at sieve i with sqrt(s[i-1] * s[i]) (s[0] with itself)."""
    s = np.asarray(sizes, dtype=float)
    return np.concatenate(([s[0]], np.sqrt(s[:-1] * s[1:])))


@pytest.mark.invariants
class TestInvariants:
    @given(k=k_values, n=n_values)
    def test_fit_recovers_exact_parameters(self, k: float, n: float) -> None:
        sizes = k * np.geomspace(0.2, 2.0, 8)
        fit = fit_rosin_rammler(
            sizes_um=sizes, passing_pct=rosin_rammler_passing_pct(size_um=sizes, k_um=k, n=n)
        )
        assert fit.k_um == pytest.approx(k, rel=1e-9)
        assert fit.n == pytest.approx(n, rel=1e-9)
        assert fit.r_squared == pytest.approx(1.0, abs=1e-12)

    @given(k=k_values, n=n_values, target=st.floats(1.0, 99.0))
    def test_passing_size_inverts_passing(self, k: float, n: float, target: float) -> None:
        fit = RosinRammlerFit(k_um=k, n=n, r_squared=1.0, n_points=2)
        size = fit.passing_size_um(percent_passing=target)
        assert fit.passing_pct(size_um=size) == pytest.approx(target, rel=1e-9)

    @given(k=k_values, n=n_values)
    def test_passing_is_monotonic_and_bounded(self, k: float, n: float) -> None:
        passing = rosin_rammler_passing_pct(size_um=np.geomspace(1, 1e6, 50), k_um=k, n=n)
        assert np.all((passing >= 0) & (passing <= 100))
        assert np.all(np.diff(passing) >= 0)

    @given(k=k_values, n=n_values)
    def test_json_round_trip(self, k: float, n: float) -> None:
        fit = RosinRammlerFit(k_um=k, n=n, r_squared=0.99, n_points=5)
        assert RosinRammlerFit.from_dict(json.loads(json.dumps(fit.to_dict()))) == fit

    # The first call imports scipy.optimize, which can exceed the dev-profile deadline.
    @settings(deadline=None)
    @given(k=k_values, shape=n_values, noise=st.lists(st.floats(-0.5, 0.5), min_size=8, max_size=8))
    def test_nonlinear_fit_is_no_worse_in_percent_passing(
        self, k: float, shape: float, noise: list[float]
    ) -> None:
        # On noisy data the nonlinear fit minimises the squared error in % passing, so it
        # can never do worse there than the linearised fit it starts from.
        sizes = k * np.geomspace(0.2, 0.9, 8)
        clean = rosin_rammler_passing_pct(size_um=sizes, k_um=k, n=shape)
        passing = np.clip(clean + np.array(noise), 0.5, 99.5)
        passing = np.maximum.accumulate(passing)
        if np.unique(passing).size < 3:
            return
        try:
            linear = fit_rosin_rammler(sizes_um=sizes, passing_pct=passing)
            nonlinear = fit_rosin_rammler(sizes_um=sizes, passing_pct=passing, method="nonlinear")
        except ValueError:
            return

        def sse(fit: Any) -> float:
            model = _rr(sizes, fit.k_um, fit.n)
            return float(np.sum((model - passing) ** 2))

        assert sse(nonlinear) <= sse(linear) * (1 + 1e-9) + 1e-12

    # The first call imports scipy.optimize, which can exceed the dev-profile deadline.
    @settings(deadline=None)
    @given(k=k_values, shape=n_values)
    def test_nonlinear_fit_recovers_exact_parameters(self, k: float, shape: float) -> None:
        sizes = k * np.geomspace(0.2, 0.9, 8)
        passing = rosin_rammler_passing_pct(size_um=sizes, k_um=k, n=shape)
        fit = fit_rosin_rammler(sizes_um=sizes, passing_pct=passing, method="nonlinear")
        assert fit.k_um == pytest.approx(k, rel=1e-7)
        assert fit.n == pytest.approx(shape, rel=1e-7)
        assert RosinRammlerFit.from_dict(json.loads(json.dumps(fit.to_dict()))) == fit


@pytest.mark.reference
class TestReference:
    """Definition-based checks of the Rosin-Rammler distribution, NOT a worked example.

    No published worked example of a Rosin-Rammler fit could be verified for H1 (model
    card). These check the defining properties of the distribution.
    """

    def test_63_2_percent_passes_at_k(self) -> None:
        # At x = k: F = 100 (1 - 1/e) = 63.21 %, the classic Rosin-Rammler property.
        assert rosin_rammler_passing_pct(size_um=500.0, k_um=500.0, n=1.2) == pytest.approx(
            100 * (1 - math.exp(-1)), rel=1e-15
        )

    def test_p80_analytic_inverse(self) -> None:
        # x80 = k (ln 5)^(1/n), from inverting F = 100 (1 - exp(-(x/k)^n)).
        fit = RosinRammlerFit(k_um=500.0, n=1.2, r_squared=1.0, n_points=2)
        assert fit.passing_size_um(percent_passing=80) == pytest.approx(
            500 * math.log(5) ** (1 / 1.2), rel=1e-12
        )

    def test_model_p80_close_to_loglog_interpolation(self) -> None:
        passing = rosin_rammler_passing_pct(size_um=SIZES, k_um=500.0, n=1.2)
        interpolated = passing_size_um(sizes_um=SIZES, passing_pct=passing, percent_passing=80)
        fit = fit_rosin_rammler(sizes_um=SIZES, passing_pct=passing)
        assert fit.passing_size_um(percent_passing=80) == pytest.approx(interpolated, rel=0.02)

    def test_napier2014_section_13_5_p80_p50(self) -> None:
        """NAPIER2014 (Napier-Munn, *Statistical Methods for Mineral Engineers*, JKMRC,
        2014), section 13.5, pp. 553 and 558-559: P80 and P50 of the cyclone overflow of
        NAPIER1996 Table A3.2 from its printed Rosin-Rammler parameters (a = 50.5 µm,
        b = 0.893).

        Printed: P80 = 86.0 µm and P50 = 33.5 µm. This checks the model inverse, not a
        fit.
        """
        fit = RosinRammlerFit(k_um=50.5, n=0.893, r_squared=1.0, n_points=11)
        assert fit.passing_size_um(percent_passing=80) == pytest.approx(86.0, abs=0.05)
        assert fit.passing_size_um(percent_passing=50) == pytest.approx(33.5, abs=0.05)

    def test_napier1996_table_a3_2_crusher_product(self) -> None:
        """NAPIER1996, Table A3.2 and Figure A3.6, pp. 384-385: crusher product.

        Printed: a = 10.4 mm (±0.05) and b = 1.289 (±0.0005) for Eq. A3.5 (a = k_um,
        b = n). The printed parameters come from an unweighted nonlinear least-squares fit
        on cumulative % passing using all nine sieves (decision 008); the default
        linearised fit gives a ≈ 9.06 mm, b ≈ 1.203 and does not reproduce them.
        """
        stream = crusher_stream()
        assert stream.passing_pct.tolist() == pytest.approx(
            [99.5, 94.4, 75.1, 55.2, 37.0, 21.9, 17.4, 14.2, 11.2], abs=1e-9
        )
        fit = stream.fit_rosin_rammler(method="nonlinear")
        assert fit.n_points == 9 and fit.method == "nonlinear"
        assert fit.k_um / 1000 == pytest.approx(10.4, abs=0.05)
        assert fit.n == pytest.approx(1.289, abs=0.0005)
        assert stream.fit_rosin_rammler().k_um / 1000 == pytest.approx(9.06, abs=0.01)

    def test_napier1996_table_a3_2_ag_mill_product(self) -> None:
        """NAPIER1996, Table A3.2 (p. 384) and Figure A3.7 (parameters printed on p. 386):
        AG mill product, 1180 to 38 µm.

        Printed: a = 190.7 µm (±0.05) and b = 0.820 (±0.0005), from the same nonlinear fit
        on all eleven sieves.
        """
        stream = Stream.from_retained(
            size_series=SizeSeries(sizes_um=[1180, 850, 600, 425, 300, 212, 150, 106, 75, 53, 38]),
            retained=[4.2, 1.6, 3.0, 4.7, 8.5, 10.1, 12.7, 9.4, 9.3, 7.3, 5.9, 23.3],
            solids_tph=1.0,
            water_m3h=0.0,
            solids_density_tm3=2.7,
        )
        fit = stream.fit_rosin_rammler(method="nonlinear")
        assert fit.k_um == pytest.approx(190.7, abs=0.05)
        assert fit.n == pytest.approx(0.820, abs=0.0005)


@pytest.mark.oracle(tool="molycop", model_id="core.psd.rosin_rammler")
class TestOracle:
    """``Utilities_Size Distribution GGS-RR.xlsx``, sheets ``Model RR`` and sieving tests.

    The Moly-Cop pairing of sizes (geometric mid-sizes) is rebuilt here so that the
    regression itself is compared; the library pairs each passing with its sieve
    (documented difference in the model card).
    """

    def test_case(self, oracle_case: dict[str, Any]) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        mid = molycop_mid_sizes(i["sizes_um"])
        passing = np.asarray(i["passing_pct"])
        keep = 100.0 - passing > 0  # Moly-Cop leaves out the points with nothing retained
        fit = fit_rosin_rammler(sizes_um=mid[keep], passing_pct=passing[keep])
        assert fit.n == pytest.approx(e["slope_log10"], rel=rel)
        assert -fit.n * math.log10(fit.k_um) == pytest.approx(e["intercept_log10"], rel=rel)
        fitted = rosin_rammler_passing_pct(size_um=mid, k_um=fit.k_um, n=fit.n)
        assert fitted.tolist() == pytest.approx(e["fitted_passing_pct"], rel=rel)
        for target, key in ((80, "fitted_p80_um"), (50, "fitted_p50_um")):
            if key not in e:
                continue
            if e[key] == 0.0:
                # Moly-Cop writes 0 when the fitted column does not bracket the target at
                # the sieve sizes; the library refuses to extrapolate.
                with pytest.raises(ValueError, match="outside the measured range"):
                    passing_size_um(
                        sizes_um=i["sizes_um"], passing_pct=fitted, percent_passing=target
                    )
                continue
            got = passing_size_um(
                sizes_um=i["sizes_um"], passing_pct=fitted, percent_passing=target
            )
            assert got == pytest.approx(e[key], rel=rel)


@pytest.mark.validity
class TestValidity:
    def test_needs_two_points(self) -> None:
        with pytest.raises(ValueError, match="at least two"):
            fit_rosin_rammler(sizes_um=[100], passing_pct=[50])

    @pytest.mark.parametrize("bad", [0.0, 100.0])
    def test_rejects_points_at_0_or_100_percent(self, bad: float) -> None:
        with pytest.raises(ValueError, match="strictly between 0 and 100"):
            fit_rosin_rammler(sizes_um=[100, 200, 400], passing_pct=[20, 50, bad])

    def test_rejects_a_decreasing_curve(self) -> None:
        with pytest.raises(ValueError, match="non-positive"):
            fit_rosin_rammler(sizes_um=[100, 200], passing_pct=[60, 30])

    @pytest.mark.parametrize(
        ("kwargs", "name"), [({"k_um": 0, "n": 1}, "k_um"), ({"k_um": 1, "n": -1}, "n")]
    )
    def test_model_parameters(self, kwargs: dict[str, float], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            rosin_rammler_passing_pct(size_um=10.0, **kwargs)

    def test_negative_size(self) -> None:
        with pytest.raises(ValueError, match="size_um"):
            rosin_rammler_passing_pct(size_um=-1.0, k_um=1.0, n=1.0)

    @pytest.mark.parametrize("target", [0, 100])
    def test_passing_size_target(self, target: float) -> None:
        fit = RosinRammlerFit(k_um=1.0, n=1.0, r_squared=1.0, n_points=2)
        with pytest.raises(ValueError, match="percent_passing"):
            fit.passing_size_um(percent_passing=target)

    def test_from_dict_rejects_unknown_keys(self) -> None:
        with pytest.raises(ValueError, match="unknown keys"):
            RosinRammlerFit.from_dict({"k_um": 1, "n": 1, "r_squared": 1, "n_points": 2, "x": 0})

    @pytest.mark.parametrize(
        ("sizes", "passing"),
        [([1873, 2786], [32.7, 32.7]), ([100, 200, 400], [50.0, 50.0, 50.0])],
    )
    def test_curves_without_spread_are_refused(
        self, sizes: list[float], passing: list[float]
    ) -> None:
        with pytest.raises(ValueError, match="^passing_pct"):
            fit_rosin_rammler(sizes_um=sizes, passing_pct=passing)

    def test_too_flat_a_curve_gives_no_finite_modulus(self) -> None:
        with pytest.raises(ValueError, match="^passing_pct.*not finite"):
            fit_rosin_rammler(sizes_um=[1000, 1001], passing_pct=[50.0, 50.0000001])

    @pytest.mark.parametrize("n_points", [True, 0, -2, 2.5, "3", None])
    def test_from_dict_validates_n_points(self, n_points: object) -> None:
        data = {"k_um": 1.0, "n": 1.0, "r_squared": 1.0, "n_points": n_points}
        with pytest.raises(ValueError, match="^n_points"):
            RosinRammlerFit.from_dict(data)

    def test_from_dict_accepts_integral_n_points(self) -> None:
        data = {"k_um": 1.0, "n": 1.0, "r_squared": 1.0, "n_points": 3.0}
        assert RosinRammlerFit.from_dict(data).n_points == 3

    @pytest.mark.parametrize("size", [True, [1.0, False], "10"])
    def test_model_rejects_booleans_and_text(self, size: object) -> None:
        with pytest.raises(ValueError, match="size_um"):
            rosin_rammler_passing_pct(size_um=size, k_um=1.0, n=1.0)

    def test_unknown_fit_method(self) -> None:
        with pytest.raises(ValueError, match="^method"):
            fit_rosin_rammler(sizes_um=[100, 200, 400], passing_pct=[20, 50, 80], method="spline")
        with pytest.raises(ValueError, match="^method"):
            RosinRammlerFit.from_dict(
                {"k_um": 1.0, "n": 1.0, "r_squared": 1.0, "n_points": 2, "method": "x"}
            )

    def test_nonlinear_fit_that_does_not_converge(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import scipy.optimize

        class Stalled:
            x = np.array([0.0, 0.0])
            status = 0
            nfev = 7
            cost = 12.5
            message = "maximum number of function evaluations exceeded"

        monkeypatch.setattr(scipy.optimize, "least_squares", lambda *a, **k: Stalled())
        with pytest.raises(ConvergenceError, match="did not converge") as info:
            fit_rosin_rammler(
                sizes_um=[100, 200, 400], passing_pct=[20, 50, 80], method="nonlinear"
            )
        assert info.value.iterations == 7 and info.value.residual == 12.5

    def test_direct_construction_validates_the_method(self) -> None:
        with pytest.raises(ValueError, match="^method"):
            RosinRammlerFit(k_um=1.0, n=1.0, r_squared=1.0, n_points=2, method="spline")
        assert RosinRammlerFit(k_um=1.0, n=1.0, r_squared=1.0, n_points=2).method == "linearized"
