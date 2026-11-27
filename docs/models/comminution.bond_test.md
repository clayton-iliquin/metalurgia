---
model_id: comminution.bond_test
name: Bond laboratory work index test (ball mill)
family: comminution
maturity: N1
sources: [NAPIER1996, WILLS2016, NAPIER2014]
expected_accuracy: []
oracles: []
---

# Bond laboratory work index test (ball mill)

## Purpose

The ball mill work index of an ore from Bond's standard grindability test: a dry
locked-cycle test in the standard Bond laboratory ball mill, with a 250 % circulating load,
repeated until the net grams of undersize of the closing screen produced per mill
revolution stop changing. The work index it gives is the `Wi` of Bond's equation
(entry `comminution.bond`), the energy reference of a 2.44 m wet overflow ball mill in
closed circuit (NAPIER1996 p. 61), and the input for sizing a ball mill or for the
efficiency ratio of an operating circuit.
Implementation: `metalurgia.calc.bond_ball_mill_work_index`. It returns a `CalcResult`
(value, first-order sd, derivatives, variance terms and validity report), the pattern of
every function of `metalurgia.calc`.

## Equations

Ball mill work index, in kWh per metric tonne (NAPIER1996 Eq. 4.6, p. 61; p. 59 states
that the work indices of the monograph are per metric tonne):

`Wi = 49.1 / (P1^0.23 Gbp^0.82 (10/√P80 − 10/√F80))` (1)

The ball mill grindability `Gbp` is the mean of the net grams of undersize per
revolution of the last three grinding periods, once they have reached equilibrium
(NAPIER1996 p. 61). The same work index per short ton is `Wi / 1.1023` (NAPIER1996
Table 4.1, p. 62, prints both).

The standard deviation comes from first-order propagation of independent errors in
`Gbp`, `F80` and `P80` (NAPIER2014 Eq. 3.31, p. 95): `sd² = Σ (∂Wi/∂x)² sd_x²`, with
`∂Wi/∂Gbp = −0.82 Wi / Gbp`, `∂Wi/∂F80 = −5 Wi F80^−1.5 / S` and
`∂Wi/∂P80 = 5 Wi P80^−1.5 / S`, where `S = 10/√P80 − 10/√F80`. The closing screen
aperture is nominal and takes no sd.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `P1` | `closing_screen_um` | µm | Aperture of the closing screen of the test |
| `Gbp` | `grams_per_revolution` | g/rev | Ball mill grindability: net grams of undersize per revolution at equilibrium |
| `F80` | `f80_um` | µm | 80 % passing size of the test feed |
| `P80` | `p80_um` | µm | 80 % passing size of the test product (the undersize of `P1`) |
| `Wi` | `bond_ball_mill_work_index(...).value` | kWh/t (metric tonne) | Ball mill work index |
| `sd_x` | `sd_grams_per_revolution`, `sd_f80_um`, `sd_p80_um` | as `x` | Standard deviations (default 0) |

## Parameters

None: the constant 49.1 and the exponents 0.23 and 0.82 are printed in (1).

## Validity range

The ranges are the conditions of the standard test.

| Variable | Min | Max | Source |
|---|---|---|---|
| `closing_screen_um` | 45 µm | — | WILLS2016 p. 113 (closing screens from 325 to 100 mesh, 45 to 150 µm); NAPIER1996 p. 61 (typical `P80` of closing sieves from 150 down to 45 µm) |
| `closing_screen_um` | — | 600 µm | NAPIER1996 p. 60 (the test is run at sieve sizes below 600 µm) |
| `f80_um` | — | 3350 µm | NAPIER1996 p. 60 (standard feed crushed to pass 3.35 mm; WILLS2016 p. 113 gives 3.36 mm, 6 mesh) |
| `P1`, `Gbp`, `F80`, `P80` | > 0 | — | Physical; `P80 < F80` and `P80 < P1` |

Bounds are inclusive. Outside a range the value is still computed with (1): the result
has one issue per range in `validity.issues` (kind `"range"`) and the function emits one
`ModelRangeWarning` that gathers them (none with `warn=False`). A finer feed than the
standard one is allowed (NAPIER1996 p. 60) and has no lower bound. A physically
impossible input (an aperture, grindability or size that is not positive, `P80 >= F80`,
or `P80 >= P1`, since the product of the test is the undersize of the closing screen)
raises `ValueError`.

## Differences from reference software

None known: no registered reference software computes the laboratory test (the Moly-Cop
tools have no Bond test sheet), so the entry has no oracle and stays at N1.

## Example

```pycon
>>> from metalurgia.calc import bond_ball_mill_work_index
>>> wi = bond_ball_mill_work_index(closing_screen_um=75, grams_per_revolution=1.22,
...                                f80_um=2540, p80_um=57, sd_grams_per_revolution=0.02)
>>> round(wi.value, 1), round(wi.value / 1.1023, 1), round(wi.sd, 2), wi.validity.ok
(13.7, 12.4, 0.18, True)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives equal central finite differences; `sd²` equals the sum of the variance terms; `Wi` scales as `Gbp^−0.82`; JSON round trip of `CalcResult` (hypothesis) | 1e-9 to 1e-12; derivatives 1e-5 relative | Pass |
| Reference | NAPIER1996 Table 4.1 (p. 62): closing sieve 75 µm, `F80` 2540 µm, `P80` 57 µm, `Gbp` 1.22 g/rev give 13.7 kWh/t and 12.4 kWh per short ton, inside every range (no warning). The mean of the last three periods of the table (1.172, 1.235, 1.259) gives the printed 1.22 and the same work index | half a unit of the last printed digit | Pass |
| Oracle | None (no reference software) | — | — |
| Validity | The declared ranges and their sources; one warning gathers every issue and points at the caller; `warn=False` keeps the same report; inclusive bounds; impossible inputs and negative sd name the argument | — | Pass |
| v0.1 | The v0.1 function differs only by its constant (49.05 against 49.1, 0.1 %) and emits a `DeprecationWarning` naming the replacement (hypothesis) | 1e-12 on the ratio | Pass |

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the Bond test functions of the v0.1 module
`comminution`. They were added in version 0.1 with the GMG guideline *Determining the
Bond Efficiency of Industrial Grinding Circuits* (rev. 2021) as their source, a
guideline not registered in `docs/references.md`; their legacy tests use the test
reports of its annexes.

- `metalurgia.bond_ball_mill_work_index(p100, gpr, f80, p80)`: Eq. (1) with the constant
  `1.1023 × 44.5 = 49.05` (the short-ton constant converted to metric tonnes, GMG
  eq. 13), where NAPIER1996 Eq. 4.6 prints 49.1. Its values are 0.1 % below those of
  the replacement, with no sd and no validity report. Replaced by
  `bond_ball_mill_work_index`; it keeps its own constant.
- `metalurgia.bond_rod_mill_work_index(p100, gpr, f80, p80)`: confirmed by NAPIER1996
  Eq. 4.5 (p. 59), the rod mill test with the constant 68.4 (metric tonnes) where the
  v0.1 function uses `1.1023 × 62 = 68.34`. No registered source has a worked example
  of the rod mill test, so it is not deprecated and stays outside the catalog.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `NAPIER1996`: p. 59 (work indices per metric tonne; Eq. 4.5, rod mill test, cited in
  the audit only); p. 60 (feed and closing screens of the ball mill test); Eq. 4.6, the
  grindability `Gbp` and the closing sieves down to 45 µm (p. 61); Table 4.1 (p. 62,
  worked Bond ball mill test).
- `WILLS2016`: p. 113 (feed and closing screens of the ball mill test).
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors).
