"""Mass balance for reverse grinding circuit."""

from metalurgia._types import GrindingCircuitResult, StreamBalance
from metalurgia.grinding.common import (
    _solids_circulating_load,
    compute_stream,
    fresh_feed_stream,
    validate_circuit_inputs,
    water_stream,
)


def reverse_circuit_balance(
    fresh_feed: float,
    *,
    moisture: float,
    specific_gravity: float,
    sol_overflow: float,
    sol_underflow: float,
    sol_feed: float,
    sol_discharge: float,
) -> GrindingCircuitResult:
    """Calculate the mass balance of a reverse grinding circuit.

    In a reverse circuit, fresh feed goes to the cyclone and the underflow
    feeds the mill (the mill receives only recirculated material).

    All arguments except ``fresh_feed`` are keyword-only: the percent-solids
    inputs are easy to transpose, and a swapped pair would produce a
    plausible-looking but wrong balance.

    Args:
        fresh_feed: Fresh feed (ton/hr wet).
        moisture: Feed moisture (%).
        specific_gravity: Specific gravity of the ore.
        sol_overflow: Percent solids in cyclone overflow (w/w).
        sol_underflow: Percent solids in cyclone underflow (w/w).
        sol_feed: Percent solids in cyclone feed (w/w).
        sol_discharge: Percent solids in mill discharge (w/w).

    Returns:
        GrindingCircuitResult with 8 streams and circulating load.

    Raises:
        ValueError: If an input is outside its physical range, or if the
            percent solids are inconsistent (would require a negative
            water addition).
    """
    validate_circuit_inputs(fresh_feed, moisture, specific_gravity, sol_discharge)
    sg = specific_gravity

    # Reverse circuit flow: Fresh Feed → Cyclone → product (overflow)
    #                                       ↑         ↓ underflow
    #                                       └── Mill ←┘
    # Key difference from direct: fresh feed enters the cyclone, NOT the mill.

    # Fresh feed
    ff = fresh_feed_stream(fresh_feed, moisture, sg)

    # At steady state, all fresh feed ore exits as cyclone overflow
    overflow = compute_stream(ff.ore_tph, sol_overflow, sg)

    cc = _solids_circulating_load(sol_overflow, sol_underflow, sol_feed)

    # Cyclone underflow: coarse material sent to the mill
    uf_ore = overflow.ore_tph * cc
    underflow = compute_stream(uf_ore, sol_underflow, sg)

    # In reverse circuit: mill feed = underflow only (no fresh feed enters the mill)
    mill_feed = StreamBalance(
        ore_tph=underflow.ore_tph,
        water_m3h=underflow.water_m3h,
        slurry_tph=underflow.slurry_tph,
        slurry_m3h=underflow.slurry_m3h,
        density=underflow.density,
        solids_vv=underflow.solids_vv,
        solids_ww=underflow.solids_ww,
    )

    # Mill discharge
    discharge = compute_stream(mill_feed.ore_tph, sol_discharge, sg)

    # Cyclone feed = overflow + underflow (in flow)
    cyc_feed_ore = underflow.ore_tph + overflow.ore_tph
    cyc_feed_water = underflow.water_m3h + overflow.water_m3h
    cyc_feed_slurry = underflow.slurry_tph + overflow.slurry_tph
    cyc_feed_vol = underflow.slurry_m3h + overflow.slurry_m3h
    cyc_feed_density = cyc_feed_slurry / cyc_feed_vol if cyc_feed_vol != 0 else 0.0
    cyc_feed_vv = (cyc_feed_ore / sg) / cyc_feed_vol * 100 if cyc_feed_vol != 0 else 0.0

    cyclone_feed = StreamBalance(
        ore_tph=cyc_feed_ore,
        water_m3h=cyc_feed_water,
        slurry_tph=cyc_feed_slurry,
        slurry_m3h=cyc_feed_vol,
        density=cyc_feed_density,
        solids_vv=cyc_feed_vv,
        solids_ww=sol_feed,
    )

    # Water to mill
    water_to_mill = water_stream(discharge.water_m3h - mill_feed.water_m3h, "Water to Mill")

    # Water to discharge
    water_to_discharge = water_stream(
        overflow.water_m3h - ff.water_m3h - (discharge.water_m3h - mill_feed.water_m3h),
        "Water to Discharge",
    )

    streams = {
        "Fresh Feed": ff,
        "Mill Feed": mill_feed,
        "Water to Mill": water_to_mill,
        "Mill Discharge": discharge,
        "Water to Discharge": water_to_discharge,
        "Cyclone Feed": cyclone_feed,
        "Cyclone Underflow": underflow,
        "Cyclone Overflow": overflow,
    }

    return GrindingCircuitResult(streams=streams, circulating_load=cc)
