---
model_id: comminution.bond
name: Bond energy, power and operating work index
family: comminution
maturity: N2
sources: [WILLS2016, KING2001, NAPIER1996, NAPIER2014, MC3]
expected_accuracy: []
oracles: [MC3-Bond-OpWI, MC3-Bond-Sizing, MC3-Bond-Throughput]
---

# Bond energy, power and operating work index

## Purpose

Bond's third theory of comminution: the specific energy needed to grind an ore of known
work index from a feed size `F80` to a product size `P80`, and the power a throughput
needs at that energy (sizing a ball or rod mill, or checking that an installed mill has
enough power). Read in reverse on an operating circuit, the measured power and
throughput give the specific energy the circuit consumes, its operating work index and
its efficiency ratio against the laboratory work index (the circuit uses more energy
than Bond's equation predicts when the ratio is below 1).
Implementation: `metalurgia.calc.bond_specific_energy`, `bond_power_kw`,
`specific_energy_kwht`, `operating_work_index` and `work_index_efficiency_ratio`. Each
returns a `CalcResult` (value, first-order sd, derivatives, variance terms and
validity report), the pattern of every function of `metalurgia.calc`.

## Equations

Specific energy from `F80` to `P80` (WILLS2016 Eq. 5.4, p. 112; KING2001 Eq. 5.167,
p. 202, with the work index defined by Eq. 5.166):

`W = 10 Wi (1/√P80 − 1/√F80)` (1)

Power that a throughput `T` needs (WILLS2016 Eq. 7.11 with every efficiency factor equal
to 1, and Ex. 7.2, p. 163; KING2001 Eq. 5.174, p. 204):

`P = W T` (2)

Specific energy of an operating circuit, (2) solved for `W` (WILLS2016 Eq. 7.11):

`W = P / T` (3)

Operating work index, (1) solved for the work index with the measured `W` (WILLS2016
p. 119 and Ex. 5.2 (a)):

`Wio = W / (10 (1/√P80 − 1/√F80))` (4)

In (4), `W` is (3) with `P` the power at the mill pinion: the motor input power less the
electrical and mechanical losses up to the pinion shaft (WILLS2016 p. 119). The gross
power overstates `Wio` and understates the ratio (5).

Efficiency ratio of the circuit (WILLS2016 p. 119, `Wilab:Wio`, and Ex. 5.2 (c)):

`Wi / Wio` (5)

Optimum feed size of a ball mill grinding an ore of work index `Wi` (KING2001
Eq. 5.171, p. 204, printed in mm):

`F0 = 4000 √(14.3 / Wi)` µm (6)

The standard deviation of every result comes from first-order propagation of
independent errors in the arguments (NAPIER2014 Eq. 3.31, p. 95):
`sd² = Σ (∂value/∂x)² sd_x²`, with the derivatives of (1) to (5) in closed form, for
example `∂W/∂F80 = 5 Wi F80^−1.5` and `∂W/∂P80 = −5 Wi P80^−1.5`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `Wi` | `work_index_kwht` | kWh/t (metric tonne) | Bond work index (laboratory or design) |
| `F80` | `f80_um` | µm | 80 % passing size of the feed |
| `P80` | `p80_um` | µm | 80 % passing size of the product |
| `T` | `throughput_tph` | t/h | Dry solids throughput |
| `P` | `power_kw` | kW | Power drawn; at the mill pinion for `operating_work_index` (4). `specific_energy_kwht` takes any basis (net at the pinion, or gross) |
| `Wio` | `operating_work_index_kwht`; `operating_work_index(...).value` | kWh/t | Operating work index |
| `W` | `bond_specific_energy(...).value`, `specific_energy_kwht(...).value` | kWh/t | Specific energy |
| `F0` | — | µm | Optimum feed size of a ball mill, (6) |
| `sd_x` | `sd_work_index_kwht`, `sd_f80_um`, `sd_p80_um`, `sd_throughput_tph`, `sd_power_kw`, `sd_operating_work_index_kwht` | as `x` | Standard deviations (default 0) |

## Parameters

None.

## Validity range

The ranges are declared on three variables, two of them derived from the arguments:

- `p80_um`: the product size `P80`.
- `reduction_ratio`: `F80 / P80` (the `Rr` of KING2001 Eqs 5.172–5.173).
- `f80_to_optimum_ratio`: `F80 / F0`, with `F0` from (6) at `Wi`; for
  `operating_work_index` at the computed `Wio`.

| Variable | Min | Max | Source |
|---|---|---|---|
| `p80_um` | 75 µm | — | NAPIER1996 p. 61 (efficiency factor for fine grinding below 75 µm) |
| `reduction_ratio` | 3 | — | KING2001 Eq. 5.173, p. 204 (efficiency factor below a reduction ratio of 3) |
| `f80_to_optimum_ratio` | — | 1 | KING2001 Eqs 5.171–5.172, p. 204 (oversize feed factor) |
| `Wi`, `F80`, `P80`, `T`, `P`, `Wio` | > 0 | — | Physical; `P80 < F80` |

Bounds are inclusive. Outside a range the value is still computed with (1) to (5): the
result has one issue per range in `validity.issues` (kind `"range"`) and the function
emits one `ModelRangeWarning` that gathers them (none with `warn=False`). The efficiency
factors that correct Bond's equation outside these conditions (KING2001 Eqs 5.168–5.173,
pp. 203–204; WILLS2016 p. 113 explains that the coarse-feed and fine-grinding factors
cover conditions outside most of Bond's calibration data) are not applied. A physically
impossible input (a size, throughput, power or work index that is not positive, or
`P80 >= F80`) raises `ValueError`. `specific_energy_kwht` and
`work_index_efficiency_ratio` have no declared range: their report is always empty.

`F0` is the optimum feed of a ball mill. A rod mill, a crusher or a whole AG/SAG circuit
(WILLS2016 Ex. 5.2: `F80` 165 mm) has a feed far above it and gets the warning: the
equation is then used beyond the ball-mill conditions the range describes.

## Differences from reference software

None in the values. The Moly-Cop `Bond_s Law` workbooks use (1) with the same constant
and metric tonnes, apply no efficiency factor and check no range (the `Bond_Mill Sizing`
base case has `F80/F0` = 1.44, which the library reports and warns). `Bond_Mill
Throughput` divides the gross power of the mill (net power plus losses) by `W` to get
the throughput; the library takes the power on whichever basis the user gives.

## Example

```pycon
>>> from metalurgia.calc import (bond_power_kw, operating_work_index,
...                              work_index_efficiency_ratio)
>>> p = bond_power_kw(work_index_kwht=10.5, f80_um=600, p80_um=110,
...                   throughput_tph=150, sd_work_index_kwht=0.5)
>>> round(p.value), round(p.sd), p.validity.ok
(859, 41, True)
>>> wio = operating_work_index(power_kw=14.6, throughput_tph=1.0,
...                            f80_um=165_000, p80_um=125, warn=False)
>>> round(wio.value, 1), [issue.variable for issue in wio.validity.issues]
(16.8, ['f80_to_optimum_ratio'])
>>> ratio = work_index_efficiency_ratio(work_index_kwht=14.0,
...                                     operating_work_index_kwht=16.8)
>>> round(ratio.value, 2)
0.83

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives of the five functions equal central finite differences; `sd²` equals the sum of the variance terms; `P = W T` with the same report; `operating_work_index` inverts `bond_specific_energy`; JSON round trip of `CalcResult` (hypothesis) | 1e-9 to 1e-12; derivatives 1e-5 relative | Pass |
| Reference | WILLS2016 Ex. 7.2 (p. 163): `W` 5.72 kWh/t and `P` 859 kW, inside every range (no warning). WILLS2016 Ex. 5.2 (p. 119): (a) `Wio` 16.8 kWh/t with a range warning (`F80/F0` = 44.7), not an error; (b) rod 4.1, ball 8.1, total 12.2 kWh/t; (c) combined work index 14.0 kWh/t and ratio 0.83 from the printed 14.0 and 16.8 (0.836 unrounded) | half a unit of the last printed digit | Pass |
| Oracle | `MC3-Bond-OpWI-001` (base case), `-002` (edge: `P80` 75 µm), `-003` (edge: reduction ratio 3): specific energy and operating work index from power, throughput, `F80` and `P80`. `MC3-Bond-Sizing-001` (base case, `F80/F0` = 1.44, reported) and `-002` (near the edge: `F80/F0` = 0.997): specific energy and power for a throughput. `MC3-Bond-Throughput-001` (base case): the power and specific energy of the throughput the workbook gives | rel 1e-9 | Pass |
| Validity | The declared ranges; one warning gathers every issue and points at the caller; `warn=False` keeps the same report; inclusive bounds; impossible inputs and negative sd name the argument; `CalcResult.from_dict` checks | — | Pass |
| v0.1 | The five v0.1 functions give the same values as their replacements (hypothesis) and emit a `DeprecationWarning` naming them | 1e-12 | Pass |

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the five v0.1 functions this entry replaces
(module `comminution`). They were added in version 0.1 with the GMG guideline
*Determining the Bond Efficiency of Industrial Grinding Circuits* (rev. 2021) as their
source, a guideline not registered in `docs/references.md`; their legacy tests use its
worked examples. The equations are confirmed by registered sources:

- `metalurgia.bond_specific_energy(work_index, f80, p80)`: Eq. (1) (WILLS2016 Eq. 5.4;
  KING2001 Eq. 5.167). Replaced by `bond_specific_energy`.
- `metalurgia.bond_mill_power(work_index, f80, p80, throughput_tph)`: Eq. (2).
  Replaced by `bond_power_kw`.
- `metalurgia.specific_energy_from_power(power_kw, throughput_tph)`: Eq. (3) (GMG
  eq. 1). Replaced by `specific_energy_kwht`.
- `metalurgia.operating_work_index(power_kw, throughput_tph, f80, p80)`: Eq. (4) (GMG
  eq. 2; WILLS2016 p. 119). Replaced by `operating_work_index`.
- `metalurgia.wi_efficiency_ratio(wi_standard, wi_operating)`: Eq. (5) (GMG eq. 4;
  WILLS2016 p. 119). Replaced by `work_index_efficiency_ratio`.

They give the same values, with no sd and no validity report. The v0.1
`bond_ball_mill_work_index` is replaced by the entry `comminution.bond_test`, whose card
audits it with `bond_rod_mill_work_index`. The other v0.1 functions of the module
(`bond_rod_mill_work_index`, `mill_critical_speed` and the mill power per tonne of
media) are not deprecated.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Eq. 5.4 (p. 112); efficiency factors for coarse feed and fine grinding
  (p. 113); operating work index and `Wilab:Wio` (p. 119); Ex. 5.2 (p. 119); Eq. 7.11
  and Ex. 7.2 (p. 163).
- `KING2001`: Eqs 5.165–5.167 (p. 202); Eqs 5.168–5.170 (p. 203); Eqs 5.171–5.174
  (p. 204).
- `NAPIER1996`: p. 61 (efficiency factor for fine grinding below a `P80` of 75 µm).
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors).
- `MC3`: `Bond_s Law/Bond_Op. Work Index.xlsx`, `Bond_Mill Sizing.xlsx` and
  `Bond_Mill Throughput.xlsx` (oracle only).
