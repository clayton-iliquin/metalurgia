"""Input checks shared by the core modules.

Every check raises :class:`ValueError` with a message that starts with the argument
name (docs/dev/conventions.md, section 4), so callers and agents know what to fix.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray


def finite_float(value: Any, name: str) -> float:
    """Return ``value`` as a float, rejecting booleans, non-numbers, NaN and infinities."""
    if isinstance(value, (bool, str, bytes)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {value!r}") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return number


def non_negative(value: Any, name: str) -> float:
    number = finite_float(value, name)
    if number < 0:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return number


def positive(value: Any, name: str) -> float:
    number = finite_float(value, name)
    if number <= 0:
        raise ValueError(f"{name} must be > 0, got {value!r}")
    return number


def in_closed_range(value: Any, name: str, low: float, high: float) -> float:
    number = finite_float(value, name)
    if not low <= number <= high:
        raise ValueError(f"{name} must be in [{low:g}, {high:g}], got {value!r}")
    return number


def float_array(values: Any, name: str, *, length: int | None = None) -> NDArray[np.float64]:
    """Return a new 1-D float array with finite entries (optionally of a given length)."""
    if isinstance(values, (str, bytes)) or not isinstance(values, (Sequence, np.ndarray)):
        raise ValueError(f"{name} must be a sequence of numbers, got {type(values).__name__}")
    try:
        array = np.array(values, dtype=float)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a sequence of numbers") from None
    if array.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional, got shape {array.shape}")
    if any(isinstance(v, bool) for v in np.asarray(values, dtype=object).ravel()):
        raise ValueError(f"{name} must hold numbers, not booleans")
    if length is not None and array.size != length:
        raise ValueError(f"{name} must have {length} values, got {array.size}")
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must hold finite numbers")
    return array


def frozen(array: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return a read-only view of ``array`` whose base is read-only too.

    numpy refuses to set ``WRITEABLE`` back to True on a view of a read-only base, so
    the returned array cannot be made writeable again through its flags. Callers pass
    arrays they own (fresh copies), never arrays received from the user.
    """
    array.flags.writeable = False
    view = array.view()
    view.flags.writeable = False
    return view


def check_keys(data: Any, *, required: set[str], optional: set[str], name: str) -> None:
    """Check that ``data`` is a mapping with the required keys and no unknown ones."""
    if not isinstance(data, Mapping):
        raise ValueError(f"{name} must be a mapping, got {type(data).__name__}")
    missing = required - data.keys()
    if missing:
        raise ValueError(f"{name} is missing keys: {sorted(missing)}")
    unknown = set(data) - required - optional
    if unknown:
        raise ValueError(f"{name} has unknown keys: {sorted(unknown)}")
