"""Flotation kinetics: batch test, Klimpel model, bank of cells and bank volume.

Catalog entries ``flotation.first_order`` (batch kinetics and its fit),
``flotation.klimpel`` (Klimpel's model and its fit), ``flotation.bank`` (recovery of a
bank of perfectly mixed cells in series) and ``flotation.cell_volume`` (effective
volume of a bank).

The cumulative recovery of a floatable mineral after a flotation time ``t`` in a batch
cell (or after a residence time ``t`` in plug flow) with a first-order rate constant
``k`` and a maximum recovery ``R∞`` is

``R = R∞ (1 − exp(−k t))``

with ``R`` and ``R∞`` in % and ``k`` in 1/min (WILLS2016 Eq. 12.51, p. 323; with
``R∞ = 100 %`` it is Eq. 12.26, p. 297, and Eq. 12.27, p. 298; NAPIER2014 Eq. 6.14,
p. 267; KING2001 Eqs 9.111–9.112, p. 338).

- :func:`first_order_recovery_pct` evaluates it and returns a
  :class:`~metalurgia.calc.CalcResult` with the first-order sd.
- :func:`fit_first_order` fits ``R∞`` and ``k`` to the cumulative recoveries of a batch
  test by unweighted least squares, with ``R∞`` bounded to [0, 100] %, and returns a
  :class:`FlotationKineticsFit` with the standard errors of both parameters.

Klimpel's model takes the rate constants of the floatable mineral spread evenly
(a rectangular distribution) from 0 to a maximum ``K``:

``R = R∞ (1 − (1 − exp(−K t)) / (K t))``

(WILLS2016 Eq. 12.53, p. 323). :func:`klimpel_recovery_pct` evaluates it and
:func:`fit_klimpel` fits ``R∞`` and ``K`` the same way as :func:`fit_first_order`
(a :class:`FlotationKineticsFit` with ``model="klimpel"``).

A bank of ``N`` perfectly mixed cells in series, with a total residence time ``T``,
recovers ``R = 1 − (N / (N + k T))^N`` (WILLS2016 Eq. 12.46, p. 308, from Eqs 12.28,
p. 298, and 12.45, p. 308): :func:`bank_recovery_pct`. The effective volume of a bank
that gives a plant residence time ``T`` is ``N Veff = F T E P / 60`` (WILLS2016
Eq. 12.54, p. 324): :func:`bank_volume_m3`. The rate constant and the time of a
laboratory test are not those of the plant: WILLS2016 scales the laboratory time up by
a factor 2.5 to estimate the plant time (p. 306 and Example 12.2, p. 324). These
functions apply no scale-up factor: they take plant values.

No registered source gives a validity range for these models, so none is declared: the
reports of these calculations are always empty.

Model cards: ``docs/models/flotation.first_order.md``,
``docs/models/flotation.klimpel.md``, ``docs/models/flotation.bank.md`` and
``docs/models/flotation.cell_volume.md``.
"""

from __future__ import annotations

import math
import operator
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import least_squares

from metalurgia.calc._result import CalcResult, _calc_result, _check_warn, _sds
from metalurgia.core._validation import (
    check_keys,
    finite_float,
    float_array,
    in_closed_range,
    non_negative,
    positive,
)
from metalurgia.errors import ConvergenceError
from metalurgia.units.base import ModelInfo, ValidityReport

__all__ = [
    "BANK_INFO",
    "CELL_VOLUME_INFO",
    "FIRST_ORDER_INFO",
    "KLIMPEL_INFO",
    "FlotationKineticsFit",
    "bank_recovery_pct",
    "bank_volume_m3",
    "first_order_recovery_pct",
    "fit_first_order",
    "fit_klimpel",
    "klimpel_recovery_pct",
]

_MODEL_ID = "flotation.first_order"
_KLIMPEL_MODEL_ID = "flotation.klimpel"
_BANK_MODEL_ID = "flotation.bank"
_CELL_VOLUME_MODEL_ID = "flotation.cell_volume"
_MODELS = ("first_order", "klimpel")
_PARAMETERS = ("max_recovery_pct", "rate_constant_per_min")
# Rate constants of the starting grid of the fit (1/min), log-spaced.
_K_GRID = np.logspace(-3.0, 2.0, 241)

#: Metadata of ``flotation.first_order`` (model card ``docs/models/flotation.first_order.md``).
#: No registered source gives a validity range, so none is declared.
FIRST_ORDER_INFO = ModelInfo(
    model_id=_MODEL_ID,
    name="First-order batch flotation kinetics",
    family="flotation",
    maturity="N1",
    sources=("WILLS2016", "NAPIER2014", "KING2001"),
    products=(),
    ranges=(),
    api=(
        "metalurgia.calc.first_order_recovery_pct",
        "metalurgia.calc.fit_first_order",
        "metalurgia.calc.FlotationKineticsFit",
    ),
)

