"""Rosin-Rammler and Gaudin-Schumann fits of a ``GranulometricCurve`` (v0.1 API).

Kept for v0.1 callers (decision 007, section 9). The regressions are delegated to
:func:`metalurgia.core.psd.fit_rosin_rammler` and
:func:`metalurgia.core.psd.fit_gaudin_schuhmann`, which new code should use (or
``Stream.fit_rosin_rammler`` / ``Stream.fit_gaudin_schuhmann``).
"""

from __future__ import annotations

import numpy as np

from metalurgia._types import GaudinSchumannResult, RosinRammlerResult
from metalurgia.core import psd
from metalurgia.granulometry.curve import GranulometricCurve


def fit_rosin_rammler(curve: GranulometricCurve) -> RosinRammlerResult:
    """Fit a Rosin-Rammler model to a granulometric curve.

    Model: F(x) = 100 * (1 - exp(-(x/k)^n)), fitted on the points with 0 < F < 100
    (linearised form ln(ln(100/(100-F))) = n*ln(x) - n*ln(k)).

    Args:
        curve: A GranulometricCurve instance.

    Returns:
        RosinRammlerResult with fitted parameters k, n, fitted values, and R².

    Raises:
        ValueError: If fewer than 2 valid data points for linearization.
    """
    mask = (curve.cum_passing > 0) & (curve.cum_passing < 100)
    if mask.sum() < 2:
        raise ValueError(
            "At least 2 data points with 0 < cum_passing < 100 are required "
            "for Rosin-Rammler fitting."
        )
    fit = psd.fit_rosin_rammler(sizes_um=curve.sizes[mask], passing_pct=curve.cum_passing[mask])
    fitted = psd.rosin_rammler_passing_pct(size_um=curve.sizes, k_um=fit.k_um, n=fit.n)
    return RosinRammlerResult(
        k=fit.k_um,
        n=fit.n,
        sizes=curve.sizes.tolist(),
        fitted_values=np.clip(fitted, 0.0, 100.0).tolist(),
        r_squared=fit.r_squared,
    )


def fit_gaudin_schumann(curve: GranulometricCurve) -> GaudinSchumannResult:
    """Fit a Gaudin-Schumann (Gates-Gaudin-Schuhmann) model to a granulometric curve.

    Model: F(x) = 100 * (x/k)^m, fitted on the points with F > 0 (linearised form
    ln(F) = m*ln(x) + (ln(100) - m*ln(k))).

    Args:
        curve: A GranulometricCurve instance.

    Returns:
        GaudinSchumannResult with fitted parameters k, m, fitted values, and R².

    Raises:
        ValueError: If fewer than 2 valid data points for linearization.
    """
    mask = curve.cum_passing > 0
    if mask.sum() < 2:
        raise ValueError(
            "At least 2 data points with cum_passing > 0 are required for Gaudin-Schumann fitting."
        )
    fit = psd.fit_gaudin_schuhmann(sizes_um=curve.sizes[mask], passing_pct=curve.cum_passing[mask])
    fitted = psd.gaudin_schuhmann_passing_pct(size_um=curve.sizes, k_um=fit.k_um, m=fit.m)
    return GaudinSchumannResult(
        k=fit.k_um,
        m=fit.m,
        sizes=curve.sizes.tolist(),
        fitted_values=np.clip(fitted, 0.0, 100.0).tolist(),
        r_squared=fit.r_squared,
    )
