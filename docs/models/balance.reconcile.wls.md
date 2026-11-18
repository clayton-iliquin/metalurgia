---
model_id: balance.reconcile.wls
name: Weighted least-squares survey reconciliation (flows, % solids, sizes, assays)
family: balance
maturity: N2
sources: [WILLS2016, NAPIER2014, NAPIER1996, NARASIMHAN2000, CROWE1983, CROWE1986]
expected_accuracy: []
oracles: [MC3-CycloBal, MC3-BallBal-Reverse]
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

Solution. At the current point the constraints are linearized, `A x + B u = c`
(NARASIMHAN2000 Eq. 5-16, p. 124; Eq. 5-32, p. 134). With `Q₂` an orthonormal basis of
the left null space of `B`, the unmeasured `u` drop out: `G x = d`, `G = Q₂ᵀ A`,
`d = Q₂ᵀ c` (NARASIMHAN2000 Eqs 3-11 to 3-18, pp. 64–66; CROWE1983 Eqs 7–13, p. 883),
and the degrees of freedom are `ν = rank G` (NARASIMHAN2000 p. 178; CROWE1983 Eq. 28;
CROWE1986 Eq. 45). In units of `σ` (`w = y/σ`, `H = G diag(σ)`) the reconciled
measurements are the closed form of NARASIMHAN2000 Eqs 3-4 and 3-8 (pp. 60, 63) on the
reduced constraints:

`x̂/σ = w − Hᵀ (H Hᵀ)⁻¹ (H w − d)` (2)

and the unmeasured follow from the observable part of `B` (NARASIMHAN2000 Eqs 3-19 to
3-29, pp. 66–68). An unmeasured variable is unobservable when it has a non-zero row in
the null-space basis of `B`, and a measurement is redundant when its column of `G` is
not zero (NARASIMHAN2000 Eqs 3-30, 3-31 and p. 71). The linearization is repeated at the
new point until it stops moving (successive linearization); in the linear case one step
is exact. It stops when the step is below 1e-10 (relative to the size of each
quantity) with the constraints closed to 1e-10, or, for weakly determined variables
(streams of nearly equal composition), when the objective no longer changes (1e-12)
and the step is below 1e-6; otherwise `ConvergenceError` after 100 linearizations
(`max_iterations`). When the objective has not changed for 5 iterations with the
constraints closed while unmeasured variables keep moving, those variables follow a
direction the data do not fix (e.g. the solids circulating in a recycle loop whose
streams are not sampled for size): they are reported as unobservable.
Rank decisions use singular value decompositions with one relative threshold
(`rank_tolerance` = 1e-10) instead of the pivoted QR of the sources; the projection is
the same.

Statistics at the solution (final linearization):

- global test `γ = (H w − d)ᵀ (H Hᵀ)⁻¹ (H w − d)` against `χ²(ν)` at `1 − α`
  (NARASIMHAN2000 Eqs 7-2 to 7-4, p. 178; CROWE1983 Eqs 28–29). At convergence `γ`
  equals the objective when no measured value is held at a bound; a measured value held
  at a bound keeps its term in the objective but leaves the projection, so then
  `objective > γ`;
- measurement test `z_i = |y_i − x̂_i| / sd(y_i − x̂_i)` (NARASIMHAN2000 Eqs 7-11 to
  7-14, p. 183; CROWE1983 Eqs 34–37) against `Φ⁻¹(1 − β/2)` with the Šidák correction
  `β = 1 − (1 − α)^(1/m_r)` (NARASIMHAN2000 Eq. 7-7, p. 181), `m_r` being the number of
  measurement tests, i.e. of redundant measurements (p. 184). CROWE1986 Eq. 55
  recommends `s = ν` instead, which gives a smaller critical value; the library keeps
  the more conservative count of NARASIMHAN2000;
