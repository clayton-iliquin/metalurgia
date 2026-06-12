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
