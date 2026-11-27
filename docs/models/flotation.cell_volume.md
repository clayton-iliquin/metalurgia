---
model_id: flotation.cell_volume
name: Effective volume of a flotation bank
family: flotation
maturity: N1
sources: [WILLS2016, NAPIER2014]
expected_accuracy: []
oracles: []
---

# Effective volume of a flotation bank

## Purpose

The volume of pulp and air that the cells of a flotation bank must hold so that the
pulp stays a given residence time in the bank, from the throughput, the percent solids,
the solids density and the gas holdup. It sizes the cells of a bank: divided by the
number of cells it gives the effective volume of one cell, to compare with the cell
sizes on offer. The residence time comes from a target recovery (`flotation.bank`) or
from a laboratory test scaled to the plant. Implementation:
`metalurgia.calc.bank_volume_m3` returns a `CalcResult` (value, first-order sd,
derivatives, variance terms and validity report), the pattern of every calculation of
`metalurgia.calc`.

## Equations

Effective volume of the `N` cells of a bank (WILLS2016 Eq. 12.54, p. 324), in m³:

`N Veff = F T E P / 60` (1)

with the pulp expansion factor for the gas holdup `GH` (WILLS2016 p. 324)

`E = 100 / (100 − GH)` (2)

and the pulp volume per tonne of dry solids, in m³/t (WILLS2016 p. 324)

`P = 1 / ρs + 100 / Cw − 1` (3)

The effective volume excludes the impeller, the internal launders and the other
internals; WILLS2016 takes it equal to the total cell volume when it is not known
(p. 324). The function returns `N Veff`; the volume of one cell is that value divided
by `N`.

The standard deviation of (1) comes from first-order propagation of independent errors
in the arguments (NAPIER2014 Eq. 3.31, p. 95): `sd² = Σ (∂V/∂x)² sd_x²`, with
`∂V/∂F = T E P / 60`, `∂V/∂T = F E P / 60`, `∂V/∂GH = 100 F T P / (60 (100 − GH)²)`,
`∂V/∂Cw = −100 F T E / (60 Cw²)` and `∂V/∂ρs = −F T E / (60 ρs²)`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `F` | `throughput_tph` | t/h | Dry solids throughput of the bank |
| `T` | `residence_time_min` | min | Plant residence time of the bank |
| `GH` | `gas_holdup_pct` | % | Gas holdup: the volume of air in the aerated pulp |
| `Cw` | `solids_pct` | % | Percent solids of the bank feed |
| `ρs` | `solids_density_tm3` | t/m³ | Solids density |
| `N Veff` | `bank_volume_m3(...).value` | m³ | Effective volume of all the cells of the bank |
| `sd_x` | `sd_throughput_tph`, `sd_residence_time_min`, `sd_gas_holdup_pct`, `sd_solids_pct`, `sd_solids_density_tm3` | as `x` | Standard deviations (default 0) |

## Parameters

| Parameter | Typical range | How it is obtained (fitted / measured / default) |
|---|---|---|
| `T` | — | Laboratory flotation time times a scale-up factor (see below), or `flotation.bank` |
| `GH` | — | Measured; WILLS2016 takes 15 % when it is not known (p. 324); no default here |
| `F` | — | Design throughput; WILLS2016 divides a daily rate by 24 h at 100 % availability and multiplies by 100 / availability otherwise (Example 12.2, p. 324) |

Scale-up: WILLS2016 defines `T` as the laboratory flotation time times a scale-up factor
(p. 324), states that a common factor is 2.5 (p. 306) and applies 2.5 in Example 12.2
(p. 324). `bank_volume_m3` applies no factor: `T` is the plant residence time. Carrying
capacity and the gas dispersion of the cells, which WILLS2016 also names as factors in
sizing (p. 324), are not part of this entry.

## Validity range

No registered source gives a validity range, so none is declared: `validity` is always
empty and `warn` never emits a warning (it is accepted like in every calculation of
`metalurgia.calc`).

| Variable | Min | Max | Source |
|---|---|---|---|
| `F` | > 0 | — | Physical |
| `T` | > 0 | — | Physical |
| `GH` | 0 % | < 100 % | Physical |
| `Cw` | > 0 % | 100 % | Physical |
| `ρs` | > 0 | — | Physical |

A value outside these limits raises `ValueError`.

## Differences from reference software

None known: no oracle case of a registered reference software covers cell sizing, so
the entry has no oracle and stays at N1 (ROADMAP 5).

## Example

```pycon
>>> from metalurgia.calc import bank_volume_m3
>>> v = bank_volume_m3(throughput_tph=24000 / 24, residence_time_min=5 * 2.5,
...                    gas_holdup_pct=15, solids_pct=35, solids_density_tm3=3)
>>> v.quantity, round(v.value), round(v.value / 7), v.validity.ok
('bank_volume_m3', 537, 77, True)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives equal central finite differences; `sd²` equals the sum of the variance terms; `V` is proportional to `F` and to `T`; with no gas and solids of density 1 t/m³, `P` is `100 / Cw`; JSON round trip of `CalcResult` (hypothesis) | 1e-12 to 1e-6; derivatives 1e-5 relative | Pass |
| Reference | WILLS2016 Example 12.2 (p. 324): 24,000 t/d (1,000 t/h), 35 % solids, solids density 3 t/m³, 5 min of laboratory time times 2.5 (12.5 min) and 15 % gas holdup give `P` 2.19 m³/t and `N Veff` 537 m³; with seven cells, `Veff` 77 m³ (no warning) | half a unit of the last printed digit | Pass |
| Oracle | None (no reference software) | — | — |
| Validity | No range is declared and no warning is emitted; impossible inputs and a negative sd name the argument | — | Pass |

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: the scale-up factor 2.5 of the laboratory flotation time (p. 306);
  Eq. 12.54, its terms and Example 12.2 (p. 324).
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors).
