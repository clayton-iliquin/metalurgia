"""Granulometric (particle size distribution) curve."""

from __future__ import annotations

import numpy as np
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
        """Return the size distribution as a pandas DataFrame."""
        return pd.DataFrame({
            "Size (microns)": self.sizes,
            "% Passing": self.cum_passing,
        })
