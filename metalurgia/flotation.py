"""Batch flotation kinetics models and flotation bank recovery.

Models follow the classical flotation kinetics literature:

- Garcia-Zuniga (1935) classical first-order model:
      R(t) = Rmax * (1 - exp(-k*t))
- Klimpel (1984) first-order model with rectangular distribution of
  rate constants:
      R(t) = Rmax * (1 - (1 - exp(-k*t)) / (k*t))

Both as presented in the flotation kinetics literature (e.g.
Physicochem. Probl. Miner. Process. 57(6), 2021, eqs. 2-3; Dowling
et al., 1985). Recovery of a bank of perfectly mixed cells in series
follows the standard tanks-in-series model.

Times are in minutes, recoveries in percent, rate constants in 1/min.

Deprecated (decision record 023): ``fit_garcia_zuniga`` is replaced by
:func:`metalurgia.calc.fit_first_order` (catalog entry ``flotation.first_order``) and
emits a ``DeprecationWarning`` that names the replacement; ``fit_klimpel`` is replaced
by :func:`metalurgia.calc.fit_klimpel` (catalog entry ``flotation.klimpel``) and
``bank_recovery`` by :func:`metalurgia.calc.bank_recovery_pct` (catalog entry
``flotation.bank``) the same way. Every function of this module is deprecated.
"""

from __future__ import annotations

import warnings

import numpy as np

from metalurgia._types import FlotationKineticsResult

# Search bounds for the rate constant (1/min). Generous: industrial
# rate constants are typically 0.1-5 1/min.
_K_LO, _K_HI = 1e-3, 1e2


def _first_order_shape(times: np.ndarray, k: float) -> np.ndarray:
    """Garcia-Zuniga model shape g(t) where R = Rmax * g(t)."""
    return 1.0 - np.exp(-k * times)


def _klimpel_shape(times: np.ndarray, k: float) -> np.ndarray:
    """Klimpel model shape g(t) where R = Rmax * g(t)."""
    kt = k * times
    return 1.0 - (1.0 - np.exp(-kt)) / kt


def _validate_kinetics_data(times, recoveries) -> tuple[np.ndarray, np.ndarray]:
    t = np.asarray(times, dtype=float)
    r = np.asarray(recoveries, dtype=float)
    if len(t) != len(r):
        raise ValueError("times and recoveries must have the same length.")
    if len(t) < 3:
        raise ValueError(
            f"At least 3 data points are required to fit a kinetics model, got {len(t)}."
        )
    if np.any(t <= 0):
        raise ValueError("All times must be positive (minutes).")
    if np.any(np.diff(t) <= 0):
        raise ValueError("times must be strictly increasing.")
    if np.any(r < 0) or np.any(r > 100):
        raise ValueError("Recoveries must be between 0 and 100 (%).")
    return t, r


def _sse_for_k(k: float, t: np.ndarray, r: np.ndarray, shape) -> tuple[float, float]:
    """Best Rmax (clamped to <= 100) and SSE for a given rate constant."""
    g = shape(t, k)
    denom = float(np.dot(g, g))
    if denom == 0.0:
        return 0.0, float(np.dot(r, r))
    # Least-squares Rmax for fixed k (model is linear in Rmax),
    # clamped to the physical limit of 100% recovery.
    r_max = min(float(np.dot(r, g) / denom), 100.0)
    residuals = r - r_max * g
    return r_max, float(np.dot(residuals, residuals))


