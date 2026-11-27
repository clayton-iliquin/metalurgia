"""Bond energy, power and work index, and the critical speed of a tumbling mill.

Catalog entries ``comminution.bond``, ``comminution.bond_test`` and
``comminution.critical_speed``.

Bond's third theory of comminution: the specific energy to grind from a feed 80 %
passing size ``F80`` to a product size ``P80`` is

``W = 10 Wi (1/√P80 − 1/√F80)``

with ``W`` and the work index ``Wi`` in kWh per metric tonne and the sizes in µm
(WILLS2016 Eq. 5.4, p. 112; KING2001 Eq. 5.167, p. 202). From it:

- the power a throughput ``T`` needs, ``P = W T`` (WILLS2016 Eq. 7.11 and Ex. 7.2,
  p. 163, without efficiency factors; KING2001 Eq. 5.174, p. 204);
- the specific energy of an operating circuit, ``W = P / T``, and its operating work
  index ``Wio``, Bond's equation solved for the work index with the measured ``W``
  from the power at the mill pinion (WILLS2016 p. 119 and Ex. 5.2);
- the efficiency ratio ``Wi / Wio`` of a circuit against the laboratory work index
  (WILLS2016 p. 119 and Ex. 5.2).

Each function returns a :class:`~metalurgia.calc.CalcResult`. The ranges of the
model are declared on derived variables (``BOND_INFO.ranges``): the product size
``p80_um`` (fine grinding below 75 µm), the reduction ratio ``F80/P80`` (below 3)
and the ratio of ``F80`` to the optimum feed size of a ball mill
``F0 = 4000 √(14.3/Wi)`` µm (above 1). Outside them the value is still computed,
with an issue in ``validity`` and one :class:`~metalurgia.errors.ModelRangeWarning`.
The efficiency factors that correct Bond's equation outside those conditions are not
applied.

The laboratory ball mill work index of Bond's grindability test (catalog entry
``comminution.bond_test``) comes from the closing screen aperture ``P1``, the net grams
of undersize produced per mill revolution at equilibrium ``Gbp`` and the ``F80`` and
``P80`` of the test (NAPIER1996 Eq. 4.6, p. 61, in kWh per metric tonne):

``Wi = 49.1 / (P1^0.23 Gbp^0.82 (10/√P80 − 10/√F80))``

The critical speed of a tumbling mill (catalog entry ``comminution.critical_speed``) is
the speed at which a ball of diameter ``d`` against the shell of a mill of diameter ``D``
stays on the shell for a full turn (KING2001 Eq. 5.61, p. 166; WILLS2016 Eq. 7.4,
p. 149), in rpm with the diameters in m:

``Nc = 42.3 / √(D − d)``

Model cards: ``docs/models/comminution.bond.md``,
``docs/models/comminution.bond_test.md`` and
``docs/models/comminution.critical_speed.md``.
"""

from __future__ import annotations

import math
import warnings
from typing import Any

from metalurgia.calc._result import CalcResult, _calc_result
from metalurgia.core._validation import non_negative, positive
from metalurgia.errors import ModelRangeWarning
from metalurgia.units.base import ModelInfo, ValidityRange, ValidityReport, check_ranges

__all__ = [
    "BOND_INFO",
    "BOND_TEST_INFO",
    "CRITICAL_SPEED_INFO",
    "bond_ball_mill_work_index",
    "bond_power_kw",
    "bond_specific_energy",
    "critical_speed_rpm",
    "operating_work_index",
    "specific_energy_kwht",
    "work_index_efficiency_ratio",
]

_MODEL_ID = "comminution.bond"
_TEST_MODEL_ID = "comminution.bond_test"
_CRITICAL_SPEED_MODEL_ID = "comminution.critical_speed"
# Constant of the ball mill test in kWh per metric tonne (NAPIER1996 Eq. 4.6, p. 61;
# p. 59: the kWh/t of the monograph are per metric tonne).
_BALL_TEST_CONSTANT = 49.1
# Critical speed constant in rpm m^0.5, as printed (KING2001 Eq. 5.61, p. 166; WILLS2016
# Eq. 7.4, p. 149; WILLS2006 Eq. 7.2, p. 148).
_CRITICAL_SPEED_CONSTANT = 42.3

