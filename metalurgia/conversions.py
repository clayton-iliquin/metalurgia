"""Explicit unit conversions (ROADMAP 3.1, decision 005) and the v0.1 slurry API.

The library works in one unit per quantity (µm for particle size, m for equipment,
kPa, t/h, m³/h, kW, kWh/t). Inputs measured in other units are converted with the
functions below, always explicitly. Each factor is built from the exact definitions of
the units (inch = 0.0254 m, avoirdupois pound = 0.45359237 kg, standard gravity =
9.80665 m/s², US gallon = 231 in³, horsepower = 550 ft·lbf/s), so it agrees with the
factors tabulated in NIST SP 811, appendix B.8, to every digit printed there.

Tyler mesh designations use the definition of the Tyler series
(:func:`metalurgia.core.sizes.tyler_opening_um`).

``solids_to_density``, ``density_to_solids`` and ``mill_charge_level`` are the v0.1
functions, kept with their positional signature (decision 007, section 9). The first
two delegate to :mod:`metalurgia.core.pulp`.

References:
    NIST811: Thompson, A., Taylor, B.N. (2008). *Guide for the Use of the International
    System of Units (SI)*. NIST Special Publication 811, appendix B.8.
"""

from __future__ import annotations

import math

from metalurgia.core import pulp as _pulp
from metalurgia.core._validation import finite_float, non_negative, positive
from metalurgia.core.sizes import TYLER_MESHES, tyler_opening_um

__all__ = [
    "bar_to_kpa",
    "density_to_solids",
    "feet_to_m",
    "hp_to_kw",
    "inches_to_m",
    "inches_to_um",
    "kpa_to_bar",
    "kpa_to_psi",
    "kw_to_hp",
    "kwh_per_short_ton_to_kwht",
    "kwht_to_kwh_per_short_ton",
    "m3h_to_usgpm",
    "m_to_feet",
    "m_to_inches",
    "mill_charge_level",
    "mm_to_um",
    "psi_to_kpa",
    "short_tph_to_tph",
    "solids_to_density",
    "tph_to_short_tph",
    "tyler_mesh_to_um",
    "um_to_inches",
    "um_to_mm",
    "um_to_tyler_mesh",
    "usgpm_to_m3h",
]

# Exact definitions (NIST SP 811, appendix B).
_INCH_M = 0.0254
_FOOT_M = 0.3048
_POUND_KG = 0.45359237
_STANDARD_GRAVITY = 9.80665  # m/s²
_POUND_FORCE_N = _POUND_KG * _STANDARD_GRAVITY

#: 1 psi in kPa (lbf/in²) = 6.894 757… kPa.
PSI_KPA = _POUND_FORCE_N / _INCH_M**2 / 1000.0
#: 1 US gallon per minute in m³/h (231 in³ per minute) = 0.227 124 7… m³/h.
USGPM_M3H = 231.0 * _INCH_M**3 * 60.0
#: 1 short ton (2000 lb) in metric tonnes = 0.907 184 74 t.
SHORT_TON_T = 2000.0 * _POUND_KG / 1000.0
#: 1 mechanical horsepower (550 ft·lbf/s) in kW = 0.745 699 9… kW.
HP_KW = 550.0 * _FOOT_M * _POUND_FORCE_N / 1000.0


# ------------------------------------------------------------------------ length
def inches_to_um(*, inches: float) -> float:
    """Inches to micrometres (particle or sieve size).

    Examples:
        >>> inches_to_um(inches=0.5)
        12700.0
    """
    return non_negative(inches, "inches") * _INCH_M * 1e6


def um_to_inches(*, size_um: float) -> float:
    """Micrometres to inches.

    Examples:
        >>> um_to_inches(size_um=25400)
        1.0
    """
    return non_negative(size_um, "size_um") / (_INCH_M * 1e6)


def inches_to_m(*, inches: float) -> float:
    """Inches to metres (equipment dimensions).

    Examples:
        >>> round(inches_to_m(inches=26), 4)
        0.6604
    """
    return non_negative(inches, "inches") * _INCH_M


def m_to_inches(*, length_m: float) -> float:
    """Metres to inches."""
    return non_negative(length_m, "length_m") / _INCH_M


def feet_to_m(*, feet: float) -> float:
    """Feet to metres (equipment dimensions).

    Examples:
        >>> round(feet_to_m(feet=18), 4)
        5.4864
    """
    return non_negative(feet, "feet") * _FOOT_M