def _fit_single_rate_model(times, recoveries, shape, model_name: str) -> FlotationKineticsResult:
    """Fit R = Rmax * g(t; k) by 1-D search over k.

    For each k the optimal Rmax is analytic (linear least squares), so
    the problem reduces to minimizing SSE(k): coarse log-spaced grid
    followed by golden-section refinement.
    """
    t, r = _validate_kinetics_data(times, recoveries)

    grid = np.logspace(np.log10(_K_LO), np.log10(_K_HI), 240)
    sses = [_sse_for_k(k, t, r, shape)[1] for k in grid]
    i_best = int(np.argmin(sses))

    # Golden-section search on log10(k) around the best grid point
    lo = np.log10(grid[max(i_best - 1, 0)])
    hi = np.log10(grid[min(i_best + 1, len(grid) - 1)])
    inv_phi = (np.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    c = b - inv_phi * (b - a)
    d = a + inv_phi * (b - a)
    fc = _sse_for_k(10**c, t, r, shape)[1]
    fd = _sse_for_k(10**d, t, r, shape)[1]
    for _ in range(80):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - inv_phi * (b - a)
            fc = _sse_for_k(10**c, t, r, shape)[1]
        else:
            a, c, fc = c, d, fd
            d = a + inv_phi * (b - a)
            fd = _sse_for_k(10**d, t, r, shape)[1]

    k = float(10 ** ((a + b) / 2.0))
    r_max, sse = _sse_for_k(k, t, r, shape)

    fitted = r_max * shape(t, k)
    ss_tot = float(np.sum((r - np.mean(r)) ** 2))
    r_squared = 1.0 - sse / ss_tot if ss_tot != 0 else 0.0

    return FlotationKineticsResult(
        model=model_name,
        r_max=r_max,
        k=k,
        times=t.tolist(),
        fitted_values=fitted.tolist(),
        r_squared=r_squared,
    )


def fit_garcia_zuniga(times, recoveries) -> FlotationKineticsResult:
    """Fit the Garcia-Zuniga classical first-order flotation model.

    Deprecated: use :func:`metalurgia.calc.fit_first_order` (decision record 023),
    which reports a maximum recovery on its 100 % bound in ``at_bound`` and gives the
    standard errors of both parameters. This function emits a ``DeprecationWarning``.

    R(t) = Rmax * (1 - exp(-k*t))

    Args:
        times: Cumulative flotation times (min), strictly increasing.
        recoveries: Cumulative recoveries (%) at each time.

    Returns:
        FlotationKineticsResult with Rmax (%), k (1/min), fitted values
        and R^2. Rmax is clamped to the physical limit of 100 %.

    Raises:
        ValueError: If fewer than 3 points, non-positive or non-increasing
            times, or recoveries outside [0, 100].
    """
    warnings.warn(
        "metalurgia.fit_garcia_zuniga is deprecated; use "
        "metalurgia.calc.fit_first_order(time_min=..., recovery_pct=...), which returns a "
        "FlotationKineticsFit (max_recovery_pct, rate_constant_per_min, their standard "
        "errors and at_bound)",
        DeprecationWarning,
        stacklevel=2,
    )
    return _fit_single_rate_model(
        times, recoveries, _first_order_shape, "Garcia-Zuniga (first-order)"
    )


def fit_klimpel(times, recoveries) -> FlotationKineticsResult:
    """Fit the Klimpel flotation model (rectangular distribution of k).

    Deprecated: use :func:`metalurgia.calc.fit_klimpel` (catalog entry
    ``flotation.klimpel``), which reports a maximum recovery on its 100 % bound in
    ``at_bound`` and gives the standard errors of both parameters. This function emits a
    ``DeprecationWarning``.

    R(t) = Rmax * (1 - (1 - exp(-k*t)) / (k*t))

    Args:
        times: Cumulative flotation times (min), strictly increasing.
        recoveries: Cumulative recoveries (%) at each time.

    Returns:
        FlotationKineticsResult with Rmax (%), k (1/min), fitted values
        and R^2. Rmax is clamped to the physical limit of 100 %.

    Raises:
        ValueError: If fewer than 3 points, non-positive or non-increasing
            times, or recoveries outside [0, 100].
    """
    warnings.warn(
        "metalurgia.fit_klimpel is deprecated; use "
        "metalurgia.calc.fit_klimpel(time_min=..., recovery_pct=...), which returns a "
        "FlotationKineticsFit (max_recovery_pct, rate_constant_per_min, their standard "
        "errors and at_bound)",
        DeprecationWarning,
        stacklevel=2,
    )
    return _fit_single_rate_model(times, recoveries, _klimpel_shape, "Klimpel")


def bank_recovery(k: float, residence_time: float, n_cells: int = 1) -> float:
    """Recovery of a bank of N perfectly mixed flotation cells in series.

    Deprecated: use :func:`metalurgia.calc.bank_recovery_pct` (catalog entry
    ``flotation.bank``), which returns the same recovery as a ``CalcResult`` with its
    first-order sd. This function emits a ``DeprecationWarning``.

    R = 1 - (1 + k*tau/N)^(-N)

    where tau is the TOTAL bank residence time, split evenly among the
    N cells (tanks-in-series model). For a single cell this reduces to
    the classic R = k*tau / (1 + k*tau); as N grows it approaches the
    plug-flow limit 1 - exp(-k*tau). At constant k*tau, more cells in
    series give higher recovery — e.g. for k*tau = 4, one cell recovers
    80% while four cells recover 93.75%.

    Args:
        k: Flotation rate constant (1/min).
        residence_time: Total bank residence time (min).
        n_cells: Number of cells in series (default 1).

    Returns:
        Recovery (%).
    """
    warnings.warn(
        "metalurgia.bank_recovery is deprecated; use "
        "metalurgia.calc.bank_recovery_pct(rate_constant_per_min=..., "
        "residence_time_min=..., n_cells=...), which returns a CalcResult (value in %, "
        "its sd and validity)",
        DeprecationWarning,
        stacklevel=2,
    )
    if k <= 0:
        raise ValueError(f"k must be > 0, got {k}")
    if residence_time <= 0:
        raise ValueError(f"residence_time must be > 0, got {residence_time}")
    if n_cells < 1 or int(n_cells) != n_cells:
        raise ValueError(f"n_cells must be a positive integer, got {n_cells}")
    n = int(n_cells)
    return 100.0 * (1.0 - (1.0 + k * residence_time / n) ** (-n))
