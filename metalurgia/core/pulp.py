"""Pulp (slurry) properties: pulp density, solids by weight and by volume, g/L.

A pulp is dry solids of density ``ρs`` (t/m³) mixed with water of density 1 t/m³.
With ``w`` the mass fraction of solids, the pulp density follows from adding the
volumes of solids and water per tonne of pulp:

    1 / ρp = w / ρs + (1 - w) / ρw                                         (1)

and the volume fraction of solids is ``φ = (w / ρs) · ρp``. The solids concentration
(mass of solids per volume of pulp) is ``ρp · w`` in t/m³, i.e. ``1000 · ρp · w`` in
g/L. Every relation here is one of these definitions rearranged; ``Stream`` uses them
for its derived properties (decision 007, section 8).

All functions take keyword-only arguments and raise :class:`ValueError` naming the
argument when an input is physically impossible.

References:
    WILLS2006, chapter 3, Eqs 3.6-3.11 (pp. 52-53): percent solids from pulp density,
    pulp density from percent solids, dilution ratio. Model card
    ``docs/models/core.pulp.md``. Validity: 0-100 % solids, pulp density in
    [1, solids density].
"""

from __future__ import annotations

from metalurgia.core._validation import finite_float, in_closed_range, positive

__all__ = [
    "WATER_DENSITY_TM3",
    "dilution_ratio",
    "pulp_density_tm3",
    "solids_concentration_gpl",
    "solids_pct_from_concentration_gpl",
    "solids_pct_from_pulp_density",
    "solids_pct_from_vol_pct",
    "solids_vol_pct",
]

#: Density of the process water, t/m³ (= g/cm³). Fixed by convention (ROADMAP 3.1).
WATER_DENSITY_TM3 = 1.0

# Relative slack when checking a measured value against a physical bound, so that a
# value computed from the bound itself (e.g. the density of a 100 % solids "pulp") is
# not rejected for a rounding error in the last digit.
_BOUND_SLACK = 1e-12


def pulp_density_tm3(*, solids_pct: float, solids_density_tm3: float) -> float:
    """Pulp density (t/m³) from percent solids by weight, equation (1).

    Args:
        solids_pct: Solids by weight, 0-100 %.
        solids_density_tm3: Density of the dry solids (t/m³), > 0.

    Returns:
        Pulp density in t/m³, between the densities of water and of the solids.

    Raises:
        ValueError: If ``solids_pct`` is outside [0, 100] or ``solids_density_tm3`` <= 0.

    Examples:
        >>> round(pulp_density_tm3(solids_pct=50, solids_density_tm3=2.7), 4)
        1.4595
    """
    w = in_closed_range(solids_pct, "solids_pct", 0.0, 100.0) / 100.0
    rho_s = positive(solids_density_tm3, "solids_density_tm3")
    return 1.0 / (w / rho_s + (1.0 - w) / WATER_DENSITY_TM3)


def solids_pct_from_pulp_density(*, pulp_density_tm3: float, solids_density_tm3: float) -> float:
    """Percent solids by weight from the pulp density (inverse of equation (1)).

    Args:
        pulp_density_tm3: Measured pulp density (t/m³). A pulp of water and solids
            cannot be lighter than water nor heavier than the solids, so it must lie in
            [1, ``solids_density_tm3``].
        solids_density_tm3: Density of the dry solids (t/m³), > 1 (with solids no denser
            than water the pulp density does not determine the solids content).

    Returns:
        Solids by weight, 0-100 %.

    Raises:
        ValueError: If ``solids_density_tm3`` <= 1 or ``pulp_density_tm3`` is outside
            [1, ``solids_density_tm3``].

    Examples:
        >>> round(solids_pct_from_pulp_density(pulp_density_tm3=1.5, solids_density_tm3=2.7), 2)
        52.94
    """
    rho_s = finite_float(solids_density_tm3, "solids_density_tm3")
    if rho_s <= WATER_DENSITY_TM3:
        raise ValueError(
            f"solids_density_tm3 must be > {WATER_DENSITY_TM3:g} (denser than water) to "
            f"infer percent solids from pulp density, got {solids_density_tm3!r}"
        )
    rho_p = finite_float(pulp_density_tm3, "pulp_density_tm3")
    low, high = WATER_DENSITY_TM3, rho_s
    if not low * (1 - _BOUND_SLACK) <= rho_p <= high * (1 + _BOUND_SLACK):
        raise ValueError(
            f"pulp_density_tm3 must be in [{low:g}, {high:g}] (between water and the dry "
            f"solids), got {pulp_density_tm3!r}"
        )
    w = (1.0 / rho_p - 1.0 / WATER_DENSITY_TM3) / (1.0 / rho_s - 1.0 / WATER_DENSITY_TM3)
    return min(100.0, max(0.0, 100.0 * w))


