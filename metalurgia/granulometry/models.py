"""Rosin-Rammler and Gaudin-Schumann model fitting for particle size distributions."""

from __future__ import annotations

import numpy as np

from metalurgia._types import GaudinSchumannResult, RosinRammlerResult
from metalurgia.granulometry.curve import GranulometricCurve


def fit_rosin_rammler(curve: GranulometricCurve) -> RosinRammlerResult:
    """Fit a Rosin-Rammler model to a granulometric curve.

    Model: F(x) = 100 * (1 - exp(-(x/k)^n))

    Linearized form: ln(ln(100/(100-F))) = n*ln(x) - n*ln(k)

    Args:
        curve: A GranulometricCurve instance.

    Returns:
        RosinRammlerResult with fitted parameters k, n, fitted values, and R².

    Raises:
        ValueError: If fewer than 2 valid data points for linearization.
    """
    sizes = curve.sizes
    cum_passing = curve.cum_passing

    # Filter out F=0 and F=100 (undefined in linearized form)
    mask = (cum_passing > 0) & (cum_passing < 100)
    if mask.sum() < 2:
        raise ValueError(
            "At least 2 data points with 0 < cum_passing < 100 are required "
            "for Rosin-Rammler fitting."
        )

    x = sizes[mask]
    f = cum_passing[mask]

    # Linearize: Y = n*X + c where Y = ln(ln(100/(100-F))), X = ln(x), c = -n*ln(k)
    Y = np.log(np.log(100.0 / (100.0 - f)))
    X = np.log(x)

    n, c = np.polyfit(X, Y, 1)
    k = np.exp(-c / n)

    # Fitted values for all original sizes, clamped to [0, 100]
    fitted = 100.0 * (1.0 - np.exp(-((curve.sizes / k) ** n)))
    fitted = np.clip(fitted, 0.0, 100.0)

    # R² on linearized data
    Y_pred = n * X + c
    ss_res = np.sum((Y - Y_pred) ** 2)
    ss_tot = np.sum((Y - np.mean(Y)) ** 2)
    r_squared = 1.0 - ss_res / ss_tot if ss_tot != 0 else 0.0

    return RosinRammlerResult(
        k=float(k),
        n=float(n),
        sizes=curve.sizes.tolist(),
        fitted_values=fitted.tolist(),
        r_squared=float(r_squared),
    )


def fit_gaudin_schumann(curve: GranulometricCurve) -> GaudinSchumannResult:
    """Fit a Gaudin-Schumann (Gates-Gaudin-Schuhmann) model to a granulometric curve.

    Model: F(x) = 100 * (x/k)^m

    Linearized form: ln(F) = m*ln(x) + (ln(100) - m*ln(k))

    Args:
        curve: A GranulometricCurve instance.

    Returns:
        GaudinSchumannResult with fitted parameters k, m, fitted values, and R².

    Raises:
        ValueError: If fewer than 2 valid data points for linearization.
    """
    sizes = curve.sizes
    cum_passing = curve.cum_passing

    # Filter out F=0 (undefined in log form)
    mask = cum_passing > 0
    if mask.sum() < 2:
        raise ValueError(
            "At least 2 data points with cum_passing > 0 are required "
            "for Gaudin-Schumann fitting."
        )

    x = sizes[mask]
    f = cum_passing[mask]

    # Linearize: ln(F) = m*ln(x) + (ln(100) - m*ln(k))
    Y = np.log(f)
    X = np.log(x)

    m, c = np.polyfit(X, Y, 1)
    # c = ln(100) - m*ln(k) => ln(k) = (ln(100) - c) / m
    k = np.exp((np.log(100.0) - c) / m)

    # Fitted values for all original sizes, clamped to [0, 100]
    fitted = 100.0 * (curve.sizes / k) ** m
    fitted = np.clip(fitted, 0.0, 100.0)

    # R² on linearized data
    Y_pred = m * X + c
    ss_res = np.sum((Y - Y_pred) ** 2)
    ss_tot = np.sum((Y - np.mean(Y)) ** 2)
    r_squared = 1.0 - ss_res / ss_tot if ss_tot != 0 else 0.0

    return GaudinSchumannResult(
        k=float(k),
        m=float(m),
        sizes=curve.sizes.tolist(),
        fitted_values=fitted.tolist(),
        r_squared=float(r_squared),
    )
