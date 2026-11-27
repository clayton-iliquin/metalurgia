"""Bond work index, comminution energy, and mill power calculations.

Formulas follow the GMG guideline "Determining the Bond Efficiency of
Industrial Grinding Circuits" (rev. 2021), Bond (1961), and the
Rowland & Kjos (Allis-Chalmers) mill power equations as presented in
standard references (Wills' Mineral Processing Technology; AMIT 135,
University of Alaska Fairbanks).

All sizes are in microns, energies in kWh per metric tonne, power in kW,
throughput in metric t/h, and mill dimensions in meters.

Deprecated (decision record 023): ``bond_specific_energy``, ``bond_mill_power``,
``specific_energy_from_power``, ``operating_work_index`` and ``wi_efficiency_ratio``
are replaced by the functions of :mod:`metalurgia.calc` (catalog entry
``comminution.bond``) and emit a ``DeprecationWarning`` that names the replacement;
likewise ``bond_ball_mill_work_index`` (catalog entry ``comminution.bond_test``) and
``mill_critical_speed`` (catalog entry ``comminution.critical_speed``).
"""

import math
import warnings


def _validate_sizes(f80: float, p80: float) -> None:
    if p80 <= 0:
        raise ValueError(f"p80 must be > 0, got {p80}")
    if f80 <= p80:
        raise ValueError(
            f"f80 ({f80}) must be greater than p80 ({p80}): comminution reduces particle size."
        )


def _warn(name: str, replacement: str) -> None:
    warnings.warn(
        f"metalurgia.{name} is deprecated; use metalurgia.calc.{replacement}, which "
        "returns a CalcResult (value, first-order sd and validity report)",
        DeprecationWarning,
        stacklevel=3,
    )


def _bond_energy(work_index: float, f80: float, p80: float) -> float:
    if work_index <= 0:
        raise ValueError(f"work_index must be > 0, got {work_index}")
    _validate_sizes(f80, p80)
    return work_index * (10.0 / math.sqrt(p80) - 10.0 / math.sqrt(f80))


def _energy_from_power(power_kw: float, throughput_tph: float) -> float:
    if power_kw <= 0:
        raise ValueError(f"power_kw must be > 0, got {power_kw}")
    if throughput_tph <= 0:
        raise ValueError(f"throughput_tph must be > 0, got {throughput_tph}")
    return power_kw / throughput_tph


def bond_specific_energy(work_index: float, f80: float, p80: float) -> float:
    """Specific energy to grind from F80 to P80 (Bond's third theory).

    Deprecated: use :func:`metalurgia.calc.bond_specific_energy` (decision record 023).
    This function emits a ``DeprecationWarning``.

    W = Wi * (10/sqrt(P80) - 10/sqrt(F80))

    Args:
        work_index: Bond work index Wi (kWh/t, metric).
        f80: 80% passing size of the feed (microns).
        p80: 80% passing size of the product (microns).

    Returns:
        Specific energy W (kWh/t).
    """
    _warn(
        "bond_specific_energy",
        "bond_specific_energy(work_index_kwht=..., f80_um=..., p80_um=...)",
    )
    return _bond_energy(work_index, f80, p80)


def bond_mill_power(work_index: float, f80: float, p80: float, throughput_tph: float) -> float:
    """Grinding power required for a given throughput (Bond's law).

    Deprecated: use :func:`metalurgia.calc.bond_power_kw` (decision record 023). This
    function emits a ``DeprecationWarning``.

    P (kW) = W (kWh/t) * T (t/h), with W from bond_specific_energy.

    Args:
        work_index: Bond work index Wi (kWh/t, metric).
        f80: 80% passing size of the feed (microns).
        p80: 80% passing size of the product (microns).
        throughput_tph: Circuit dry throughput (metric t/h).

    Returns:
        Power at the mill pinion (kW).
    """
    _warn(
        "bond_mill_power",
        "bond_power_kw(work_index_kwht=..., f80_um=..., p80_um=..., throughput_tph=...)",
    )
    if throughput_tph <= 0:
        raise ValueError(f"throughput_tph must be > 0, got {throughput_tph}")
    return _bond_energy(work_index, f80, p80) * throughput_tph


def specific_energy_from_power(power_kw: float, throughput_tph: float) -> float:
    """Specific energy input of an operating circuit (GMG eq. 1).

    Deprecated: use :func:`metalurgia.calc.specific_energy_kwht` (decision record 023).
    This function emits a ``DeprecationWarning``.

    W = P / T

    Args:
        power_kw: Equipment power at the drive pinion(s) (kW).
        throughput_tph: Circuit dry tonnage (metric t/h).

    Returns:
        Specific energy W (kWh/t).
    """
    _warn("specific_energy_from_power", "specific_energy_kwht(power_kw=..., throughput_tph=...)")
    return _energy_from_power(power_kw, throughput_tph)


