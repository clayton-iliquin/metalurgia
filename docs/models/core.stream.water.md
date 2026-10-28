---
model_id: core.stream.water
name: Water addition and removal (dilution to a target percent solids)
family: core
maturity: N0
sources: [MC3]
oracles: [MC3-Diluter]
---

# Water addition and removal

## Purpose

Adds or removes water without touching the solids: dilution water to a cyclone feed
sump, a thickener or filter taken as a dewatering step, a target percent solids.
Implementation: `Stream.add_water(water_m3h=)`, `Stream.with_water(water_m3h=)` and
`Stream.with_solids_pct(solids_pct=)`.

## Equations

With dry solids `M` (t/h) and water density 1 t/m³, the water for a target percent
solids `P` by weight is

`W = M · (100 / P − 1)`,

and the dilution water is `W − W_feed` (negative: water removed). Solids, their size
distribution, density and assays are unchanged.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `M` | `total_solids_tph` | t/h | Dry solids |
| `W` | `water_m3h` | m³/h | Water |
| `P` | `solids_pct` | % | Target percent solids by weight, in (0, 100] |

## Parameters

None.

## Validity range

`solids_pct` must be in (0, 100] and the stream must carry solids; removing more water
than the stream carries is refused. Violations raise `ValueError` naming the argument.

## Differences from reference software

None found: `Utilities_Diluter.xlsx` (MC3) uses the same balance and agrees to 1e-6,
including negative dilution water (`MC3-Diluter-002`) and complete dewatering
(`MC3-Diluter-003`).

## Validation

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Adding water changes only water and is undone by removing it; the target percent solids is reached; scaling keeps intensive properties (hypothesis) | 1e-12 / 1e-9 | Pass |
| Reference | Definition-based (feed properties of a hand-computed stream) | 1e-12 | Pass |
| Oracle | `MC3-Diluter-001` (65 → 35 %), `-002` (65 → 70 %, water removed), `-003` (edge: 350 t/h to 100 % solids) | rel 1e-6 | Pass |
| Validity | Negative water beyond what the stream carries, `solids_pct` of 0, stream without solids | — | Pass |

Maturity **N0**: the N2 oracle requirement is met; no verified published worked
example yet (N1).

## References

- MC3: Moly-Cop Tools 3.0, `Utilities_Diluter.xlsx` (oracle only).
- Decision record `docs/decisions/007-diseno-stream.md`, section 5.
