"""Shared functions for grinding circuits."""

from metalurgia._types import StreamBalance
from metalurgia.hydrocyclone import circulating_load  # noqa: F401


def compute_stream(
    ore_tph: float, solids_ww: float, specific_gravity: float
) -> StreamBalance:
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


def water_stream(water_m3h: float) -> StreamBalance:
    """Create a StreamBalance containing only water.

    Args:
        water_m3h: Water volumetric flow (m³/hr).

    Returns:
        StreamBalance with zero solids.
    """
    return StreamBalance(
        ore_tph=0.0,
        water_m3h=water_m3h,
        slurry_tph=water_m3h,
        slurry_m3h=water_m3h,
        density=1.0 if water_m3h > 0 else 0.0,
        solids_vv=0.0,
        solids_ww=0.0,
    )


def fresh_feed_stream(
    feed_tph: float, moisture: float, specific_gravity: float
) -> StreamBalance:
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
