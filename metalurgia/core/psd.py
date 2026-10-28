"""Particle size distributions: passing-size interpolation and RR / GGS models.

Three models live here (model cards in ``docs/models/``):

- ``core.psd.interpolation``: size at a given cumulative percent passing, interpolated
  between the two sieves that bracket it (:func:`passing_size_um`).
- ``core.psd.rosin_rammler``: Rosin-Rammler distribution and its linearised
  least-squares fit (:func:`fit_rosin_rammler`).
- ``core.psd.gaudin_schuhmann``: Gates-Gaudin-Schuhmann distribution and its fit
  (:func:`fit_gaudin_schuhmann`).

The functions work on plain arrays (sizes in µm, cumulative percent passing); ``Stream``
calls them with its sieve series. They fit exactly the points they are given: choosing
which points to use (e.g. dropping sieves at 0 % or 100 % passing) is the caller's job.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from metalurgia.core._validation import check_keys, finite_float, float_array, positive

__all__ = [
    "INTERPOLATION_METHODS",
    "GaudinSchuhmannFit",
    "RosinRammlerFit",
    "fit_gaudin_schuhmann",
    "fit_rosin_rammler",
    "gaudin_schuhmann_passing_pct",
    "passing_size_um",
    "rosin_rammler_passing_pct",
]

#: Interpolation spaces accepted by :func:`passing_size_um`; the first is the default.
INTERPOLATION_METHODS = ("loglog", "semilog", "linear")


def _paired_curve(
    sizes_um: Sequence[float] | NDArray[np.float64],
    passing_pct: Sequence[float] | NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Validate a (size, cumulative passing) curve and return it sorted by size."""
    sizes = float_array(sizes_um, "sizes_um")
    passing = float_array(passing_pct, "passing_pct", length=sizes.size)
    if np.any(sizes <= 0):
        raise ValueError("sizes_um must be > 0 (µm)")
    if np.any((passing < 0) | (passing > 100)):
        raise ValueError("passing_pct must be in [0, 100]")
    order = np.argsort(sizes, kind="stable")
    sizes, passing = sizes[order], passing[order]
    if np.any(np.diff(sizes) == 0):
        raise ValueError("sizes_um must not repeat a size")
    return sizes, passing


# ------------------------------------------------------------------ interpolation
def passing_size_um(
    *,
    sizes_um: Sequence[float] | NDArray[np.float64],
    passing_pct: Sequence[float] | NDArray[np.float64],
    percent_passing: float,
    method: str = "loglog",
) -> float:
    """Size (µm) at which ``percent_passing`` % of the solids pass (P80, P50…).

    The two measured points that bracket the target are interpolated; there is no
    extrapolation. Interpolation spaces:

    - ``"loglog"`` (default): ``ln(size)`` linear in ``ln(% passing)``. Exact for a
      Gates-Gaudin-Schuhmann distribution (a straight line on log-log axes) and the
      method used by Moly-Cop Tools 3.0 for its D80 and D50 (oracle cases
      ``MC3-SizeDist-*``, ``MC3-Mixer-*``). Points at 0 % passing are ignored because
      their logarithm is undefined.
    - ``"semilog"``: ``ln(size)`` linear in % passing.
    - ``"linear"``: size linear in % passing.

    If several sizes share the target value, the smallest is returned (the size at which
    the curve first reaches the target).

    Args:
        sizes_um: Sieve sizes (µm), in any order, no repeats.
        passing_pct: Cumulative percent passing at each size, 0-100, non-decreasing with
            size.
        percent_passing: Target, strictly between 0 and 100.
        method: One of :data:`INTERPOLATION_METHODS`.

    Returns:
        Interpolated size in µm.

    Raises:
        ValueError: If the curve is invalid or not monotonic, the method is unknown, or
            the target is not bracketed by the measured points.

    References:
        NAPIER1996, Table 4.1 (p. 62): F80 and P80 of a Bond test, reproduced by the
        default; MC3 (observed behaviour). Model card
        ``docs/models/core.psd.interpolation.md``.

    Examples:
        >>> round(passing_size_um(sizes_um=[1000, 500, 250], passing_pct=[95, 70, 40],
        ...                       percent_passing=80), 1)
        677.0
    """
    if method not in INTERPOLATION_METHODS:
        raise ValueError(f"method must be one of {INTERPOLATION_METHODS}, got {method!r}")
    target = finite_float(percent_passing, "percent_passing")
    if not 0 < target < 100:
        raise ValueError(f"percent_passing must be in (0, 100), got {percent_passing!r}")
    sizes, passing = _paired_curve(sizes_um, passing_pct)
    if np.any(np.diff(passing) < 0):
        raise ValueError("passing_pct must be non-decreasing with size")
    if method == "loglog":
        keep = passing > 0
        sizes, passing = sizes[keep], passing[keep]
    reached = np.nonzero(passing >= target)[0]
    if passing.size == 0 or reached.size == 0 or (reached[0] == 0 and passing[0] > target):
        low = float(passing[0]) if passing.size else math.nan
        high = float(passing[-1]) if passing.size else math.nan
        raise ValueError(
            f"percent_passing {target:g} is outside the measured range [{low:g}, {high:g}] "
            f"% passing (sizes {float(sizes[0]) if sizes.size else math.nan:g}-"
            f"{float(sizes[-1]) if sizes.size else math.nan:g} µm); extrapolation is not "
            "supported, extend the size series to bracket it"
        )
    j = int(reached[0])
    if passing[j] == target:
        return float(sizes[j])
    p0, p1 = passing[j - 1], passing[j]
    x0, x1 = sizes[j - 1], sizes[j]
    if method == "linear":
        return float(x0 + (target - p0) * (x1 - x0) / (p1 - p0))
    if method == "semilog":
        t = (target - p0) / (p1 - p0)
    else:
        t = (math.log(target) - math.log(p0)) / (math.log(p1) - math.log(p0))
    return float(math.exp(math.log(x0) + t * (math.log(x1) - math.log(x0))))