- covariance of all estimates by linear propagation (NARASIMHAN2000 Eqs 3-8 to 3-10,
  p. 63; covariance of the adjustments Eq. 7-13); derived quantities by the delta
  method. With `ν = 0` this is the textbook propagation of NAPIER2014 Eqs 3.34–3.36,
  3.42, 3.43 and WILLS2016 Eq. 3.33.

Notes:

- Undetermined ratios: a split, recovery or size partition whose denominator is below
  1e-9 of its scale (feed solids, metal or class total of the node) is `null`.
- `"poorly_determined"`: an unmeasured flow, % solids or assay, or a derived split or
  recovery, whose sd exceeds its value (`sd/|value| > 1`, `POORLY_DETERMINED_RATIO`) or
  is not finite. It is a warning about the data (nearly equal compositions), not an error.
- Fixed values or a basis that contradict a balance raise `ValueError` naming the balance
  and the fixed values, before iterating, when the contradiction is structural: a balance
  whose variables are all fixed, or a combination of linear constraints (solids and water
  balances without sizes, closures) that cannot close. A contradiction through bilinear
  constraints cannot be told apart from a start off the constraint surface; it shows up
  as a failed solve, and the `ConvergenceError` message names the balances and fixed
  values involved at the last linearization.
- Unobservable variables are held at their current value during the iterations (their
  null-space part would drift without bound), and the convergence test uses only the
  measured and observable variables and the constraints free of unobservable ones. A
  `ConvergenceError` names the undetermined quantities when there are any.
  `solver.max_constraint_residual` covers only those constraints: the ones that involve
  an unobservable quantity stay open, and that quantity is returned as None.
- Start: unmeasured solids flows begin at 1 % of the largest flow or more, so that a
  degenerate start (for example no recycle) does not hide the information the size
  distributions carry. A variable whose Jacobian column is negligible (relative 1e-10,
  in units of its typical value; e.g. the assay of a stream with numerically zero flow)
  is unobservable rather than a ratio of round-off.
- `validity.ok` is `True` only when there are no issues of any kind (decision 012).
  `"poorly_determined"` also fires for quantities that are statistically consistent with
  zero (a small flow or recovery whose sd exceeds it), so `ok = False` then means "read
  the issues", not "the reconciliation failed".

- `normalized_adjustment = (y − x̂)/σ` is descriptive. It is not a test statistic; the
  test is `test_statistic` above.
- A measurement that is not redundant gets a zero adjustment. This holds for the
  diagonal covariance used here (CROWE1983 p. 883); with correlated errors it would not.
- Bounds: the projection cannot enforce them on unmeasured variables (NARASIMHAN2000
  p. 132). The library uses an active set after convergence (`bounds=True`, default); a
  variable held at a bound is reported as `"clipped"`. It is a heuristic: the worst
  violation is fixed at its bound and the balance solved again, and a bound once active
  is never released, so the result is not guaranteed to be the bounded optimum. In 58
  random bounded cases it matched a bounded SLSQP solution. `bounds=False` returns the
  unbounded optimum, as the published examples print it.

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

## Known limitations (H4b)

- No splitter node (equal composition of all outlets; NARASIMHAN2000 p. 91, CROWE1983
  Eq. 42). It can be approximated by leaving the outlet compositions unmeasured, but
  their equality is then not enforced.
- No nodal (constraint) test and no leak hypothesis (NARASIMHAN2000 Eqs 7-5, 7-6;
  CROWE1983 Eq. 33); a leak can be modelled as an extra unmeasured outlet (CROWE1983
  Ex. 2, tested). No serial elimination of gross errors and no GLR test.
- Assays by size class, pulp density and dilution ratio as measurements.

## Scope of the verification

- The Moly-Cop `CycloBal_Single` cases validate the **linear adjustment at a given
  split**: the workbook's own split is an input, so they check the weighted adjustment
  of sizes and % solids, not the estimation of the split.
- `BallBal_Reverse` validates that **consistent data are not adjusted** in a closed
  circuit with recycle and unmeasured water additions.
