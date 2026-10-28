"""The v0.1 slurry and granulometry API kept over the v2 core (decision 007, section 9).

These tests check the compatibility contract: same names, positional signatures and
result types as v0.1, with the values now coming from ``metalurgia.core``. The physics
itself is tested in ``tests/core/``. Physics checks of the retired legacy modules
``tests/test_conversions.py`` (v0.1) and ``tests/test_granulometry.py`` were migrated
there; the checks of v0.1 API details (mesh-count limits, column names, sorting) were
dropped (ROADMAP 9), except the ones below that pin behaviour existing callers rely on.

Layers: every class is ``regression`` (the v0.1 results are the approved baseline);
the input checks inside them are also ``validity``.
"""

from __future__ import annotations

import importlib.util

import numpy as np
import pytest

import metalurgia
from metalurgia.conversions import density_to_solids, mill_charge_level, solids_to_density
from metalurgia.core import fit_gaudin_schuhmann, fit_rosin_rammler, passing_size_um
from metalurgia.granulometry import GranulometricCurve
from metalurgia.granulometry import fit_gaudin_schumann as legacy_fit_ggs
from metalurgia.granulometry import fit_rosin_rammler as legacy_fit_rr

SIZES = [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38]
CUM_PASSING = [99.0, 95.0, 78.0, 55.0, 38.0, 22.0, 12.0, 7.5, 4.5, 3.0]
HAS_PANDAS = importlib.util.find_spec("pandas") is not None


@pytest.mark.regression
class TestSlurryWrappers:
    def test_still_exported_from_the_package(self) -> None:
        assert metalurgia.solids_to_density is solids_to_density
        assert metalurgia.density_to_solids is density_to_solids
        assert metalurgia.mill_charge_level is mill_charge_level

    def test_positional_signature_and_values(self) -> None:
        assert solids_to_density(2.7, 0) == pytest.approx(1.0)
        assert solids_to_density(2.7, 100) == pytest.approx(2.7)
        assert density_to_solids(2.7, 1.0) == pytest.approx(0.0)
        for pct in (20, 40, 60, 80):
            assert density_to_solids(2.7, solids_to_density(2.7, pct)) == pytest.approx(pct)

    @pytest.mark.validity
    @pytest.mark.parametrize("density", [0.9, 3.0])
    def test_density_to_solids_rejects_impossible_pulp_density(self, density: float) -> None:
        # Was a strict xfail in H0 (v0.1 gap); fixed in H1 by delegating to core.pulp.
        with pytest.raises(ValueError, match="pulp_density must be in"):
            density_to_solids(2.7, density)

    @pytest.mark.validity
    @pytest.mark.parametrize(
        ("call", "name"),
        [
            (lambda: solids_to_density(0.0, 50.0), "specific_gravity"),
            (lambda: solids_to_density(-2.7, 50.0), "specific_gravity"),
            (lambda: solids_to_density(2.7, -0.1), "percent_solids"),
            (lambda: solids_to_density(2.7, 100.1), "percent_solids"),
            (lambda: density_to_solids(1.0, 1.2), "specific_gravity"),
            (lambda: density_to_solids(2.7, 0.0), "pulp_density"),
        ],
    )
    def test_v01_messages_name_the_v01_arguments(self, call: object, name: str) -> None:
        with pytest.raises(ValueError, match=name):
            call()  # type: ignore[operator]

    @pytest.mark.validity
    def test_mill_charge_level_unchanged(self) -> None:
        # (1.13 - 1.26 H/D) * 100: H/D = 0.5 gives 50 %, H = 0 gives 113 %.
        assert mill_charge_level(1.0, 2.0) == pytest.approx(50.0)
        assert mill_charge_level(0.0, 2.0) == pytest.approx(113.0)
        for args in ((1.0, 0.0), (-1.0, 2.0), (3.0, 2.0)):
            with pytest.raises(ValueError):
                mill_charge_level(*args)


