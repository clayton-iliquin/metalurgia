---
model_id: balance.reconcile.wls
name: Weighted least-squares survey reconciliation (flows, % solids, sizes, assays)
family: balance
maturity: N1
sources: [WILLS2016, NAPIER2014, NAPIER1996, NARASIMHAN2000, CROWE1983, CROWE1986]
oracles: []
---

# Weighted least-squares survey reconciliation

## Purpose

Adjusts the measurements of a plant survey (solids and water flows, % solids, % retained
by size class, global assays) so that every balance node closes, by the smallest
changes weighted by each measurement's standard deviation, and estimates the quantities
that were not measured. It reports which quantities the data determine, whether the
data are consistent with their errors (chi-square test), which measurements are
suspect, and the standard deviation of every estimate and of the derived splits,
recoveries, size partitions and circulating loads. Implementation:
`metalurgia.balance.reconcile` (and `analyze_survey`, `circulating_load`); design in
decision record [015](../decisions/015-balance-reconciliacion.md).

## Equations

Objective, with `y` the measurements and `σ` their standard deviations (WILLS2016
§3.6.4, p. 77; NAPIER2014 §13.2.3, Eqs 13.14–13.17, pp. 536–540):

`min Σ ((x − y)/σ)²` (1)

subject, at each node and stream, to the constraints of
`metalurgia/balance/_network.py`:

| Constraint | Equation | When |
|---|---|---|
| solids | `Σ_in S − Σ_out S = 0` | node conserves solids but not sizes |
| water | `Σ_in W − Σ_out W = 0` | node conserves water |
| size class `k` | `Σ_in S r_k − Σ_out S r_k = 0` | node conserves sizes |
| element `e` | `Σ_in S a_e − Σ_out S a_e = 0` | node conserves `e` |
| closure | `Σ_k r_k − 100 = 0` | stream has a size distribution |
| % solids | `P (S + W) − 100 S = 0` | % solids measured |

`S` solids (t/h), `W` water (m³/h, 1 t/m³), `P` % solids, `r_k` % retained, `a_e`
global assay in its declared unit. Bounds: `S, W ≥ 0`, `0 ≤ P, r ≤ 100`,
`0 ≤ a ≤` the unit maximum.

Solution (NARASIMHAN2000; CROWE1983 for the projection, CROWE1986 for the bilinear
case; cited by source until their equation numbers are verified): at the current point
the constraints are linearized, `A x + B u = c`. With `Q₂` an orthonormal basis of the
left null space of `B`, the unmeasured `u` drop out: `G x = d`, `G = Q₂ᵀ A`,
`d = Q₂ᵀ c`, and the degrees of freedom are `ν = rank G`. In units of `σ`
(`w = y/σ`, `H = G diag(σ)`) the reconciled measurements are the projection

`x̂/σ = w − Hᵀ (H Hᵀ)⁻¹ (H w − d)` (2)

and the unmeasured follow from the observable part of `B`. The linearization is
repeated at the new point until it stops moving (successive linearization); in the
linear case one step is exact.

Statistics at the solution:

- global test `γ = (H w − d)ᵀ (H Hᵀ)⁻¹ (H w − d)` against `χ²(ν)` at `1 − α`;
- measurement test `z_i = |y_i − x̂_i| / sd(y_i − x̂_i)` against `Φ⁻¹(1 − β/2)` with the
  Šidák correction `β = 1 − (1 − α)^(1/m_r)` over the `m_r` redundant measurements;
- covariance of all estimates by linear propagation; derived quantities by the delta
  method. With `ν = 0` this is the textbook propagation of NAPIER2014 Eqs 3.34–3.36,
  3.42, 3.43 and WILLS2016 Eq. 3.33.

## Symbols and units

| Symbol | Key | Unit | Description |
|---|---|---|---|
| `S` | `<id>.solids_tph` | t/h | Dry solids flow |
| `W` | `<id>.water_m3h` | m³/h | Water flow |
| `P` | `<id>.solids_pct` | % | Percent solids by weight |
| `r_k` | `<id>.retained_pct[k]` | % | Percent retained in class `k` (pan last) |
| `a_e` | `<id>.assays.<e>` | `%`, `g/t`, `ppm` | Global assay of element `e` |
| `σ` | `sd` | as the quantity | Standard deviation of a measurement |
| `α` | `alpha` | — | Significance level (default 0.05) |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `sd` of each measurement | — | Given by the user, or from an explicit error model; no silent default (record 015, section 4) |
| `alpha` | 0.01–0.10 | Chosen |

## Validity range

The method has no range of its own. The results depend on the standard deviations
given: the error model is echoed in `result.survey`. Observability, redundancy and
`ν` are evaluated at the final linearization; for bilinear balances they are local.
Behaviour: data that fail the global test, suspect measurements, undetermined
quantities and estimates held at a bound are reported in `result.validity`; no warning
is emitted (record 015).

## Differences from reference software

Pending (H4a oracles).

## Validation

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Reference, linear | NAPIER2014 §3.9.3 (three meters, exact formulas and `var(Q) = ⅔σ²`); Ex. 3.6 (`var(O)` 18.89, sd 4.3); WILLS2016 Ex. 3.14 (estimability and redundancy, both cases) | exact; half a printed unit | Pass |
| Reference, bilinear (one node) | WILLS2016 Ex. 3.12 (adjusted assays to 3 s.f., adjustment % ±0.006, split 0.0653) and Table 3.3 (concentrate 1674.1 t, Zn 87.35 %, Cu 25.71 %); NAPIER2014 Ex. 13.1 (M 11.36 %, SST 2.87416, % of SST) and Ex. 13.2 (relative weights: M 11.63 %, SST 0.0097); Ex. 3.14 (R_u 68.1 % ± 1.89 % from % solids); Ex. 3.10 and 3.13 through the reconciliation with `ν = 0`; WILLS2016 Ex. 3.17 and 3.18 (water and solids recoveries from % solids) | half a printed unit | Pass |
| Reference, loose (not counted) | NAPIER1996 Tables 5.4–5.6: raw cyclone survey with the sizing error model; balanced U/F 0.58 ± 0.03 (JKMBal 198/340), % solids within 1 % of the printed balance (the sd of the % solids is not printed; 1 % assumed) | loose | Pass |

## References

- `WILLS2016`: §3.6.4 and Ex. 3.12 (p. 77), §3.6.8 and Ex. 3.14 (p. 82), Table 3.3
  (p. 83), Ex. 3.17 and 3.18 (p. 86).
- `NAPIER2014`: Ex. 3.6 (p. 92), Ex. 3.10 (pp. 97–98), Ex. 3.13 (p. 105), Ex. 3.14
  (p. 106), §3.9.3 (pp. 107–109), §13.2.3, Eqs 13.14–13.17, Ex. 13.1 and 13.2
  (pp. 536–540).
- `NAPIER1996`: Tables 5.4–5.5 (pp. 125–126), loose check.
- `NAPIER1996`: Table 5.6 (p. 127), the sizing error model.
- `NARASIMHAN2000`, `CROWE1983`, `CROWE1986`: the general matrix method (pending
  verification).