# -------------------------------------------------------------------------- models
def rosin_rammler_passing_pct(
    *, size_um: float | Sequence[float] | NDArray[np.float64], k_um: float, n: float
) -> Any:
    """Rosin-Rammler cumulative percent passing: ``100 · (1 − exp(−(x / k)ⁿ))``.

    ``k_um`` is the size at which 63.2 % (``1 − 1/e``) passes; ``n`` is the spread.

    Returns:
        A float for a scalar ``size_um``, otherwise a numpy array.

    References:
        ROSIN1933 (pending verification); NAPIER1996, Appendix 3, Eqs A3.5-A3.6
        (p. 385). Model card
        ``docs/models/core.psd.rosin_rammler.md``.

    Examples:
        >>> round(rosin_rammler_passing_pct(size_um=500.0, k_um=500.0, n=1.2), 2)
        63.21
    """
    k = positive(k_um, "k_um")
    spread = positive(n, "n")
    x = _sizes(size_um)
    result = 100.0 * (1.0 - np.exp(-((x / k) ** spread)))
    return float(result) if result.ndim == 0 else result


def gaudin_schuhmann_passing_pct(
    *, size_um: float | Sequence[float] | NDArray[np.float64], k_um: float, m: float
) -> Any:
    """Gates-Gaudin-Schuhmann cumulative percent passing: ``100 · min(1, (x / k)ᵐ)``.

    ``k_um`` is the size modulus (the size at which 100 % passes); ``m`` is the slope
    of the distribution on log-log axes.

    References:
        GAUDIN1926; SCHUHMANN1940 (pending verification); NAPIER1996, Appendix 3,
        Eqs A3.3-A3.4 (p. 385). Model
        card ``docs/models/core.psd.gaudin_schuhmann.md``.

    Examples:
        >>> round(gaudin_schuhmann_passing_pct(size_um=1000.0, k_um=2000.0, m=0.85), 2)
        55.48
    """
    k = positive(k_um, "k_um")
    slope = positive(m, "m")
    x = _sizes(size_um)
    result = 100.0 * np.minimum(1.0, (x / k) ** slope)
    return float(result) if result.ndim == 0 else result


def _sizes(size_um: Any) -> NDArray[np.float64]:
    if any(
        isinstance(v, (bool, np.bool_, str, bytes))
        for v in np.ravel(np.asarray(size_um, dtype=object))
    ):
        raise ValueError("size_um must be a number or a sequence of numbers (not booleans or text)")
    x = np.asarray(size_um, dtype=float)
    if not np.all(np.isfinite(x)) or np.any(x < 0):
        raise ValueError("size_um must be finite and >= 0 (µm)")
    return x


