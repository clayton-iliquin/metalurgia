---
model_id: balance.two_product
name: Two-product balance, split, recovery and their variances
family: balance
maturity: N2
sources: [WILLS2016, NAPIER2014, WILLS2006]
expected_accuracy: []
oracles: [MC3-CycloBal]
---

# Two-product balance

## Purpose

The classical balance of one node with one feed and two products, using one component
measured on the three streams: an assay, the % of a size class, a cumulative % passing
or a dilution ratio. It gives the mass split to the concentrate (or underflow), the
recovery of the component, the circulating load of a classifier in a closed grinding
circuit, and their standard deviations by first-order error propagation. Used as a quick
check of survey data, to estimate a circulating load from each size class or from the
percent solids, and as the reference against which the general reconciliation
(`balance.reconcile.wls`) is tested when it has no redundancy. For a survey with more
than one node or redundant measurements, use `balance.reconcile.wls` and its
`circulating_load`, which use the same convention.
Implementation: `metalurgia.balance.two_product_split`,
`metalurgia.balance.two_product_recovery` and
`metalurgia.balance.two_product_circulating_load`, which return a `TwoProductEstimate`
(value, sd, derivatives, variance terms).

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

Circulating load of a classifier in a closed grinding circuit: the solids returned to
the mill (underflow `U`) per unit of circuit product (overflow `O`, equal to the new feed
at steady state), a ratio (WILLS2016 Ex. 3.15, pp. 84–85, `CL = U/O`; p. 170, expressed
as a ratio or percentage of the new feed). With `s = U/F` from (1), the underflow in the
role of the concentrate (`c = u`, `t = o`):

`CL = s / (1 − s) = (f − o) / (u − f)` (4)

Its derivatives are those of (1) times `1/(1 − s)²`. The component is the % of a size
class (WILLS2016 Ex. 3.15), a cumulative % passing, or the dilution ratio of each stream
(WILLS2016 Ex. 3.18, p. 86); from percent solids `x` the dilution ratio is

`D = (100 − x) / x` (5)

(WILLS2016 Eq. 3.17, p. 60), and the derivative of (4) with respect to `x` takes the
factor `dD/dx = −100/x²`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `f`, `c`, `t` | `feed`, `concentrate`, `tail` | any common unit (%, g/t, fraction, dilution ratio) | The component in the feed and the two products |
| `σ_f`, `σ_c`, `σ_t` | `sd_feed`, `sd_concentrate`, `sd_tail` | same unit | Standard deviations (default 0) |
| `C/F` | `two_product_split(...).value` | fraction | Mass split to the concentrate |
| `R` | `two_product_recovery(...).value` | fraction | Recovery of the component to the concentrate |
| `u`, `o` | `underflow`, `overflow` | as `f` | The component in the classifier underflow and overflow (`two_product_circulating_load`) |
| `x` | `feed`, `underflow`, `overflow` with `quantity="percent_solids"` | % (w/w) | Percent solids, converted with (5) |
| `CL` | `two_product_circulating_load(...).value` | ratio (1.6 = 160 %) | Circulating load `U/O` |

## Parameters

None.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `c − t` | ≠ 0 | — | Eqs (1)–(2) |
| `f` (recovery) | > 0 | — | Eq. (2) |
| `u − f` (circulating load) | ≠ 0 | — | Eq. (4) |
| `x` (percent solids) | > 0 | 100 | Eq. (5) |

The split is not clipped to [0, 1]: a value outside it means the component does not
discriminate between the products (WILLS2016 Table 3.2, the Fe row gives −96 %). The
first-order sd is poor when `c − t` is small compared with the errors (WILLS2016
Ex. 3.19 (b): R = 85.6 % ± 20 %). The same holds for a size class where the three
streams are nearly equal (WILLS2016 Ex. 3.15: the 105 and 74 µm classes give splits of
0.051 and 0.118 against about 0.62 for the others); the circulating load is not clipped
either, and a negative value means the component does not discriminate.

## Differences from reference software

None known. Moly-Cop `CycloBal_Single` computes one circulating load per size class with
Eq. (1) on the cumulative % passing of the three cyclone streams, and one from the %
solids with Eq. (1) on the reciprocal of the % solids.

## Example