def operating_work_index(power_kw: float, throughput_tph: float, f80: float, p80: float) -> float:
    """Actual operating Bond work index of a circuit (GMG eq. 2).

    Deprecated: use :func:`metalurgia.calc.operating_work_index` (decision record 023).
    This function emits a ``DeprecationWarning``.

    Wio = W / (10/sqrt(P80) - 10/sqrt(F80))

    Args:
        power_kw: Equipment power at the drive pinion(s) (kW).
        throughput_tph: Circuit dry tonnage (metric t/h).
        f80: 80% passing size of the circuit feed (microns).
        p80: 80% passing size of the circuit product (microns).

    Returns:
        Operating work index Wio (kWh/t).
    """
    _warn(
        "operating_work_index",
        "operating_work_index(power_kw=..., throughput_tph=..., f80_um=..., p80_um=...)",
    )
    _validate_sizes(f80, p80)
    w = _energy_from_power(power_kw, throughput_tph)
    return w / (10.0 / math.sqrt(p80) - 10.0 / math.sqrt(f80))


def wi_efficiency_ratio(wi_standard: float, wi_operating: float) -> float:
    """Bond work index efficiency ratio of a circuit (GMG eq. 4).

    Deprecated: use :func:`metalurgia.calc.work_index_efficiency_ratio` (decision record
    023). This function emits a ``DeprecationWarning``.

    Wi Efficiency Ratio = WiSTD / WioACT

    A ratio of 1.0 (100%) means the circuit consumes the same energy per
    tonne as the Bond standard circuit; below 1.0 it consumes more
    (less efficient), above 1.0 it consumes less.

    Args:
        wi_standard: Standard (design/test) circuit Bond work index (kWh/t).
        wi_operating: Actual operating Bond work index (kWh/t).

    Returns:
        Efficiency ratio (dimensionless; multiply by 100 for percent).
    """
    _warn(
        "wi_efficiency_ratio",
        "work_index_efficiency_ratio(work_index_kwht=..., operating_work_index_kwht=...)",
    )
    if wi_standard <= 0:
        raise ValueError(f"wi_standard must be > 0, got {wi_standard}")
    if wi_operating <= 0:
        raise ValueError(f"wi_operating must be > 0, got {wi_operating}")
    return wi_standard / wi_operating


def bond_ball_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float:
    """Bond ball mill work index from the standard grindability test (GMG eq. 13).

    Deprecated: use :func:`metalurgia.calc.bond_ball_mill_work_index` (decision record
    023), whose constant 49.1 (NAPIER1996 Eq. 4.6) is 0.1 % above the 1.1023 * 44.5 of
    this function. This function emits a ``DeprecationWarning``.

    WiBM = 1.1023 * 44.5 / (P100^0.23 * gpr^0.82 * (10/sqrt(P80) - 10/sqrt(F80)))

    Args:
        p100: Closing screen aperture of the test (microns).
        gpr: Equilibrium net grams of undersize produced per mill revolution.
        f80: 80% passing size of the test feed (microns).
        p80: 80% passing size of the test product (microns).

    Returns:
        Ball mill work index WiBM (kWh/t, metric basis).
    """
    _warn(
        "bond_ball_mill_work_index",
        "bond_ball_mill_work_index(closing_screen_um=..., grams_per_revolution=..., "
        "f80_um=..., p80_um=...)",
    )
    if p100 <= 0:
        raise ValueError(f"p100 must be > 0, got {p100}")
    if gpr <= 0:
        raise ValueError(f"gpr must be > 0, got {gpr}")
    _validate_sizes(f80, p80)
    return (1.1023 * 44.5) / (
        p100**0.23 * gpr**0.82 * (10.0 / math.sqrt(p80) - 10.0 / math.sqrt(f80))
    )


def bond_rod_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float:
    """Bond rod mill work index from the standard grindability test (GMG eq. 12).

    WiRM = 1.1023 * 62 / (P100^0.23 * gpr^0.625 * (10/sqrt(P80) - 10/sqrt(F80)))

    Args:
        p100: Closing screen aperture of the test (microns).
        gpr: Equilibrium net grams of undersize produced per mill revolution.
        f80: 80% passing size of the test feed (microns).
        p80: 80% passing size of the test product (microns).

    Returns:
        Rod mill work index WiRM (kWh/t, metric basis).
    """
    if p100 <= 0:
        raise ValueError(f"p100 must be > 0, got {p100}")
    if gpr <= 0:
        raise ValueError(f"gpr must be > 0, got {gpr}")
    _validate_sizes(f80, p80)
    return (1.1023 * 62.0) / (
        p100**0.23 * gpr**0.625 * (10.0 / math.sqrt(p80) - 10.0 / math.sqrt(f80))
    )