#: Metadata of ``comminution.bond`` (model card ``docs/models/comminution.bond.md``).
BOND_INFO = ModelInfo(
    model_id=_MODEL_ID,
    name="Bond energy, power and operating work index",
    family="comminution",
    maturity="N2",
    sources=("WILLS2016", "KING2001", "NAPIER1996", "NAPIER2014", "MC3"),
    products=(),
    ranges=(
        ValidityRange(variable="p80_um", low=75.0, high=None, unit="µm", source="NAPIER1996"),
        ValidityRange(variable="reduction_ratio", low=3.0, high=None, unit="-", source="KING2001"),
        ValidityRange(
            variable="f80_to_optimum_ratio", low=None, high=1.0, unit="-", source="KING2001"
        ),
    ),
    api=tuple(
        "metalurgia.calc." + name
        for name in (
            "bond_specific_energy",
            "bond_power_kw",
            "specific_energy_kwht",
            "operating_work_index",
            "work_index_efficiency_ratio",
        )
    ),
)

#: Metadata of ``comminution.bond_test`` (model card ``docs/models/comminution.bond_test.md``).
BOND_TEST_INFO = ModelInfo(
    model_id=_TEST_MODEL_ID,
    name="Bond laboratory work index test (ball mill)",
    family="comminution",
    maturity="N1",
    sources=("NAPIER1996", "WILLS2016", "NAPIER2014"),
    products=(),
    ranges=(
        ValidityRange(
            variable="closing_screen_um", low=45.0, high=None, unit="µm", source="WILLS2016"
        ),
        ValidityRange(
            variable="closing_screen_um", low=None, high=600.0, unit="µm", source="NAPIER1996"
        ),
        ValidityRange(variable="f80_um", low=None, high=3350.0, unit="µm", source="NAPIER1996"),
    ),
    api=("metalurgia.calc.bond_ball_mill_work_index",),
)

#: Metadata of ``comminution.critical_speed`` (model card
#: ``docs/models/comminution.critical_speed.md``). No registered source gives a validity
#: range, so none is declared.
CRITICAL_SPEED_INFO = ModelInfo(
    model_id=_CRITICAL_SPEED_MODEL_ID,
    name="Critical speed of a tumbling mill",
    family="comminution",
    maturity="N2",
    sources=("KING2001", "WILLS2016", "WILLS2006", "NAPIER1996", "NAPIER2014", "MC3"),
    products=(),
    ranges=(),
    api=("metalurgia.calc.critical_speed_rpm",),
)


def _check_warn(warn: Any) -> None:
    if not isinstance(warn, bool):
        raise ValueError(f"warn must be True or False, got {warn!r}")


def _sizes(f80_um: Any, p80_um: Any) -> tuple[float, float]:
    f80 = positive(f80_um, "f80_um")
    p80 = positive(p80_um, "p80_um")
    if p80 >= f80:
        raise ValueError(
            f"p80_um must be smaller than f80_um ({f80:g}), got {p80:g}: grinding reduces the size"
        )
    return f80, p80


def _sds(**sds: Any) -> dict[str, float]:
    """The standard deviations, keyed by argument name (``sd_x`` becomes ``x``)."""
    return {name.removeprefix("sd_"): non_negative(value, name) for name, value in sds.items()}


def _optimum_feed_size_um(work_index_kwht: float) -> float:
    """Optimum feed size of a ball mill, ``F0 = 4000 √(14.3/Wi)`` µm (KING2001 Eq. 5.171)."""
    return 4000.0 * math.sqrt(14.3 / work_index_kwht)


def _validity(*, work_index_kwht: float, f80: float, p80: float) -> ValidityReport:
    values = {
        "p80_um": p80,
        "reduction_ratio": f80 / p80,
        "f80_to_optimum_ratio": f80 / _optimum_feed_size_um(work_index_kwht),
    }
    return ValidityReport(issues=tuple(check_ranges(BOND_INFO.ranges, values)))


