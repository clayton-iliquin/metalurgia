"""Contract of the registered library units (decision record 012).

The agreement of every model with its card (identifier, family, maturity, sources) is
checked for the whole catalog in ``tests/test_catalog.py`` (decision record 019).
"""

from __future__ import annotations

import pytest

import metalurgia.units.classification  # noqa: F401  (registers the library units)
from metalurgia.units import registered_units

LIBRARY_UNITS = {
    model_id: cls
    for model_id, cls in registered_units().items()
    if cls.__module__.startswith("metalurgia.")
}


@pytest.mark.validity
def test_library_units_are_registered() -> None:
    expected = {
        "classification.partition.whiten",
        "classification.partition.plitt",
        "classification.hydrocyclone.plitt",
    }
    assert expected <= set(LIBRARY_UNITS)