def m_to_feet(*, length_m: float) -> float:
    """Metres to feet."""
    return non_negative(length_m, "length_m") / _FOOT_M


def mm_to_um(*, size_mm: float) -> float:
    """Millimetres to micrometres."""
    return non_negative(size_mm, "size_mm") * 1000.0


def um_to_mm(*, size_um: float) -> float:
    """Micrometres to millimetres."""
    return non_negative(size_um, "size_um") / 1000.0


# ------------------------------------------------------------------------- mesh
def tyler_mesh_to_um(*, mesh: float) -> float:
    """Nominal opening (µm) of a Tyler sieve (2.5 to 400 mesh).

    Examples:
        >>> round(tyler_mesh_to_um(mesh=65), 1)
        208.3
    """
    return tyler_opening_um(mesh)


def um_to_tyler_mesh(*, size_um: float, rel_tol: float = 0.01) -> float:
    """Tyler mesh designation whose nominal opening matches ``size_um``.

    Args:
        size_um: Sieve opening (µm).
        rel_tol: Largest relative difference accepted between ``size_um`` and the
            nominal Tyler opening (default 1 %, the spread between the geometric series
            and commercial tables).

    Raises:
        ValueError: If no Tyler sieve opening lies within ``rel_tol`` of ``size_um``.

    Examples:
        >>> um_to_tyler_mesh(size_um=74)
        200.0
    """
    size = positive(size_um, "size_um")
    tol = positive(rel_tol, "rel_tol")
    mesh = min(TYLER_MESHES, key=lambda m: abs(math.log(tyler_opening_um(m) / size)))
    if abs(tyler_opening_um(mesh) - size) > tol * size:
        raise ValueError(
            f"size_um {size_um!r} is not a Tyler sieve opening within {tol:.1%} "
            f"(closest: {mesh:g} mesh = {tyler_opening_um(mesh):.4g} µm)"
        )
    return float(mesh)


# --------------------------------------------------------------------- pressure
def psi_to_kpa(*, psi: float) -> float:
    """Pounds-force per square inch (gauge or absolute, unchanged) to kPa.

    Examples:
        >>> round(psi_to_kpa(psi=10), 4)
        68.9476
    """
    return finite_float(psi, "psi") * PSI_KPA


def kpa_to_psi(*, pressure_kpa: float) -> float:
    """kPa to pounds-force per square inch."""
    return finite_float(pressure_kpa, "pressure_kpa") / PSI_KPA


def bar_to_kpa(*, bar: float) -> float:
    """Bar to kPa (1 bar = 100 kPa)."""
    return finite_float(bar, "bar") * 100.0


def kpa_to_bar(*, pressure_kpa: float) -> float:
    """kPa to bar."""
    return finite_float(pressure_kpa, "pressure_kpa") / 100.0


# ------------------------------------------------------------------------- flow
def usgpm_to_m3h(*, usgpm: float) -> float:
    """US gallons per minute to m³/h.

    Examples:
        >>> round(usgpm_to_m3h(usgpm=1000), 2)
        227.12
    """
    return non_negative(usgpm, "usgpm") * USGPM_M3H


def m3h_to_usgpm(*, flow_m3h: float) -> float:
    """m³/h to US gallons per minute."""
    return non_negative(flow_m3h, "flow_m3h") / USGPM_M3H


def short_tph_to_tph(*, short_tph: float) -> float:
    """Short tons (2000 lb) per hour to metric tonnes per hour.

    Examples:
        >>> round(short_tph_to_tph(short_tph=1000), 3)
        907.185
    """
    return non_negative(short_tph, "short_tph") * SHORT_TON_T


def tph_to_short_tph(*, solids_tph: float) -> float:
    """Metric tonnes per hour to short tons per hour."""
    return non_negative(solids_tph, "solids_tph") / SHORT_TON_T


# ------------------------------------------------------------- power and energy
def hp_to_kw(*, hp: float) -> float:
    """Mechanical horsepower (550 ft·lbf/s) to kW.

    Examples:
        >>> round(hp_to_kw(hp=1000), 2)
        745.7
    """
    return non_negative(hp, "hp") * HP_KW


def kw_to_hp(*, power_kw: float) -> float:
    """kW to mechanical horsepower."""
    return non_negative(power_kw, "power_kw") / HP_KW


