---
model_id: balance.n_product
name: N-product balance, splits and recoveries from N - 1 components
family: balance
maturity: N1
sources: [WILLS2016, NAPIER2014]
expected_accuracy: []
oracles: []
---

# N-product balance

## Purpose

The classical balance of one node with one feed and `N` products (`N − 1` concentrates
and a tail), using `N − 1` components measured on the `N + 1` streams: assays, the % of a
size class, or any other component conserved by the node. It gives the mass split of the
feed solids to each product, the recovery of each component to each product, and their
standard deviations by first-order error propagation. Used for the metallurgical balance
of a plant producing several concentrates (Cu and Zn, or Cu, Pb and Zn) from the assays
of a shift or a day.
Implementation: `metalurgia.balance.n_product_balance`, which returns an
`NProductBalance` (`splits` and `recoveries`, each a `Value` with its sd).

It solves only the exactly determined case: one node and exactly `N − 1` components. It
adjusts nothing and always closes the balance, so it cannot detect bad data; a split
below 0 or above 1 is the only sign of inconsistent assays. With more components
(redundant data), several nodes, measured flows, or to test for gross errors, use
`balance.reconcile.wls` (`metalurgia.balance.reconcile`). At `N = 2` it is the
two-product balance (`balance.two_product`).

## Equations

Solids balance and one balance per component `j` over the products `k` (WILLS2016
Eqs 3.28–3.29, p. 70; `N − 1` components are needed for `N` products, Table 3.1, p. 71),
with the mass splits `s_k = W_k/W_F`:

`Σ_k s_k = 1` (1)

`Σ_k s_k x_jk = f_j`, `j = 1 … N − 1` (2)

Together, `A s = b` with `A` the `N × N` matrix whose first row is ones and whose other
rows are the components of the products, and `b = (1, f_1, …, f_(N−1))`. It has one
solution when `A` is not singular (the products differ in the components). At `N = 2`,
(1)–(2) give `s = (f − t)/(c − t)` (WILLS2016 Eqs 3.25–3.26, p. 70).

Recovery of component `j` to product `k`, from the definition `R = W_C x_C / (W_F x_F)`
(WILLS2016 Eq. 3.27, p. 70):

`R_jk = s_k x_jk / f_j` (3)

Variance from independent errors in the components, to first order (WILLS2016 Eq. 3.30,
p. 71; NAPIER2014 Eq. 3.31, p. 95):

`V(y) = Σ_i (∂y/∂θ_i)² V(θ_i)` (4)

over every input `θ_i` (each `f_j` and each `x_jk`). Differentiating `s = A⁻¹ b`,
`∂s/∂f_j = A⁻¹ e_j` and `∂s/∂x_jk = −s_k A⁻¹ e_j`, with `e_j` the unit vector of the row
of component `j`; the derivatives of (3) follow by the product rule.

Tonnages: the splits are fractions of the dry feed. From a wet feed tonnage and its
moisture (%), `dry = wet (1 − moisture/100)` and each product is `s_k × dry`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `f_j` | `feed[j]` | any unit, common to the streams of each component | Component `j` in the feed (> 0) |
| `x_jk` | `concentrates[k][j]`, `tail[j]` | as `f_j` | Component `j` in product `k` |
| `σ` | `sd_feed`, `sd_concentrates`, `sd_tail` | as the component | Standard deviations (default 0) |
| `s_k` | `splits[k].value` | fraction | Mass split of the feed solids to product `k` |
| `R_jk` | `recoveries[k][j].value` | fraction | Recovery of component `j` to product `k` |

## Parameters

None.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| Number of components | `N − 1` | `N − 1` | WILLS2016 Table 3.1 |
| Condition number of `A`, each row scaled to a largest value of 1 | — | 10¹² | Eqs (1)–(2); limit of v0.1 |
| `f_j` | > 0 | — | Eq. (3) |

The splits are not clipped to [0, 1]: a value outside it means the assays are not
consistent with a balance of these products (as the Fe row of WILLS2016 Table 3.2, p. 72,
shows at `N = 2`). The first-order sd is poor when the products differ little in the
components (`A` nearly singular), as for the two-product balance (WILLS2016 Ex. 3.19).
Above a condition number of 10¹² the splits are numerical noise, so the system is refused
with the products that are nearly a mixture of each other. Both checks, singular and
nearly singular, scale each row first, so the unit of a component does not change them.

## Differences from reference software

None known. No reference software was run for this model.

## Example