# ----------------------------------------------------------------------------- fits
@dataclass(frozen=True, kw_only=True)
class RosinRammlerFit:
    """Fitted Rosin-Rammler distribution (see :func:`fit_rosin_rammler`).

    Attributes:
        k_um: Size at 63.2 % passing (µm).
        n: Distribution spread (dimensionless).
        r_squared: Coefficient of determination of the linearised regression.
        n_points: Number of points used in the fit.
    """

    k_um: float
    n: float
    r_squared: float
    n_points: int

    def passing_pct(self, *, size_um: float) -> float:
        """Model cumulative percent passing at ``size_um`` (µm)."""
        return float(rosin_rammler_passing_pct(size_um=size_um, k_um=self.k_um, n=self.n))

    def passing_size_um(self, *, percent_passing: float) -> float:
        """Model size (µm) at ``percent_passing``: ``k · (−ln(1 − F/100))^(1/n)``."""
        target = _open_percent(percent_passing)
        return self.k_um * (-math.log(1.0 - target / 100.0)) ** (1.0 / self.n)

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "k_um": self.k_um,
            "n": self.n,
            "r_squared": self.r_squared,
            "n_points": self.n_points,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RosinRammlerFit:
        """Inverse of :meth:`to_dict`."""
        check_keys(
            data,
            required={"k_um", "n", "r_squared", "n_points"},
            optional=set(),
            name="rosin_rammler_fit",
        )
        return cls(
            k_um=positive(data["k_um"], "k_um"),
            n=positive(data["n"], "n"),
            r_squared=finite_float(data["r_squared"], "r_squared"),
            n_points=_n_points(data["n_points"]),
        )


@dataclass(frozen=True, kw_only=True)
class GaudinSchuhmannFit:
    """Fitted Gates-Gaudin-Schuhmann distribution (see :func:`fit_gaudin_schuhmann`).

    Attributes:
        k_um: Size modulus, the size at which 100 % passes (µm).
        m: Distribution slope on log-log axes (dimensionless).
        r_squared: Coefficient of determination of the linearised regression.
        n_points: Number of points used in the fit.
    """

    k_um: float
    m: float
    r_squared: float
    n_points: int

    def passing_pct(self, *, size_um: float) -> float:
        """Model cumulative percent passing at ``size_um`` (µm), capped at 100."""
        return float(gaudin_schuhmann_passing_pct(size_um=size_um, k_um=self.k_um, m=self.m))

    def passing_size_um(self, *, percent_passing: float) -> float:
        """Model size (µm) at ``percent_passing``: ``k · (F/100)^(1/m)``."""
        target = _open_percent(percent_passing)
        return self.k_um * (target / 100.0) ** (1.0 / self.m)

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "k_um": self.k_um,
            "m": self.m,
            "r_squared": self.r_squared,
            "n_points": self.n_points,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> GaudinSchuhmannFit:
        """Inverse of :meth:`to_dict`."""
        check_keys(
            data,
            required={"k_um", "m", "r_squared", "n_points"},
            optional=set(),
            name="gaudin_schuhmann_fit",
        )
        return cls(
            k_um=positive(data["k_um"], "k_um"),
            m=positive(data["m"], "m"),
            r_squared=finite_float(data["r_squared"], "r_squared"),
            n_points=_n_points(data["n_points"]),
        )


