"""Hydrocyclone mass balance."""

import warnings

from metalurgia._types import HydrocycloneResult, StreamBalance


def circulating_load(sol_overflow: float, sol_underflow: float, sol_feed: float) -> float:
    """Calculate the circulating load using the solids dilution method.

    Deprecated: use :func:`metalurgia.balance.two_product_circulating_load` with
    ``quantity="percent_solids"``, which gives the same value with its sd and a cited
    source (decision record 024). This function emits a ``DeprecationWarning``.

    Args:
        sol_overflow: Percent solids in overflow (w/w).
        sol_underflow: Percent solids in underflow (w/w).
        sol_feed: Percent solids in feed (w/w).

    Returns:
        Circulating load (dimensionless ratio).
    """
    warnings.warn(
        "metalurgia.circulating_load is deprecated; use "
        "metalurgia.balance.two_product_circulating_load(feed=..., underflow=..., "
        "overflow=..., quantity='percent_solids'), which also gives the sd",
        DeprecationWarning,
        stacklevel=2,
    )
    return _solids_circulating_load(sol_overflow, sol_underflow, sol_feed)


def _solids_circulating_load(sol_overflow: float, sol_underflow: float, sol_feed: float) -> float:
    """The v0.1 circulating load from percent solids, used by the circuit balances."""
    streams = [
        ("sol_overflow", sol_overflow),
        ("sol_underflow", sol_underflow),
        ("sol_feed", sol_feed),
    ]
    for name, val in streams:
        if not (0 < val <= 100):
            raise ValueError(f"{name} must be in (0, 100], got {val}")
    if not (sol_overflow <= sol_feed < sol_underflow):
        raise ValueError(
            f"Expected sol_overflow <= sol_feed < sol_underflow, "
            f"got {sol_overflow} <= {sol_feed} < {sol_underflow}"
        )
    # Solids dilution method for circulating load:
    #   CC = (1/OF - 1/F) / (1/F - 1/UF)
    # where OF, F, UF are % solids in overflow, feed, and underflow.
    # CC expresses how many tons of material recirculate per ton of overflow product.
    return (1 / sol_overflow - 1 / sol_feed) / (1 / sol_feed - 1 / sol_underflow)


def _stream_balance(ore_tph: float, solids_ww: float, specific_gravity: float) -> StreamBalance:
    """Compute the full balance of a stream from dry ore and percent solids."""
    slurry_tph = ore_tph / solids_ww * 100
    water_m3h = slurry_tph - ore_tph
    slurry_m3h = ore_tph / specific_gravity + water_m3h
    density = slurry_tph / slurry_m3h
    solids_vv = (ore_tph / specific_gravity) / slurry_m3h * 100

    return StreamBalance(
        ore_tph=ore_tph,
        water_m3h=water_m3h,
        slurry_tph=slurry_tph,
        slurry_m3h=slurry_m3h,
        density=density,
        solids_vv=solids_vv,
        solids_ww=solids_ww,
    )


def hydrocyclone_balance(
    feed_tph: float,
    *,
    specific_gravity: float,
    sol_feed: float,
    sol_underflow: float,
    sol_overflow: float,
) -> HydrocycloneResult:
    """Calculate the full mass balance of a hydrocyclone.

    All arguments except ``feed_tph`` are keyword-only: the percent-solids
    inputs are easy to transpose, and a swapped pair would produce a
    plausible-looking but wrong balance.

    Args:
        feed_tph: Dry ore in feed (ton/hr).
        specific_gravity: Specific gravity of the ore.
        sol_feed: Percent solids in feed (w/w).
        sol_underflow: Percent solids in underflow (w/w).
        sol_overflow: Percent solids in overflow (w/w).

    Returns:
        HydrocycloneResult with feed, overflow, and underflow balances.
    """
    if feed_tph <= 0:
        raise ValueError(f"feed_tph must be > 0, got {feed_tph}")
    if specific_gravity <= 0:
        raise ValueError(f"specific_gravity must be > 0, got {specific_gravity}")
    cc = _solids_circulating_load(sol_overflow, sol_underflow, sol_feed)

    # Split feed ore between overflow and underflow using CC:
    #   feed = OF + UF, and UF = OF * CC  →  OF = feed / (1 + CC)
    of_ore = feed_tph / (1 + cc)
    uf_ore = of_ore * cc

    overflow = _stream_balance(of_ore, sol_overflow, specific_gravity)
    underflow = _stream_balance(uf_ore, sol_underflow, specific_gravity)

    # Feed balance by summing OF + UF
    feed_ore = feed_tph
    feed_water = overflow.water_m3h + underflow.water_m3h
    feed_slurry_tph = overflow.slurry_tph + underflow.slurry_tph
    feed_slurry_m3h = overflow.slurry_m3h + underflow.slurry_m3h
    feed_density = feed_slurry_tph / feed_slurry_m3h
    feed_solids_vv = (feed_ore / specific_gravity) / feed_slurry_m3h * 100

    feed = StreamBalance(
        ore_tph=feed_ore,
        water_m3h=feed_water,
        slurry_tph=feed_slurry_tph,
        slurry_m3h=feed_slurry_m3h,
        density=feed_density,
        solids_vv=feed_solids_vv,
        solids_ww=sol_feed,
    )

    return HydrocycloneResult(
        feed=feed,
        overflow=overflow,
        underflow=underflow,
        circulating_load=cc,
    )
