"""Sieve size series (``metalurgia.core.sizes``), one class per layer."""

from __future__ import annotations

import json
import math
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from metalurgia.core.sizes import TYLER_MESHES, SizeSeries, tyler_opening_um

tops = st.floats(min_value=1.0, max_value=1e6, allow_nan=False)
ratios = st.floats(min_value=1.01, max_value=4.0, allow_nan=False)
counts = st.integers(min_value=1, max_value=40)


@st.composite
def custom_series(draw: st.DrawFn) -> SizeSeries:
    sizes = draw(
        st.lists(
            st.floats(min_value=0.1, max_value=1e6, allow_nan=False),
            min_size=1,
            max_size=30,
            unique=True,
        )
    )
    return SizeSeries(sizes_um=sorted(sizes, reverse=True))


@pytest.mark.invariants
class TestInvariants:
    @given(top=tops, ratio=ratios, n=counts)
    def test_geometric_is_strictly_descending_with_constant_ratio(
        self, top: float, ratio: float, n: int
    ) -> None:
        series = SizeSeries.geometric(top_um=top, ratio=ratio, n_sieves=n)
        sizes = series.sizes_um
        assert series.n_sieves == n and series.n_classes == n + 1
        assert sizes[0] == top
        assert all(a > b for a, b in zip(sizes, sizes[1:]))
        assert all(math.isclose(a / b, ratio, rel_tol=1e-9) for a, b in zip(sizes, sizes[1:]))

    @given(series=custom_series())
    def test_class_bounds_cover_zero_to_infinity_without_gaps(self, series: SizeSeries) -> None:
        bounds = series.class_bounds_um()
        assert len(bounds) == series.n_classes
        assert bounds[0][0] == math.inf and bounds[-1][1] == 0.0
        assert all(upper > lower for upper, lower in bounds)
        assert all(a[1] == b[0] for a, b in zip(bounds, bounds[1:]))  # contiguous

    @given(series=custom_series())
    def test_json_round_trip(self, series: SizeSeries) -> None:
        assert SizeSeries.from_dict(json.loads(json.dumps(series.to_dict()))) == series

    @given(coarse=st.sampled_from(TYLER_MESHES), fine=st.sampled_from(TYLER_MESHES))
    def test_tyler_with_intermediates_has_fourth_root_ratio(
        self, coarse: float, fine: float
    ) -> None:
        if TYLER_MESHES.index(fine) <= TYLER_MESHES.index(coarse):
            return
        series = SizeSeries.tyler(coarsest_mesh=coarse, finest_mesh=fine, intermediate=True)
        assert series.n_sieves == TYLER_MESHES.index(fine) - TYLER_MESHES.index(coarse) + 1
        sizes = series.sizes_um
        assert all(math.isclose(a / b, 2**0.25, rel_tol=1e-12) for a, b in zip(sizes, sizes[1:]))


@pytest.mark.reference
class TestReference:
    """Tyler series definition: 200 mesh = 0.0029 in = 73.66 µm, ratio sqrt(2).

    The anchor and ratio are the definition of the Tyler Standard Screen Scale
    (WILLS2016, chapter 4, pending verification). This is a definition-based check, not
    a worked example.
    """

    def test_anchor_and_basic_ratio(self) -> None:
        assert tyler_opening_um(200) == pytest.approx(0.0029 * 25_400, rel=1e-15)
        assert tyler_opening_um(150) / tyler_opening_um(200) == pytest.approx(math.sqrt(2))
        assert tyler_opening_um(170) / tyler_opening_um(200) == pytest.approx(2**0.25)

    def test_sqrt2_series(self) -> None:
        series = SizeSeries.sqrt2(top_um=1000, n_sieves=5)
        assert series.sizes_um[-1] == pytest.approx(250.0)


@pytest.mark.oracle(tool="molycop", model_id="core.size_series")
class TestOracle:
    """Moly-Cop Tools 3.0 ``Utilities_Std Sieve Series.xlsx``."""

    def test_tyler_openings(self, oracle_case: dict[str, Any]) -> None:
        e, rel = oracle_case["expected"], oracle_case["tolerances"]["rel"]
        assert oracle_case["inputs"]["tyler_200_mesh_opening_in"] == 0.0029
        expected_um = [1000 * v for v in e["tyler_opening_mm_2p5_to_14_mesh"]] + e[
            "tyler_opening_um_16_to_400_mesh"
        ]
        assert len(expected_um) == len(TYLER_MESHES)
        series = SizeSeries.tyler(coarsest_mesh=2.5, finest_mesh=400, intermediate=True)
        assert series.sizes_um == pytest.approx(expected_um, rel=rel)

    def test_iso_fourth_root_series(self, oracle_case: dict[str, Any]) -> None:
        reference = oracle_case["inputs"]["iso_reference_um"]
        expected = oracle_case["expected"]["iso_series_um_below_reference"]
        series = SizeSeries.geometric(top_um=reference, ratio=2**0.25, n_sieves=len(expected) + 1)
        assert series.sizes_um[1:] == pytest.approx(expected, rel=oracle_case["tolerances"]["rel"])


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize(
        "sizes",
        [[], [100, 100], [50, 100], [100, -1], [100, 0], [100, float("inf")], [[1, 2]]],
    )
    def test_rejects_invalid_sizes(self, sizes: Any) -> None:
        with pytest.raises(ValueError, match="sizes_um"):
            SizeSeries(sizes_um=sizes)

    def test_rejects_text(self) -> None:
        with pytest.raises(ValueError, match="sizes_um"):
            SizeSeries(sizes_um="1000")  # type: ignore[arg-type]

    def test_requires_keywords(self) -> None:
        with pytest.raises(TypeError):
            SizeSeries([100, 50])  # type: ignore[misc]

    @pytest.mark.parametrize(
        ("kwargs", "name"),
        [
            ({"top_um": 0, "ratio": 2, "n_sieves": 3}, "top_um"),
            ({"top_um": 100, "ratio": 1, "n_sieves": 3}, "ratio"),
            ({"top_um": 100, "ratio": 2, "n_sieves": 0}, "n_sieves"),
            ({"top_um": 100, "ratio": 2, "n_sieves": 2.5}, "n_sieves"),
        ],
    )
    def test_geometric_arguments(self, kwargs: dict[str, Any], name: str) -> None:
        with pytest.raises(ValueError, match=name):
            SizeSeries.geometric(**kwargs)

    def test_tyler_rejects_unknown_mesh(self) -> None:
        with pytest.raises(ValueError, match="mesh"):
            tyler_opening_um(11)

    def test_tyler_rejects_reversed_ends(self) -> None:
        with pytest.raises(ValueError, match="finest_mesh"):
            SizeSeries.tyler(coarsest_mesh=200, finest_mesh=65)

    def test_tyler_basic_series_rejects_intermediate_end(self) -> None:
        with pytest.raises(ValueError, match="coarsest_mesh"):
            SizeSeries.tyler(coarsest_mesh=80, finest_mesh=200)

    @pytest.mark.parametrize(
        "data", [{"sizes_um": [1]} | {"extra": 1}, {}, [1, 2], {"sizes_um": "12"}]
    )
    def test_from_dict_rejects_bad_payloads(self, data: Any) -> None:
        with pytest.raises(ValueError):
            SizeSeries.from_dict(data)

    def test_is_immutable(self) -> None:
        series = SizeSeries(sizes_um=[100])
        with pytest.raises(AttributeError):
            series.sizes_um = (50.0,)  # type: ignore[misc]
        array = series.as_array()
        with pytest.raises(ValueError):
            array[0] = 1.0