```pycon
>>> from metalurgia.balance import n_product_balance
>>> b = n_product_balance(
...     feed={"Cu": 0.867, "Zn": 2.896},
...     concentrates={"Cu conc": {"Cu": 25.0, "Zn": 4.0},
...                   "Zn conc": {"Cu": 0.5, "Zn": 50.0}},
...     tail={"Cu": 0.1, "Zn": 0.3},
...     sd_feed={"Cu": 0.02, "Zn": 0.05},
... )
>>> {k: round(v.value, 3) for k, v in b.splits.items()}
{'Cu conc': 0.03, 'Zn conc': 0.05, 'tail': 0.92}
>>> round(b.recoveries["Zn conc"]["Zn"].value, 3)
0.863

```

## Verification

No registered source prints a worked example with three or more products and a tail
assay. The search covered WILLS2016 chapter 3 (the n-product formula, Eqs 3.28–3.29 and
Table 3.1, has no numerical example with more than two products; Ex. 1.6, p. 23, has
three products but no tail assay), WILLS2006 (Ex. 1.3, p. 27, the same data with no tail
assay; Ex. 3.16, p. 75, two two-product nodes in series with one element, not an
n-product case), NAPIER2014 chapters 3 and 13 (two-product examples only) and, by text
search, KING2001 and NARASIMHAN2000. The level is N1 because at `N = 2` the model
reproduces the published two-product examples; **for `N >= 3` it is checked only by
invariants**: closure of the solids and component balances, finite differences of the sd,
and agreement with `balance.reconcile.wls` on non-redundant data. A realistic Cu-Pb-Zn
plant case is kept as a regression test; it has no registered source, so it does not
count as a reference.

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | `N` = 2, 3, 4 (hypothesis): the splits of a consistent node are recovered and add up to 1, recoveries add up to 1 for each component and equal (3); sd equal the central finite differences for every input (`N` = 3, 4); sd add in quadrature; results do not depend on the unit of a component; at `N = 2` value and sd equal `two_product_split` and `two_product_recovery`; the order of the concentrates does not matter; on non-redundant data (`N` = 3, 4) `reconcile` has 0 degrees of freedom, adjusts nothing and gives the same splits, recoveries and sd | 1e-9 (closure); sd 1e-5 (finite differences), 1e-4 (`reconcile`) | Pass |
| Reference | At `N = 2`: WILLS2016 Ex. 3.8 (split 0.067, recovery 0.884), Table 3.2 Zn and Fe rows, Ex. 3.19 (a) and (b); NAPIER2014 Ex. 3.10 (sd of the recovery 1.93 % Cu, 1.67 % Au) and Ex. 3.13 (yield 76.7 % ± 4.3 %) | half a unit of the last printed digit | Pass |
| Oracle | None | — | — |
| Regression | A Cu-Pb-Zn plant case with no registered source (four products, assays in %, 4000 t dry feed): dry tonnes and recoveries frozen at three decimals, and equal to v0.1 `balance_3_concentrates` | 5e-4 (frozen values), 1e-9 (v0.1) | Pass |
| Validity | Not a mapping, no concentrate, a concentrate named `tail`, fewer or more than `N − 1` components (more: the message points to `reconcile`), missing or unknown components or products, non-finite values, negative sd, a feed value <= 0, a singular or nearly singular system (condition number above 10¹², with the products named), the limit independent of the unit of a component | — | Pass |
| v0.1 | `balance_1_concentrate`, `balance_2_concentrates` and `balance_3_concentrates`: their dry tonnages equal the splits times the dry feed and their distributions (%) equal 100 × the recoveries (hypothesis, `N` = 2, 3, 4); all three emit a `DeprecationWarning` naming the replacement | 1e-9 | Pass |

## Provenance audit of the v0.1 functions

Rule 4.2 audit of the three v0.1 functions this entry replaces
(`metalurgia.balance_1_concentrate`, `balance_2_concentrates` and
`balance_3_concentrates`, module `concentration`): in the first commit of version 0.1,
with no source. They are Eqs (1)–(2) for `N` = 2, 3 and 4 (WILLS2016 Eqs 3.25 and
3.28–3.29, Table 3.1), solved as a linear system, with the recovery (3) in percent
(their "distribution"), the dry feed `wet (100 − humidity)/100` and each product
`split × dry feed`; the metal masses take the assays as %. Differences: they refuse a
system whose condition number exceeds 10¹² on the unscaled matrix (the replacement uses
the same limit with each row scaled to a largest value of 1, so it does not depend on the
unit of a component), they return a distribution of 0 for a feed assay of 0 (the
replacement requires a feed value > 0), and they give no sd. Replaced by
`n_product_balance`; the tonnages are the splits times the dry feed.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Eqs 3.25–3.29 and Ex. 3.8 (p. 70), Table 3.1 and Eq. 3.30 (p. 71),
  Table 3.2 (p. 72), Ex. 3.19 (pp. 86–87).
- `NAPIER2014`: Eq. 3.31 (p. 95); Eqs 3.34–3.36 and Ex. 3.10 (pp. 97–98); Ex. 3.13
  (p. 105).