def _finish(
    *,
    quantity: str,
    value: float,
    derivatives: dict[str, float],
    sds: dict[str, float],
    validity: ValidityReport,
    warn: bool,
    model_id: str = _MODEL_ID,
) -> CalcResult:
    result = _calc_result(
        model_id=model_id,
        quantity=quantity,
        value=value,
        derivatives=derivatives,
        sds=sds,
        validity=validity,
    )
    if warn and not validity.ok:
        detail = "; ".join(issue.message for issue in validity.issues)
        # stacklevel 3: the caller of the public function.
        warnings.warn(f"{model_id}: {detail}", ModelRangeWarning, stacklevel=3)
    return result


def bond_specific_energy(
    *,
    work_index_kwht: float,
    f80_um: float,
    p80_um: float,
    sd_work_index_kwht: float = 0.0,
    sd_f80_um: float = 0.0,
    sd_p80_um: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Specific energy to grind from ``F80`` to ``P80``, ``W = 10 Wi (1/√P80 − 1/√F80)``.

    Args:
        work_index_kwht: Bond work index ``Wi`` (kWh per metric tonne, > 0).
        f80_um: 80 % passing size of the feed (µm, > 0).
        p80_um: 80 % passing size of the product (µm, smaller than ``f80_um``).
        sd_work_index_kwht, sd_f80_um, sd_p80_um: Their standard deviations (>= 0,
            default 0).
        warn: Emit a :class:`~metalurgia.errors.ModelRangeWarning` when the evaluation
            is outside the ranges of the model (default ``True``); the report is in
            ``validity`` either way.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``quantity`` ``"specific_energy_kwht"``
        (kWh/t).

    Raises:
        ValueError: If a value is not finite, ``Wi`` or a size is not positive,
            ``p80_um >= f80_um``, an sd is negative or ``warn`` is not a bool.

    References:
        WILLS2016 Eq. 5.4 (p. 112) and Ex. 7.2 (p. 163); KING2001 Eq. 5.167 (p. 202).

    Examples:
        >>> w = bond_specific_energy(work_index_kwht=10.5, f80_um=600, p80_um=110)
        >>> round(w.value, 2), w.validity.ok
        (5.72, True)
    """
    _check_warn(warn)
    wi = positive(work_index_kwht, "work_index_kwht")
    f80, p80 = _sizes(f80_um, p80_um)
    sds = _sds(sd_work_index_kwht=sd_work_index_kwht, sd_f80_um=sd_f80_um, sd_p80_um=sd_p80_um)
    span = 10.0 * (1.0 / math.sqrt(p80) - 1.0 / math.sqrt(f80))
    derivatives = {
        "work_index_kwht": span,
        "f80_um": 5.0 * wi * f80**-1.5,
        "p80_um": -5.0 * wi * p80**-1.5,
    }
    return _finish(
        quantity="specific_energy_kwht",
        value=wi * span,
        derivatives=derivatives,
        sds=sds,
        validity=_validity(work_index_kwht=wi, f80=f80, p80=p80),
        warn=warn,
    )


def bond_power_kw(
    *,
    work_index_kwht: float,
    f80_um: float,
    p80_um: float,
    throughput_tph: float,
    sd_work_index_kwht: float = 0.0,
    sd_f80_um: float = 0.0,
    sd_p80_um: float = 0.0,
    sd_throughput_tph: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Power that Bond's equation requires for a throughput, ``P = W T``.

    ``W`` is :func:`bond_specific_energy`. No efficiency factor is applied: ``P`` is the
    power at the mill pinion of the Bond standard circuit.

    Args:
        work_index_kwht: Bond work index ``Wi`` (kWh per metric tonne, > 0).
        f80_um: 80 % passing size of the feed (µm, > 0).
        p80_um: 80 % passing size of the product (µm, smaller than ``f80_um``).
        throughput_tph: Dry solids throughput ``T`` (t/h, > 0).
        sd_work_index_kwht, sd_f80_um, sd_p80_um, sd_throughput_tph: Their standard
            deviations (>= 0, default 0).
        warn: As in :func:`bond_specific_energy`.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``quantity`` ``"power_kw"`` (kW).

    Raises:
        ValueError: As :func:`bond_specific_energy`, or if ``throughput_tph`` is not
            positive.

    References:
        WILLS2016 Eq. 7.11 and Ex. 7.2 (p. 163); KING2001 Eq. 5.174 (p. 204).

    Examples:
        >>> p = bond_power_kw(work_index_kwht=10.5, f80_um=600, p80_um=110,
        ...                   throughput_tph=150)
        >>> round(p.value)
        859
    """
    _check_warn(warn)
    t = positive(throughput_tph, "throughput_tph")
    energy = bond_specific_energy(
        work_index_kwht=work_index_kwht,
        f80_um=f80_um,
        p80_um=p80_um,
        sd_work_index_kwht=sd_work_index_kwht,
        sd_f80_um=sd_f80_um,
        sd_p80_um=sd_p80_um,
        warn=False,
    )
    sds = _sds(
        sd_work_index_kwht=sd_work_index_kwht,
        sd_f80_um=sd_f80_um,
        sd_p80_um=sd_p80_um,
        sd_throughput_tph=sd_throughput_tph,
    )
    derivatives = {name: d * t for name, d in energy.derivatives.items()}
    derivatives["throughput_tph"] = energy.value
    return _finish(
        quantity="power_kw",
        value=energy.value * t,
        derivatives=derivatives,
        sds=sds,
        validity=energy.validity,
        warn=warn,
    )


def specific_energy_kwht(
    *,
    power_kw: float,
    throughput_tph: float,
    sd_power_kw: float = 0.0,
    sd_throughput_tph: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Specific energy of an operating circuit, ``W = P / T``.

    The model declares no range on this quantity: ``validity`` is always empty and
    ``warn`` never emits a warning (it is accepted like in every function of
    :mod:`metalurgia.calc`).

    Args:
        power_kw: Power drawn ``P`` (kW, > 0), on the basis the user chooses (net at
            the pinion, or gross).
        throughput_tph: Dry solids throughput ``T`` (t/h, > 0).
        sd_power_kw, sd_throughput_tph: Their standard deviations (>= 0, default 0).
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``quantity`` ``"specific_energy_kwht"``
        (kWh/t).

    Raises:
        ValueError: If a value is not finite, ``P`` or ``T`` is not positive, an sd is
            negative or ``warn`` is not a bool.

    References:
        WILLS2016 Eq. 7.11 (p. 163) and p. 119.

    Examples:
        >>> round(specific_energy_kwht(power_kw=3150, throughput_tph=450).value, 2)
        7.0
    """
    _check_warn(warn)
    p = positive(power_kw, "power_kw")
    t = positive(throughput_tph, "throughput_tph")
    sds = _sds(sd_power_kw=sd_power_kw, sd_throughput_tph=sd_throughput_tph)
    return _finish(
        quantity="specific_energy_kwht",
        value=p / t,
        derivatives={"power_kw": 1.0 / t, "throughput_tph": -p / (t * t)},
        sds=sds,
        validity=ValidityReport(),
        warn=warn,
    )


def operating_work_index(
    *,
    power_kw: float,
    throughput_tph: float,
    f80_um: float,
    p80_um: float,
    sd_power_kw: float = 0.0,
    sd_throughput_tph: float = 0.0,
    sd_f80_um: float = 0.0,
    sd_p80_um: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Operating work index of a circuit, ``Wio = (P/T) / (10 (1/√P80 − 1/√F80))``.

    Bond's equation solved for the work index with the specific energy ``P/T`` the
    circuit consumes. ``P`` is the power at the mill pinion: the motor input power less
    the electrical and mechanical losses up to the pinion shaft (WILLS2016 p. 119). The
    gross (motor input) power overstates ``Wio`` and understates the efficiency ratio
    ``Wi / Wio``. The optimum feed size of the range ``f80_to_optimum_ratio`` is taken
    at ``Wio``.

    Args:
        power_kw: Power at the mill pinion ``P`` (kW, > 0), not the motor input power.
        throughput_tph: Dry solids throughput ``T`` (t/h, > 0).
        f80_um: 80 % passing size of the circuit feed (µm, > 0).
        p80_um: 80 % passing size of the circuit product (µm, smaller than ``f80_um``).
        sd_power_kw, sd_throughput_tph, sd_f80_um, sd_p80_um: Their standard deviations
            (>= 0, default 0).
        warn: As in :func:`bond_specific_energy`.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``quantity``
        ``"operating_work_index_kwht"`` (kWh/t).

    Raises:
        ValueError: If a value is not finite, ``P``, ``T`` or a size is not positive,
            ``p80_um >= f80_um``, an sd is negative or ``warn`` is not a bool.

    References:
        WILLS2016 p. 119 and Ex. 5.2 (p. 119).

    Examples:
        >>> wio = operating_work_index(power_kw=14.6, throughput_tph=1.0,
        ...                            f80_um=165_000, p80_um=125, warn=False)
        >>> round(wio.value, 1), [i.variable for i in wio.validity.issues]
        (16.8, ['f80_to_optimum_ratio'])
    """
    _check_warn(warn)
    energy = specific_energy_kwht(
        power_kw=power_kw,
        throughput_tph=throughput_tph,
        sd_power_kw=sd_power_kw,
        sd_throughput_tph=sd_throughput_tph,
    )
    f80, p80 = _sizes(f80_um, p80_um)
    sds = _sds(
        sd_power_kw=sd_power_kw,
        sd_throughput_tph=sd_throughput_tph,
        sd_f80_um=sd_f80_um,
        sd_p80_um=sd_p80_um,
    )
    span = 10.0 * (1.0 / math.sqrt(p80) - 1.0 / math.sqrt(f80))
    wio = energy.value / span
    derivatives = {name: d / span for name, d in energy.derivatives.items()}
    # d(span)/d(F80) = 5 F80^-1.5 and d(span)/d(P80) = -5 P80^-1.5.
    derivatives["f80_um"] = -wio / span * 5.0 * f80**-1.5
    derivatives["p80_um"] = wio / span * 5.0 * p80**-1.5
    return _finish(
        quantity="operating_work_index_kwht",
        value=wio,
        derivatives=derivatives,
        sds=sds,
        validity=_validity(work_index_kwht=wio, f80=f80, p80=p80),
        warn=warn,
    )


def work_index_efficiency_ratio(
    *,
    work_index_kwht: float,
    operating_work_index_kwht: float,
    sd_work_index_kwht: float = 0.0,
    sd_operating_work_index_kwht: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Efficiency ratio of a circuit, ``Wi / Wio``.

    The laboratory (or standard) work index over the operating work index: below 1 the
    circuit uses more energy per tonne than Bond's equation predicts. The model declares
    no range on it: ``validity`` is always empty and ``warn`` never emits a warning.

    Args:
        work_index_kwht: Laboratory or standard work index ``Wi`` (kWh/t, > 0).
        operating_work_index_kwht: Operating work index ``Wio`` (kWh/t, > 0), for
            example from :func:`operating_work_index`.
        sd_work_index_kwht, sd_operating_work_index_kwht: Their standard deviations
            (>= 0, default 0).
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``quantity``
        ``"work_index_efficiency_ratio"`` (dimensionless; 0.83 is 83 %).

    Raises:
        ValueError: If a value is not finite, a work index is not positive, an sd is
            negative or ``warn`` is not a bool.

    References:
        WILLS2016 p. 119 and Ex. 5.2 (p. 119).

    Examples:
        >>> r = work_index_efficiency_ratio(work_index_kwht=14.0,
        ...                                 operating_work_index_kwht=16.8)
        >>> round(r.value, 2)
        0.83
    """
    _check_warn(warn)
    wi = positive(work_index_kwht, "work_index_kwht")
    wio = positive(operating_work_index_kwht, "operating_work_index_kwht")
    sds = _sds(
        sd_work_index_kwht=sd_work_index_kwht,
        sd_operating_work_index_kwht=sd_operating_work_index_kwht,
    )
    return _finish(
        quantity="work_index_efficiency_ratio",
        value=wi / wio,
        derivatives={"work_index_kwht": 1.0 / wio, "operating_work_index_kwht": -wi / wio**2},
        sds=sds,
        validity=ValidityReport(),
        warn=warn,
    )


def bond_ball_mill_work_index(
    *,
    closing_screen_um: float,
    grams_per_revolution: float,
    f80_um: float,
    p80_um: float,
    sd_grams_per_revolution: float = 0.0,
    sd_f80_um: float = 0.0,
    sd_p80_um: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Ball mill work index of Bond's laboratory grindability test.

    ``Wi = 49.1 / (P1^0.23 Gbp^0.82 (10/√P80 − 10/√F80))`` in kWh per metric tonne
    (NAPIER1996 Eq. 4.6). ``Gbp`` is the ball mill grindability: the mean of the net
    grams of undersize produced per mill revolution over the last three grinding periods
    of the locked-cycle test, once they have reached equilibrium. The work index in kWh
    per short ton is ``Wi / 1.1023``.

    The ranges are the conditions of the standard test: a closing screen from 45 µm
    (WILLS2016) to 600 µm (NAPIER1996) and a feed that passes 3.35 mm, so ``F80`` up to
    3350 µm (NAPIER1996). Outside them the value is still computed, with an issue in
    ``validity`` and one :class:`~metalurgia.errors.ModelRangeWarning`.

    Args:
        closing_screen_um: Aperture of the closing screen of the test ``P1`` (µm, > 0).
            It is the nominal aperture, not a measurement: it takes no sd.
        grams_per_revolution: Ball mill grindability ``Gbp`` (g per revolution, > 0).
        f80_um: 80 % passing size of the test feed (µm, > 0).
        p80_um: 80 % passing size of the test product (µm, smaller than ``f80_um``
            and than ``closing_screen_um``: the product passes the closing screen).
        sd_grams_per_revolution, sd_f80_um, sd_p80_um: Their standard deviations
            (>= 0, default 0).
        warn: Emit a :class:`~metalurgia.errors.ModelRangeWarning` when the test
            conditions are outside the ranges of the model (default ``True``); the
            report is in ``validity`` either way.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``model_id``
        ``"comminution.bond_test"`` and ``quantity`` ``"work_index_kwht"`` (kWh per
        metric tonne).

    Raises:
        ValueError: If a value is not finite, the aperture, ``Gbp`` or a size is not
            positive, ``p80_um >= f80_um``, ``p80_um >= closing_screen_um``, an sd is
            negative or ``warn`` is not a bool.

    References:
        NAPIER1996 Eq. 4.6 (p. 61) and Table 4.1 (p. 62); test conditions NAPIER1996
        p. 60 and WILLS2016 p. 113.

    Examples:
        >>> wi = bond_ball_mill_work_index(closing_screen_um=75, grams_per_revolution=1.22,
        ...                                f80_um=2540, p80_um=57)
        >>> wi.quantity, round(wi.value, 1), round(wi.value / 1.1023, 1), wi.validity.ok
        ('work_index_kwht', 13.7, 12.4, True)
    """
    _check_warn(warn)
    p1 = positive(closing_screen_um, "closing_screen_um")
    gbp = positive(grams_per_revolution, "grams_per_revolution")
    f80, p80 = _sizes(f80_um, p80_um)
    if p80 >= p1:
        raise ValueError(
            f"p80_um must be smaller than closing_screen_um ({p1:g}), got {p80:g}: the "
            "product of the test passes the closing screen"
        )
    sds = _sds(
        sd_grams_per_revolution=sd_grams_per_revolution, sd_f80_um=sd_f80_um, sd_p80_um=sd_p80_um
    )
    span = 10.0 * (1.0 / math.sqrt(p80) - 1.0 / math.sqrt(f80))
    wi = _BALL_TEST_CONSTANT / (p1**0.23 * gbp**0.82 * span)
    # d(span)/d(F80) = 5 F80^-1.5 and d(span)/d(P80) = -5 P80^-1.5.
    derivatives = {
        "grams_per_revolution": -0.82 * wi / gbp,
        "f80_um": -wi / span * 5.0 * f80**-1.5,
        "p80_um": wi / span * 5.0 * p80**-1.5,
    }
    values = {"closing_screen_um": p1, "f80_um": f80}
    validity = ValidityReport(issues=tuple(check_ranges(BOND_TEST_INFO.ranges, values)))
    return _finish(
        quantity="work_index_kwht",
        value=wi,
        derivatives=derivatives,
        sds=sds,
        validity=validity,
        warn=warn,
        model_id=_TEST_MODEL_ID,
    )


def critical_speed_rpm(
    *,
    diameter_m: float,
    media_diameter_m: float = 0.0,
    sd_diameter_m: float = 0.0,
    sd_media_diameter_m: float = 0.0,
    warn: bool = True,
) -> CalcResult:
    """Critical speed of a tumbling mill, ``Nc = 42.3 / √(D − d)`` rpm.

    The speed at which a ball (or rod) of diameter ``d`` carried by the shell of a mill
    of diameter ``D`` stays against the shell for a full turn: above it the medium
    centrifuges (KING2001 Eq. 5.61; WILLS2016 Eq. 7.4). ``D`` is the diameter inside the
    liners (KING2001 p. 164; NAPIER1996 p. 270). With ``d = 0`` (the default) it is the
    critical speed of a particle at the liner, the form of KING2001 and of the
    Moly-Cop tools. The operating speed of a mill is a fraction of ``Nc``: multiply
    ``value`` by it. The equation assumes that the medium does not slip on the liner
    (WILLS2016 p. 149).

    The model declares no range: ``validity`` is always empty and ``warn`` never emits a
    warning (it is accepted like in every function of :mod:`metalurgia.calc`).

    Args:
        diameter_m: Mill diameter inside the liners ``D`` (m, > 0).
        media_diameter_m: Diameter of the largest ball or rod ``d`` (m, >= 0 and smaller
            than ``diameter_m``; default 0).
        sd_diameter_m, sd_media_diameter_m: Their standard deviations (>= 0, default 0).
        warn: Accepted for a uniform signature; no range applies.

    Returns:
        A :class:`~metalurgia.calc.CalcResult` with ``model_id``
        ``"comminution.critical_speed"`` and ``quantity`` ``"critical_speed_rpm"`` (rpm).

    Raises:
        ValueError: If a value is not finite, ``diameter_m`` is not positive,
            ``media_diameter_m`` is negative or not smaller than ``diameter_m``, an sd is
            negative or ``warn`` is not a bool.

    References:
        KING2001 Eq. 5.61 (p. 166) and Eq. 5.54 (p. 164); WILLS2016 Eq. 7.4 (p. 149);
        WILLS2006 Eq. 7.2 (p. 148); NAPIER1996 worked example (p. 270).

    Examples:
        >>> nc = critical_speed_rpm(diameter_m=8.0)
        >>> nc.quantity, round(nc.value, 2), round(0.72 * nc.value, 2)
        ('critical_speed_rpm', 14.96, 10.77)
        >>> round(critical_speed_rpm(diameter_m=0.5, media_diameter_m=0.04).value, 1)
        62.4
    """
    _check_warn(warn)
    d_mill = positive(diameter_m, "diameter_m")
    d_media = non_negative(media_diameter_m, "media_diameter_m")
    if d_media >= d_mill:
        raise ValueError(
            f"media_diameter_m must be smaller than diameter_m ({d_mill:g}), got {d_media:g}"
        )
    sds = _sds(sd_diameter_m=sd_diameter_m, sd_media_diameter_m=sd_media_diameter_m)
    span = d_mill - d_media
    nc = _CRITICAL_SPEED_CONSTANT / math.sqrt(span)
    # dNc/dD = -Nc / (2 (D - d)) and dNc/dd = Nc / (2 (D - d)).
    return _finish(
        quantity="critical_speed_rpm",
        value=nc,
        derivatives={"diameter_m": -0.5 * nc / span, "media_diameter_m": 0.5 * nc / span},
        sds=sds,
        validity=ValidityReport(),
        warn=warn,
        model_id=_CRITICAL_SPEED_MODEL_ID,
    )