def kwh_per_short_ton_to_kwht(*, kwh_per_short_ton: float) -> float:
    """Specific energy from kWh per short ton to kWh per metric tonne.

    Bond work indices published in kWh/short ton are converted with this factor
    (1 kWh/st = 1.102 kWh/t).

    Examples:
        >>> round(kwh_per_short_ton_to_kwht(kwh_per_short_ton=12), 3)
        13.228
    """
    return non_negative(kwh_per_short_ton, "kwh_per_short_ton") / SHORT_TON_T


def kwht_to_kwh_per_short_ton(*, specific_energy_kwht: float) -> float:
    """Specific energy from kWh per metric tonne to kWh per short ton."""
    return non_negative(specific_energy_kwht, "specific_energy_kwht") * SHORT_TON_T


# ------------------------------------------------------------------ v0.1 slurry API
def solids_to_density(specific_gravity: float, percent_solids: float) -> float:
    """Convert weight percent solids to slurry density (v0.1 API).

    Thin wrapper over :func:`metalurgia.core.pulp.pulp_density_tm3`, kept for v0.1
    callers (decision 007, section 9). New code should use the core function or
    ``Stream.pulp_density_tm3``.

    Args:
        specific_gravity: Specific gravity of the ore.
        percent_solids: Weight percent solids (w/w).

    Returns:
        Slurry density (ton/m³).

    Raises:
        ValueError: If ``specific_gravity`` <= 0 or ``percent_solids`` is outside [0, 100].

    Examples:
        A slurry at 50 % solids (w/w) of an ore with specific gravity 2.7:

        >>> round(solids_to_density(2.7, 50.0), 4)
        1.4595
    """
    if finite_float(specific_gravity, "specific_gravity") <= 0:
        raise ValueError(f"specific_gravity must be > 0, got {specific_gravity}")
    pct = finite_float(percent_solids, "percent_solids")
    if not 0 <= pct <= 100:
        raise ValueError(f"percent_solids must be in [0, 100], got {percent_solids}")
    return _pulp.pulp_density_tm3(solids_pct=pct, solids_density_tm3=specific_gravity)


def density_to_solids(specific_gravity: float, pulp_density: float) -> float:
    """Convert slurry density to weight percent solids (v0.1 API).

    Thin wrapper over :func:`metalurgia.core.pulp.solids_pct_from_pulp_density`. Since
    0.2.0 a pulp density outside [1, ``specific_gravity``] is rejected: it would mean a
    percent solids outside [0, 100].

    Args:
        specific_gravity: Specific gravity of the ore, > 1.
        pulp_density: Slurry density (ton/m³), in [1, ``specific_gravity``].

    Returns:
        Weight percent solids (w/w).

    Raises:
        ValueError: If ``specific_gravity`` <= 1 or ``pulp_density`` is outside
            [1, ``specific_gravity``].

    Examples:
        A pulp weighing 1.5 t/m³ made of an ore with specific gravity 2.7:

        >>> round(density_to_solids(2.7, 1.5), 2)
        52.94
    """
    if finite_float(specific_gravity, "specific_gravity") <= 1:
        raise ValueError(f"specific_gravity must be > 1, got {specific_gravity}")
    density = finite_float(pulp_density, "pulp_density")
    if density <= 0:
        raise ValueError(f"pulp_density must be > 0, got {pulp_density}")
    try:
        return _pulp.solids_pct_from_pulp_density(
            pulp_density_tm3=density, solids_density_tm3=specific_gravity
        )
    except ValueError as exc:
        # Re-raise with the v0.1 argument name so the message names what the caller passed.
        raise ValueError(str(exc).replace("pulp_density_tm3", "pulp_density", 1)) from None


def mill_charge_level(free_height: float, diameter: float) -> float:
    """Calculate the mill charge level (v0.1 API, unchanged; ported in H3).

    Uses the empirical relationship between the free height and the
    effective mill diameter to estimate the percent fill level.

    Args:
        free_height: Free height inside the mill (m).
        diameter: Effective mill diameter (m).

    Returns:
        Charge level (%).
    """
    if diameter <= 0:
        raise ValueError(f"diameter must be > 0, got {diameter}")
    if free_height < 0:
        raise ValueError(f"free_height must be >= 0, got {free_height}")
    if free_height > diameter:
        raise ValueError(f"free_height ({free_height}) cannot exceed diameter ({diameter})")
    # Bond's empirical formula (from his Allis-Chalmers work):
    # charge_level ≈ 113 - 126 * (H/D), where H is the free height
    # (empty space above the charge) and D is the internal mill diameter.
    # Reliable for charge levels above roughly 20% (AMIT 135, lesson 7).
    return (1.13 - 1.26 * (free_height / diameter)) * 100