```pycon
>>> from metalurgia.balance import (two_product_circulating_load,
...                                 two_product_recovery, two_product_split)
>>> s = two_product_split(feed=3.93, concentrate=52.07, tail=0.49)
>>> round(s.value, 4)
0.0667
>>> r = two_product_recovery(feed=0.4, concentrate=21, tail=0.15,
...                          sd_feed=0.013, sd_concentrate=0.13, sd_tail=0.006)
>>> round(100 * r.value, 2), round(100 * r.sd, 2)
(62.95, 1.93)
>>> cl = two_product_circulating_load(feed=33, underflow=65, overflow=15,
...                                   quantity="percent_solids")
>>> round(cl.value, 2)
2.44

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | The split closes the balance of the component; `R = (C/F)*c/f`; derivatives equal central finite differences; split and sd do not depend on the unit; `CL = s/(1 − s)` closes the balance and its derivatives (component and percent solids) equal finite differences; percent solids give the load of their dilution ratios (hypothesis) | 1e-9; derivatives 1e-4 | Pass |
| Reference | WILLS2016 Ex. 3.8 (split 0.067, ratio 15.0, enrichment 13.25, recovery 0.884); Table 3.2, Zn and Fe rows; Ex. 3.9 variance coefficients (Zn 10.25733, 0.00026, 574.7472; Cu 481789.5, 41.88541, 581801.1); Ex. 3.19 (a) and (b); NAPIER2014 Ex. 3.10 (Cu: terms 1.51, 7.9×10⁻⁶, 2.22, sd 1.93 %; Au: 1.12, 6.1×10⁻⁵, 1.66, sd 1.67 %); Ex. 3.13 (yield 76.7 % ± 4.3 % from Sn, 77.8 % ± 0.2 % from the water-solids ratios); circulating load: WILLS2016 Ex. 3.15 (U/F of the ten size classes, regression U/F 0.616, CL 1.60), Ex. 3.18 (split 0.614 from 55, 41 and 70 % solids), WILLS2006 Ex. 3.10 and 3.11 (CL 2.44 and 1.56 from percent solids) | half a unit of the last printed digit (Ex. 3.18 from the printed, rounded dilution ratios: 1e-3) | Pass |
| Oracle | `MC3-CycloBal-001` to `-003` (`CycloBal_Single`, base case and two edited copies, one at the edge: circulating load 4.0): the seven per-class circulating loads from the cumulative % passing, their mean, and the load from the reciprocal of the % solids; the same loads from `two_product_circulating_load` (cumulative % passing, and `quantity="percent_solids"`) | `flows_rel` 1e-6 | Pass |
| Validity | `c = t`, `f <= 0` for the recovery, negative sd, non-finite values; for the load `u = o`, `u = f`, an unknown `quantity`, a percent solids outside (0, 100] | — | Pass |
| v0.1 | `metal_recovery` equals 100 × `two_product_recovery`, and the v0.1 `circulating_load` equals `two_product_circulating_load` with percent solids (hypothesis); both emit a `DeprecationWarning` naming the replacement | 1e-12; 1e-9 | Pass |

Book errata found while transcribing (the tests use the equation, not the misprint):

- WILLS2016 Table 3.2, Cu row: 4.5 / 95.5 % is printed in both printings, but
  `(0.16 − 0.14)/(0.66 − 0.14)` = 3.85 %.
- WILLS2016 Ex. 3.19: in (a) the middle variance term is 7.225×10⁻⁷, printed 7.225×10⁻¹⁰
  (negligible either way); in (b) the prefactor is 3.11675×10⁴, printed 3.11675. Both
  final variances (0.00011 and 0.01044) are right. The confidence interval is printed as
  2σ, not 1.96σ.

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the two v0.1 functions this entry replaces:

- `metalurgia.metal_recovery`: in the first commit of version 0.1, with no source. It is
  Eq. (2) in percent (WILLS2016 Ex. 3.8–3.9, Eq. 3.33; NAPIER2014 Eqs 3.34–3.36), with
  stricter input checks (`c > t`, `f > t`). Replaced by `two_product_recovery`.
- `metalurgia.circulating_load` (module `hydrocyclone`): in the first commit of version
  0.1, with no source; written as `(1/o − 1/f) / (1/f − 1/u)` on the percent solids. It
  is Eq. (4) on the dilution ratios (5), since `D = 100/x − 1` and the split does not
  change when the component is shifted or scaled; same convention `U/O`. Confirmed by
  WILLS2006 Ex. 3.10 and 3.11 (p. 70) and the `CycloBal_Single` oracle. Replaced by
  `two_product_circulating_load` with `quantity="percent_solids"`. The circuit balances
  of version 0.1 (`hydrocyclone_balance`, the grinding circuits) keep their own copy and
  are not deprecated.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Ex. 3.8 (p. 70), Ex. 3.9 and Eq. 3.33 (p. 71), Table 3.2 (p. 72),
  Ex. 3.19 (pp. 86–87).
- `WILLS2016`, circulating load: Eq. 3.17 (p. 60), Ex. 3.15 (pp. 84–85), Ex. 3.18
  (p. 86), definition in ch. 7 (p. 170).
- `NAPIER2014`: Eqs 3.34–3.36 and Ex. 3.10 (pp. 97–98); Eq. 3.42 and Ex. 3.13 (p. 105).
- `WILLS2006`: Ex. 3.10 and 3.11 (p. 70), circulating load from percent solids.
