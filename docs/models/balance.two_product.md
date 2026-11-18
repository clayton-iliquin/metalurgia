---
model_id: balance.two_product
name: Two-product balance, split, recovery and their variances
family: balance
maturity: N2
sources: [WILLS2016, NAPIER2014]
expected_accuracy: []
oracles: [MC3-CycloBal]
---

# Two-product balance

## Purpose

The classical balance of one node with one feed and two products, using one component
measured on the three streams: an assay, the % of a size class, a cumulative % passing
or a dilution ratio. It gives the mass split to the concentrate (or underflow), the
recovery of the component and their standard deviations by first-order error
propagation. Used as a quick check of survey data, to estimate a circulating load from
each size class, and as the reference against which the general reconciliation
(`balance.reconcile.wls`) is tested when it has no redundancy.
Implementation: `metalurgia.balance.two_product_split` and
`metalurgia.balance.two_product_recovery`, which return a `TwoProductEstimate` (value,
sd, derivatives, variance terms).

## Equations

Mass split to the concentrate (WILLS2016 Ex. 3.8, p. 70; the yield of NAPIER2014
Ex. 3.13, p. 105):

`C/F = (f − t) / (c − t)` (1)

Recovery of the component to the concentrate (WILLS2016 Ex. 3.8–3.9, pp. 70–71):

`R = c (f − t) / (f (c − t))` (2)

Variance from independent errors in `f`, `c` and `t` (WILLS2016 Eq. 3.33, p. 71;
NAPIER2014 Eqs 3.34–3.36, p. 97, for the recovery and Eq. 3.42, p. 105, for the split):

`V = (∂/∂f)² V_f + (∂/∂c)² V_c + (∂/∂t)² V_t` (3)

with, for (1), `∂/∂f = 1/(c − t)`, `∂/∂c = −(f − t)/(c − t)²`, `∂/∂t = (f − c)/(c − t)²`,
and for (2), `∂/∂f = c t / (f² (c − t))`, `∂/∂c = −t (f − t) / (f (c − t)²)`,
`∂/∂t = c (f − c) / (f (c − t)²)`. The squared derivatives are the coefficients that
WILLS2016 prints in Ex. 3.9 (`variance_coefficients`).

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `f`, `c`, `t` | `feed`, `concentrate`, `tail` | any common unit (%, g/t, fraction, dilution ratio) | The component in the feed and the two products |
| `σ_f`, `σ_c`, `σ_t` | `sd_feed`, `sd_concentrate`, `sd_tail` | same unit | Standard deviations (default 0) |
| `C/F` | `two_product_split(...).value` | fraction | Mass split to the concentrate |
| `R` | `two_product_recovery(...).value` | fraction | Recovery of the component to the concentrate |

## Parameters

None.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `c − t` | ≠ 0 | — | Eqs (1)–(2) |
| `f` (recovery) | > 0 | — | Eq. (2) |

The split is not clipped to [0, 1]: a value outside it means the component does not
discriminate between the products (WILLS2016 Table 3.2, the Fe row gives −96 %). The
first-order sd is poor when `c − t` is small compared with the errors (WILLS2016
Ex. 3.19 (b): R = 85.6 % ± 20 %).

## Differences from reference software

None known. Moly-Cop `CycloBal_Single` computes one circulating load per size class with
Eq. (1) on the cumulative % passing of the three cyclone streams, and one from the %
solids with Eq. (1) on the reciprocal of the % solids.

## Example

```pycon
>>> from metalurgia.balance import two_product_recovery, two_product_split
>>> s = two_product_split(feed=3.93, concentrate=52.07, tail=0.49)
>>> round(s.value, 4)
0.0667
>>> r = two_product_recovery(feed=0.4, concentrate=21, tail=0.15,
...                          sd_feed=0.013, sd_concentrate=0.13, sd_tail=0.006)
>>> round(100 * r.value, 2), round(100 * r.sd, 2)
(62.95, 1.93)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | The split closes the balance of the component; `R = (C/F)*c/f`; derivatives equal central finite differences; split and sd do not depend on the unit (hypothesis) | 1e-9; derivatives 1e-4 | Pass |
| Reference | WILLS2016 Ex. 3.8 (split 0.067, ratio 15.0, enrichment 13.25, recovery 0.884); Table 3.2, Zn and Fe rows; Ex. 3.9 variance coefficients (Zn 10.25733, 0.00026, 574.7472; Cu 481789.5, 41.88541, 581801.1); Ex. 3.19 (a) and (b); NAPIER2014 Ex. 3.10 (Cu: terms 1.51, 7.9×10⁻⁶, 2.22, sd 1.93 %; Au: 1.12, 6.1×10⁻⁵, 1.66, sd 1.67 %); Ex. 3.13 (yield 76.7 % ± 4.3 % from Sn, 77.8 % ± 0.2 % from the water-solids ratios) | half a unit of the last printed digit | Pass |
| Oracle | `MC3-CycloBal-001` to `-003` (`CycloBal_Single`, base case and two edited copies, one at the edge: circulating load 4.0): the seven per-class circulating loads from the cumulative % passing, their mean, and the load from the reciprocal of the % solids | `flows_rel` 1e-6 | Pass |
| Validity | `c = t`, `f <= 0` for the recovery, negative sd, non-finite values | — | Pass |

Book errata found while transcribing (the tests use the equation, not the misprint):

- WILLS2016 Table 3.2, Cu row: 4.5 / 95.5 % is printed in both printings, but
  `(0.16 − 0.14)/(0.66 − 0.14)` = 3.85 %.
- WILLS2016 Ex. 3.19: in (a) the middle variance term is 7.225×10⁻⁷, printed 7.225×10⁻¹⁰
  (negligible either way); in (b) the prefactor is 3.11675×10⁴, printed 3.11675. Both
  final variances (0.00011 and 0.01044) are right. The confidence interval is printed as
  2σ, not 1.96σ.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Ex. 3.8 (p. 70), Ex. 3.9 and Eq. 3.33 (p. 71), Table 3.2 (p. 72),
  Ex. 3.19 (pp. 86–87).
- `NAPIER2014`: Eqs 3.34–3.36 and Ex. 3.10 (pp. 97–98); Eq. 3.42 and Ex. 3.13 (p. 105).
