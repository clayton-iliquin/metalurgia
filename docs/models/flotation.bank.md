---
model_id: flotation.bank
name: Recovery of a bank of perfectly mixed flotation cells
family: flotation
maturity: N1
sources: [WILLS2016, NAPIER2014]
expected_accuracy: []
oracles: []
---

# Recovery of a bank of perfectly mixed flotation cells

## Purpose

The recovery of a floatable mineral in a bank of flotation cells in series, each
perfectly mixed, from its first-order rate constant and the residence time of the bank.
It compares banks of different lengths at the same residence time (more cells recover
more, towards plug flow) and gives the residence time a target recovery needs; with the
residence time, `flotation.cell_volume` sizes the cells. Implementation:
`metalurgia.calc.bank_recovery_pct` returns a `CalcResult` (value, first-order sd,
derivatives, variance terms and validity report), the pattern of every calculation of
`metalurgia.calc`.

## Equations

Recovery of a single perfectly mixed cell with mean residence time `τ` (WILLS2016
Eq. 12.28, p. 298, derived in Appendix V, p. 485), as a fraction:

`Ri = k τ / (1 + k τ)` (1)

Recovery of a bank of `N` cells with the same recovery `Ri`, each recovering that
fraction of its own feed (WILLS2016 Eq. 12.45, p. 308):

`Rbk = 1 − (1 − Ri)^N` (2)

With (1) in (2) and `τ = T / N`, where `T` is the residence time of the whole bank
(WILLS2016 Eq. 12.46, p. 308), in %:

`R = 100 (1 − (N / (N + k T))^N)` (3)

With `N = 1` it is (1); as `N` grows it approaches the plug flow solution
`R = 100 (1 − exp(−k T))` (WILLS2016 p. 308 and Eq. 12.27, p. 298), the equation of
`flotation.first_order` with `R∞ = 100 %`.

The standard deviation of (3) comes from first-order propagation of independent errors
in the arguments (NAPIER2014 Eq. 3.31, p. 95): `sd² = Σ (∂R/∂x)² sd_x²`, with
`∂R/∂k = T S`, `∂R/∂T = k S` and `S = 100 N (N / (N + k T))^N / (N + k T)`. The number
of cells is exact and takes no sd.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `k` | `rate_constant_per_min` | 1/min | First-order flotation rate constant, the same in every cell |
| `T` | `residence_time_min` | min | Residence time of the whole bank, split equally among its cells |
| `N` | `n_cells` | — | Number of cells in series (integer, default 1) |
| `R` | `bank_recovery_pct(...).value` | % | Recovery of the bank |
| `sd_x` | `sd_rate_constant_per_min`, `sd_residence_time_min` | as `x` | Standard deviations (default 0) |

## Parameters

| Parameter | Typical range | How it is obtained (fitted / measured / default) |
|---|---|---|
| `k` | — | Fitted to a batch test (`flotation.first_order`) and scaled to the plant (see below) |
| `T` | — | Measured (tracer test) or set by design |
| `N` | — | Design of the bank |

Scale-up: a rate constant fitted to a laboratory batch test is not the plant one.
WILLS2016 states a common scale-up factor of 2.5 that multiplies the laboratory
flotation time to estimate the plant flotation time, equivalent to dividing the rate
constant by 2.5 because only the product `k T` enters (p. 306), and applies it in
Example 12.2 (p. 324). `bank_recovery_pct` applies no factor: `k` and `T` are plant
values, and the factor to use is the user's choice.

## Validity range

No registered source gives a validity range, so none is declared: `validity` is always
empty and `warn` never emits a warning (it is accepted like in every calculation of
`metalurgia.calc`).

| Variable | Min | Max | Source |
|---|---|---|---|
| `k` | > 0 | — | Physical |
| `T` | 0 | — | Physical |
| `N` | 1 | — | Physical (an integer) |

A value outside these limits raises `ValueError`. The model assumes perfectly mixed
cells, the same `k` and the same residence time in every cell, and a mineral that floats
completely (no maximum recovery below 100 %); WILLS2016 justifies equal cell recoveries
when selectivity is considered (p. 308).

## Differences from reference software

None known: no oracle case of a registered reference software covers flotation banks,
so the entry has no oracle and stays at N1 (ROADMAP 5).

## Example

```pycon
>>> from metalurgia.calc import bank_recovery_pct
>>> a = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=9.0)
>>> b = bank_recovery_pct(rate_constant_per_min=0.1, residence_time_min=9.0)
>>> round(a.value / 100, 2), round(b.value / 100, 2), round((a.value - b.value) / 100, 2)
(0.9, 0.47, 0.43)
>>> r = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0, n_cells=4,
...                       sd_rate_constant_per_min=0.1)
>>> round(r.value, 2), round(r.sd, 2), r.validity.ok
(93.75, 1.25, True)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives equal central finite differences; `sd²` equals the sum of the variance terms; (3) equals (2) with (1) at `τ = T / N`; `R` rises with `N` and approaches plug flow (`N` = 10⁶); only `k T` matters; JSON round trip of `CalcResult` (hypothesis) | 1e-12 to 1e-6; derivatives 1e-5 relative | Pass |
| Reference | WILLS2016 Table 12.6 (p. 307), fully mixed: `kA` 1 and `kB` 0.1 1/min at 9 min give `RA` 0.90, `RB` 0.47 and a separation efficiency of 0.43 (no warning) | half a unit of the last printed digit | Pass |
| Oracle | None (no reference software) | — | — |
| Validity | No range is declared and no warning is emitted; impossible inputs, a non-integer `n_cells` and a negative sd name the argument | — | Pass |
| v0.1 | `bank_recovery` gives the same recovery as the replacement (hypothesis) and emits a `DeprecationWarning` naming it | 1e-9 relative | Pass |

The reference case checks one cell (Eq. 12.28 inside (3)); WILLS2016 shows the effect of
`N` only as a figure (Figure 12.44, p. 308), with no printed value, so `N > 1` is
covered by the invariants that tie (3) to (1) and (2).

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the v0.1 function this entry replaces (module
`flotation`). It was added in version 0.1 with the tanks-in-series model as its source,
not registered in `docs/references.md`; its legacy tests check `k T = 4` (80 % with one
cell, 93.75 % with four) against an online overview, also not registered.

- `metalurgia.bank_recovery(k, residence_time, n_cells=1)`: Eq. (3) written as
  `1 − (1 + k T / N)^(−N)`, confirmed by WILLS2016 Eq. 12.46, with `residence_time` the
  residence time of the whole bank. It returns a float in %, with no sd; it rejects a
  residence time of 0 (the replacement returns 0 %) and accepts an integral float for
  `n_cells` (the replacement requires an integer). Replaced by `bank_recovery_pct`,
  which gives the same values.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Eq. 12.27 and Eq. 12.28 (p. 298, plug flow and perfectly mixed cell);
  the scale-up factor 2.5 of the laboratory flotation time (p. 306); Table 12.6
  (p. 307); Eqs 12.45–12.46 and Figure 12.44 (p. 308, bank recovery); Example 12.2
  (p. 324, the factor applied); Appendix V (p. 485, derivation of Eq. 12.28).
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors).