def _n_points(value: Any) -> int:
    """Validate a point count read from JSON: a positive integer, not a boolean."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer)):
        raise ValueError(f"n_points must be a positive integer, got {value!r}")
    if isinstance(value, float) and not value.is_integer() or value < 1:
        raise ValueError(f"n_points must be a positive integer, got {value!r}")
    return int(value)


def _require_spread(passing: NDArray[np.float64], y: NDArray[np.float64]) -> None:
    """Reject curves that carry no slope information (all points at one passing value)."""
    if np.unique(passing).size < 2 or not float(np.ptp(y)) > 0:
        raise ValueError(
            "passing_pct must hold at least two distinct values to fit a distribution "
            "(all the points given have the same percent passing, so the slope is undefined)"
        )


def _size_modulus(log_k: float, model: str) -> float:
    """``exp(log_k)``, rejecting a modulus that overflows or is not finite."""
    try:
        k = math.exp(log_k)
    except OverflowError:
        k = math.inf
    if not (math.isfinite(k) and k > 0):
        raise ValueError(
            f"passing_pct gives a {model} size modulus that is not finite "
            f"(ln k = {log_k:.3g}); the curve is too flat to fit"
        )
    return k


def _open_percent(percent_passing: float) -> float:
    target = finite_float(percent_passing, "percent_passing")
    if not 0 < target < 100:
        raise ValueError(f"percent_passing must be in (0, 100), got {percent_passing!r}")
    return target


def _linear_fit(x: NDArray[np.float64], y: NDArray[np.float64]) -> tuple[float, float, float]:
    """Ordinary least squares ``y = slope · x + intercept``; returns slope, intercept, R²."""
    slope, intercept = np.polyfit(x, y, 1)
    residual = y - (slope * x + intercept)
    total = y - y.mean()
    ss_tot = float(np.dot(total, total))
    r_squared = 1.0 - float(np.dot(residual, residual)) / ss_tot if ss_tot > 0 else 1.0
    return float(slope), float(intercept), r_squared


def fit_rosin_rammler(
    *,
    sizes_um: Sequence[float] | NDArray[np.float64],
    passing_pct: Sequence[float] | NDArray[np.float64],
) -> RosinRammlerFit:
    """Least-squares Rosin-Rammler fit on the linearised distribution.

    ``ln(−ln(1 − F/100)) = n · ln(x) − n · ln(k)`` is fitted by ordinary least squares on
    every point given, so all of them must satisfy 0 < F < 100.

    Args:
        sizes_um: Sizes (µm), at least two distinct ones.
        passing_pct: Cumulative percent passing at each size, strictly between 0 and 100.

    Returns:
        The fitted parameters and the R² of the linearised regression.

    Raises:
        ValueError: If fewer than two points are given, a point is at 0 % or 100 %
            passing, all the points share one passing value, the fitted spread is not
            positive (a curve that decreases with size) or the size modulus is not finite.

    References:
        ROSIN1933 (pending verification); NAPIER1996, Appendix 3, Eqs A3.5-A3.6
        (p. 385). Model card
        ``docs/models/core.psd.rosin_rammler.md``.

    Examples:
        >>> fit = fit_rosin_rammler(sizes_um=[100, 300, 1000],
        ...                         passing_pct=[13.49, 41.83, 89.95])
        >>> round(fit.k_um), round(fit.n, 2)
        (500, 1.2)
    """
    sizes, passing = _paired_curve(sizes_um, passing_pct)
    if sizes.size < 2:
        raise ValueError("sizes_um must hold at least two points to fit a distribution")
    if np.any((passing <= 0) | (passing >= 100)):
        raise ValueError(
            "passing_pct must be strictly between 0 and 100 for a Rosin-Rammler fit "
            "(the linearised form is undefined at 0 % and 100 %)"
        )
    y = np.log(-np.log(1.0 - passing / 100.0))
    _require_spread(passing, y)
    slope, intercept, r_squared = _linear_fit(np.log(sizes), y)
    if not (math.isfinite(slope) and slope > 0):
        raise ValueError(
            f"passing_pct gives a non-positive Rosin-Rammler spread n = {slope:.3g}; "
            "the distribution must increase with size"
        )
    return RosinRammlerFit(
        k_um=_size_modulus(-intercept / slope, "Rosin-Rammler"),
        n=slope,
        r_squared=r_squared,
        n_points=sizes.size,
    )


def fit_gaudin_schuhmann(
    *,
    sizes_um: Sequence[float] | NDArray[np.float64],
    passing_pct: Sequence[float] | NDArray[np.float64],
) -> GaudinSchuhmannFit:
    """Least-squares Gates-Gaudin-Schuhmann fit on log-log axes.

    ``ln(F) = m · ln(x) + ln(100) − m · ln(k)`` is fitted by ordinary least squares on
    every point given, so all of them must satisfy 0 < F <= 100.

    Args:
        sizes_um: Sizes (µm), at least two distinct ones.
        passing_pct: Cumulative percent passing at each size, in (0, 100].

    Returns:
        The fitted parameters and the R² of the linearised regression.

    Raises:
        ValueError: If fewer than two points are given, a point is at 0 % passing, all
            the points share one passing value, the fitted slope is not positive or the
            size modulus is not finite.

    References:
        GAUDIN1926; SCHUHMANN1940 (pending verification); NAPIER1996, Appendix 3,
        Eqs A3.3-A3.4 (p. 385). Model
        card ``docs/models/core.psd.gaudin_schuhmann.md``.

    Examples:
        >>> fit = fit_gaudin_schuhmann(sizes_um=[300, 600, 1200],
        ...                            passing_pct=[19.94, 35.94, 64.78])
        >>> round(fit.k_um, -1), round(fit.m, 2)
        (2000.0, 0.85)
    """
    sizes, passing = _paired_curve(sizes_um, passing_pct)
    if sizes.size < 2:
        raise ValueError("sizes_um must hold at least two points to fit a distribution")
    if np.any(passing <= 0):
        raise ValueError(
            "passing_pct must be > 0 for a Gaudin-Schuhmann fit (log of 0 % is undefined)"
        )
    y = np.log(passing)
    _require_spread(passing, y)
    slope, intercept, r_squared = _linear_fit(np.log(sizes), y)
    if not (math.isfinite(slope) and slope > 0):
        raise ValueError(
            f"passing_pct gives a non-positive Gaudin-Schuhmann slope m = {slope:.3g}; "
            "the distribution must increase with size"
        )
    return GaudinSchuhmannFit(
        k_um=_size_modulus((math.log(100.0) - intercept) / slope, "Gaudin-Schuhmann"),
        m=slope,
        r_squared=r_squared,
        n_points=sizes.size,
    )
