"""Passing-size interpolation (``core.psd.interpolation``), one class per layer.

Model card: ``docs/models/core.psd.interpolation.md``. Physics checks migrated from the
v0.1 ``tests/test_granulometry.py`` (``TestDSize``).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from metalurgia.core import SizeSeries, Stream
from metalurgia.core.psd import INTERPOLATION_METHODS, passing_size_um

methods = st.sampled_from(INTERPOLATION_METHODS)


@st.composite
def curves(draw: st.DrawFn) -> tuple[list[float], list[float]]:
    """A monotonic cumulative-passing curve on 3-15 distinct sieves."""
    n = draw(st.integers(min_value=3, max_value=15))
    sizes = sorted(
        draw(st.lists(st.floats(1.0, 1e5), min_size=n, max_size=n, unique=True)), reverse=True
    )
    passing = sorted(draw(st.lists(st.floats(0.0, 100.0), min_size=n, max_size=n)), reverse=True)
    return sizes, passing


def assert_like_molycop(
    sizes: Any, passing: Any, target: float, expected: float, rel: float
) -> None:
    """Compare a log-log passing size with a Moly-Cop D80/D50.

    Moly-Cop writes 0 when no pair of sieves strictly brackets the target (documented
    difference, model card). Then the library must return the sieve that sits exactly on
    the target if there is one, and otherwise refuse to extrapolate.
    """

    def got() -> float:
        return passing_size_um(sizes_um=sizes, passing_pct=passing, percent_passing=target)

    if expected != 0.0:
        assert got() == pytest.approx(expected, rel=rel)
        return
    on_target = [s for s, p in zip(sizes, passing) if p == target]
    if on_target:
        assert got() == min(on_target)
    else:
        with pytest.raises(ValueError, match="outside the measured range"):
            got()


@pytest.mark.invariants
class TestInvariants:
    @given(curve=curves(), target=st.floats(0.5, 99.5), method=methods)
    def test_result_lies_between_the_bracketing_sieves(
        self, curve: tuple[list[float], list[float]], target: float, method: str
    ) -> None:
        sizes, passing = curve
        keep = [p > 0 for p in passing] if method == "loglog" else [True] * len(passing)
        usable = [p for p, k in zip(passing, keep) if k]
        assume(usable and min(usable) <= target <= max(usable))
        size = passing_size_um(
            sizes_um=sizes, passing_pct=passing, percent_passing=target, method=method
        )
        # The smallest size that reaches the target, or one between it and the largest
        # size that stays below the target.
        below = [s for s, p, k in zip(sizes, passing, keep) if k and p < target]
        above = [s for s, p, k in zip(sizes, passing, keep) if k and p >= target]
        assert size <= min(above) * (1 + 1e-12)
        if below:
            assert max(below) * (1 - 1e-12) <= size

    @given(curve=curves(), method=methods, a=st.floats(1, 99), b=st.floats(1, 99))
    def test_monotonic_in_the_target(
        self, curve: tuple[list[float], list[float]], method: str, a: float, b: float
    ) -> None:
        sizes, passing = curve
        low, high = sorted((a, b))
        try:
            small = passing_size_um(
                sizes_um=sizes, passing_pct=passing, percent_passing=low, method=method
            )
            large = passing_size_um(
                sizes_um=sizes, passing_pct=passing, percent_passing=high, method=method
            )
        except ValueError:
            assume(False)
        assert small <= large * (1 + 1e-12)

    @given(curve=curves(), method=methods)
    def test_order_of_the_points_does_not_matter(
        self, curve: tuple[list[float], list[float]], method: str
    ) -> None:
        sizes, passing = curve
        try:
            forward = passing_size_um(
                sizes_um=sizes, passing_pct=passing, percent_passing=50, method=method
            )
        except ValueError:
            assume(False)
        backward = passing_size_um(
            sizes_um=sizes[::-1], passing_pct=passing[::-1], percent_passing=50, method=method
        )
        assert forward == backward

    @given(k=st.floats(10, 1e5), m=st.floats(0.2, 3.0), target=st.floats(1, 95))
    def test_loglog_is_exact_on_a_gaudin_schuhmann_curve(
        self, k: float, m: float, target: float
    ) -> None:
        # A GGS curve is a straight line on log-log axes, so log-log interpolation
        # between any two of its points reproduces it exactly.
        sizes = k * np.array([1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125, 0.015625]) ** (1 / m)
        passing = 100.0 * (sizes / k) ** m
        assume(passing[-1] <= target)
        got = passing_size_um(sizes_um=sizes, passing_pct=passing, percent_passing=target)
        assert got == pytest.approx(k * (target / 100) ** (1 / m), rel=1e-9)


@pytest.mark.reference
class TestReference:
    """Published examples (NAPIER1996 Table 4.1, WILLS2006 Table 4.3) and checks of the
    three interpolation formulas written from the formulas themselves.

    Sources (docs/references.md): NAPIER1996 = Napier-Munn, T.J. et al. (1996),
    *Mineral Comminution Circuits*, JKMRC; WILLS2006 = Wills, B.A., Napier-Munn, T.J.
    (2006), *Wills' Mineral Processing Technology*, 7th ed. Tolerances are half a unit of
    the last printed digit (ROADMAP 6.4).
    """

    SIZES = [850, 1180, 1700, 2360]
    PASSING = [55.0, 64.0, 87.0, 99.0]

    def test_napier1996_table_4_1_f80_p80(self) -> None:
        """NAPIER1996, Table 4.1 (Bond ball-mill grindability test), p. 62.

        Printed: feed F80 = 2540 µm and product P80 = 57 µm (±0.5). The book does not
        state its interpolation method, and the printed F80 is ambiguous: linear
        interpolation gives 2540.2 µm (2540 to the unit), log-log 2541.7 µm (2540 only if
        the value is read as rounded to 10 µm) and semi-log 2531.2 µm (neither). So the
        test asserts linear within ±0.5 and the default log-log within ±5; it does not
        decide between them. P80 is 56.8 µm by either method. The default rests on
        Moly-Cop and on log-log being exact for Gaudin-Schuhmann curves (model card).
        """
        feed = Stream.from_passing(
            size_series=SizeSeries(sizes_um=[3350, 2800, 2360, 1700, 850, 425, 212, 150, 75]),
            passing_pct=[100.00, 89.50, 73.41, 51.10, 28.57, 19.53, 13.64, 11.30, 7.40],
            solids_tph=1.0,
            water_m3h=0.0,
            solids_density_tm3=2.7,
        )
        product = Stream.from_passing(
            size_series=SizeSeries(sizes_um=[75, 63, 53, 38]),
            passing_pct=[100.00, 88.10, 75.09, 56.69],
            solids_tph=1.0,
            water_m3h=0.0,
            solids_density_tm3=2.7,
        )
        assert feed.passing_size_um(percent_passing=80, method="linear") == pytest.approx(
            2540, abs=0.5
        )
        assert feed.p80_um == pytest.approx(2540, abs=5)
        assert product.p80_um == pytest.approx(57, abs=0.5)
        assert product.passing_size_um(percent_passing=80, method="linear") == pytest.approx(
            57, abs=0.5
        )

    def test_wills2006_table_4_3_sieve_test(self) -> None:
        """WILLS2006, Table 4.3 (results of a typical sieve test), p. 94 (= WILLS2016,
        Table 4.3, p. 95, unchanged).

        Masses retained (g) on 250, 180, 125, 90, 63 and 45 µm and in the pan. Printed
        weight % and cumulative % undersize to one decimal (±0.05). The first two rows are
        left out: the book prints 0.1 % on +250 µm (0.02 g of 44.54 g is 0.045 %) and
        offsets it in the next row, so they do not follow from the masses by rounding.
        """
        stream = Stream.from_retained(
            size_series=SizeSeries(sizes_um=[250, 180, 125, 90, 63, 45]),
            retained=[0.02, 1.32, 4.23, 9.44, 13.10, 11.56, 4.87],
            solids_tph=1.0,
            water_m3h=0.0,
            solids_density_tm3=2.7,
        )
        weight_pct = (100 * stream.retained_frac).tolist()
        assert weight_pct[2:] == pytest.approx([9.5, 21.2, 29.4, 26.0, 10.9], abs=0.05)
        passing = stream.passing_pct.tolist()
        assert passing[1:] == pytest.approx([97.0, 87.5, 66.3, 36.9, 10.9], abs=0.05)

    def test_semilog(self) -> None:
        log_d80 = math.log(1180) + (80 - 64) / (87 - 64) * (math.log(1700) - math.log(1180))
        got = passing_size_um(
            sizes_um=self.SIZES, passing_pct=self.PASSING, percent_passing=80, method="semilog"
        )
        assert got == pytest.approx(math.exp(log_d80), rel=1e-12)

    def test_loglog(self) -> None:
        t = (math.log(80) - math.log(64)) / (math.log(87) - math.log(64))
        expected = math.exp(math.log(1180) + t * (math.log(1700) - math.log(1180)))
        got = passing_size_um(sizes_um=self.SIZES, passing_pct=self.PASSING, percent_passing=80)
        assert got == pytest.approx(expected, rel=1e-12)

    def test_linear(self) -> None:
        got = passing_size_um(
            sizes_um=self.SIZES, passing_pct=self.PASSING, percent_passing=80, method="linear"
        )
        assert got == pytest.approx(1180 + 16 / 23 * 520, rel=1e-12)

    @pytest.mark.parametrize("method", INTERPOLATION_METHODS)
    def test_measured_point_is_returned_exactly(self, method: str) -> None:
        got = passing_size_um(
            sizes_um=[425, 850, 1700], passing_pct=[38, 80, 95], percent_passing=80, method=method
        )
        assert got == 850.0

    def test_loglog_ignores_points_at_zero_passing(self) -> None:
        got = passing_size_um(
            sizes_um=[212, 425, 850, 1700], passing_pct=[0, 38, 60, 85], percent_passing=50
        )
        assert 425 < got < 850


@pytest.mark.oracle(tool="molycop", model_id="core.psd.interpolation")
class TestOracle:
    """``Utilities_Size Distribution.xlsx`` (sieving tests) and ``_Fit.xlsx`` (D50)."""

    def test_case(self, oracle_case: dict[str, Any]) -> None:
        i, e, tol = oracle_case["inputs"], oracle_case["expected"], oracle_case["tolerances"]
        if "retained_g" in i:
            self._check_sieving_test(i, e, tol)
        else:
            sizes, passing = i["sizes_um"], i["passing_pct"]  # D50 on the fitted curve
            assert_like_molycop(sizes, passing, 50.0, e["p50_um"], tol["p80_rel"])

    @staticmethod
    def _check_sieving_test(i: dict[str, Any], e: dict[str, Any], tol: dict[str, float]) -> None:
        pan = i["sample_g"] - sum(i["retained_g"])
        assert pan == pytest.approx(e["pan_g"], rel=1e-12)
        stream = Stream.from_retained(
            size_series=SizeSeries(sizes_um=i["sizes_um"]),
            retained=[*i["retained_g"], pan],
            solids_tph=1.0,
            water_m3h=0.0,
            solids_density_tm3=2.7,
        )
        assert stream.passing_pct.tolist() == pytest.approx(
            e["passing_pct"], abs=tol["psd_abs_pct"]
        )
        sizes, passing = stream.size_series.sizes_um, stream.passing_pct.tolist()
        assert_like_molycop(sizes, passing, 80.0, e["p80_um"], tol["p80_rel"])
        assert_like_molycop(sizes, passing, 50.0, e["p50_um"], tol["p80_rel"])
        if e["p80_um"] != 0.0:
            assert stream.p80_um == pytest.approx(e["p80_um"], rel=tol["p80_rel"])


@pytest.mark.validity
class TestValidity:
    def test_out_of_range_target_is_refused_with_an_actionable_message(self) -> None:
        with pytest.raises(ValueError, match="extend the size series"):
            passing_size_um(sizes_um=[425, 850, 1700], passing_pct=[38, 60, 75], percent_passing=80)

    def test_target_below_the_finest_point_is_refused(self) -> None:
        with pytest.raises(ValueError, match="outside the measured range"):
            passing_size_um(sizes_um=[425, 850], passing_pct=[38, 60], percent_passing=20)

    @pytest.mark.parametrize("target", [0, 100, -5, 120, float("nan")])
    def test_target_must_be_strictly_between_0_and_100(self, target: float) -> None:
        with pytest.raises(ValueError, match="percent_passing"):
            passing_size_um(sizes_um=[425, 850], passing_pct=[38, 60], percent_passing=target)

    def test_unknown_method(self) -> None:
        with pytest.raises(ValueError, match="method"):
            passing_size_um(
                sizes_um=[425, 850], passing_pct=[38, 60], percent_passing=50, method="spline"
            )

    def test_non_monotonic_curve(self) -> None:
        with pytest.raises(ValueError, match="non-decreasing"):
            passing_size_um(sizes_um=[425, 850, 1700], passing_pct=[38, 30, 75], percent_passing=50)

    @pytest.mark.parametrize(
        ("sizes", "passing", "name"),
        [
            ([425, 850], [38], "passing_pct"),
            ([425, -850], [38, 60], "sizes_um"),
            ([425, 425], [38, 60], "sizes_um"),
            ([425, 850], [38, 160], "passing_pct"),
        ],
    )
    def test_invalid_curves(self, sizes: list[float], passing: list[float], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            passing_size_um(sizes_um=sizes, passing_pct=passing, percent_passing=50)
