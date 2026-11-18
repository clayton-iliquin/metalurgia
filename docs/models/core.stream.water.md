---
model_id: core.stream.water
name: Water addition and removal (dilution to a target percent solids)
family: core
maturity: N2
sources: [WILLS2006, MC3]
expected_accuracy: []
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

`W = M * (100 / P − 1)`,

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

## Example

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> dry = Stream(size_series=SizeSeries(sizes_um=[1.0]), solids_tph=[500, 0], water_m3h=0,
...              solids_density_tm3=2.7)
>>> wet = dry.with_solids_pct(solids_pct=40)
>>> print(wet.water_m3h, round(wet.pulp_m3h, 1))
750.0 935.2
>>> print(round(wet.add_water(water_m3h=-250).solids_pct, 1))
50.0

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Adding water changes only water and is undone by removing it; the target percent solids is reached; scaling keeps intensive properties (hypothesis) | 1e-12 / 1e-9 | Pass |
| Reference | WILLS2006 Examples 3.3 (p. 53) and 3.7 (p. 68): water to bring dry solids to 40 % and 35 % solids, via `with_solids_pct` | half a unit of the printed digit | Pass |
| Oracle | `MC3-Diluter-001` (65 → 35 %), `-002` (65 → 70 %, water removed), `-003` (edge: 350 t/h to 100 % solids) | rel 1e-6 | Pass |
| Validity | Negative water beyond what the stream carries, `solids_pct` of 0, stream without solids | — | Pass |

Verification level **N2**: published examples reproduced (N1: WILLS2006 Examples 3.3 and 3.7) and
three Moly-Cop cases, one near the edge (N2).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- WILLS2006: Wills, B.A., Napier-Munn, T.J. (2006). *Wills' Mineral Processing
  Technology*, 7th ed. Examples 3.3 (p. 53) and 3.7 (p. 68). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Diluter.xlsx` (oracle only).
- Decision record `docs/decisions/007-diseno-stream.md`, section 5.