def mill_critical_speed(diameter: float, media_diameter: float = 0.0) -> float:
    """Critical rotational speed of a tumbling mill.

    Deprecated: use :func:`metalurgia.calc.critical_speed_rpm` (decision record 023),
    which gives the same value. This function emits a ``DeprecationWarning``.

    Nc = 42.3 / sqrt(D - d)

    The speed at which centrifugal force equals gravity and the grinding
    media centrifuge (stop doing useful work). Mills typically operate at
    65-80% of critical speed. The media diameter is often negligible and
    may be omitted.

    Args:
        diameter: Mill effective internal diameter D (m).
        media_diameter: Grinding media (ball/rod) diameter d (m). Default 0.

    Returns:
        Critical speed Nc (rpm).
    """
    _warn("mill_critical_speed", "critical_speed_rpm(diameter_m=..., media_diameter_m=...)")
    if diameter <= 0:
        raise ValueError(f"diameter must be > 0, got {diameter}")
    if media_diameter < 0:
        raise ValueError(f"media_diameter must be >= 0, got {media_diameter}")
    if media_diameter >= diameter:
        raise ValueError(
            f"media_diameter ({media_diameter}) must be smaller than mill diameter ({diameter})"
        )
    return 42.3 / math.sqrt(diameter - media_diameter)


def _validate_charge_and_speed(charge_fraction: float, fraction_critical: float) -> None:
    if not (0 < charge_fraction < 1):
        raise ValueError(f"charge_fraction must be in (0, 1), got {charge_fraction}")
    if not (0 < fraction_critical < 1):
        raise ValueError(f"fraction_critical must be in (0, 1), got {fraction_critical}")


def ball_mill_power_per_tonne_balls(
    diameter: float, charge_fraction: float, fraction_critical: float
) -> float:
    """Power draw of a wet overflow ball mill per tonne of grinding balls.

    Bond's equation as presented in Wills' Mineral Processing Technology
    and AMIT 135 (lesson 7):

        PM/MB = 15.6 * D^0.3 * Cs * (1 - 0.937*J) * (1 - 0.1 / 2^(9 - 10*Cs))

    Algebraically equivalent to the Rowland & Kjos (Allis-Chalmers) form
    4.879 * D^0.3 * (3.2 - 3*J) * Cs * (...). Multiply the result by the
    ball charge mass (tonnes) for total power at the pinion.

    Note: the Rowland & Kjos ball-size correction term (Ss), which adds a
    small amount of power for mills larger than 3.3 m diameter with large
    top-size balls, is not included; for such mills this equation
    underpredicts power draw by a few percent.

    Args:
        diameter: Mill effective internal diameter D (m).
        charge_fraction: Fraction of mill volume occupied by the ball
            charge, J (e.g. 0.35 for 35%).
        fraction_critical: Fraction of critical speed Cs (e.g. 0.72).

    Returns:
        Power draw per tonne of balls (kW/t).
    """
    if diameter <= 0:
        raise ValueError(f"diameter must be > 0, got {diameter}")
    _validate_charge_and_speed(charge_fraction, fraction_critical)
    return (
        15.6
        * diameter**0.3
        * fraction_critical
        * (1.0 - 0.937 * charge_fraction)
        * (1.0 - 0.1 / 2 ** (9.0 - 10.0 * fraction_critical))
    )


def rod_mill_power_per_tonne_rods(
    diameter: float, charge_fraction: float, fraction_critical: float
) -> float:
    """Power draw of a rod mill per tonne of rods (Rowland & Kjos).

    As presented in AMIT 135 (lesson 8):

        PM/MR = 1.752 * D^(1/3) * (6.3 - 5.4*J) * Cs

    Multiply the result by the rod charge mass (tonnes) for total power
    at the pinion.

    Args:
        diameter: Mill effective internal diameter D (m).
        charge_fraction: Fraction of mill volume occupied by the rod
            charge, J (e.g. 0.35 for 35%).
        fraction_critical: Fraction of critical speed Cs (e.g. 0.65).

    Returns:
        Power draw per tonne of rods (kW/t).
    """
    if diameter <= 0:
        raise ValueError(f"diameter must be > 0, got {diameter}")
    _validate_charge_and_speed(charge_fraction, fraction_critical)
    return 1.752 * diameter ** (1.0 / 3.0) * (6.3 - 5.4 * charge_fraction) * fraction_critical
