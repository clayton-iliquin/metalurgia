"""Gates-Gaudin-Schuhmann distribution and fit (``core.psd.gaudin_schuhmann``).

Model card: ``docs/models/core.psd.gaudin_schuhmann.md``. Physics checks migrated from
the v0.1 ``tests/test_granulometry.py`` (``TestGaudinSchumann``, ``TestModelDSize``).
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
    GaudinSchuhmannFit,
    fit_gaudin_schuhmann,
    gaudin_schuhmann_passing_pct,
    passing_size_um,
)
from metalurgia.errors import ConvergenceError

k_values = st.floats(min_value=10.0, max_value=1e5)
m_values = st.floats(min_value=0.2, max_value=3.0)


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


def _ggs(x: Any, k: float, m: float) -> Any:
    return 100.0 * (x / k) ** m


def molycop_mid_sizes(sizes: list[float]) -> np.ndarray:
    """Moly-Cop pairs the passing at sieve i with sqrt(s[i-1] * s[i]) (s[0] with itself)."""
    s = np.asarray(sizes, dtype=float)
    return np.concatenate(([s[0]], np.sqrt(s[:-1] * s[1:])))


@pytest.mark.invariants
class TestInvariants:
    @given(k=k_values, m=m_values)
    def test_fit_recovers_exact_parameters(self, k: float, m: float) -> None:
        sizes = k * np.geomspace(0.01, 0.9, 8)
        fit = fit_gaudin_schuhmann(
            sizes_um=sizes, passing_pct=gaudin_schuhmann_passing_pct(size_um=sizes, k_um=k, m=m)
        )
        assert fit.k_um == pytest.approx(k, rel=1e-9)
        assert fit.m == pytest.approx(m, rel=1e-9)
        assert fit.r_squared == pytest.approx(1.0, abs=1e-12)

    @given(k=k_values, m=m_values, target=st.floats(1.0, 99.0))
    def test_passing_size_inverts_passing(self, k: float, m: float, target: float) -> None:
        fit = GaudinSchuhmannFit(k_um=k, m=m, r_squared=1.0, n_points=2)
        size = fit.passing_size_um(percent_passing=target)
        assert fit.passing_pct(size_um=size) == pytest.approx(target, rel=1e-9)

    @given(k=k_values, m=m_values)
    def test_passing_is_monotonic_and_capped_at_100(self, k: float, m: float) -> None:
        passing = gaudin_schuhmann_passing_pct(size_um=np.geomspace(1, 1e6, 50), k_um=k, m=m)
        assert np.all((passing >= 0) & (passing <= 100))
        assert np.all(np.diff(passing) >= 0)

    @given(k=k_values, m=m_values)
    def test_json_round_trip(self, k: float, m: float) -> None:
        fit = GaudinSchuhmannFit(k_um=k, m=m, r_squared=0.9, n_points=4)
        assert GaudinSchuhmannFit.from_dict(json.loads(json.dumps(fit.to_dict()))) == fit

    # The first call imports scipy.optimize, which can exceed the dev-profile deadline.
    @settings(deadline=None)
    @given(k=k_values, shape=m_values, noise=st.lists(st.floats(-0.5, 0.5), min_size=8, max_size=8))
    def test_nonlinear_fit_is_no_worse_in_percent_passing(
        self, k: float, shape: float, noise: list[float]
    ) -> None:
        # On noisy data the nonlinear fit minimises the squared error in % passing, so it
        # can never do worse there than the linearised fit it starts from.
        sizes = k * np.geomspace(0.2, 0.9, 8)
        clean = gaudin_schuhmann_passing_pct(size_um=sizes, k_um=k, m=shape)
        passing = np.clip(clean + np.array(noise), 0.5, 99.5)
        passing = np.maximum.accumulate(passing)
        if np.unique(passing).size < 3:
            return
        try:
            linear = fit_gaudin_schuhmann(sizes_um=sizes, passing_pct=passing)
            nonlinear = fit_gaudin_schuhmann(
                sizes_um=sizes, passing_pct=passing, method="nonlinear"
            )
        except ValueError:
            return

        def sse(fit: Any) -> float:
            model = _ggs(sizes, fit.k_um, fit.m)
            return float(np.sum((model - passing) ** 2))

        assert sse(nonlinear) <= sse(linear) * (1 + 1e-9) + 1e-12

    # The first call imports scipy.optimize, which can exceed the dev-profile deadline.
    @settings(deadline=None)
    @given(k=k_values, shape=m_values)
    def test_nonlinear_fit_recovers_exact_parameters(self, k: float, shape: float) -> None:
        sizes = k * np.geomspace(0.2, 0.9, 8)
        passing = gaudin_schuhmann_passing_pct(size_um=sizes, k_um=k, m=shape)
        fit = fit_gaudin_schuhmann(sizes_um=sizes, passing_pct=passing, method="nonlinear")
        assert fit.k_um == pytest.approx(k, rel=1e-7)
        assert fit.m == pytest.approx(shape, rel=1e-7)
        assert GaudinSchuhmannFit.from_dict(json.loads(json.dumps(fit.to_dict()))) == fit


@pytest.mark.reference
class TestReference:
    """Definition-based checks of the GGS distribution, NOT a worked example.

    The v0.1 test cited a web worked example (K = 2000 µm, m = 0.85, P80 ≈ 1540 µm) that
    could not be verified for H1; it is not used as a reference (model card).
    """

    def test_power_law_and_size_modulus(self) -> None:
        assert gaudin_schuhmann_passing_pct(size_um=2000.0, k_um=2000.0, m=0.85) == 100.0
        assert gaudin_schuhmann_passing_pct(size_um=1000.0, k_um=2000.0, m=0.85) == (
            pytest.approx(100 * 0.5**0.85, rel=1e-15)
        )

    def test_p80_analytic_inverse(self) -> None:
        # x80 = k 0.8^(1/m), from inverting F = 100 (x/k)^m.
        fit = GaudinSchuhmannFit(k_um=2000.0, m=0.85, r_squared=1.0, n_points=2)
        assert fit.passing_size_um(percent_passing=80) == pytest.approx(
            2000 * 0.8 ** (1 / 0.85), rel=1e-12
        )

    def test_loglog_interpolation_reproduces_the_model(self) -> None:
        sizes = np.array([300.0, 425.0, 600.0, 850.0, 1180.0, 1700.0, 2000.0])
        passing = gaudin_schuhmann_passing_pct(size_um=sizes, k_um=2000.0, m=0.85)
        got = passing_size_um(sizes_um=sizes, passing_pct=passing, percent_passing=80)
        assert got == pytest.approx(2000 * 0.8 ** (1 / 0.85), rel=1e-9)

    def test_napier1996_table_a3_2_crusher_product(self) -> None:
        """NAPIER1996, Table A3.2 and Figure A3.6, pp. 384-385: crusher product.

        Printed: k = 22.9 mm (±0.05) and m = 0.715 (±0.0005) for Eq. A3.3. The printed
        parameters come from an unweighted nonlinear least-squares fit of the power law
        (not capped at 100 %) on cumulative % passing using all nine sieves (decision
        008); the default linearised fit gives m ≈ 0.764.
        """
        fit = crusher_stream().fit_gaudin_schuhmann(method="nonlinear")
        assert fit.n_points == 9 and fit.method == "nonlinear"
        assert fit.k_um / 1000 == pytest.approx(22.9, abs=0.05)
        assert fit.m == pytest.approx(0.715, abs=0.0005)
        assert crusher_stream().fit_gaudin_schuhmann().m == pytest.approx(0.764, abs=0.001)


@pytest.mark.oracle(tool="molycop", model_id="core.psd.gaudin_schuhmann")
class TestOracle:
    """``Utilities_Size Distribution GGS-RR.xlsx``, sheets ``Model GGS`` and sieving tests.

    The Moly-Cop pairing of sizes (geometric mid-sizes) and point set (every point,
    including those at 100 % passing) are rebuilt here to compare the regression itself;
    see the model card for the library's own choices.
    """

    def test_case(self, oracle_case: dict[str, Any]) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        mid = molycop_mid_sizes(i["sizes_um"])
        # The workbook's cumulative sums reach 100.00000000000004 %: clip the rounding.
        passing = np.minimum(np.asarray(i["passing_pct"]), 100.0)
        fit = fit_gaudin_schuhmann(sizes_um=mid, passing_pct=passing)
        assert fit.m == pytest.approx(e["slope_log10"], rel=rel)
        assert 2.0 - fit.m * math.log10(fit.k_um) == pytest.approx(e["intercept_log10"], rel=rel)
        fitted = gaudin_schuhmann_passing_pct(size_um=mid, k_um=fit.k_um, m=fit.m)
        assert fitted.tolist() == pytest.approx(e["fitted_passing_pct"], rel=rel)
        for target, key in ((80, "fitted_p80_um"), (50, "fitted_p50_um")):
            if key not in e:
                continue
            got = passing_size_um(
                sizes_um=i["sizes_um"], passing_pct=fitted, percent_passing=target
            )
            assert got == pytest.approx(e[key], rel=rel)


@pytest.mark.validity
class TestValidity:
    def test_needs_two_points(self) -> None:
        with pytest.raises(ValueError, match="at least two"):
            fit_gaudin_schuhmann(sizes_um=[100], passing_pct=[50])

    def test_rejects_points_at_zero(self) -> None:
        with pytest.raises(ValueError, match="> 0"):
            fit_gaudin_schuhmann(sizes_um=[100, 200], passing_pct=[0, 50])

    def test_accepts_points_at_100_percent(self) -> None:
        fit = fit_gaudin_schuhmann(sizes_um=[100, 200, 400], passing_pct=[40, 70, 100])
        assert fit.n_points == 3

    def test_rejects_a_decreasing_curve(self) -> None:
        with pytest.raises(ValueError, match="non-positive"):
            fit_gaudin_schuhmann(sizes_um=[100, 200], passing_pct=[60, 30])

    @pytest.mark.parametrize(
        ("kwargs", "name"), [({"k_um": -1, "m": 1}, "k_um"), ({"k_um": 1, "m": 0}, "m")]
    )
    def test_model_parameters(self, kwargs: dict[str, float], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            gaudin_schuhmann_passing_pct(size_um=10.0, **kwargs)

    def test_passing_size_target(self) -> None:
        fit = GaudinSchuhmannFit(k_um=1.0, m=1.0, r_squared=1.0, n_points=2)
        with pytest.raises(ValueError, match="percent_passing"):
            fit.passing_size_um(percent_passing=100)

    def test_from_dict_rejects_missing_keys(self) -> None:
        with pytest.raises(ValueError, match="missing keys"):
            GaudinSchuhmannFit.from_dict({"k_um": 1, "m": 1})

    @pytest.mark.parametrize(
        ("sizes", "passing"),
        [([1873, 2786], [32.7, 32.7]), ([100, 200, 400], [50.0, 50.0, 50.0])],
    )
    def test_curves_without_spread_are_refused(
        self, sizes: list[float], passing: list[float]
    ) -> None:
        with pytest.raises(ValueError, match="^passing_pct"):
            fit_gaudin_schuhmann(sizes_um=sizes, passing_pct=passing)

    def test_too_flat_a_curve_gives_no_finite_modulus(self) -> None:
        with pytest.raises(ValueError, match="^passing_pct.*not finite"):
            fit_gaudin_schuhmann(sizes_um=[1000, 1001], passing_pct=[50.0, 50.0000001])

    @pytest.mark.parametrize("n_points", [True, 0, -2, 2.5, "3", None])
    def test_from_dict_validates_n_points(self, n_points: object) -> None:
        data = {"k_um": 1.0, "m": 1.0, "r_squared": 1.0, "n_points": n_points}
        with pytest.raises(ValueError, match="^n_points"):
            GaudinSchuhmannFit.from_dict(data)

    def test_from_dict_accepts_integral_n_points(self) -> None:
        data = {"k_um": 1.0, "m": 1.0, "r_squared": 1.0, "n_points": 3.0}
        assert GaudinSchuhmannFit.from_dict(data).n_points == 3

    @pytest.mark.parametrize("size", [True, [1.0, False], "10"])
    def test_model_rejects_booleans_and_text(self, size: object) -> None:
        with pytest.raises(ValueError, match="size_um"):
            gaudin_schuhmann_passing_pct(size_um=size, k_um=1.0, m=1.0)

    def test_unknown_fit_method(self) -> None:
        with pytest.raises(ValueError, match="^method"):
            fit_gaudin_schuhmann(
                sizes_um=[100, 200, 400], passing_pct=[20, 50, 80], method="spline"
            )
        with pytest.raises(ValueError, match="^method"):
            GaudinSchuhmannFit.from_dict(
                {"k_um": 1.0, "m": 1.0, "r_squared": 1.0, "n_points": 2, "method": "x"}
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
            fit_gaudin_schuhmann(
                sizes_um=[100, 200, 400], passing_pct=[20, 50, 80], method="nonlinear"
            )
        assert info.value.iterations == 7 and info.value.residual == 12.5

    def test_direct_construction_validates_the_method(self) -> None:
        with pytest.raises(ValueError, match="^method"):
            GaudinSchuhmannFit(k_um=1.0, m=1.0, r_squared=1.0, n_points=2, method="spline")
        assert GaudinSchuhmannFit(k_um=1.0, m=1.0, r_squared=1.0, n_points=2).method == "linearized"