- The **bilinear estimation of splits and unmeasured flows** rests on the F1/F2
  references (NARASIMHAN2000 Table 4-7, the Smith–Ichiyen circuit; CROWE1983 Ex. 2;
  WILLS2016 Ex. 3.12; NAPIER2014 Ex. 13.1–13.2) and on the invariants (including an
  independent SLSQP solution); it has no F3 (software) match.

The card keeps N2 on this basis (ROADMAP 5: at least one F1/F2 worked example and three
or more software cases, one near an edge).

## Differences from reference software

Moly-Cop Tools 3.0 (`MC3`), values only:

- `CycloBal_Single` estimates the circulating load of a cyclone from each size class and
  from the % solids (two-product formula, `balance.two_product`), takes a weighted mean
  with user weights, and then adjusts the % retained and the **reciprocal** of the %
  solids at that fixed split, sharing each correction among the streams in inverse
  proportion to per-stream weights (checked on an edited copy: the weights act as
  inverse variances). The library reproduces it with both flows fixed at that split,
  sd = 1/√weight for the % retained and sd = P²/√weight for the % solids, which is the
  same weighting to first order. The % retained agree to 1e-12; the % solids to
  5×10⁻⁶ (base case), 4.9×10⁻⁴ (case 002, large adjustments) and 10⁻¹⁰ (case 003),
  inside the documented relative tolerance 1e-3. The workbook does not enforce bounds;
  its cases were chosen so that no adjusted value is negative (an edited copy that gave
  −0.08 % retained was replaced).
- Moly-Cop chooses the split heuristically (mean of size-class and % solids estimates);
  the library estimates it within the same least-squares problem. The comparison uses
  the workbook's split as an input, so it validates the adjustment, not the choice of
  split.
- `BallBal_Reverse` (consistent data): the library returns the data unchanged and the
  same circulating load, flows and size distributions.
