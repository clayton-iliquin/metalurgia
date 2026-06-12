"""Tests for the granulometry module."""

import numpy as np
import pytest

from metalurgia.granulometry.curve import GranulometricCurve
from metalurgia.granulometry.models import fit_gaudin_schumann, fit_rosin_rammler
from metalurgia.granulometry.plotting import GranulometryPlot

# Realistic test data (descending order to also test sorting)
SIZES = [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38]
CUM_PASSING = [99.0, 95.0, 78.0, 55.0, 38.0, 22.0, 12.0, 7.5, 4.5, 3.0]


class TestGranulometricCurve:
    def test_construction_valid(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        assert len(curve.sizes) == 10

    def test_sorted_ascending(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        assert curve.sizes[0] < curve.sizes[-1]
        assert list(curve.sizes) == sorted(SIZES)

    def test_cum_passing_follows_sort(self):
        curve = GranulometricCurve([100, 50, 200], [80, 50, 95])
        assert list(curve.sizes) == [50, 100, 200]
        assert list(curve.cum_passing) == [50, 80, 95]

    def test_minimum_meshes(self):
        curve = GranulometricCurve([50, 100, 200], [30, 60, 90])
        assert len(curve.sizes) == 3

    def test_maximum_meshes(self):
        sizes = list(range(1, 26))
        passing = [float(i * 4) for i in range(1, 26)]
        curve = GranulometricCurve(sizes, passing)
        assert len(curve.sizes) == 25

    def test_too_few_meshes(self):
        with pytest.raises(ValueError, match="between 3 and 25"):
            GranulometricCurve([100, 200], [50, 80])

    def test_too_many_meshes(self):
        sizes = list(range(1, 27))
        passing = [float(i) for i in range(1, 27)]
        with pytest.raises(ValueError, match="between 3 and 25"):
            GranulometricCurve(sizes, passing)

    def test_mismatched_lengths(self):
        with pytest.raises(ValueError, match="same length"):
            GranulometricCurve([100, 200, 300], [50, 80])

    def test_negative_size(self):
        with pytest.raises(ValueError, match="positive"):
            GranulometricCurve([-1, 100, 200], [10, 50, 80])

    def test_zero_size(self):
        with pytest.raises(ValueError, match="positive"):
            GranulometricCurve([0, 100, 200], [10, 50, 80])

    def test_passing_above_100(self):
        with pytest.raises(ValueError, match="between 0 and 100"):
            GranulometricCurve([50, 100, 200], [10, 50, 110])

    def test_passing_below_0(self):
        with pytest.raises(ValueError, match="between 0 and 100"):
            GranulometricCurve([50, 100, 200], [-5, 50, 80])

    def test_to_dataframe(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        df = curve.to_dataframe()
        assert list(df.columns) == ["Size (microns)", "% Passing"]
        assert df.shape == (10, 2)

    def test_accepts_numpy_arrays(self):
        curve = GranulometricCurve(
            np.array([100, 200, 300]),
            np.array([30, 60, 90]),
        )
        assert len(curve.sizes) == 3


class TestRosinRammler:
    def test_fit_returns_valid_result(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = fit_rosin_rammler(curve)
        assert result.k > 0
        assert result.n > 0
        assert 0 <= result.r_squared <= 1.0
        assert len(result.fitted_values) == len(SIZES)
        assert len(result.sizes) == len(SIZES)

    def test_known_distribution(self):
        """Generate data from known RR params and recover them."""
        k_true, n_true = 500.0, 1.2
        sizes = np.array([38, 53, 75, 106, 150, 212, 300, 425, 600, 850])
        f = 100.0 * (1.0 - np.exp(-((sizes / k_true) ** n_true)))
        curve = GranulometricCurve(sizes.tolist(), f.tolist())
        result = fit_rosin_rammler(curve)
        assert result.k == pytest.approx(k_true, rel=0.01)
        assert result.n == pytest.approx(n_true, rel=0.01)
        assert result.r_squared == pytest.approx(1.0, abs=0.01)

    def test_fitted_values_in_range(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = fit_rosin_rammler(curve)
        for v in result.fitted_values:
            assert 0 <= v <= 100

    def test_to_dataframe(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = fit_rosin_rammler(curve)
        df = result.to_dataframe()
        assert "Size (microns)" in df.columns
        assert "% Passing (RR)" in df.columns
        assert df.shape == (10, 2)


class TestGaudinSchumann:
    def test_fit_returns_valid_result(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = fit_gaudin_schumann(curve)
        assert result.k > 0
        assert result.m > 0
        assert 0 <= result.r_squared <= 1.0
        assert len(result.fitted_values) == len(SIZES)

    def test_known_distribution(self):
        """Generate data from known GGS params and recover them."""
        k_true, m_true = 10000.0, 0.8
        sizes = np.array([38, 75, 150, 300, 600, 1200, 2400, 4800])
        f = 100.0 * (sizes / k_true) ** m_true
        curve = GranulometricCurve(sizes.tolist(), f.tolist())
        result = fit_gaudin_schumann(curve)
        assert result.k == pytest.approx(k_true, rel=0.05)
        assert result.m == pytest.approx(m_true, rel=0.05)

    def test_fitted_values_clamped(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = fit_gaudin_schumann(curve)
        for v in result.fitted_values:
            assert 0 <= v <= 100

    def test_to_dataframe(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = fit_gaudin_schumann(curve)
        df = result.to_dataframe()
        assert "Size (microns)" in df.columns
        assert "% Passing (GGS)" in df.columns
        assert df.shape == (10, 2)


class TestDSize:
    """d-value interpolation (D80/F80/P80, D50).

    Reference values come from published industry documentation:

    - Gaudin-Schuhmann percentile formula and worked example
      (myengineeringtools.com, "Gaudin-Schuhmann Distribution Parameters"):
      P80 = K * 0.8^(1/m); with K = 2000 um and m = 0.85, P80 ~= 1540 um.
    - Percentile interpolation in log-size space
      (myengineeringtools.com, "Particle Size Distribution by Sieve Analysis").
    - Bracketing two data points and interpolating, with PSDs traditionally
      straight on log-log axes (A. Doll, "Which particle size distribution
      model to use?", SAGMILLING.COM; F. Bond 1952). The GMG Bond Efficiency
      guideline (2021) leaves the exact interpolation method to each lab.
    """

    def _ggs_curve(self, k=2000.0, m=0.85):
        # Exact Gaudin-Schumann data sampled at standard sieve sizes (um)
        sizes = np.array([300.0, 425.0, 600.0, 850.0, 1180.0, 1700.0, 2000.0])
        f = 100.0 * (sizes / k) ** m
        return GranulometricCurve(sizes.tolist(), f.tolist())

    def test_documented_ggs_p80_example(self):
        # K=2000 um, m=0.85 => P80 = 2000 * 0.8^(1/0.85) ~= 1540 um
        # (myengineeringtools.com worked example; exact value 1538.2 um).
        # Log-log interpolation is exact on GGS data because the
        # distribution is a straight line on log-log axes.
        curve = self._ggs_curve()
        expected = 2000.0 * 0.8 ** (1.0 / 0.85)
        assert curve.d80() == pytest.approx(expected, rel=1e-9)
        assert curve.d80() == pytest.approx(1540.0, rel=0.005)

    def test_documented_ggs_d50(self):
        # Same documented formula at 50%: d50 = K * 0.5^(1/m)
        curve = self._ggs_curve()
        expected = 2000.0 * 0.5 ** (1.0 / 0.85)
        assert curve.d50() == pytest.approx(expected, rel=1e-9)

    def test_semilog_matches_documented_formula(self):
        # myengineeringtools.com formula: linear interpolation of log(d)
        # against % passing between the two bracketing sieves.
        curve = GranulometricCurve(
            [850, 1180, 1700, 2360], [55.0, 64.0, 87.0, 99.0]
        )
        # bracketing pair for 80%: (1180 um, 64%) and (1700 um, 87%)
        log_d80 = np.log(1180) + (80.0 - 64.0) / (87.0 - 64.0) * (
            np.log(1700) - np.log(1180)
        )
        assert curve.d80(method="semilog") == pytest.approx(np.exp(log_d80))

    def test_linear_matches_numpy_interp(self):
        curve = GranulometricCurve(
            [850, 1180, 1700, 2360], [55.0, 64.0, 87.0, 99.0]
        )
        expected = np.interp(80.0, [55.0, 64.0, 87.0, 99.0], [850, 1180, 1700, 2360])
        assert curve.d_size(80, method="linear") == pytest.approx(expected)

    def test_exact_data_point_returned(self):
        # When the target % passing is a measured point, all methods must
        # return that sieve size exactly (no interpolation needed).
        curve = GranulometricCurve([425, 850, 1700], [38.0, 80.0, 95.0])
        for method in ("loglog", "semilog", "linear"):
            assert curve.d80(method=method) == pytest.approx(850.0)

    def test_d50_smaller_than_d80(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        assert curve.d50() < curve.d80()

    def test_methods_agree_within_bracket(self):
        # All methods interpolate within the same bracketing sieves, so
        # results must lie between those sieve sizes.
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        for method in ("loglog", "semilog", "linear"):
            d80 = curve.d80(method=method)
            assert 2000 < d80 < 4750  # 78% @ 2000 um, 95% @ 4750 um

    def test_out_of_range_raises(self):
        curve = GranulometricCurve([425, 850, 1700], [38.0, 60.0, 75.0])
        with pytest.raises(ValueError, match="outside"):
            curve.d80()  # data only reaches 75% passing

    def test_invalid_percent_raises(self):
        curve = GranulometricCurve([425, 850, 1700], [38.0, 60.0, 75.0])
        with pytest.raises(ValueError, match="percent_passing"):
            curve.d_size(0)
        with pytest.raises(ValueError, match="percent_passing"):
            curve.d_size(100)

    def test_unknown_method_raises(self):
        curve = GranulometricCurve([425, 850, 1700], [38.0, 60.0, 75.0])
        with pytest.raises(ValueError, match="Unknown method"):
            curve.d_size(50, method="spline")

    def test_non_monotonic_curve_raises(self):
        curve = GranulometricCurve([425, 850, 1700], [38.0, 30.0, 75.0])
        with pytest.raises(ValueError, match="non-decreasing"):
            curve.d50()

    def test_loglog_skips_zero_passing_points(self):
        # A 0% passing point is undefined in log space and must be ignored,
        # not crash the interpolation.
        curve = GranulometricCurve([212, 425, 850, 1700], [0.0, 38.0, 60.0, 85.0])
        d80 = curve.d80()
        assert 850 < d80 < 1700


class TestModelDSize:
    """Percentile sizes from fitted RR / GGS models (analytic inverses)."""

    def test_ggs_documented_p80_example(self):
        # Fit exact GGS data (K=2000, m=0.85) and check the documented
        # worked example: P80 = 2000 * 0.8^(1/0.85) ~= 1540 um
        # (myengineeringtools.com, Gaudin-Schuhmann reference sheet).
        sizes = np.array([300.0, 425.0, 600.0, 850.0, 1180.0, 1700.0])
        f = 100.0 * (sizes / 2000.0) ** 0.85
        result = fit_gaudin_schumann(GranulometricCurve(sizes.tolist(), f.tolist()))
        assert result.d80() == pytest.approx(2000.0 * 0.8 ** (1.0 / 0.85), rel=1e-3)
        assert result.d80() == pytest.approx(1540.0, rel=0.005)

    def test_rr_classic_63_2_property(self):
        # Classic Rosin-Rammler property (Wills' Mineral Processing
        # Technology): at x = k, cumulative passing = 100*(1 - 1/e) = 63.21%.
        k_true, n_true = 500.0, 1.2
        sizes = np.array([38, 53, 75, 106, 150, 212, 300, 425, 600, 850])
        f = 100.0 * (1.0 - np.exp(-((sizes / k_true) ** n_true)))
        result = fit_rosin_rammler(GranulometricCurve(sizes.tolist(), f.tolist()))
        f_at_k = 100.0 * (1.0 - np.exp(-1.0))  # 63.212...
        assert result.d_size(f_at_k) == pytest.approx(k_true, rel=1e-3)

    def test_rr_d80_analytic_inverse(self):
        # x80 = k * (ln 5)^(1/n), from inverting F(x) = 100*(1-exp(-(x/k)^n))
        k_true, n_true = 500.0, 1.2
        sizes = np.array([38, 53, 75, 106, 150, 212, 300, 425, 600, 850])
        f = 100.0 * (1.0 - np.exp(-((sizes / k_true) ** n_true)))
        result = fit_rosin_rammler(GranulometricCurve(sizes.tolist(), f.tolist()))
        assert result.d80() == pytest.approx(
            k_true * np.log(5.0) ** (1.0 / n_true), rel=1e-3
        )

    def test_model_d50_smaller_than_d80(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        rr = fit_rosin_rammler(curve)
        ggs = fit_gaudin_schumann(curve)
        assert rr.d50() < rr.d80()
        assert ggs.d50() < ggs.d80()

    def test_model_matches_curve_interpolation(self):
        # On well-behaved RR data, the model d80 and the curve loglog
        # interpolation should agree closely (within a few percent).
        k_true, n_true = 500.0, 1.2
        sizes = np.array([38, 53, 75, 106, 150, 212, 300, 425, 600, 850])
        f = 100.0 * (1.0 - np.exp(-((sizes / k_true) ** n_true)))
        curve = GranulometricCurve(sizes.tolist(), f.tolist())
        result = fit_rosin_rammler(curve)
        assert result.d80() == pytest.approx(curve.d80(), rel=0.05)

    def test_invalid_percent_raises(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        rr = fit_rosin_rammler(curve)
        ggs = fit_gaudin_schumann(curve)
        for model in (rr, ggs):
            with pytest.raises(ValueError, match="percent_passing"):
                model.d_size(0)
            with pytest.raises(ValueError, match="percent_passing"):
                model.d_size(100)


try:
    import matplotlib
    matplotlib.use("Agg")
    _HAS_MATPLOTLIB = True
except (ImportError, Exception):
    _HAS_MATPLOTLIB = False


@pytest.mark.skipif(not _HAS_MATPLOTLIB, reason="matplotlib not available or broken")
class TestGranulometryPlot:
    def test_figure_creation(self):

        curve = GranulometricCurve(SIZES, CUM_PASSING)
        plot = GranulometryPlot()
        plot.add_curve(curve, label="Test")
        fig = plot.figure()
        assert fig is not None
        ax = fig.axes[0]
        assert ax.get_xscale() == "log"
        assert ax.get_yscale() == "log"

    def test_with_models(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        plot = GranulometryPlot()
        plot.add_curve(curve, label="Exp", rr=True, ggs=True)
        fig = plot.figure()
        ax = fig.axes[0]
        # 3 lines: Exp + GGS + RR
        assert len(ax.lines) >= 3

    def test_multiple_curves(self):
        curve1 = GranulometricCurve(SIZES, CUM_PASSING)
        curve2 = GranulometricCurve(
            [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
            [98.0, 90.0, 70.0, 48.0, 30.0, 18.0, 10.0, 6.0, 3.5, 2.0],
        )
        plot = GranulometryPlot(title="Comparison")
        plot.add_curve(curve1, label="Feed")
        plot.add_curve(curve2, label="Product")
        fig = plot.figure()
        ax = fig.axes[0]
        assert len(ax.lines) == 2

    def test_reference_lines(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        plot = GranulometryPlot()
        plot.add_curve(curve)
        plot.add_hline(80.0)
        plot.add_vline(150.0)
        fig = plot.figure()
        assert fig is not None

    def test_custom_color_marker(self):
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        plot = GranulometryPlot()
        plot.add_curve(curve, label="Custom", color="green", marker="^")
        fig = plot.figure()
        ax = fig.axes[0]
        line = ax.lines[0]
        assert line.get_color() == "green"
