---
model_id: balance.compare
name: Comparison of an equipment model with a reconciled survey
family: balance
maturity: N0
sources: [NARASIMHAN2000, NAPIER1996]
expected_accuracy: []
oracles: []
---

# Comparison of an equipment model with a reconciled survey

## Purpose

Connects the balance with the equipment models: the measured (reconciled) partition of
a classifier node, a partition curve fitted to it that becomes unit parameters, and a
class-by-class comparison of a unit's products with the balanced streams. It answers
"does this model, with these parameters, reproduce my survey?". Implementation:
`metalurgia.balance.node_partition`, `fit_node_partition` and `compare_unit`
(decision records 015 and 016).

## Equations

- Partition of a node to an output `o`, class `k`: `P_k = S_o r_ok / Σ_in S r_k`
  (NAPIER1996 Eq. 12.1, the measured partition), through
  `metalurgia.units.classification.split_summary` on the mixed inputs; its sd is the
  first-order sd from the reconciliation covariance.
- `fit_node_partition` is `fit_plitt` or `fit_whiten` on that partition (unweighted, as
  in H2); `to_params()` uses the reconciled water recovery of the node.
- `compare_unit` runs the unit on the balanced feed (`run(..., warn=False)`) and, for
  every product and class, `z = (model − balanced) / sd(balanced)`. The critical value
  is Šidák-corrected over the compared classes (NARASIMHAN2000 Eq. 7-7); classes above it
  are reported as `"model_mismatch"`.

## Symbols and units

| Symbol | Key | Unit | Description |
|---|---|---|---|
| `P_k` | `partition_frac` | fraction | Partition of class `k` to the output |
| `r_ok` | `retained_pct` | % | % retained of class `k` in output `o` |
| `z` | `Compared.z` | — | Residual in units of the balance sd |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `alpha` | 0.01–0.10 | Chosen (default 0.05) |
| `products` | — | Unit product name → survey stream id, given explicitly |

## Validity range

`z` includes only the uncertainty of the balance, not that of the model parameters, so
it overstates a mismatch when the parameters were fitted to the same survey. The fits
are unweighted; weighted fits with the reconciled sd are for H4b.

## Differences from reference software

None compared (N0).

## Example

```pycon
>>> from metalurgia.balance import (compare_unit, fit_node_partition, read_survey_csv,
...     reconcile)
>>> from metalurgia.units.classification import PlittClassifier
>>> result = reconcile(read_survey_csv("examples/surveys/cyclone_survey"))
>>> fitted = fit_node_partition(result, node="cyclone", product="cu")
>>> round(fitted.fit.d50c_um), round(fitted.fit.sharpness, 1)
(108, 2.3)
>>> unit = PlittClassifier(params=fitted.to_params())
>>> comparison = compare_unit(result, node="cyclone", unit=unit,
...                           products={"underflow": "cu", "overflow": "co"})
>>> comparison.flagged, round(comparison.max_abs_retained_pct, 1)
((), 1.7)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | A survey simulated with `PlittClassifier` and reconciled: `node_partition` equals the unit's partition, `compare_unit` residuals are zero, `fit_node_partition` recovers `d50c`, `m` and the bypass and `to_params()` the water recovery; same with the Whiten curve; JSON round trips (hypothesis) | 1e-7 to 1e-5 | Pass |
| Validity | A wrong cut size is reported as `model_mismatch`; every argument is checked | — | Pass |

N0: it builds on functions at N1/N2 (`balance.reconcile.wls`, the partition curves); no
published worked example of the comparison itself.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `NAPIER1996`: Eq. 12.1 (p. 276), the measured partition.
- `NARASIMHAN2000`: Eq. 7-7 (p. 181), the Šidák correction.