- `CrushBal_Closed` is not used (its per-class estimates and adjustments reference the
  wrong rows, so its outputs are not a reliable oracle).

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Random consistent circuits (single node with 2–4 products, two nodes in series, closed grinding circuit with recycle and water additions) with seeded noise: every balance closes (relative 1e-9) and the balanced streams conserve solids by class and water; noise-free data are not adjusted (objective ≈ 0, ≤ 3 iterations); scaling every sd by `k` keeps the estimates and divides the objective by `k²`; flow units and assay units (% vs g/t) do not matter; reconciling twice changes nothing; `reconciled_sd ≤ sd` and non-redundant measurements are not adjusted; the order of streams and nodes does not matter; JSON round trips; linear networks equal the closed form of NARASIMHAN2000 Eq. 3-8; an independent solver (scipy SLSQP) on the same objective agrees to 1e-6 (hypothesis) | 1e-9 to 1e-6 | Pass |
| Validity | Each invalid survey names the field; a 20σ error on a redundant measurement gives `inconsistent` and flags it (`gross_error`); an unmeasured water addition with no water information is `unobservable`; a negative unmeasured flow is held at 0 (`clipped`) and the balance solved again; balanced streams refuse undetermined or negative quantities; `ConvergenceError` when the linearizations are cut short | — | Pass |
| Reference, linear | NAPIER2014 §3.9.3 (three meters, exact formulas and `var(Q) = ⅔σ²`); Ex. 3.6 (`var(O)` 18.89, sd 4.3); WILLS2016 Ex. 3.14 (estimability and redundancy, both cases) | exact; half a printed unit | Pass |
| Reference, bilinear (one node) | WILLS2016 Ex. 3.12 (adjusted assays to 3 s.f., adjustment % ±0.006, split 0.0653) and Table 3.3 (concentrate 1674.1 t, Zn 87.35 %, Cu 25.71 %); NAPIER2014 Ex. 13.1 (M 11.36 %, SST 2.87416, % of SST) and Ex. 13.2 (relative weights: M 11.63 %, SST 0.0097); Ex. 3.14 (R_u 68.1 % ± 1.89 % from % solids); Ex. 3.10 and 3.13 through the reconciliation with `ν = 0`; WILLS2016 Ex. 3.17 and 3.18 (water and solids recoveries from % solids) | half a printed unit | Pass |
| Reference, multi-node linear | NARASIMHAN2000 Ex. 1-1 to 1-3 (Figure 1-2: reconciled flows, ν, observability and redundancy of the three cases, adjustments and their sd 0.8165), Ex. 7-1 to 7-3 (γ 16.674, χ² critical 9.488, covariance of the adjustments, measurement tests, flagged {2, 4, 6} at 1.96 and {2} with Šidák), Ex. 3-1 and 3-2 (projection: rank 3, reduced row ±[0.5, −0.5], classification); CROWE1983 Ex. 2 (units in series: γ 17.7, adjustments and tests; stream 2 deleted; leak at unit 2) | half a printed unit (inclusive); tests ±0.01 where the paper rounds | Pass |
| Reference, multi-node bilinear | NARASIMHAN2000 Table 4-7 (Smith and Ichiyen Cu–Zn flotation circuit, 4 nodes, 8 streams, sd 6.56 % of each measured assay, unbounded): flows ±5×10⁻⁵, assays to half the printed digit, ν = 3; with bounds the unmeasured Zn of stream 8 (−13.77 %) is held at 0 and reported | as printed | Pass |
| Oracle | `MC3-CycloBal-001` (base case), `-002` (unequal stream weights, % solids weight 2, new % solids), `-003` (edge: circulating load 4.0 from the % solids alone, overflow weight 4, 1200 t/h): adjusted % passing of the three streams, adjusted % solids, flows and circulating load at the workbook's split; `MC3-BallBal-Reverse-001` (reverse ball-mill circuit with sump and mill water additions, consistent data): zero adjustments, circulating load 3.8495, cyclone flows and size distributions | `psd_abs_pct` 1e-6, `flows_rel` 1e-6, `rel` 1e-3 (% solids) | Pass |
| Reference, loose (not counted) | NAPIER1996 Tables 5.4–5.6: raw cyclone survey with the sizing error model; balanced U/F 0.58 ± 0.03 (JKMBal 198/340), % solids within 1 % of the printed balance (the sd of the % solids is not printed; 1 % assumed) | loose | Pass |

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: §3.6.4 and Ex. 3.12 (p. 77), §3.6.8 and Ex. 3.14 (p. 82), Table 3.3
  (p. 83), Ex. 3.17 and 3.18 (p. 86).
- `NAPIER2014`: Ex. 3.6 (p. 92), Ex. 3.10 (pp. 97–98), Ex. 3.13 (p. 105), Ex. 3.14
  (p. 106), §3.9.3 (pp. 107–109), §13.2.3, Eqs 13.14–13.17, Ex. 13.1 and 13.2
  (pp. 536–540).
- `NAPIER1996`: Tables 5.4–5.5 (pp. 125–126), loose check.
- `NAPIER1996`: Table 5.6 (p. 127), the sizing error model.
- `NARASIMHAN2000`: Eqs 3-4, 3-8 to 3-31 (pp. 60–71), 5-16, 5-32, 7-2 to 7-14
  (pp. 177–184); Ex. 1-1 to 1-3, 3-1, 3-2, 7-1 to 7-3; Table 4-7 (pp. 102–113).
- `CROWE1983`: Eqs 7–13, 28–29, 34–37 (pp. 883–885); Ex. 2 (pp. 886–887).
- `CROWE1986`: Eqs 8–32, 45, 55 (pp. 618–620).
- `MC3`: `Hydrocyclones/CycloBal_Single.xlsx`, `Ball Mills/BallBal_Reverse.xlsx`
  (numerical oracle only).