@pytest.mark.regression
class TestGranulometricCurve:
    def test_interpolation_matches_the_core(self) -> None:
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        for method in ("loglog", "semilog", "linear"):
            assert curve.d_size(80, method=method) == passing_size_um(
                sizes_um=SIZES, passing_pct=CUM_PASSING, percent_passing=80, method=method
            )
        assert curve.d80() == curve.d_size(80)
        assert curve.d50() == curve.d_size(50)

    @pytest.mark.validity
    def test_sorts_and_validates_like_v01(self) -> None:
        curve = GranulometricCurve([100, 50, 200], [80, 50, 95])
        assert curve.sizes.tolist() == [50, 100, 200]
        for args, message in (
            (([100, 200], [50, 80]), "between 3 and 25"),
            (([100, 200, 300], [50, 80]), "same length"),
            (([0, 100, 200], [10, 50, 80]), "positive"),
            (([50, 100, 200], [10, 50, 110]), "between 0 and 100"),
        ):
            with pytest.raises(ValueError, match=message):
                GranulometricCurve(*args)
        with pytest.raises(ValueError, match="Unknown method"):
            curve.d_size(50, method="spline")

    @pytest.mark.skipif(not HAS_PANDAS, reason="needs the pandas extra")
    def test_to_dataframe(self) -> None:
        assert GranulometricCurve(SIZES, CUM_PASSING).to_dataframe().shape == (10, 2)


@pytest.mark.regression
class TestLegacyFits:
    def test_rosin_rammler_delegates_to_the_core(self) -> None:
        curve = GranulometricCurve(SIZES, CUM_PASSING)
        result = legacy_fit_rr(curve)
        core = fit_rosin_rammler(sizes_um=SIZES, passing_pct=CUM_PASSING)
        assert (result.k, result.n, result.r_squared) == (core.k_um, core.n, core.r_squared)
        assert len(result.fitted_values) == len(SIZES)
        assert result.d80() == pytest.approx(core.passing_size_um(percent_passing=80))

    def test_gaudin_schumann_keeps_points_at_100_percent(self) -> None:
        # v0.1 fitted every point with F > 0, including those at 100 %.
        sizes, passing = [100, 200, 400, 800], [30.0, 55.0, 100.0, 100.0]
        result = legacy_fit_ggs(GranulometricCurve(sizes, passing))
        core = fit_gaudin_schuhmann(sizes_um=sizes, passing_pct=passing)
        assert (result.k, result.m) == (core.k_um, core.m)
        assert max(result.fitted_values) <= 100.0

    @pytest.mark.validity
    def test_need_two_usable_points(self) -> None:
        with pytest.raises(ValueError, match="At least 2"):
            legacy_fit_rr(GranulometricCurve([50, 100, 200], [0.0, 100.0, 100.0]))
        with pytest.raises(ValueError, match="At least 2"):
            legacy_fit_ggs(GranulometricCurve([50, 100, 200], [0.0, 0.0, 10.0]))

    @pytest.mark.validity
    def test_degenerate_fits_now_raise(self) -> None:
        # v0.1 returned k = inf here; since H1 the core refuses the fit (CHANGELOG).
        flat = GranulometricCurve([300, 600, 1200], [40.0, 40.0, 40.0])
        for fit in (legacy_fit_rr, legacy_fit_ggs):
            with pytest.raises(ValueError, match="^passing_pct"):
                fit(flat)

    def test_plateau_returns_the_smallest_size(self) -> None:
        # Changed in H1 (CHANGELOG): v0.1 returned 521 µm.
        assert GranulometricCurve([277, 521, 1000], [20, 20, 90]).d_size(20) == 277.0

    @pytest.mark.validity
    def test_booleans_are_rejected(self) -> None:
        with pytest.raises(ValueError, match="specific_gravity"):
            solids_to_density(True, 50.0)

    def test_recovers_known_parameters(self) -> None:
        sizes = np.array([38, 53, 75, 106, 150, 212, 300, 425, 600, 850], dtype=float)
        rr = 100.0 * (1.0 - np.exp(-((sizes / 500.0) ** 1.2)))
        result = legacy_fit_rr(GranulometricCurve(sizes.tolist(), rr.tolist()))
        assert (result.k, result.n) == (pytest.approx(500.0), pytest.approx(1.2))