#: Metadata of ``flotation.klimpel`` (model card ``docs/models/flotation.klimpel.md``).
#: No registered source gives a validity range, so none is declared. N0: the books
#: publish the equation but no worked example. Its fit returns the
#: :class:`FlotationKineticsFit` of ``flotation.first_order``, which owns that class.
KLIMPEL_INFO = ModelInfo(
    model_id=_KLIMPEL_MODEL_ID,
    name="Klimpel batch flotation kinetics",
    family="flotation",
    maturity="N0",
    sources=("WILLS2016", "NAPIER2014"),
    products=(),
    ranges=(),
    api=("metalurgia.calc.klimpel_recovery_pct", "metalurgia.calc.fit_klimpel"),
)

#: Metadata of ``flotation.bank`` (model card ``docs/models/flotation.bank.md``).
#: No registered source gives a validity range, so none is declared.
BANK_INFO = ModelInfo(
    model_id=_BANK_MODEL_ID,
    name="Recovery of a bank of perfectly mixed flotation cells",
    family="flotation",
    maturity="N1",
    sources=("WILLS2016", "NAPIER2014"),
    products=(),
    ranges=(),
    api=("metalurgia.calc.bank_recovery_pct",),
)

#: Metadata of ``flotation.cell_volume`` (model card ``docs/models/flotation.cell_volume.md``).
#: No registered source gives a validity range, so none is declared.
CELL_VOLUME_INFO = ModelInfo(
    model_id=_CELL_VOLUME_MODEL_ID,
    name="Effective volume of a flotation bank",
    family="flotation",
    maturity="N1",
    sources=("WILLS2016", "NAPIER2014"),
    products=(),
    ranges=(),
    api=("metalurgia.calc.bank_volume_m3",),
)


# Below x = K t of _SERIES_BELOW the Klimpel shape and its slope are summed as series
# (the closed forms lose digits to cancellation near 0); the first term left out is
# below 1e-19 there.
_SERIES_BELOW = 0.1
_SERIES_TERMS = 11
# K t is capped here, so that an overflow to infinity gives the limits, not NaN.
_LARGEST = float(np.finfo(float).max)


def _klimpel_shape(x: Any) -> NDArray[np.float64]:
    """``f(x) = 1 − (1 − exp(−x)) / x`` for ``x = K t >= 0``, with ``f(0) = 0``."""
    x = np.asarray(x, dtype=float)
    small = x < _SERIES_BELOW
    safe, tiny = np.where(small, 1.0, np.minimum(x, _LARGEST)), np.where(small, x, 0.0)
    closed = 1.0 + np.expm1(-safe) / safe
    # f(x) = Σ (−1)^(n+1) x^n / (n + 1)!, n >= 1.
    series = sum(
        (-1.0) ** (n + 1) * tiny**n / math.factorial(n + 1) for n in range(1, _SERIES_TERMS + 1)
    )
    return np.asarray(np.where(small, series, closed), dtype=float)


def _klimpel_slope(x: Any) -> NDArray[np.float64]:
    """``f'(x) = (1 − (1 + x) exp(−x)) / x²``, with ``f'(0) = 1/2``."""
    x = np.asarray(x, dtype=float)
    small = x < _SERIES_BELOW
    safe, tiny = np.where(small, 1.0, np.minimum(x, _LARGEST)), np.where(small, x, 0.0)
    closed = (-np.expm1(-safe) - safe * np.exp(-safe)) / safe / safe
    # f'(x) = Σ (−1)^(n+1) n x^(n−1) / (n + 1)!, n >= 1.
    series = sum(
        (-1.0) ** (n + 1) * n * tiny ** (n - 1) / math.factorial(n + 1)
        for n in range(1, _SERIES_TERMS + 1)
    )
    return np.asarray(np.where(small, series, closed), dtype=float)


def _model_shape(model: str, x: Any) -> NDArray[np.float64]:
    """``R / R∞`` of a kinetic model at ``x = k t``."""
    if model == "klimpel":
        return _klimpel_shape(x)
    return np.asarray(-np.expm1(-np.asarray(x, dtype=float)), dtype=float)


def _model_slope(model: str, x: Any) -> NDArray[np.float64]:
    """Derivative of :func:`_model_shape` with respect to ``x = k t``."""
    if model == "klimpel":
        return _klimpel_slope(x)
    return np.asarray(np.exp(-np.asarray(x, dtype=float)), dtype=float)


