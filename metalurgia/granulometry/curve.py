"""Granulometric (particle size distribution) curve."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from metalurgia._optional import import_pandas

if TYPE_CHECKING:
    import pandas as pd


class GranulometricCurve:
    """Particle size distribution represented as cumulative percent passing.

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
            raise ValueError(
                f"Number of mesh sizes must be between 3 and 25, got {len(sizes)}."
            )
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
        return pd.DataFrame({
            "Size (microns)": self.sizes,
            "% Passing": self.cum_passing,
        })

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
        if not (0 < percent_passing < 100):
            raise ValueError(
                f"percent_passing must be in (0, 100), got {percent_passing}"
            )
        if np.any(np.diff(self.cum_passing) < 0):
            raise ValueError(
                "cum_passing must be non-decreasing with size to interpolate d-values."
            )

        cp = self.cum_passing
        sizes = self.sizes

        if method == "loglog":
            # log(% passing) is undefined at 0; drop those points (they can
            # never bracket a strictly positive target from below in log space)
            mask = cp > 0
            cp, sizes = cp[mask], sizes[mask]

        if len(cp) < 2 or not (cp[0] <= percent_passing <= cp[-1]):
            lo = cp[0] if len(cp) else float("nan")
            hi = cp[-1] if len(cp) else float("nan")
            raise ValueError(
                f"percent_passing {percent_passing} is outside the interpolable "
                f"data range [{lo}, {hi}]; extrapolation is not supported."
            )

        if method == "linear":
            return float(np.interp(percent_passing, cp, sizes))
        if method == "semilog":
            return float(np.exp(np.interp(percent_passing, cp, np.log(sizes))))
        if method == "loglog":
            return float(
                np.exp(np.interp(np.log(percent_passing), np.log(cp), np.log(sizes)))
            )
        raise ValueError(
            f"Unknown method {method!r}; expected 'loglog', 'semilog', or 'linear'."
        )

    def d80(self, method: str = "loglog") -> float:
        """Size at 80% cumulative passing (F80 for feed, P80 for product)."""
        return self.d_size(80.0, method=method)

    def d50(self, method: str = "loglog") -> float:
        """Median size: 50% cumulative passing."""
        return self.d_size(50.0, method=method)
