"""Shared functions for grinding circuits."""

from metalurgia._types import StreamBalance
from metalurgia.hydrocyclone import _solids_circulating_load  # noqa: F401

# Tolerance for water balances: tiny negative values from floating-point
# subtraction are treated as zero; anything below is a real inconsistency.
_WATER_TOLERANCE_M3H = 1e-9


def validate_circuit_inputs(
    fresh_feed: float,
    moisture: float,
    specific_gravity: float,
    sol_discharge: float,
    feed_name: str = "fresh_feed",
) -> None:
    """Validate the inputs shared by all grinding circuit balances.

    The percent solids of the cyclone streams (overflow, underflow, feed)
    are validated separately by ``_solids_circulating_load``.

    Args:
        fresh_feed: Wet fresh feed (ton/hr).
        moisture: Feed moisture (%).
        specific_gravity: Specific gravity of the ore.
        sol_discharge: Percent solids in mill discharge (w/w).
        feed_name: Parameter name to use in error messages.

    Raises:
        ValueError: If any input is outside its physical range.
    """
    if fresh_feed <= 0:
        raise ValueError(f"{feed_name} must be > 0, got {fresh_feed}")
    if not (0 <= moisture < 100):
        raise ValueError(f"moisture must be in [0, 100), got {moisture}")
    if specific_gravity <= 0:
        raise ValueError(f"specific_gravity must be > 0, got {specific_gravity}")
    if not (0 < sol_discharge <= 100):
        raise ValueError(f"sol_discharge must be in (0, 100], got {sol_discharge}")


def compute_stream(ore_tph: float, solids_ww: float, specific_gravity: float) -> StreamBalance:
    """Compute the full balance of a stream from dry ore and percent solids.

    Args:
        ore_tph: Dry ore mass flow (ton/hr).
        solids_ww: Weight percent solids (w/w).
        specific_gravity: Specific gravity of the ore.

    Returns:
        StreamBalance with all volumetric and mass properties.
    """
    slurry_tph = ore_tph / solids_ww * 100
    water_m3h = slurry_tph - ore_tph
    slurry_m3h = ore_tph / specific_gravity + water_m3h
    density = slurry_tph / slurry_m3h if slurry_m3h != 0 else 0.0
    solids_vv = (ore_tph / specific_gravity) / slurry_m3h * 100 if slurry_m3h != 0 else 0.0

    return StreamBalance(
        ore_tph=ore_tph,
        water_m3h=water_m3h,
        slurry_tph=slurry_tph,
        slurry_m3h=slurry_m3h,
        density=density,
        solids_vv=solids_vv,
        solids_ww=solids_ww,
    )


def water_stream(water_m3h: float, label: str = "Water addition") -> StreamBalance:
    """Create a StreamBalance containing only water.

    Args:
        water_m3h: Water volumetric flow (m³/hr). Must be >= 0.
        label: Stream name used in the error message.

    Returns:
        StreamBalance with zero solids.

    Raises:
        ValueError: If the water addition is negative, which means the given
            percent solids are physically inconsistent (reaching the
            downstream percent solids would require *removing* water).
    """
    if water_m3h < -_WATER_TOLERANCE_M3H:
        raise ValueError(
            f"{label} would be negative ({water_m3h:.3f} m³/hr). The given "
            "percent solids are inconsistent: reaching the downstream percent "
            "solids would require removing water from the slurry. Check that "
            "each stream after a water addition point is more dilute (lower "
            "% solids) than the combined streams entering it."
        )
    water_m3h = max(water_m3h, 0.0)
    return StreamBalance(
        ore_tph=0.0,
        water_m3h=water_m3h,
        slurry_tph=water_m3h,
        slurry_m3h=water_m3h,
        density=1.0 if water_m3h > 0 else 0.0,
        solids_vv=0.0,
        solids_ww=0.0,
    )


def fresh_feed_stream(feed_tph: float, moisture: float, specific_gravity: float) -> StreamBalance:
    """Compute the fresh feed stream accounting for moisture.

    Args:
        feed_tph: Wet feed mass flow (ton/hr).
        moisture: Feed moisture (%).
        specific_gravity: Specific gravity of the ore.

    Returns:
        StreamBalance for the fresh feed stream.
    """
    ore_tph = feed_tph * (100 - moisture) / 100
    slurry_tph = feed_tph
    water_m3h = slurry_tph - ore_tph
    slurry_m3h = ore_tph / specific_gravity + water_m3h
    solids_ww = ore_tph / slurry_tph * 100
    density = slurry_tph / slurry_m3h if slurry_m3h != 0 else 0.0
    solids_vv = (ore_tph / specific_gravity) / slurry_m3h * 100 if slurry_m3h != 0 else 0.0

    return StreamBalance(
        ore_tph=ore_tph,
        water_m3h=water_m3h,
        slurry_tph=slurry_tph,
        slurry_m3h=slurry_m3h,
        density=density,
        solids_vv=solids_vv,
        solids_ww=solids_ww,
    )
