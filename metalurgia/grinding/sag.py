"""Mass balance for D-SAG circuit (SAG mill + ball mill)."""

from metalurgia._types import GrindingCircuitResult, StreamBalance
from metalurgia.grinding.common import fresh_feed_stream, water_stream
from metalurgia.grinding.reverse import reverse_circuit_balance


def sag_circuit_balance(
    fresh_charge: float,
    moisture: float,
    specific_gravity: float,
    sag_solid_discharge: float,
    cc_pebbles: float,
    moisture_pebbles: float,
    sol_overflow: float,
    sol_underflow: float,
    sol_feed: float,
    sol_discharge: float,
) -> GrindingCircuitResult:
    """Calculate the mass balance of a D-SAG circuit.

    Circuit: SAG Mill -> Trommel -> Ball Mill -> Cyclone.
    Pebbles (trommel oversize) recirculate to the SAG.

    Args:
        fresh_charge: Fresh feed to the SAG (ton/hr wet).
        moisture: Feed moisture (%).
        specific_gravity: Specific gravity of the ore.
        sag_solid_discharge: Percent solids in SAG discharge (w/w).
        cc_pebbles: Pebbles circulating load (% of dry fresh feed).
        moisture_pebbles: Pebbles moisture (%).
        sol_overflow: Percent solids in cyclone overflow (w/w).
        sol_underflow: Percent solids in cyclone underflow (w/w).
        sol_feed: Percent solids in cyclone feed (w/w).
        sol_discharge: Percent solids in ball mill discharge (w/w).

    Returns:
        GrindingCircuitResult with 12 streams and cyclone circulating load.
    """
    sg = specific_gravity

    # D-SAG circuit flow:
    #   Fresh Feed + Pebbles → SAG Mill → Trommel screen
    #        ↑                              ↓ oversize    ↓ undersize
    #        └──────── Pebbles ─────────────┘             ↓
    #                                    Ball Mill (reverse circuit) → Cyclone → Product

    ff = fresh_feed_stream(fresh_charge, moisture, sg)

    # The ball mill section operates as a reverse circuit (see reverse.py).
    # It receives the trommel undersize (fines) as its fresh feed.
    ball_mill = reverse_circuit_balance(
        fresh_charge, moisture, sg, sol_overflow, sol_underflow, sol_feed, sol_discharge
    )

    # Pebbles: oversize rocks from the trommel screen that return to the SAG.
    # Their mass is a % of fresh feed dry ore (cc_pebbles).
    pebbles_ore = ff.ore_tph * cc_pebbles / 100
    pebbles_water = pebbles_ore * moisture_pebbles / (100 - moisture_pebbles)
    pebbles_slurry = pebbles_ore + pebbles_water
    pebbles_vol = pebbles_ore / sg + pebbles_water
    pebbles_ww = 100 - moisture_pebbles
    pebbles_density = pebbles_slurry / pebbles_vol if pebbles_vol != 0 else 0.0
    pebbles_vv = (pebbles_ore / sg) / pebbles_vol * 100 if pebbles_vol != 0 else 0.0

    over_trommel = StreamBalance(
        ore_tph=pebbles_ore,
        water_m3h=pebbles_water,
        slurry_tph=pebbles_slurry,
        slurry_m3h=pebbles_vol,
        density=pebbles_density,
        solids_vv=pebbles_vv,
        solids_ww=pebbles_ww,
    )

    # SAG discharge: total ore = fresh feed + recirculated pebbles
    sag_ore = pebbles_ore + ff.ore_tph
    sag_slurry = sag_ore / sag_solid_discharge * 100
    sag_water = sag_slurry - sag_ore
    sag_vol = sag_ore / sg + sag_water
    sag_density = sag_slurry / sag_vol if sag_vol != 0 else 0.0
    sag_vv = (sag_ore / sg) / sag_vol * 100 if sag_vol != 0 else 0.0

    sag_discharge = StreamBalance(
        ore_tph=sag_ore,
        water_m3h=sag_water,
        slurry_tph=sag_slurry,
        slurry_m3h=sag_vol,
        density=sag_density,
        solids_vv=sag_vv,
        solids_ww=sag_solid_discharge,
    )

    # Under trommel: fine material that passes through the screen to the ball mill.
    # Ore mass = SAG discharge ore - pebbles ore = fresh feed ore (mass conservation).
    ut_ore = ff.ore_tph
    ut_water = sag_water - pebbles_water
    ut_slurry = ut_water + ut_ore
    ut_vol = ut_ore / sg + ut_water
    ut_ww = ut_ore / ut_slurry * 100 if ut_slurry != 0 else 0.0
    ut_density = ut_slurry / ut_vol if ut_vol != 0 else 0.0
    ut_vv = (ut_ore / sg) / ut_vol * 100 if ut_vol != 0 else 0.0

    under_trommel = StreamBalance(
        ore_tph=ut_ore,
        water_m3h=ut_water,
        slurry_tph=ut_slurry,
        slurry_m3h=ut_vol,
        density=ut_density,
        solids_vv=ut_vv,
        solids_ww=ut_ww,
    )

    # Water to SAG
    water_to_sag_vol = sag_vol - (ff.slurry_m3h + over_trommel.slurry_m3h)
    water_to_sag = water_stream(water_to_sag_vol)

    # Build result with all streams
    streams = {
        "Fresh Feed": ff,
        "Water to SAG": water_to_sag,
        "SAG Disch.": sag_discharge,
        "Over Trommel": over_trommel,
        "Under Trommel": under_trommel,
    }

    # Add ball mill streams
    for name, stream in ball_mill.streams.items():
        if name != "Fresh Feed":
            streams[name] = stream

    return GrindingCircuitResult(
        streams=streams,
        circulating_load=ball_mill.circulating_load,
    )
