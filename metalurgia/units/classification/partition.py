"""Partition (efficiency) curves of size classifiers, their bypass, fitting and units.

Convention: the **partition** of a size class is the fraction of the feed of that class
that reports to the **underflow** (coarse product). JKMRC sources write the same curves
as efficiency to overflow, ``Eo = 1 - partition``.

- Corrected curves (no bypass): :func:`whiten_corrected_partition` (Whiten, with the
  fish-hook ``beta``), :func:`rosin_rammler_corrected_partition` (Reid / Plitt) and
  :func:`logistic_corrected_partition`.
- Bypass: :func:`actual_partition` (corrected → actual) and :func:`corrected_partition`
  (Kelsall correction, actual → corrected).
- Measured partition of a reconciled balance: :func:`partition_from_streams`.
- Fits: :func:`fit_whiten` and :func:`fit_plitt` (minimal; general fitting is H4b).
- Units: :class:`WhitenClassifier` (``classification.partition.whiten``) and
  :class:`PlittClassifier` (``classification.partition.plitt``).

Model cards: ``docs/models/classification.partition.whiten.md`` and
``docs/models/classification.partition.plitt.md``.

References:
    NAPIER1996 ch. 12, Eqs 12.1–12.11 (pp. 276–284); NAPIER2014 Ex. 6.9–6.10, 6.14
    (pp. 272–286); KING2001 Eqs 4.149–4.166 (pp. 119–122); WILLS2016 Eqs 9.18a, 11.9;
    JKSM6 models 200 and 210/211.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import brentq, least_squares

from metalurgia.core._validation import finite_float, float_array, in_closed_range, positive
from metalurgia.core.sizes import SizeSeries
from metalurgia.core.stream import Stream
from metalurgia.errors import ConvergenceError
from metalurgia.units.base import (
    ModelInfo,
    Unit,
    UnitParams,
    UnitResult,
    ValidityIssue,
    ValidityReport,
)

__all__ = [
    "PartitionFit",
    "PlittClassifier",
    "PlittCurveParams",
    "WhitenClassifier",
    "WhitenParams",
    "actual_partition",
    "class_sizes_um",
    "corrected_partition",
    "d50c_for_solids_density",
    "fit_plitt",
    "fit_whiten",
    "logistic_corrected_partition",
    "partition_from_streams",
    "rosin_rammler_corrected_partition",
    "whiten_beta_star",
    "whiten_corrected_partition",
]

FloatArray = NDArray[np.float64]
ArrayLike = Sequence[float] | FloatArray
LN2 = math.log(2.0)
# Largest fitted bypass: 1 would leave nothing to classify (d50c and sharpness undefined).
_BYPASS_MAX = 1.0 - 1e-9


# --------------------------------------------------------------------------- class sizes
def class_sizes_um(size_series: SizeSeries) -> FloatArray:
    """Representative size (µm) of each of the ``n_classes`` size classes.

    Geometric mean of the two sieves that bound each class; for the top class (retained
    on the coarsest sieve ``s0``) the geometric mean of ``s0`` and ``√2·s0``; for the pan
    (below the finest sieve) half the finest sieve. The convention of Moly-Cop
    ``CycloSim_Single`` (model card ``classification.partition.plitt``).

    Examples:
        >>> class_sizes_um(SizeSeries(sizes_um=[400, 200, 100])).round(1).tolist()
        [475.7, 282.8, 141.4, 50.0]
    """
    sieves = size_series.as_array()
    upper = np.concatenate(([sieves[0] * math.sqrt(2.0)], sieves))
    lower = np.concatenate((sieves, [0.0]))
    sizes = np.sqrt(upper * lower)
    sizes[-1] = sieves[-1] / 2.0
    return sizes


def _sizes(size_um: ArrayLike | float) -> FloatArray:
    sizes = np.atleast_1d(np.asarray(size_um, dtype=float))
    if sizes.ndim != 1 or not np.all(np.isfinite(sizes)) or np.any(sizes < 0):
        raise ValueError("size_um must hold finite sizes >= 0 (µm)")
    return sizes


# ------------------------------------------------------------------------ corrected curves
def _whiten_overflow(x: FloatArray, alpha: float, beta: float, beta_star: float) -> FloatArray:
    """Eq. 12.11 of NAPIER1996, written to avoid overflow for large exponents."""
    y = alpha * beta_star * x
    top = np.maximum(alpha, y)
    numerator = (1.0 + beta * beta_star * x) * (np.exp(alpha - top) - np.exp(-top))
    denominator = np.exp(y - top) + np.exp(alpha - top) - 2.0 * np.exp(-top)
    return np.asarray(numerator / denominator, dtype=float)


def whiten_beta_star(*, alpha: float, beta: float) -> float:
    """``β*`` of the Whiten curve: the value that keeps the corrected cut at ``d50c``.

    Solves ``Eoc(1) = 1/2`` in Eq. 12.11 (NAPIER1996 p. 284; JKSM6 M200.13). ``β = 0``
    gives ``β* = 1``.

    Raises:
        ValueError: If ``alpha <= 0`` or ``beta < 0``.

    Examples:
        >>> whiten_beta_star(alpha=2.0, beta=0.0)
        1.0
    """
    a = positive(alpha, "alpha")
    b = finite_float(beta, "beta")
    if b < 0:
        raise ValueError(f"beta must be >= 0, got {beta!r}")
    if b == 0:
        return 1.0
    one = np.array([1.0])

    def excess(bs: float) -> float:
        return float(_whiten_overflow(one, a, b, bs)[0]) - 0.5

    high = 1.0
    while excess(high) > 0:  # Eoc(1) decreases to 0 as β* grows; it is 1 at β* = 0.
        high *= 2.0
    return float(brentq(excess, 0.0, high, xtol=1e-14, rtol=1e-14))


def whiten_corrected_partition(
    *, size_um: ArrayLike | float, d50c_um: float, alpha: float, beta: float = 0.0
) -> FloatArray:
    """Whiten corrected partition to underflow, ``1 − Eoc(d/d50c)``.

    ``Eoc`` is NAPIER1996 Eq. 12.11 (p. 284; JKSM6 M200.11), Eq. 12.9 when ``beta = 0``.
    With ``beta > 0`` the curve has a fish-hook and may be negative at fine sizes.

    Args:
        size_um: Particle size(s), µm.
        d50c_um: Corrected cut size, µm (> 0).
        alpha: Sharpness, > 0.
        beta: Fish-hook parameter, >= 0.

    Examples:
        >>> whiten_corrected_partition(size_um=[10, 50, 200], d50c_um=50, alpha=3).round(4)
        array([0.0413, 0.5   , 0.9999])
    """
    d50 = positive(d50c_um, "d50c_um")
    beta_star = whiten_beta_star(alpha=alpha, beta=beta)
    x = _sizes(size_um) / d50
    return 1.0 - _whiten_overflow(x, float(alpha), float(beta), beta_star)


def rosin_rammler_corrected_partition(
    *, size_um: ArrayLike | float, d50c_um: float, m: float
) -> FloatArray:
    """Reid / Plitt corrected partition, ``1 − exp(−ln2 (d/d50c)^m)`` (NAPIER1996 Eq. 12.5).

    Examples:
        >>> rosin_rammler_corrected_partition(size_um=[50, 100], d50c_um=50, m=2).round(4)
        array([0.5   , 0.9375])
    """
    d50 = positive(d50c_um, "d50c_um")
    sharpness = positive(m, "m")
    x = _sizes(size_um) / d50
    return np.asarray(-np.expm1(-LN2 * x**sharpness), dtype=float)


def logistic_corrected_partition(
    *, size_um: ArrayLike | float, d50c_um: float, sharpness: float
) -> FloatArray:
    """Logistic corrected partition, ``1 / (1 + (d/d50c)^−λ)`` (KING2001 Eq. 4.151).

    ``λ`` relates to the sharpness index ``SI = d25/d75`` by ``λ = −ln 9 / ln SI``
    (KING2001 Eq. 4.160).

    Examples:
        >>> logistic_corrected_partition(size_um=[50], d50c_um=50, sharpness=4).tolist()
        [0.5]
    """
    d50 = positive(d50c_um, "d50c_um")
    lam = positive(sharpness, "sharpness")
    x = _sizes(size_um) / d50
    with np.errstate(divide="ignore"):
        return np.asarray(1.0 / (1.0 + np.power(x, -lam)), dtype=float)


def d50c_for_solids_density(
    *,
    d50c_um: float,
    solids_density_tm3: float,
    new_solids_density_tm3: float,
    liquid_density_tm3: float = 1.0,
    exponent: float = 0.5,
) -> float:
    """Corrected cut size for solids of another density (NAPIER1996 Eq. 12.35, p. 314).

    ``d50c_new = d50c · ((ρs − ρl) / (ρs_new − ρl))^exponent``; 0.5 for Stokes settling,
    1.0 for the turbulent limit (KING2001 Ex. 4.5).

    Examples:
        >>> round(d50c_for_solids_density(d50c_um=16.5, solids_density_tm3=2.67,
        ...                               new_solids_density_tm3=5.01), 2)
        10.65
    """
    d50 = positive(d50c_um, "d50c_um")
    rho_l = positive(liquid_density_tm3, "liquid_density_tm3")
    rho = positive(solids_density_tm3, "solids_density_tm3")
    rho_new = positive(new_solids_density_tm3, "new_solids_density_tm3")
    if rho <= rho_l or rho_new <= rho_l:
        raise ValueError(
            "solids_density_tm3 and new_solids_density_tm3 must exceed liquid_density_tm3"
        )
    return d50 * ((rho - rho_l) / (rho_new - rho_l)) ** finite_float(exponent, "exponent")


# ------------------------------------------------------------------------------- bypass
def _bypasses(fines: float, coarse: float) -> tuple[float, float]:
    bf = in_closed_range(fines, "fines_bypass_frac", 0.0, 1.0)
    bc = in_closed_range(coarse, "coarse_bypass_frac", 0.0, 1.0)
    if bf + bc > 1.0:
        raise ValueError(f"fines_bypass_frac + coarse_bypass_frac must be <= 1, got {bf + bc:g}")
    return bf, bc


def actual_partition(
    *, corrected: ArrayLike, fines_bypass_frac: float, coarse_bypass_frac: float = 0.0
) -> FloatArray:
    """Actual partition to underflow: ``Bf + (1 − Bf − Bc) · c``, clipped to [0, 1].

    ``Bf`` short-circuits to the underflow, ``Bc`` to the overflow (WILLS2016 Eq. 11.9;
    with ``Bc = 0`` Kelsall's form, NAPIER1996 Eq. 12.3). The clip only acts on a
    fish-hook (Whiten ``beta > 0``), as JKSimMet does (NAPIER1996 p. 284).

    Examples:
        >>> actual_partition(corrected=[0.0, 0.5, 1.0], fines_bypass_frac=0.2).round(6).tolist()
        [0.2, 0.6, 1.0]
    """
    c = float_array(corrected, "corrected")
    bf, bc = _bypasses(fines_bypass_frac, coarse_bypass_frac)
    return np.clip(bf + (1.0 - bf - bc) * c, 0.0, 1.0)


def corrected_partition(
    *, actual: ArrayLike, fines_bypass_frac: float, coarse_bypass_frac: float = 0.0
) -> FloatArray:
    """Kelsall correction: ``(P − Bf) / (1 − Bf − Bc)`` (NAPIER1996 Eq. 12.3, p. 278).

    Not clipped: measured points below the bypass give negative values (WILLS2016
    Ex. 9.2 prints one).

    Raises:
        ValueError: If ``Bf + Bc = 1`` (nothing is classified).

    Examples:
        >>> corrected_partition(actual=[0.2, 0.6, 1.0], fines_bypass_frac=0.2).round(6).tolist()
        [0.0, 0.5, 1.0]
    """
    p = float_array(actual, "actual")
    bf, bc = _bypasses(fines_bypass_frac, coarse_bypass_frac)
    if bf + bc >= 1.0:
        raise ValueError("fines_bypass_frac + coarse_bypass_frac must be < 1 to correct a curve")
    return (p - bf) / (1.0 - bf - bc)


def partition_from_streams(*, feed: Stream, underflow: Stream) -> FloatArray:
    """Measured partition of a (reconciled) balance: ``U_i / F_i`` (NAPIER1996 Eq. 12.1).

    Classes without feed solids give ``nan`` (no information); the fit functions skip
    them.

    Raises:
        ValueError: If the streams do not share the size series, or the underflow carries
            more solids than the feed in some class (the balance does not close).

    Examples:
        >>> s = SizeSeries(sizes_um=[100])
        >>> f = Stream(size_series=s, solids_tph=[40, 60], water_m3h=50, solids_density_tm3=2.7)
        >>> u = Stream(size_series=s, solids_tph=[36, 12], water_m3h=10, solids_density_tm3=2.7)
        >>> partition_from_streams(feed=f, underflow=u).tolist()
        [0.9, 0.2]
    """
    if not isinstance(feed, Stream) or not isinstance(underflow, Stream):
        raise ValueError("feed and underflow must be Stream objects")
    if feed.size_series != underflow.size_series:
        raise ValueError("underflow must share the size_series of the feed")
    f, u = feed.solids_tph, underflow.solids_tph
    if np.any(u > f * (1 + 1e-9) + 1e-12):
        raise ValueError("underflow carries more solids than the feed in some size class")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(f > 0, np.minimum(u / np.where(f > 0, f, 1.0), 1.0), np.nan)


# -------------------------------------------------------------------------------- fitting
@dataclass(frozen=True, kw_only=True)
class PartitionFit:
    """Result of :func:`fit_whiten` or :func:`fit_plitt`.

    Attributes:
        model: ``"whiten"`` or ``"plitt"``.
        method: ``"nonlinear"`` or ``"linearized"``.
        d50c_um: Fitted corrected cut size (µm).
        sharpness: Fitted ``alpha`` (Whiten) or ``m`` (Plitt).
        bypass_frac: Fines bypass to underflow (fitted, or the fixed value given).
        beta: Whiten fish-hook (fixed), 0 for Plitt.
        bypass_fitted: Whether the bypass was a fitted parameter.
        sse: Sum of squared residuals of the partition (fraction units); for
            ``"linearized"``, in the linearised space.
        residual_std: ``sqrt(sse / (n_points − n_params))``.
        std_errors: Standard errors by parameter name (``d50c_um``, ``sharpness``,
            ``bypass_frac``), linearised estimate ``s² (JᵀJ)⁻¹``; for ``"linearized"``,
            from the regression of Eq. 12.6 (``d50c_um`` then propagated to first order).
            A parameter at a bound has no standard error (it is left out, and the others
            are computed with it fixed); if ``JᵀJ`` is singular the mapping is empty.
        n_points: Points used (classes with a finite partition).
        at_bound: Fitted parameters that ended on a bound of their physical domain
            (only ``"bypass_frac"`` has bounds, [0, 1)). A bypass at 0 means the data
            ask for a negative bypass, i.e. the curve does not describe the fines.
    """

    model: str
    method: str
    d50c_um: float
    sharpness: float
    bypass_frac: float
    beta: float
    bypass_fitted: bool
    sse: float
    residual_std: float
    std_errors: dict[str, float]
    n_points: int
    at_bound: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "model": self.model,
            "method": self.method,
            "d50c_um": self.d50c_um,
            "sharpness": self.sharpness,
            "bypass_frac": self.bypass_frac,
            "beta": self.beta,
            "bypass_fitted": self.bypass_fitted,
            "sse": self.sse,
            "residual_std": self.residual_std,
            "std_errors": dict(self.std_errors),
            "n_points": self.n_points,
            "at_bound": list(self.at_bound),
        }


def _fit_points(size_um: ArrayLike, partition_frac: ArrayLike) -> tuple[FloatArray, FloatArray]:
    sizes = float_array(size_um, "size_um")
    if isinstance(partition_frac, (str, bytes)):
        raise ValueError("partition_frac must be a sequence of numbers")
    p = np.asarray(partition_frac, dtype=float)
    if p.shape != sizes.shape:
        raise ValueError(
            f"partition_frac must have one value per size ({sizes.size}), got {p.size}"
        )
    keep = np.isfinite(p)
    sizes, p = sizes[keep], p[keep]
    if np.any(sizes <= 0):
        raise ValueError("size_um must be > 0 at every fitted point")
    if np.any((p < -0.5) | (p > 1.5)):
        raise ValueError("partition_frac must be fractions (0-1), not percent")
    return sizes, p


def _nonlinear_fit(
    *,
    model: str,
    curve: Any,
    sizes: FloatArray,
    p: FloatArray,
    bypass_frac: float | None,
    beta: float,
) -> PartitionFit:
    fit_bypass = bypass_frac is None
    n_params = 3 if fit_bypass else 2
    if sizes.size <= n_params:
        raise ValueError(
            f"partition_frac needs more than {n_params} finite points to fit, got {sizes.size}"
        )
    fixed_b = 0.0 if bypass_frac is None else in_closed_range(bypass_frac, "bypass_frac", 0, 1)
    # Starting point: bypass from the finest points, d50c where the curve crosses its
    # midpoint (log interpolation over the sorted sizes), sharpness 2.
    order = np.argsort(sizes)
    b0 = float(np.clip(np.min(p), 1e-6, 0.9)) if fit_bypass else fixed_b
    mid = b0 + (1.0 - b0) / 2.0
    d0 = float(np.exp(np.interp(mid, np.maximum.accumulate(p[order]), np.log(sizes[order]))))

    def unpack(q: FloatArray) -> tuple[float, float, float]:
        d50, s = float(np.exp(q[0])), float(np.exp(q[1]))
        b = float(q[2]) if fit_bypass else fixed_b
        return d50, s, b

    def residuals(q: FloatArray) -> FloatArray:
        d50, s, b = unpack(q)
        return np.asarray(b + (1.0 - b) * curve(sizes, d50, s) - p, dtype=float)

    start = [math.log(d0), math.log(2.0)] + ([b0] if fit_bypass else [])
    # d50c and the sharpness are fitted as logarithms, so they stay > 0; the bypass is
    # bounded to [0, 1) (trust-region reflective, which supports bounds).
    lower = [-np.inf, -np.inf] + ([0.0] if fit_bypass else [])
    upper = [np.inf, np.inf] + ([_BYPASS_MAX] if fit_bypass else [])
    solution = least_squares(
        residuals,
        np.array(start),
        method="trf",
        bounds=(lower, upper),
        xtol=1e-15,
        ftol=1e-15,
        gtol=1e-15,
    )
    if not solution.success:
        raise ConvergenceError(
            iterations=int(solution.nfev),
            residual=float(np.sum(solution.fun**2)),
            message=f"fit_{model} did not converge ({solution.message})",
        )
    d50, s, b = unpack(solution.x)
    sse = float(np.sum(solution.fun**2))
    dof = sizes.size - n_params
    s2 = sse / dof
    # Jacobian with respect to the natural parameters (d50c, sharpness, bypass): the fit
    # ran in log space for the first two, so rescale those columns by 1/value.
    jac = solution.jac / np.array([d50, s, 1.0][:n_params])
    names = ["d50c_um", "sharpness", "bypass_frac"][:n_params]
    at_bound = ("bypass_frac",) if fit_bypass and (b <= 1e-12 or b >= _BYPASS_MAX) else ()
    free = [i for i, name in enumerate(names) if name not in at_bound]
    std_errors: dict[str, float] = {}
    try:
        cov = np.linalg.inv(jac[:, free].T @ jac[:, free]) * s2
        errors = np.sqrt(np.clip(np.diag(cov), 0.0, None))
        std_errors = {names[i]: float(e) for i, e in zip(free, errors)}
    except np.linalg.LinAlgError:
        pass
    return PartitionFit(
        model=model,
        method="nonlinear",
        d50c_um=d50,
        sharpness=s,
        bypass_frac=b,
        beta=beta,
        bypass_fitted=fit_bypass,
        sse=sse,
        residual_std=math.sqrt(s2),
        std_errors=std_errors,
        n_points=int(sizes.size),
        at_bound=at_bound,
    )


def fit_whiten(
    *,
    size_um: ArrayLike,
    partition_frac: ArrayLike,
    bypass_frac: float | None = None,
    beta: float = 0.0,
) -> PartitionFit:
    """Fit the Whiten curve with bypass to a measured or reconciled partition.

    Unweighted least squares on the actual partition to underflow,
    ``P = B + (1 − B)(1 − Eoc(d/d50c))``, as in NAPIER2014 Ex. 6.9–6.10. ``d50c`` and
    ``alpha`` are always fitted (both > 0); the bypass ``B`` too unless given, bounded to
    [0, 1) (trust-region reflective). A bypass that ends at a bound is listed in
    ``at_bound``. The fish-hook ``beta`` is fixed (fitting it is not recommended, JKSM6).

    Args:
        size_um: Representative size of each point (µm), e.g. :func:`class_sizes_um`.
        partition_frac: Partition to underflow (fractions); ``nan`` points are skipped
            (:func:`partition_from_streams` gives ``nan`` for empty feed classes).
        bypass_frac: Fixed bypass, or ``None`` to fit it.
        beta: Fixed fish-hook parameter (>= 0).

    Raises:
        ValueError: If there are too few points or the inputs are not fractions.
        ConvergenceError: If the optimiser fails.

    Examples:
        >>> sizes = [10, 20, 40, 80, 160]
        >>> p = actual_partition(corrected=whiten_corrected_partition(
        ...     size_um=sizes, d50c_um=45, alpha=3), fines_bypass_frac=0.25)
        >>> fit = fit_whiten(size_um=sizes, partition_frac=p)
        >>> round(fit.d50c_um, 3), round(fit.sharpness, 3), round(fit.bypass_frac, 3)
        (45.0, 3.0, 0.25)
    """
    sizes, p = _fit_points(size_um, partition_frac)
    b = finite_float(beta, "beta")
    beta_star = whiten_beta_star(alpha=1.0, beta=b) if b == 0 else None

    def curve(d: FloatArray, d50: float, alpha: float) -> FloatArray:
        bs = beta_star if beta_star is not None else whiten_beta_star(alpha=alpha, beta=b)
        return 1.0 - _whiten_overflow(d / d50, alpha, b, bs)

    return _nonlinear_fit(
        model="whiten", curve=curve, sizes=sizes, p=p, bypass_frac=bypass_frac, beta=b
    )


FitMethod = Literal["nonlinear", "linearized"]


def fit_plitt(
    *,
    size_um: ArrayLike,
    partition_frac: ArrayLike,
    bypass_frac: float | None = None,
    method: FitMethod = "nonlinear",
) -> PartitionFit:
    """Fit the Plitt (Rosin-Rammler) curve with bypass to a measured partition.

    ``method="nonlinear"``: unweighted least squares on ``P = B + (1 − B) c(d)``
    (NAPIER2014 Ex. 6.14, Solver solution), fitting ``d50c`` and ``m`` (both > 0) and,
    unless given, ``B`` bounded to [0, 1) (listed in ``at_bound`` if it ends on a
    bound). ``method="linearized"``: Kelsall-correct with the given ``bypass_frac``
    (required) and regress Eq. 12.6 of NAPIER1996 by ordinary least squares, using the
    points with ``1e-9 < c < 1 − 1e-9`` (NAPIER2014 Ex. 6.14, regression solution).

    Raises:
        ValueError: If there are too few points, the inputs are not fractions, or
            ``method="linearized"`` without ``bypass_frac``.
        ConvergenceError: If the optimiser fails.

    Examples:
        >>> sizes = [10, 20, 40, 80, 160]
        >>> p = rosin_rammler_corrected_partition(size_um=sizes, d50c_um=30, m=2)
        >>> fit = fit_plitt(size_um=sizes, partition_frac=p, bypass_frac=0.0)
        >>> round(fit.d50c_um, 6), round(fit.sharpness, 6)
        (30.0, 2.0)
    """
    sizes, p = _fit_points(size_um, partition_frac)

    def curve(d: FloatArray, d50: float, m: float) -> FloatArray:
        return np.asarray(-np.expm1(-LN2 * (d / d50) ** m), dtype=float)

    if method == "nonlinear":
        return _nonlinear_fit(
            model="plitt", curve=curve, sizes=sizes, p=p, bypass_frac=bypass_frac, beta=0.0
        )
    if method != "linearized":
        raise ValueError(f"method must be 'nonlinear' or 'linearized', got {method!r}")
    if bypass_frac is None:
        raise ValueError("bypass_frac must be given for method='linearized'")
    b = in_closed_range(bypass_frac, "bypass_frac", 0.0, 1.0)
    c = corrected_partition(actual=p, fines_bypass_frac=b)
    # Points within 1e-9 of 0 or 1 carry no slope information in floating point (one ulp
    # below 1 gives a meaningless ln ln term).
    keep = (c > 1e-9) & (c < 1.0 - 1e-9)
    if np.count_nonzero(keep) < 3:
        raise ValueError("partition_frac needs at least 3 points with 0 < corrected < 1")
    x, y = np.log(sizes[keep]), np.log(np.log(1.0 / (1.0 - c[keep])) / LN2)
    (slope, intercept), cov_matrix = np.polyfit(x, y, 1, cov="unscaled")
    residual = y - (slope * x + intercept)
    sse = float(np.sum(residual**2))
    s2 = sse / (x.size - 2)
    cov = cov_matrix * s2
    d50 = math.exp(-intercept / slope)
    # First-order propagation for ln d50c = −intercept / slope.
    grad = np.array([intercept / slope**2, -1.0 / slope])
    d50_error = d50 * math.sqrt(max(float(grad @ cov @ grad), 0.0))
    return PartitionFit(
        model="plitt",
        method="linearized",
        d50c_um=d50,
        sharpness=float(slope),
        bypass_frac=b,
        beta=0.0,
        bypass_fitted=False,
        sse=sse,
        residual_std=math.sqrt(s2),
        std_errors={"d50c_um": d50_error, "sharpness": math.sqrt(float(cov[0, 0]))},
        n_points=int(x.size),
    )


# ---------------------------------------------------------------------------------- units
def _water_and_fines(water: Any, fines: Any) -> tuple[float, float]:
    rf = in_closed_range(water, "water_to_underflow_frac", 0.0, 1.0)
    bf = rf if fines is None else in_closed_range(fines, "fines_bypass_frac", 0.0, 1.0)
    return rf, bf


def _classify(
    *,
    unit: Unit,
    feed: Stream,
    corrected: FloatArray,
    sizes: FloatArray,
    water_to_underflow: float,
    fines_bypass: float,
    coarse_bypass: float,
    quantities: dict[str, float],
    issues: list[ValidityIssue],
) -> UnitResult:
    raw = fines_bypass + (1.0 - fines_bypass - coarse_bypass) * corrected
    partition = np.clip(raw, 0.0, 1.0)
    split = feed.split_by_partition(partition_frac=partition, water_frac=water_to_underflow)
    underflow, overflow = split.first, split.second
    total = feed.total_solids_tph
    quantities = dict(quantities)
    quantities["solids_to_underflow_frac"] = (
        underflow.total_solids_tph / total if total > 0 else float("nan")
    )
    quantities = {k: v for k, v in quantities.items() if math.isfinite(v)}
    return UnitResult(
        model_id=unit.info.model_id,
        params=unit.params.to_dict(),
        products={"overflow": overflow, "underflow": underflow},
        quantities=quantities,
        partition={"underflow": partition, "overflow": 1.0 - partition},
        curves={"size_um": sizes, "corrected_underflow_frac": corrected},
        validity=ValidityReport(issues=tuple(issues)),
    )


@dataclass(frozen=True, kw_only=True)
class WhitenParams(UnitParams):
    """Parameters of :class:`WhitenClassifier` (model card ``classification.partition.whiten``).

    Args:
        d50c_um: Corrected cut size (µm), > 0.
        alpha: Sharpness, > 0.
        beta: Fish-hook parameter, >= 0 (default 0).
        water_to_underflow_frac: Water recovery to underflow ``Rf`` (JK: ``1 − C``).
        fines_bypass_frac: Bypass of every class to underflow; ``None`` (default) uses
            ``Rf`` (JK model 210); a value sets it apart (JK 211, ``1 − F``).
    """

    d50c_um: float
    alpha: float
    water_to_underflow_frac: float
    beta: float = 0.0
    fines_bypass_frac: float | None = None

    def __post_init__(self) -> None:
        positive(self.d50c_um, "d50c_um")
        whiten_beta_star(alpha=self.alpha, beta=self.beta)  # validates alpha and beta
        _water_and_fines(self.water_to_underflow_frac, self.fines_bypass_frac)


class WhitenClassifier(Unit):
    """Classifier with a fixed Whiten efficiency curve and bypass (JK 210/211).

    Products ``overflow`` and ``underflow``; quantities ``d50c_um``, ``alpha``,
    ``beta_star``, ``water_to_underflow_frac``, ``fines_bypass_frac`` and
    ``solids_to_underflow_frac``; ``curves`` holds the class sizes and the corrected
    partition.

    References:
        NAPIER1996 Eqs 12.3, 12.9, 12.11 (pp. 278–284); JKSM6 models 210/211, M200.11–13.

    Examples:
        >>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
        ...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100,
        ...     solids_pct=50, solids_density_tm3=2.7)
        >>> unit = WhitenClassifier(params=WhitenParams(d50c_um=150, alpha=3,
        ...                                             water_to_underflow_frac=0.3))
        >>> result = unit.run(feed)
        >>> round(result.product("underflow").total_solids_tph, 2)
        67.26
    """

    info = ModelInfo(
        model_id="classification.partition.whiten",
        name="Whiten efficiency curve with bypass (JK 210/211)",
        family="classification",
        maturity="N1",
        sources=("NAPIER1996", "NAPIER2014", "JKSM6", "WILLS2016"),
        products=("overflow", "underflow"),
    )
    params_type = WhitenParams

    def _simulate(self, feed: Stream) -> UnitResult:
        p: WhitenParams = self.params
        rf, bf = _water_and_fines(p.water_to_underflow_frac, p.fines_bypass_frac)
        sizes = class_sizes_um(feed.size_series)
        beta_star = whiten_beta_star(alpha=p.alpha, beta=p.beta)
        corrected = 1.0 - _whiten_overflow(sizes / p.d50c_um, p.alpha, p.beta, beta_star)
        issues = []
        raw = bf + (1.0 - bf) * corrected
        if np.any(raw < 0):
            issues.append(
                ValidityIssue(
                    kind="clipped",
                    variable="beta",
                    value=float(p.beta),
                    low=None,
                    high=None,
                    source="NAPIER1996",
                    message=(
                        f"beta = {p.beta:g}: the fish-hook makes the efficiency to overflow "
                        "exceed 1 in some size class; it is truncated at 1, as in JKSimMet "
                        "(NAPIER1996 p. 284)"
                    ),
                )
            )
        return _classify(
            unit=self,
            feed=feed,
            corrected=corrected,
            sizes=sizes,
            water_to_underflow=rf,
            fines_bypass=bf,
            coarse_bypass=0.0,
            quantities={
                "d50c_um": float(p.d50c_um),
                "alpha": float(p.alpha),
                "beta_star": beta_star,
                "water_to_underflow_frac": rf,
                "fines_bypass_frac": bf,
            },
            issues=issues,
        )


@dataclass(frozen=True, kw_only=True)
class PlittCurveParams(UnitParams):
    """Parameters of :class:`PlittClassifier` (model card ``classification.partition.plitt``).

    Args:
        d50c_um: Corrected cut size (µm), > 0.
        m: Sharpness, > 0.
        water_to_underflow_frac: Water recovery to underflow ``Rf``.
        fines_bypass_frac: Fines bypass to underflow; ``None`` (default) uses ``Rf``.
        coarse_bypass_frac: Coarse bypass to overflow (default 0).
    """

    d50c_um: float
    m: float
    water_to_underflow_frac: float
    fines_bypass_frac: float | None = None
    coarse_bypass_frac: float = 0.0

    def __post_init__(self) -> None:
        positive(self.d50c_um, "d50c_um")
        positive(self.m, "m")
        _, bf = _water_and_fines(self.water_to_underflow_frac, self.fines_bypass_frac)
        _bypasses(bf, self.coarse_bypass_frac)


class PlittClassifier(Unit):
    """Classifier with a fixed Plitt (Rosin-Rammler) partition curve and bypasses.

    Products ``overflow`` and ``underflow``; quantities ``d50c_um``, ``m``,
    ``water_to_underflow_frac``, ``fines_bypass_frac``, ``coarse_bypass_frac`` and
    ``solids_to_underflow_frac``.

    References:
        NAPIER1996 Eqs 12.3, 12.5 (pp. 278–280); KING2001 Eqs 4.149, 4.166;
        WILLS2016 Eq. 11.9.

    Examples:
        >>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
        ...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100,
        ...     solids_pct=50, solids_density_tm3=2.7)
        >>> unit = PlittClassifier(params=PlittCurveParams(d50c_um=150, m=2,
        ...                                                water_to_underflow_frac=0.3))
        >>> round(unit.run(feed).product("overflow").p80_um, 1)
        127.1
    """

    info = ModelInfo(
        model_id="classification.partition.plitt",
        name="Plitt (Rosin-Rammler) partition curve with bypass",
        family="classification",
        maturity="N2",
        sources=("NAPIER1996", "NAPIER2014", "KING2001", "WILLS2016", "WILLS2006"),
        products=("overflow", "underflow"),
    )
    params_type = PlittCurveParams

    def _simulate(self, feed: Stream) -> UnitResult:
        p: PlittCurveParams = self.params
        rf, bf = _water_and_fines(p.water_to_underflow_frac, p.fines_bypass_frac)
        sizes = class_sizes_um(feed.size_series)
        corrected = rosin_rammler_corrected_partition(size_um=sizes, d50c_um=p.d50c_um, m=p.m)
        return _classify(
            unit=self,
            feed=feed,
            corrected=corrected,
            sizes=sizes,
            water_to_underflow=rf,
            fines_bypass=bf,
            coarse_bypass=float(p.coarse_bypass_frac),
            quantities={
                "d50c_um": float(p.d50c_um),
                "m": float(p.m),
                "water_to_underflow_frac": rf,
                "fines_bypass_frac": bf,
                "coarse_bypass_frac": float(p.coarse_bypass_frac),
            },
            issues=[],
        )