def dilution_ratio(*, solids_pct: float) -> float:
    """Dilution ratio: mass of water per unit mass of dry solids, ``(100 − P) / P``.

    Args:
        solids_pct: Solids by weight, in (0, 100].

    Raises:
        ValueError: If ``solids_pct`` is outside (0, 100].

    References:
        WILLS2006, chapter 3, Eq. 3.11 (p. 53).

    Examples:
        >>> round(dilution_ratio(solids_pct=30), 4)
        2.3333
    """
    pct = finite_float(solids_pct, "solids_pct")
    if not 0 < pct <= 100:
        raise ValueError(f"solids_pct must be in (0, 100], got {solids_pct!r}")
    return (100.0 - pct) / pct


def solids_vol_pct(*, solids_pct: float, solids_density_tm3: float) -> float:
    """Percent solids by volume from percent solids by weight.

    Examples:
        >>> round(solids_vol_pct(solids_pct=58.8235294117647, solids_density_tm3=2.8), 4)
        33.7838
    """
    w = in_closed_range(solids_pct, "solids_pct", 0.0, 100.0) / 100.0
    rho_s = positive(solids_density_tm3, "solids_density_tm3")
    solids_volume = w / rho_s
    return min(100.0, 100.0 * (solids_volume / (solids_volume + (1.0 - w) / WATER_DENSITY_TM3)))


def solids_pct_from_vol_pct(*, solids_vol_pct: float, solids_density_tm3: float) -> float:
    """Percent solids by weight from percent solids by volume.

    Examples:
        >>> round(solids_pct_from_vol_pct(solids_vol_pct=33.7837837838, solids_density_tm3=2.8), 4)
        58.8235
    """
    phi = in_closed_range(solids_vol_pct, "solids_vol_pct", 0.0, 100.0) / 100.0
    rho_s = positive(solids_density_tm3, "solids_density_tm3")
    solids_mass = phi * rho_s
    return min(100.0, 100.0 * (solids_mass / (solids_mass + (1.0 - phi) * WATER_DENSITY_TM3)))


def solids_concentration_gpl(*, solids_pct: float, solids_density_tm3: float) -> float:
    """Solids concentration (g of dry solids per litre of pulp) from percent solids.

    Examples:
        >>> round(solids_concentration_gpl(solids_pct=50, solids_density_tm3=2.7), 1)
        729.7
    """
    rho_p = pulp_density_tm3(solids_pct=solids_pct, solids_density_tm3=solids_density_tm3)
    return 1000.0 * rho_p * float(solids_pct) / 100.0


def solids_pct_from_concentration_gpl(
    *, solids_concentration_gpl: float, solids_density_tm3: float
) -> float:
    """Percent solids by weight from the solids concentration in g/L.

    Args:
        solids_concentration_gpl: Dry solids per litre of pulp (g/L), in
            [0, 1000 · ``solids_density_tm3``].
        solids_density_tm3: Density of the dry solids (t/m³), > 0.

    Examples:
        >>> round(solids_pct_from_concentration_gpl(
        ...     solids_concentration_gpl=729.7297, solids_density_tm3=2.7), 3)
        50.0
    """
    rho_s = positive(solids_density_tm3, "solids_density_tm3")
    gpl = finite_float(solids_concentration_gpl, "solids_concentration_gpl")
    high = 1000.0 * rho_s
    if not 0.0 <= gpl <= high * (1 + _BOUND_SLACK):
        raise ValueError(
            f"solids_concentration_gpl must be in [0, {high:g}] (dry solids per litre "
            f"cannot exceed the solids density), got {solids_concentration_gpl!r}"
        )
    c = min(gpl, high) / 1000.0
    # c = rho_p * w and 1/rho_p = w/rho_s + (1 - w)/rho_w
    #   =>  w = c / (rho_w + c * (1 - rho_w/rho_s))
    w = c / (WATER_DENSITY_TM3 + c * (1.0 - WATER_DENSITY_TM3 / rho_s))
    return min(100.0, max(0.0, 100.0 * w))
