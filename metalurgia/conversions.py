"""Slurry property conversions and mill geometry calculations."""


def solids_to_density(specific_gravity: float, percent_solids: float) -> float:
    """Convert weight percent solids to slurry density.

    Args:
        specific_gravity: Specific gravity of the ore.
        percent_solids: Weight percent solids (w/w).

    Returns:
        Slurry density (ton/m³).

    Examples:
        A slurry at 50 % solids (w/w) of an ore with specific gravity 2.7:

        >>> round(solids_to_density(2.7, 50.0), 4)
        1.4595
    """
    if specific_gravity <= 0:
        raise ValueError(f"specific_gravity must be > 0, got {specific_gravity}")
    if not (0 <= percent_solids <= 100):
        raise ValueError(f"percent_solids must be in [0, 100], got {percent_solids}")
    # Weighted-harmonic-mean formula for slurry density:
    # 1/density = (fraction_solids / SG_ore) + (fraction_water / SG_water)
    # where SG_water = 1 ton/m³, so: 1/density = f/SG + (1-f)
    fraction = percent_solids / 100
    return 1 / (fraction / specific_gravity + 1 - fraction)


def density_to_solids(specific_gravity: float, pulp_density: float) -> float:
    """Convert slurry density to weight percent solids.

    Args:
        specific_gravity: Specific gravity of the ore.
        pulp_density: Slurry density (ton/m³).

    Returns:
        Weight percent solids (w/w).

    Examples:
        A pulp weighing 1.5 t/m³ made of an ore with specific gravity 2.7:

        >>> round(density_to_solids(2.7, 1.5), 2)
        52.94
    """
    if specific_gravity <= 1:
        raise ValueError(f"specific_gravity must be > 1, got {specific_gravity}")
    if pulp_density <= 0:
        raise ValueError(f"pulp_density must be > 0, got {pulp_density}")
    # Inverse of solids_to_density: solve for fraction from
    # 1/density = f/SG + (1-f), rearranged to:
    # f = (1/density - 1) / (1/SG - 1)
    return ((1 / pulp_density) - 1) / ((1 / specific_gravity) - 1) * 100


def mill_charge_level(free_height: float, diameter: float) -> float:
    """Calculate the mill charge level.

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
        raise ValueError(
            f"free_height ({free_height}) cannot exceed diameter ({diameter})"
        )
    # Bond's empirical formula (from his Allis-Chalmers work):
    # charge_level ≈ 113 - 126 * (H/D), where H is the free height
    # (empty space above the charge) and D is the internal mill diameter.
    # Reliable for charge levels above roughly 20% (AMIT 135, lesson 7).
    return (1.13 - 1.26 * (free_height / diameter)) * 100
