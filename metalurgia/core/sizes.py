"""Sieve size series shared by every stream of a circuit (ROADMAP 3.2, decision 007).

A :class:`SizeSeries` holds ``n`` sieve apertures in µm, strictly descending. They
define ``n + 1`` size classes: class 0 is the material retained on the coarsest sieve,
class ``i`` (``1 <= i <= n - 1``) passes sieve ``i - 1`` and is retained on sieve ``i``,
and class ``n`` is the undersize of the finest sieve (the pan).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from metalurgia.core._validation import (
    check_keys,
    finite_float,
    float_array,
    frozen,
    positive,
)

__all__ = [
    "SizeSeries",
    "TYLER_200_MESH_UM",
    "TYLER_MESHES",
    "tyler_opening_um",
]

#: Opening of the Tyler 200-mesh reference sieve: 0.0029 in = 73.66 µm.
TYLER_200_MESH_UM = 0.0029 * 25_400.0

# Tyler mesh designations, coarse to fine, with their position k in fourth-root-of-2
# steps from the 200-mesh reference (opening = 73.66 µm * 2**(k/4)). Even k form the
# basic sqrt(2) series; odd k are the intermediate sieves.
_TYLER_STEPS: dict[float, int] = {
    2.5: 27,
    3: 26,
    3.5: 25,
    4: 24,
    5: 23,
    6: 22,
    7: 21,
    8: 20,
    9: 19,
    10: 18,
    12: 17,
    14: 16,
    16: 15,
    20: 14,
    24: 13,
    28: 12,
    32: 11,
    35: 10,
    42: 9,
    48: 8,
    60: 7,
    65: 6,
    80: 5,
    100: 4,
    115: 3,
    150: 2,
    170: 1,
    200: 0,
    250: -1,
    270: -2,
    325: -3,
    400: -4,
}

#: Tyler mesh designations supported, coarse to fine (2.5 to 400 mesh).
TYLER_MESHES: tuple[float, ...] = tuple(_TYLER_STEPS)


def tyler_opening_um(mesh: float) -> float:
    """Opening (µm) of a Tyler sieve, from the definition of the Tyler series.

    The Tyler Standard Screen Scale is a geometric series anchored at the 200-mesh
    sieve (0.0029 in = 73.66 µm) with ratio sqrt(2) between basic sieves and
    2**(1/4) when the intermediate sieves are included. Commercial tables round the
    openings; real woven-wire apertures can differ from the geometric value by up to
    about 1 %.

    Args:
        mesh: Tyler mesh designation, one of :data:`TYLER_MESHES` (2.5 to 400).

    Returns:
        Nominal opening in µm.

    Raises:
        ValueError: If ``mesh`` is not a Tyler designation between 2.5 and 400.

    References:
        WILLS2016, chapter 4 (sieve analysis: Tyler series, 200 mesh = 74 µm, ratio
        sqrt(2)). Pending verification against the book (docs/references.md).

    Examples:
        >>> round(tyler_opening_um(200), 2)
        73.66
        >>> round(tyler_opening_um(100), 2)
        147.32
    """
    number = finite_float(mesh, "mesh")
    if number not in _TYLER_STEPS:
        raise ValueError(
            f"mesh must be a Tyler designation between 2.5 and 400 "
            f"({', '.join(f'{m:g}' for m in TYLER_MESHES)}), got {mesh!r}"
        )
    return TYLER_200_MESH_UM * 2.0 ** (_TYLER_STEPS[number] / 4.0)


@dataclass(frozen=True, kw_only=True)
class SizeSeries:
    """Sieve apertures in µm, strictly descending, defining ``n_sieves + 1`` classes.

    Args:
        sizes_um: Sieve apertures in µm, finite, positive and strictly descending (at
            least one).

    Raises:
        ValueError: If ``sizes_um`` is empty, holds non-finite or non-positive values,
            or is not strictly descending.

    Examples:
        >>> series = SizeSeries(sizes_um=[1000, 500, 250])
        >>> series.n_sieves, series.n_classes
        (3, 4)
        >>> SizeSeries.from_dict(series.to_dict()) == series
        True
    """

    sizes_um: tuple[float, ...]

    def __post_init__(self) -> None:
        sizes = float_array(self.sizes_um, "sizes_um")
        if sizes.size == 0:
            raise ValueError("sizes_um must hold at least one sieve size")
        if np.any(sizes <= 0):
            raise ValueError("sizes_um must be > 0 (sieve apertures in µm)")
        if np.any(np.diff(sizes) >= 0):
            raise ValueError("sizes_um must be strictly descending (coarsest sieve first)")
        object.__setattr__(self, "sizes_um", tuple(float(s) for s in sizes))

    # ------------------------------------------------------------------ constructors
    @classmethod
    def geometric(cls, *, top_um: float, ratio: float, n_sieves: int) -> SizeSeries:
        """Geometric series: ``top_um``, ``top_um / ratio``, ``top_um / ratio**2``…

        Args:
            top_um: Coarsest sieve aperture (µm), > 0.
            ratio: Ratio between consecutive apertures, > 1.
            n_sieves: Number of sieves, >= 1.

        Raises:
            ValueError: If an argument is out of range.

        Examples:
            >>> SizeSeries.geometric(top_um=1000, ratio=2, n_sieves=3).sizes_um
            (1000.0, 500.0, 250.0)
        """
        top = positive(top_um, "top_um")
        r = finite_float(ratio, "ratio")
        if r <= 1:
            raise ValueError(f"ratio must be > 1, got {ratio!r}")
        count = _positive_int(n_sieves, "n_sieves")
        return cls(sizes_um=tuple(top / r**i for i in range(count)))

    @classmethod
    def sqrt2(cls, *, top_um: float, n_sieves: int) -> SizeSeries:
        """Geometric series with ratio sqrt(2), the default series (ROADMAP 3.2).

        Examples:
            >>> [round(s, 1) for s in SizeSeries.sqrt2(top_um=1000, n_sieves=3).sizes_um]
            [1000.0, 707.1, 500.0]
        """
        return cls.geometric(top_um=top_um, ratio=math.sqrt(2.0), n_sieves=n_sieves)

    @classmethod
    def tyler(
        cls, *, coarsest_mesh: float, finest_mesh: float, intermediate: bool = False
    ) -> SizeSeries:
        """Tyler sieves from ``coarsest_mesh`` to ``finest_mesh`` (see :func:`tyler_opening_um`).

        Args:
            coarsest_mesh: Tyler designation of the coarsest sieve.
            finest_mesh: Tyler designation of the finest sieve (a higher mesh number).
            intermediate: Include the intermediate sieves (ratio 2**(1/4)). By default
                only the basic sqrt(2) series is used, and both ends must belong to it.

        Raises:
            ValueError: If a designation is unknown, does not belong to the requested
                series, or ``finest_mesh`` is not finer than ``coarsest_mesh``.

        Examples:
            >>> SizeSeries.tyler(coarsest_mesh=65, finest_mesh=200).n_sieves
            4
        """
        tyler_opening_um(coarsest_mesh)  # validates the designations
        tyler_opening_um(finest_mesh)
        top, bottom = _TYLER_STEPS[float(coarsest_mesh)], _TYLER_STEPS[float(finest_mesh)]
        if bottom >= top:
            raise ValueError(
                f"finest_mesh must be finer (higher mesh number) than coarsest_mesh, "
                f"got {finest_mesh!r} and {coarsest_mesh!r}"
            )
        step = 1 if intermediate else 2
        if not intermediate:
            for name, value, k in (
                ("coarsest_mesh", coarsest_mesh, top),
                ("finest_mesh", finest_mesh, bottom),
            ):
                if k % 2:
                    raise ValueError(
                        f"{name} {value!r} is an intermediate Tyler sieve; "
                        "use intermediate=True or a sieve of the basic sqrt(2) series"
                    )
        return cls(
            sizes_um=tuple(
                TYLER_200_MESH_UM * 2.0 ** (k / 4.0) for k in range(top, bottom - 1, -step)
            )
        )

    # -------------------------------------------------------------------- properties
    @property
    def n_sieves(self) -> int:
        """Number of sieves."""
        return len(self.sizes_um)

    @property
    def n_classes(self) -> int:
        """Number of size classes: ``n_sieves + 1`` (the last one is the pan)."""
        return len(self.sizes_um) + 1

    def as_array(self) -> NDArray[np.float64]:
        """Sieve apertures (µm) as a new read-only numpy array."""
        return frozen(np.array(self.sizes_um, dtype=float))

    def class_bounds_um(self) -> list[tuple[float, float]]:
        """Upper and lower size bound (µm) of each class.

        The upper bound of class 0 is ``math.inf`` and the lower bound of the pan is 0.

        Examples:
            >>> SizeSeries(sizes_um=[100, 50]).class_bounds_um()
            [(inf, 100.0), (100.0, 50.0), (50.0, 0.0)]
        """
        uppers = (math.inf, *self.sizes_um)
        lowers = (*self.sizes_um, 0.0)
        return list(zip(uppers, lowers))

    # ------------------------------------------------------------------ serialization
    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation: ``{"sizes_um": [...]}``."""
        return {"sizes_um": list(self.sizes_um)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SizeSeries:
        """Inverse of :meth:`to_dict`.

        Raises:
            ValueError: If ``data`` is not a mapping with exactly the key ``sizes_um`` or
                the sizes are invalid.
        """
        check_keys(data, required={"sizes_um"}, optional=set(), name="size_series")
        sizes = data["sizes_um"]
        if not isinstance(sizes, Sequence) or isinstance(sizes, (str, bytes)):
            raise ValueError("sizes_um must be a list of numbers")
        return cls(sizes_um=tuple(sizes))


def _positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1, got {value!r}")
    return int(value)