def first_order_recovery_pct(
    *,
    time_min: float,
    rate_constant_per_min: float,
    max_recovery_pct: float = 100.0,
    sd_time_min: float = 0.0,
    sd_rate_constant_per_min: float = 0.0,
    sd_max_recovery_pct: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Cumulative recovery of first-order flotation, ``R = R∞ (1 − exp(−k t))``.

    ``t`` is the flotation time of a batch test, or the residence time of a cell in
    plug flow (the same equation). With the default ``R∞ = 100 %`` it is the simple
    first-order model; a fitted ``R∞`` (:func:`fit_first_order`) describes a mineral
    that does not float completely.

    The model declares no range: ``validity`` is always empty and ``warn`` never emits
    a warning (it is accepted like in every function of :mod:`metalurgia.calc`).

    Args:
        time_min: Flotation time ``t`` (min, >= 0).
        rate_constant_per_min: First-order rate constant ``k`` (1/min, > 0).
        max_recovery_pct: Maximum recovery ``R∞``, the recovery after an infinite
            flotation time (%, in [0, 100]; default 100).
        sd_time_min, sd_rate_constant_per_min, sd_max_recovery_pct: Their standard
            deviations (>= 0, default 0). The errors are taken as independent; the
            parameters of one fit are not (their covariance is not used).
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``model_id``
        ``"flotation.first_order"`` and ``quantity`` ``"recovery_pct"`` (%).

    Raises:
        ValueError: If a value is not finite, ``time_min`` is negative,
            ``rate_constant_per_min`` is not positive, ``max_recovery_pct`` is outside
            [0, 100], an sd is negative or ``warn`` is not a bool.

    References:
        WILLS2016 Eq. 12.51 (p. 323), Eq. 12.26 (p. 297), Eq. 12.27 (p. 298) and
        Table 12.6 (p. 307); NAPIER2014 Eq. 6.14 (p. 267); KING2001 Eqs 9.111–9.112
        (p. 338).

    Examples:
        >>> r = first_order_recovery_pct(time_min=2.3, rate_constant_per_min=1.0)
        >>> r.quantity, round(r.value, 1), r.validity.ok
        ('recovery_pct', 90.0, True)
    """
    _check_warn(warn)
    t = non_negative(time_min, "time_min")
    k = positive(rate_constant_per_min, "rate_constant_per_min")
    r_inf = in_closed_range(max_recovery_pct, "max_recovery_pct", 0.0, 100.0)
    sds = _sds(
        sd_time_min=sd_time_min,
        sd_rate_constant_per_min=sd_rate_constant_per_min,
        sd_max_recovery_pct=sd_max_recovery_pct,
    )
    remaining = math.exp(-k * t)
    # dR/dt = R∞ k e^(−kt), dR/dk = R∞ t e^(−kt), dR/dR∞ = 1 − e^(−kt).
    derivatives = {
        "time_min": r_inf * k * remaining,
        "rate_constant_per_min": r_inf * t * remaining,
        "max_recovery_pct": -math.expm1(-k * t),
    }
    return _calc_result(
        model_id=_MODEL_ID,
        quantity="recovery_pct",
        value=r_inf * derivatives["max_recovery_pct"],
        derivatives=derivatives,
        sds=sds,
        validity=ValidityReport(),
    )


def klimpel_recovery_pct(
    *,
    time_min: float,
    rate_constant_per_min: float,
    max_recovery_pct: float = 100.0,
    sd_time_min: float = 0.0,
    sd_rate_constant_per_min: float = 0.0,
    sd_max_recovery_pct: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Cumulative recovery of Klimpel's model, ``R = R∞ (1 − (1 − exp(−K t)) / (K t))``.

    Klimpel's model takes the first-order rate constants of the floatable mineral
    spread evenly from 0 to a maximum ``K`` (a rectangular distribution): ``R`` is the
    first-order recovery averaged over that distribution, so it lies below the
    first-order recovery at ``K / 2`` and approaches ``R∞`` more slowly (as
    ``R∞ (1 − 1 / (K t))``). At ``t = 0`` it is 0. ``rate_constant_per_min`` is the
    maximum ``K``, not a mean, and a fitted ``K`` (:func:`fit_klimpel`) is not
    comparable with a first-order ``k``.

    The model declares no range: ``validity`` is always empty and ``warn`` never emits
    a warning (it is accepted like in every function of :mod:`metalurgia.calc`).

    Args:
        time_min: Flotation time ``t`` (min, >= 0).
        rate_constant_per_min: Maximum rate constant of the distribution ``K``
            (1/min, > 0).
        max_recovery_pct: Maximum recovery ``R∞``, the recovery after an infinite
            flotation time (%, in [0, 100]; default 100).
        sd_time_min, sd_rate_constant_per_min, sd_max_recovery_pct: Their standard
            deviations (>= 0, default 0). The errors are taken as independent; the
            parameters of one fit are not (their covariance is not used).
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``model_id`` ``"flotation.klimpel"``
        and ``quantity`` ``"recovery_pct"`` (%).

    Raises:
        ValueError: If a value is not finite, ``time_min`` is negative,
            ``rate_constant_per_min`` is not positive, ``max_recovery_pct`` is outside
            [0, 100], an sd is negative or ``warn`` is not a bool.

    References:
        WILLS2016 Eq. 12.53 (p. 323); NAPIER2014 Eq. 3.31 (p. 95) for the sd.

    Examples:
        >>> r = klimpel_recovery_pct(time_min=2, rate_constant_per_min=2,
        ...                          max_recovery_pct=90)
        >>> r.model_id, round(r.value, 1), r.validity.ok
        ('flotation.klimpel', 67.9, True)
    """
    _check_warn(warn)
    t = non_negative(time_min, "time_min")
    k = positive(rate_constant_per_min, "rate_constant_per_min")
    r_inf = in_closed_range(max_recovery_pct, "max_recovery_pct", 0.0, 100.0)
    sds = _sds(
        sd_time_min=sd_time_min,
        sd_rate_constant_per_min=sd_rate_constant_per_min,
        sd_max_recovery_pct=sd_max_recovery_pct,
    )
    shape = float(_klimpel_shape(k * t))
    slope = float(_klimpel_slope(k * t))
    # dR/dt = R∞ K f'(K t), dR/dK = R∞ t f'(K t), dR/dR∞ = f(K t).
    derivatives = {
        "time_min": r_inf * k * slope,
        "rate_constant_per_min": r_inf * t * slope,
        "max_recovery_pct": shape,
    }
    return _calc_result(
        model_id=_KLIMPEL_MODEL_ID,
        quantity="recovery_pct",
        value=r_inf * shape,
        derivatives=derivatives,
        sds=sds,
        validity=ValidityReport(),
    )


def _n_cells(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError(f"n_cells must be an integer, got {value!r}")
    try:
        n = operator.index(value)
    except TypeError:
        raise ValueError(f"n_cells must be an integer, got {value!r}") from None
    if n < 1:
        raise ValueError(f"n_cells must be >= 1, got {value!r}")
    return n


def bank_recovery_pct(
    *,
    rate_constant_per_min: float,
    residence_time_min: float,
    n_cells: int = 1,
    sd_rate_constant_per_min: float = 0.0,
    sd_residence_time_min: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Recovery of a bank of perfectly mixed cells in series, ``R = 1 − (N / (N + k T))^N``.

    ``T`` is the residence time of the whole bank, split equally among its ``N`` cells,
    each perfectly mixed and with the same first-order rate constant ``k`` (so every
    cell recovers the same fraction of its feed). With one cell it is
    ``R = k T / (1 + k T)``; as ``N`` grows it approaches plug flow,
    ``R = 1 − exp(−k T)`` (:func:`first_order_recovery_pct`). The maximum recovery is
    100 %: a mineral that does not float completely is not described.

    ``k`` and ``T`` are plant values. A rate constant fitted to a laboratory batch test
    (:func:`fit_first_order`) is not the plant one: WILLS2016 scales the laboratory time
    up by a factor 2.5 to estimate the plant time (p. 306 and Example 12.2, p. 324),
    which is the same as dividing the laboratory ``k`` by 2.5 at equal time (only the
    product ``k T`` enters the equation). No factor is applied here.

    The model declares no range: ``validity`` is always empty and ``warn`` never emits
    a warning (it is accepted like in every function of :mod:`metalurgia.calc`).

    Args:
        rate_constant_per_min: First-order rate constant ``k`` (1/min, > 0).
        residence_time_min: Residence time of the whole bank ``T`` (min, >= 0).
        n_cells: Number of cells in series ``N`` (an integer >= 1; default 1).
        sd_rate_constant_per_min, sd_residence_time_min: Their standard deviations
            (>= 0, default 0), taken as independent.
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``model_id`` ``"flotation.bank"``
        and ``quantity`` ``"recovery_pct"`` (%).

    Raises:
        ValueError: If a value is not finite, ``rate_constant_per_min`` is not positive,
            ``residence_time_min`` is negative, ``n_cells`` is not an integer >= 1, an
            sd is negative or ``warn`` is not a bool.

    References:
        WILLS2016 Eqs 12.45–12.46 (p. 308), Eq. 12.28 (p. 298) and Table 12.6 (p. 307).

    Examples:
        >>> r = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=9.0)
        >>> r.quantity, round(r.value, 1), r.validity.ok
        ('recovery_pct', 90.0, True)
        >>> round(bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0,
        ...                         n_cells=4).value, 2)
        93.75
    """
    _check_warn(warn)
    k = positive(rate_constant_per_min, "rate_constant_per_min")
    t = non_negative(residence_time_min, "residence_time_min")
    n = _n_cells(n_cells)
    sds = _sds(
        sd_rate_constant_per_min=sd_rate_constant_per_min,
        sd_residence_time_min=sd_residence_time_min,
    )
    kt = k * t
    # (N / (N + kT))^N, the fraction of the floatable feed left in the bank tail.
    log_remaining = -n * math.log1p(kt / n)
    remaining = math.exp(log_remaining)
    # dR/d(kT) = 100 N (N / (N + kT))^N / (N + kT), times T for k and k for T.
    slope = 100.0 * n * remaining / (n + kt)
    derivatives = {
        "rate_constant_per_min": slope * t,
        "residence_time_min": slope * k,
    }
    return _calc_result(
        model_id=_BANK_MODEL_ID,
        quantity="recovery_pct",
        value=-100.0 * math.expm1(log_remaining),
        derivatives=derivatives,
        sds=sds,
        validity=ValidityReport(),
    )


def bank_volume_m3(
    *,
    throughput_tph: float,
    residence_time_min: float,
    gas_holdup_pct: float,
    solids_pct: float,
    solids_density_tm3: float,
    sd_throughput_tph: float = 0.0,
    sd_residence_time_min: float = 0.0,
    sd_gas_holdup_pct: float = 0.0,
    sd_solids_pct: float = 0.0,
    sd_solids_density_tm3: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Effective volume of a flotation bank, ``N Veff = F T E P / 60``.

    The volume of pulp and air the cells of a bank must hold so that the pulp stays a
    residence time ``T`` in the bank: ``F`` is the throughput of dry solids,
    ``E = 100 / (100 − GH)`` expands the pulp volume by the gas holdup ``GH`` and
    ``P = 1 / ρs + 100 / Cw − 1`` is the pulp volume per tonne of solids (``ρs`` the
    solids density, ``Cw`` the percent solids). Dividing by the number of cells gives
    the effective volume of one cell (without the impeller, launders and other
    internals; WILLS2016 takes it as the total volume of the cell when it is not known).

    ``T`` is the plant residence time. WILLS2016 obtains it from the laboratory
    flotation time times a scale-up factor, 2.5 in its example (p. 306 and
    Example 12.2, p. 324); no factor is applied here. WILLS2016 takes a gas holdup of
    15 % when it is not known (p. 324); here it must be given.

    The model declares no range: ``validity`` is always empty and ``warn`` never emits
    a warning (it is accepted like in every function of :mod:`metalurgia.calc`).

    Args:
        throughput_tph: Dry solids throughput of the bank ``F`` (t/h, > 0).
        residence_time_min: Plant residence time of the bank ``T`` (min, > 0).
        gas_holdup_pct: Gas holdup ``GH``, the volume of air in the aerated pulp
            (%, in [0, 100)).
        solids_pct: Percent solids of the bank feed ``Cw`` (%, in (0, 100]).
        solids_density_tm3: Solids density ``ρs`` (t/m³, > 0).
        sd_throughput_tph, sd_residence_time_min, sd_gas_holdup_pct: Their standard
            deviations (>= 0, default 0), taken as independent.
        sd_solids_pct, sd_solids_density_tm3: The same for the pulp arguments.
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``model_id``
        ``"flotation.cell_volume"`` and ``quantity`` ``"bank_volume_m3"`` (m³), the
        effective volume of all the cells of the bank.

    Raises:
        ValueError: If a value is not finite, ``throughput_tph``,
            ``residence_time_min`` or ``solids_density_tm3`` is not positive,
            ``gas_holdup_pct`` is outside [0, 100), ``solids_pct`` is outside (0, 100],
            an sd is negative or ``warn`` is not a bool.

    References:
        WILLS2016 Eq. 12.54 and Example 12.2 (p. 324).

    Examples:
        >>> v = bank_volume_m3(throughput_tph=1000, residence_time_min=12.5,
        ...                    gas_holdup_pct=15, solids_pct=35, solids_density_tm3=3)
        >>> v.quantity, round(v.value), round(v.value / 7)
        ('bank_volume_m3', 537, 77)
    """
    _check_warn(warn)
    f = positive(throughput_tph, "throughput_tph")
    t = positive(residence_time_min, "residence_time_min")
    gh = finite_float(gas_holdup_pct, "gas_holdup_pct")
    if not 0.0 <= gh < 100.0:
        raise ValueError(f"gas_holdup_pct must be in [0, 100), got {gas_holdup_pct!r}")
    cw = finite_float(solids_pct, "solids_pct")
    if not 0.0 < cw <= 100.0:
        raise ValueError(f"solids_pct must be in (0, 100], got {solids_pct!r}")
    rho = positive(solids_density_tm3, "solids_density_tm3")
    sds = _sds(
        sd_throughput_tph=sd_throughput_tph,
        sd_residence_time_min=sd_residence_time_min,
        sd_gas_holdup_pct=sd_gas_holdup_pct,
        sd_solids_pct=sd_solids_pct,
        sd_solids_density_tm3=sd_solids_density_tm3,
    )
    expansion = 100.0 / (100.0 - gh)
    pulp_m3_per_t = 1.0 / rho + 100.0 / cw - 1.0
    volume = f * t * expansion * pulp_m3_per_t / 60.0
    # dE/dGH = 100 / (100 − GH)², dP/dCw = −100 / Cw², dP/dρs = −1 / ρs².
    derivatives = {
        "throughput_tph": t * expansion * pulp_m3_per_t / 60.0,
        "residence_time_min": f * expansion * pulp_m3_per_t / 60.0,
        "gas_holdup_pct": f * t * pulp_m3_per_t / 60.0 * 100.0 / (100.0 - gh) ** 2,
        "solids_pct": -f * t * expansion / 60.0 * 100.0 / cw**2,
        "solids_density_tm3": -f * t * expansion / 60.0 / rho**2,
    }
    return _calc_result(
        model_id=_CELL_VOLUME_MODEL_ID,
        quantity="bank_volume_m3",
        value=volume,
        derivatives=derivatives,
        sds=sds,
        validity=ValidityReport(),
    )


@dataclass(frozen=True, kw_only=True)
class FlotationKineticsFit:
    """Result of :func:`fit_first_order` and :func:`fit_klimpel`.

    Attributes:
        model: ``"first_order"``, ``R = R∞ (1 − exp(−k t))``, or ``"klimpel"``,
            ``R = R∞ (1 − (1 − exp(−K t)) / (K t))``.
        max_recovery_pct: Fitted maximum recovery ``R∞`` (%, in [0, 100]).
        rate_constant_per_min: Fitted rate constant (1/min): ``k`` of the first-order
            model, the maximum ``K`` of the distribution of Klimpel's model.
        sse: Sum of squared residuals of the recovery (%²).
        residual_std: ``sqrt(sse / (n_points − 2))`` (%).
        std_errors: Standard errors by parameter name (``max_recovery_pct``,
            ``rate_constant_per_min``), linearised estimate ``s² (JᵀJ)⁻¹`` with
            ``s² = sse / (n_points − 2)`` (NAPIER2014 Ex. 6.10, p. 274, and Excel
            Hint 6.4, p. 275). A parameter at a bound has no standard error (it is left
            out, and the other is computed with it fixed); if ``JᵀJ`` is singular the
            mapping is empty.
        n_points: Points used in the fit.
        at_bound: Fitted parameters that ended on a bound of their domain (only
            ``"max_recovery_pct"`` has bounds, [0, 100] %). ``R∞`` at 100 % means
            that the data ask for a maximum recovery above 100 %: the fit is then
            the model with ``R∞ = 100 %``.
    """

    model: str
    max_recovery_pct: float
    rate_constant_per_min: float
    sse: float
    residual_std: float
    std_errors: dict[str, float]
    n_points: int
    at_bound: tuple[str, ...] = ()

    def recovery_pct(self, *, time_min: float) -> float:
        """Recovery of the fitted model at ``time_min`` (%), without an sd.

        For an sd, pass the fitted values to :func:`first_order_recovery_pct` or
        :func:`klimpel_recovery_pct`, after ``model`` (which treat them as independent).

        Raises:
            ValueError: If ``time_min`` is not finite or is negative.
        """
        t = non_negative(time_min, "time_min")
        x = self.rate_constant_per_min * t
        return float(self.max_recovery_pct * _model_shape(self.model, x))

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "model": self.model,
            "max_recovery_pct": self.max_recovery_pct,
            "rate_constant_per_min": self.rate_constant_per_min,
            "sse": self.sse,
            "residual_std": self.residual_std,
            "std_errors": dict(self.std_errors),
            "n_points": self.n_points,
            "at_bound": list(self.at_bound),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> FlotationKineticsFit:
        """Inverse of :meth:`to_dict`; validates the keys.

        Raises:
            ValueError: If a key is missing or unknown, or a value has the wrong type.
        """
        keys = {
            "model",
            "max_recovery_pct",
            "rate_constant_per_min",
            "sse",
            "residual_std",
            "std_errors",
            "n_points",
            "at_bound",
        }
        check_keys(data, required=keys, optional=set(), name="flotation kinetics fit")
        if data["model"] not in _MODELS:
            raise ValueError(f"model must be one of {list(_MODELS)}, got {data['model']!r}")
        errors = data["std_errors"]
        if not isinstance(errors, Mapping):
            raise ValueError("std_errors must be a mapping of parameter names to numbers")
        at_bound = data["at_bound"]
        if isinstance(at_bound, str) or not isinstance(at_bound, Sequence):
            raise ValueError("at_bound must be a list of parameter names")
        n_points = data["n_points"]
        if isinstance(n_points, bool) or not isinstance(n_points, int):
            raise ValueError(f"n_points must be an integer, got {n_points!r}")
        return cls(
            model=str(data["model"]),
            max_recovery_pct=finite_float(data["max_recovery_pct"], "max_recovery_pct"),
            rate_constant_per_min=finite_float(
                data["rate_constant_per_min"], "rate_constant_per_min"
            ),
            sse=finite_float(data["sse"], "sse"),
            residual_std=finite_float(data["residual_std"], "residual_std"),
            std_errors={str(k): finite_float(v, f"std_errors[{k!r}]") for k, v in errors.items()},
            n_points=n_points,
            at_bound=tuple(str(name) for name in at_bound),
        )


def _fit_points(
    time_min: ArrayLike, recovery_pct: ArrayLike
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    t = float_array(time_min, "time_min")
    r = float_array(recovery_pct, "recovery_pct", length=t.size)
    if t.size < 3:
        raise ValueError(f"time_min needs at least 3 points to fit 2 parameters, got {t.size}")
    if np.any(t < 0):
        raise ValueError("time_min must be >= 0 at every point (min)")
    if np.unique(t[t > 0]).size < 2:
        raise ValueError("time_min needs at least 2 different positive times")
    if np.any((r < 0) | (r > 100)):
        raise ValueError("recovery_pct must be in [0, 100] at every point (%)")
    if not np.any(r > 0):
        raise ValueError("recovery_pct must have a positive value: nothing floated")
    return t, r


def _start(model: str, t: NDArray[np.float64], r: NDArray[np.float64]) -> tuple[float, float]:
    """Starting point: the best ``k`` of a log grid, each with its least-squares ``R∞``
    (the model is linear in ``R∞``), clipped to [0, 100]."""
    best = (math.inf, 1.0, 100.0)
    for k in _K_GRID:
        shape = _model_shape(model, k * t)
        r_inf = float(np.clip(np.dot(r, shape) / np.dot(shape, shape), 0.0, 100.0))
        sse = float(np.sum((r - r_inf * shape) ** 2))
        if sse < best[0]:
            best = (sse, float(k), r_inf)
    return best[1], best[2]


def _fit(
    model: str, function: str, time_min: ArrayLike, recovery_pct: ArrayLike
) -> FlotationKineticsFit:
    """Least-squares fit of ``R = R∞ f(k t)`` shared by :func:`fit_first_order` and
    :func:`fit_klimpel` (``model`` picks ``f``, ``function`` names the public function)."""
    t, r = _fit_points(time_min, recovery_pct)
    k0, r0 = _start(model, t, r)

    def residuals(q: NDArray[np.float64]) -> NDArray[np.float64]:
        return np.asarray(float(q[1]) * _model_shape(model, math.exp(q[0]) * t) - r, dtype=float)

    # k is fitted as a logarithm, so it stays > 0; R∞ is bounded to [0, 100].
    solution = least_squares(
        residuals,
        np.array([math.log(k0), r0]),
        method="trf",
        bounds=([-np.inf, 0.0], [np.inf, 100.0]),
        xtol=1e-15,
        ftol=1e-15,
        gtol=1e-15,
    )
    if not solution.success:  # pragma: no cover - trf converges on a 2-parameter fit
        raise ConvergenceError(
            iterations=int(solution.nfev),
            residual=float(np.sum(solution.fun**2)),
            message=f"{function} did not converge ({solution.message})",
        )
    k = math.exp(float(solution.x[0]))
    r_inf = float(solution.x[1])
    at_bound: tuple[str, ...] = ()
    if solution.active_mask[1] != 0:
        at_bound = ("max_recovery_pct",)
        r_inf = 0.0 if solution.active_mask[1] < 0 else 100.0
    fun = residuals(np.array([math.log(k), r_inf]))
    sse = float(np.sum(fun**2))
    s2 = sse / (t.size - 2)
    # Jacobian of the recovery with respect to the natural parameters (R∞, k).
    jac = np.column_stack([_model_shape(model, k * t), r_inf * t * _model_slope(model, k * t)])
    free = [i for i, name in enumerate(_PARAMETERS) if name not in at_bound]
    std_errors: dict[str, float] = {}
    try:
        cov = np.linalg.inv(jac[:, free].T @ jac[:, free]) * s2
        errors = np.sqrt(np.clip(np.diag(cov), 0.0, None))
        if np.all(np.isfinite(errors)):
            std_errors = {_PARAMETERS[i]: float(e) for i, e in zip(free, errors, strict=True)}
    except np.linalg.LinAlgError:
        pass
    return FlotationKineticsFit(
        model=model,
        max_recovery_pct=r_inf,
        rate_constant_per_min=k,
        sse=sse,
        residual_std=math.sqrt(s2),
        std_errors=std_errors,
        n_points=int(t.size),
        at_bound=at_bound,
    )


def fit_first_order(*, time_min: ArrayLike, recovery_pct: ArrayLike) -> FlotationKineticsFit:
    """Fit ``R = R∞ (1 − exp(−k t))`` to the cumulative recoveries of a batch test.

    Unweighted least squares on the recovery in %, as in NAPIER2014 (Eq. 6.14 and its
    Solver solution, pp. 267–269), fitting ``R∞`` bounded to [0, 100] % and ``k > 0``
    (trust-region reflective, from the best point of a log grid of ``k``). A
    maximum recovery that ends on a bound is listed in ``at_bound``; its standard
    error is then left out.

    Args:
        time_min: Cumulative flotation time of each point (min, >= 0); any order,
            repeated times allowed (replicates).
        recovery_pct: Cumulative recovery at each time (%, in [0, 100]).

    Returns:
        A :class:`FlotationKineticsFit` with ``model`` ``"first_order"``.

    Raises:
        ValueError: If the inputs are not finite, have different lengths, have fewer
            than 3 points or fewer than 2 different positive times, a time is negative,
            a recovery is outside [0, 100] or every recovery is 0.
        ConvergenceError: If the optimiser fails.

    References:
        WILLS2016 Eq. 12.51 (p. 323) and Appendix VI (pp. 487–488); NAPIER2014 Eq. 6.14
        (p. 267), Ex. 6.10 (p. 274) and Excel Hint 6.4 (p. 275).

    Examples:
        >>> times = [0.5, 1, 1.5, 2, 4, 6.5, 10, 14, 20]
        >>> recoveries = [37.25, 59.28, 74.38, 82.77, 95.53, 96.85, 97.47, 97.96, 98.29]
        >>> fit = fit_first_order(time_min=times, recovery_pct=recoveries)
        >>> round(fit.max_recovery_pct, 1), round(fit.rate_constant_per_min, 2), fit.at_bound
        (97.7, 0.95, ())
    """
    return _fit("first_order", "fit_first_order", time_min, recovery_pct)


def fit_klimpel(*, time_min: ArrayLike, recovery_pct: ArrayLike) -> FlotationKineticsFit:
    """Fit ``R = R∞ (1 − (1 − exp(−K t)) / (K t))`` to the recoveries of a batch test.

    Klimpel's model (:func:`klimpel_recovery_pct`), fitted as :func:`fit_first_order`
    fits the first-order model: unweighted least squares on the recovery in %, ``R∞``
    bounded to [0, 100] % and ``K > 0`` (trust-region reflective, from the best point
    of a log grid of ``K``), standard errors ``s² (JᵀJ)⁻¹`` and a maximum recovery on
    a bound listed in ``at_bound`` with no standard error. ``K`` is the maximum rate
    constant of the distribution, not comparable with a first-order ``k``.

    Args:
        time_min: Cumulative flotation time of each point (min, >= 0); any order,
            repeated times allowed (replicates).
        recovery_pct: Cumulative recovery at each time (%, in [0, 100]).

    Returns:
        A :class:`FlotationKineticsFit` with ``model`` ``"klimpel"``.

    Raises:
        ValueError: If the inputs are not finite, have different lengths, have fewer
            than 3 points or fewer than 2 different positive times, a time is negative,
            a recovery is outside [0, 100] or every recovery is 0.
        ConvergenceError: If the optimiser fails.

    References:
        WILLS2016 Eq. 12.53 (p. 323); NAPIER2014 Ex. 6.10 (p. 274) and Excel Hint 6.4
        (p. 275) for the standard errors.

    Examples:
        >>> times, recoveries = [0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5]
        >>> fit = fit_klimpel(time_min=times, recovery_pct=recoveries)
        >>> fit.model, round(fit.max_recovery_pct, 1), round(fit.rate_constant_per_min, 2)
        ('klimpel', 93.7, 1.53)
    """
    return _fit("klimpel", "fit_klimpel", time_min, recovery_pct)
