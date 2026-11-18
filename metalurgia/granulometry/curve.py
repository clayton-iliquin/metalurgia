"""Granulometric (particle size distribution) curve (v0.1 API).

Kept for v0.1 callers (decision 007, section 9). The interpolation is delegated to
:func:`metalurgia.core.psd.passing_size_um`; new code should use ``Stream`` (its
``passing_pct``, ``passing_size_um`` and ``p80_um``) or the core function directly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from metalurgia._optional import import_pandas
from metalurgia.core.psd import INTERPOLATION_METHODS, passing_size_um

if TYPE_CHECKING:
    import pandas as pd


class GranulometricCurve:
    """Particle size distribution represented as cumulative percent passing.

    The points are sorted by size, ascending, whatever their input order.

    Args:
        sizes: Particle sizes in microns (mesh openings).
        cum_passing: Cumulative percent passing for each size.

    Raises:
        ValueError: If fewer than 3 or more than 25 mesh sizes,
                     if lengths do not match, or if values are out of range.
    """

    def __init__(
        self,
        sizes: list[float] | np.ndarray,
        cum_passing: list[float] | np.ndarray,
    ) -> None:
        sizes = np.asarray(sizes, dtype=float)
        cum_passing = np.asarray(cum_passing, dtype=float)

        if len(sizes) != len(cum_passing):
            raise ValueError("sizes and cum_passing must have the same length.")
        if not (3 <= len(sizes) <= 25):
            raise ValueError(f"Number of mesh sizes must be between 3 and 25, got {len(sizes)}.")
        if np.any(sizes <= 0):
            raise ValueError("All particle sizes must be positive.")
        if np.any(cum_passing < 0) or np.any(cum_passing > 100):
            raise ValueError("Cumulative percent passing must be between 0 and 100.")

        order = np.argsort(sizes)
        self.sizes: np.ndarray = sizes[order]
        self.cum_passing: np.ndarray = cum_passing[order]

    def to_dataframe(self) -> pd.DataFrame:
        """Return the size distribution as a pandas DataFrame (needs ``metalurgia[pandas]``)."""
        pd = import_pandas()
        return pd.DataFrame(
            {
                "Size (microns)": self.sizes,
                "% Passing": self.cum_passing,
            }
        )

    def d_size(self, percent_passing: float, method: str = "loglog") -> float:
        """Interpolate the size at which a given percent of the mass passes.

        This is the generic d-value: d_size(80) is the D80 (called F80 for a
        feed stream, P80 for a product stream), d_size(50) is the D50, etc.
        The two data points bracketing the target percent are interpolated
        (no extrapolation outside the measured range).

        The interpolation space is configurable because industry practice is
        not standardized — the GMG Bond Efficiency guideline (2021) explicitly
        leaves the interpolation of the 80% passing size to each laboratory:

        - ``"loglog"`` (default): linear in log(size) vs log(% passing).
          Consistent with the Bond / Gaudin-Schumann tradition of plotting
          PSDs as straight lines on log-log paper; exact when the curve
          follows a Gaudin-Schumann distribution.
        - ``"semilog"``: linear in log(size) vs % passing.
        - ``"linear"``: linear in size vs % passing.

        Args:
            percent_passing: Target cumulative percent passing (0-100).
            method: Interpolation space: "loglog", "semilog", or "linear".

        Returns:
            Interpolated particle size (microns).

        Raises:
            ValueError: If the target is outside the measured data range,
                the curve is not monotonically non-decreasing, or the
                method name is unknown.
        """
        if method not in INTERPOLATION_METHODS:
            raise ValueError(
                f"Unknown method {method!r}; expected 'loglog', 'semilog', or 'linear'."
            )
        return passing_size_um(
            sizes_um=self.sizes,
            passing_pct=self.cum_passing,
            percent_passing=percent_passing,
            method=method,
        )

    def d80(self, method: str = "loglog") -> float:
        """Size at 80% cumulative passing (F80 for feed, P80 for product)."""
        return self.d_size(80.0, method=method)

    def d50(self, method: str = "loglog") -> float:
        """Median size: 50% cumulative passing."""
        return self.d_size(50.0, method=method)
