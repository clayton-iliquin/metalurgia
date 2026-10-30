"""Fixtures shared by the classification tests."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from metalurgia.units import UnitResult


def _check_cyclosim_products(result: UnitResult, e: dict[str, Any], rel: float) -> None:
    """Compare a classifier result with the expected outputs of a CycloSim_Single case."""
    assert result.curves["size_um"] == pytest.approx(e["class_sizes_um"], rel=rel)
    assert result.partition["underflow"] == pytest.approx(e["partition_frac"], rel=rel)
    assert result.curves["corrected_underflow_frac"] == pytest.approx(
        e["corrected_partition_frac"], rel=rel
    )
    for name in ("underflow", "overflow"):
        stream = result.product(name)
        assert stream.total_solids_tph == pytest.approx(e[f"{name}_solids_tph"], rel=rel)
        assert stream.water_m3h == pytest.approx(e[f"{name}_water_m3h"], rel=rel)
        assert stream.pulp_m3h == pytest.approx(e[f"{name}_pulp_m3h"], rel=rel)
        assert stream.solids_pct == pytest.approx(e[f"{name}_solids_pct"], rel=rel)
        assert stream.passing_pct == pytest.approx(e[f"{name}_passing_pct"], rel=rel)


@pytest.fixture
def check_cyclosim_products() -> Callable[[UnitResult, dict[str, Any], float], None]:
    """The comparison of a classifier result with a Moly-Cop CycloSim_Single case."""
    return _check_cyclosim_products
