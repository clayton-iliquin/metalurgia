"""Explicit unit conversions (``metalurgia.conversions``), one class per layer.

Replaces the v0.1 legacy module of the same name: its slurry checks moved to
``tests/core/test_pulp.py`` and the v0.1 wrappers are checked in
``tests/test_legacy_api.py``.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from metalurgia import conversions as cv
from metalurgia.core.sizes import TYLER_MESHES

values = st.floats(min_value=0.0, max_value=1e7, allow_nan=False)

# (forward, inverse, forward keyword, inverse keyword)
PAIRS = [
    (cv.inches_to_um, cv.um_to_inches, "inches", "size_um"),
    (cv.inches_to_m, cv.m_to_inches, "inches", "length_m"),
    (cv.feet_to_m, cv.m_to_feet, "feet", "length_m"),
    (cv.mm_to_um, cv.um_to_mm, "size_mm", "size_um"),
    (cv.psi_to_kpa, cv.kpa_to_psi, "psi", "pressure_kpa"),
    (cv.bar_to_kpa, cv.kpa_to_bar, "bar", "pressure_kpa"),
    (cv.usgpm_to_m3h, cv.m3h_to_usgpm, "usgpm", "flow_m3h"),
    (cv.short_tph_to_tph, cv.tph_to_short_tph, "short_tph", "solids_tph"),
    (cv.hp_to_kw, cv.kw_to_hp, "hp", "power_kw"),
    (
        cv.kwh_per_short_ton_to_kwht,
        cv.kwht_to_kwh_per_short_ton,
        "kwh_per_short_ton",
        "specific_energy_kwht",
    ),
]


@pytest.mark.invariants
class TestInvariants:
    @pytest.mark.parametrize(("forward", "inverse", "fk", "ik"), PAIRS)
    @given(x=values)
    def test_round_trip(self, forward: Any, inverse: Any, fk: str, ik: str, x: float) -> None:
        assert inverse(**{ik: forward(**{fk: x})}) == pytest.approx(x, rel=1e-12, abs=1e-12)

    @pytest.mark.parametrize(("forward", "inverse", "fk", "ik"), PAIRS)
    @given(a=values, b=values)
    def test_linear(self, forward: Any, inverse: Any, fk: str, ik: str, a: float, b: float) -> None:
        assert forward(**{fk: a + b}) == pytest.approx(
            forward(**{fk: a}) + forward(**{fk: b}), rel=1e-12, abs=1e-12
        )

    @given(mesh=st.sampled_from(TYLER_MESHES))
    def test_tyler_round_trip(self, mesh: float) -> None:
        assert cv.um_to_tyler_mesh(size_um=cv.tyler_mesh_to_um(mesh=mesh)) == mesh


@pytest.mark.reference
class TestReference:
    """NIST SP 811 (2008), appendix B.8, factors as printed there (key NIST811).

    Tolerance: half a unit of the last printed digit (ROADMAP 6.4); NIST prints the
    non-exact factors with 7 significant figures. Exact factors (inch, foot, bar) are
    checked to machine precision.
    """

    @pytest.mark.parametrize(
        ("call", "printed", "half_unit"),
        [
            (lambda: cv.inches_to_m(inches=1), 2.54e-2, 1e-17),  # exact
            (lambda: cv.feet_to_m(feet=1), 3.048e-1, 1e-16),  # exact
            (lambda: cv.bar_to_kpa(bar=1), 1.0e2, 0.0),  # exact (1.0 E+05 Pa)
            (lambda: cv.psi_to_kpa(psi=1), 6.894757, 5e-7),
            (lambda: cv.usgpm_to_m3h(usgpm=1), 3.785412e-3 * 60, 5e-10 * 60),
            (lambda: cv.short_tph_to_tph(short_tph=1), 9.071847e-1, 5e-8),
            (lambda: cv.hp_to_kw(hp=1), 7.456999e-1, 5e-8),
        ],
    )
    def test_nist_appendix_b8(self, call: Any, printed: float, half_unit: float) -> None:
        assert call() == pytest.approx(printed, abs=half_unit, rel=1e-15)


@pytest.mark.oracle(tool="molycop", model_id="conversions.units")
class TestOracle:
    """Moly-Cop Tools 3.0 ``Utilities_Conv. Factors.xlsx``, factors for one unit."""

    CALLS = {
        "in_to_cm": lambda: cv.inches_to_m(inches=1) * 100,
        "in_to_m": lambda: cv.inches_to_m(inches=1),
        "ft_to_m": lambda: cv.feet_to_m(feet=1),
        "psi_to_kpa": lambda: cv.psi_to_kpa(psi=1),
        "kpa_to_psi": lambda: cv.kpa_to_psi(pressure_kpa=1),
        "usgpm_to_m3h": lambda: cv.usgpm_to_m3h(usgpm=1),
        "m3h_to_usgpm": lambda: cv.m3h_to_usgpm(flow_m3h=1),
        "short_ton_to_t": lambda: cv.short_tph_to_tph(short_tph=1),
        "t_to_short_ton": lambda: cv.tph_to_short_tph(solids_tph=1),
        "hp_to_kw": lambda: cv.hp_to_kw(hp=1),
        "kw_to_hp": lambda: cv.kw_to_hp(power_kw=1),
        "kwh_per_short_ton_to_kwht": lambda: cv.kwh_per_short_ton_to_kwht(kwh_per_short_ton=1),
    }

    def test_factors(self, oracle_case: dict[str, Any]) -> None:
        assert oracle_case["inputs"]["one_unit"] == 1.0
        rel = oracle_case["tolerances"]["rel"]
        for name, expected in oracle_case["expected"].items():
            assert self.CALLS[name]() == pytest.approx(expected, rel=rel), name


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize(("forward", "inverse", "fk", "ik"), PAIRS[:4] + PAIRS[6:])
    def test_negative_magnitudes_are_rejected(
        self, forward: Any, inverse: Any, fk: str, ik: str
    ) -> None:
        with pytest.raises(ValueError, match=fk):
            forward(**{fk: -1.0})
        with pytest.raises(ValueError, match=ik):
            inverse(**{ik: -1.0})

    def test_gauge_pressures_may_be_negative(self) -> None:
        assert cv.psi_to_kpa(psi=-1) == pytest.approx(-cv.PSI_KPA)
        assert cv.kpa_to_bar(pressure_kpa=-50) == -0.5

    @pytest.mark.parametrize("value", [float("nan"), float("inf"), "3", None, True])
    def test_non_numbers_are_rejected(self, value: Any) -> None:
        with pytest.raises(ValueError, match="psi"):
            cv.psi_to_kpa(psi=value)

    def test_unknown_tyler_mesh(self) -> None:
        with pytest.raises(ValueError, match="mesh"):
            cv.tyler_mesh_to_um(mesh=13)

    def test_size_that_is_not_a_tyler_sieve(self) -> None:
        with pytest.raises(ValueError, match="not a Tyler sieve"):
            cv.um_to_tyler_mesh(size_um=80)

    def test_keyword_only(self) -> None:
        with pytest.raises(TypeError):
            cv.psi_to_kpa(10)  # type: ignore[misc]
