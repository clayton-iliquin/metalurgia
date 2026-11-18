---
model_id: classification.partition.plitt
name: Plitt (Reid / Rosin-Rammler) partition curve with bypass
family: classification
maturity: N2
sources: [NAPIER1996, NAPIER2014, KING2001, WILLS2016, WILLS2006]
expected_accuracy: []
oracles: [MC3-CycloSim]
---

# Plitt (Rosin-Rammler) partition curve with bypass

## Purpose

The Rosin-Rammler form of the corrected classification curve used by Plitt's
hydrocyclone model, by Moly-Cop Tools and by many plant studies, with a fines bypass to
the underflow and an optional coarse bypass to the overflow. Used to simulate a
classifier with a known curve and, through `fit_plitt`, to describe a measured or
reconciled partition by `d50c`, `m` and the bypass. Implementation:
`metalurgia.units.classification.PlittClassifier` and the functions
`rosin_rammler_corrected_partition`, `actual_partition`, `corrected_partition`,
`partition_from_streams` and `fit_plitt` in
`metalurgia.units.classification.partition`.

## Equations

Corrected partition to underflow (Reid/Plitt; NAPIER1996 Eq. 12.5, p. 280;
KING2001 Eq. 4.149, p. 119; WILLS2016 Eq. 9.18a, p. 205; NAPIER2014 Eq. 6.18, p. 285):

`c(d) = 1 − exp(−ln 2 * (d / d50c)^m)` (1)

Linearised form (NAPIER1996 Eq. 12.6, p. 281; NAPIER2014 Eq. 6.19):
`ln[ln(1/(1 − c)) / ln 2] = m ln d − m ln d50c`.

Actual partition with a fines bypass `Bf` to underflow and a coarse bypass `Bc` to
overflow (the two short-circuit fractions of King and Juckes, WILLS2016 Eq. 11.9,
p. 263; with `Bc = 0` it is Kelsall's form, NAPIER1996 Eq. 12.3, KING2001 Eq. 4.166):

`P(d) = Bf + (1 − Bf − Bc) c(d)` (2)

The water recovery to underflow `Rf` is a separate parameter; by default
`Bf = Rf` (Kelsall's assumption, NAPIER1996 p. 278).

Measured partition from a reconciled balance (NAPIER1996 Eq. 12.1, p. 276):
`P_i = U_i / F_i`, the underflow solids of class `i` over the feed solids of class `i`.

Representative size of each class: as in `classification.partition.whiten` (geometric
mean of the bounding sieves, `s₀*2^(1/4)` for the top class, `sₙ₋₁/2` for the pan).

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `d50c` | `d50c_um` | µm | Corrected cut size |
| `m` | `m` | — | Sharpness (> 0) |
| `Rf` | `water_to_underflow_frac` | — | Water recovery to underflow |
| `Bf` | `fines_bypass_frac` | — | Fines bypass to underflow; `None` = `Rf` |
| `Bc` | `coarse_bypass_frac` | — | Coarse bypass to overflow (default 0) |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `d50c_um` | process-dependent | fitted or from a cyclone model |
| `m` | about 1.5–3.5 for most hydrocyclones (NAPIER1996 p. 281) | fitted |
| bypasses | 0–0.5 | water balance and fit |

## Validity range

Descriptive curve without a published validity range: no `ModelRangeWarning` for
parameter values. `Bf + Bc ≤ 1` and all fractions in [0, 1], else `ValueError`.

## Differences from reference software

Moly-Cop `CycloSim_Single` (MC3) evaluates Eq. (2) with `Bf = λ*Bpw` and a coarse
bypass `Bpc`; given its `d50c`, `m`, `Bf`, `Bc` and water bypass, the library gives the
same products. One difference: the workbook writes Eq. (1) with the rounded constant
0.693 (as printed in KING2001 Eq. 4.149 and WILLS2016 Eq. 9.18a) instead of `ln 2`
(NAPIER1996 Eq. 12.5). Its nominal `d50c` is then the size where the corrected
partition is `1 − 2^(−0.693/ln 2)` = 0.49995, not 0.5. The library keeps `ln 2`, so that
`c(d50c) = 1/2` holds by definition; the workbook curve is the library curve with
`d50c * (ln 2 / 0.693)^(1/m)` (a relative change of about 1e-4/m), which is what the
oracle test passes. The class sizes follow the convention above.

## Fitting

`fit_plitt(size_um=, partition_frac=, bypass_frac=None, method="nonlinear")`:
unweighted least squares on the actual partition, fitting `d50c`, `m` and (unless fixed)
`Bf`; `method="linearized"` applies the Kelsall correction with the given bypass and
regresses Eq. 12.6 (NAPIER2014 Ex. 6.14 shows both). Standard errors as in
`fit_whiten`.

## Stream-level helpers

Decision record [016](../decisions/016-ayudas-desde-corrientes.md). Wrappers and
definitions on top of this model; they do not change its verification level.

- `split_summary(feed=, underflow=, overflow=None)` returns a `SplitSummary`: class
  sizes, the partition `U_i/F_i` (NAPIER1996 Eq. 12.1; `nan`/`null` for empty classes),
  the solids split, the water recovery to underflow `Rf = W_u/W_f` (WILLS2016
  Ex. 3.17–3.18), and the closure of the three streams when the overflow is given.
- `fit_plitt_from_streams(feed=, underflow=, bypass_frac=None, method="nonlinear")` is
  `split_summary` followed by `fit_plitt`; it returns a `StreamPartitionFit`.
- `PartitionFit.to_params(water_to_underflow_frac=)` and
  `StreamPartitionFit.to_params()` give `PlittCurveParams` with `m = sharpness`, an
  explicit `fines_bypass_frac = bypass_frac` (the fitted bypass is not necessarily
  `Rf`) and `coarse_bypass_frac = 0` (not fitted). The stream version takes `Rf` from
  the streams.

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> from metalurgia.units.classification import (PlittClassifier, PlittCurveParams,
...     fit_plitt_from_streams)
>>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100, solids_pct=60,
...     solids_density_tm3=2.7)
>>> result = PlittClassifier(params=PlittCurveParams(d50c_um=120, m=2.2,
...     water_to_underflow_frac=0.35, fines_bypass_frac=0.2)).run(feed)
>>> fitted = fit_plitt_from_streams(feed=feed, underflow=result.product("underflow"))
>>> params = fitted.to_params()
>>> round(params.d50c_um, 3), round(params.m, 3), round(params.fines_bypass_frac, 3)
(120.0, 2.2, 0.2)
>>> round(params.water_to_underflow_frac, 3)
0.35

```

## Example

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> from metalurgia.units.classification import (PlittClassifier, PlittCurveParams,
...     class_sizes_um, fit_plitt, partition_from_streams)
>>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100, solids_pct=60,
...     solids_density_tm3=2.7)
>>> cyclone = PlittClassifier(params=PlittCurveParams(d50c_um=120, m=2.2,
...                                                   water_to_underflow_frac=0.35))
>>> result = cyclone.run(feed)
>>> under, over = result.product("underflow"), result.product("overflow")
>>> round(under.total_solids_tph, 1), round(over.p80_um, 1), round(under.solids_pct, 1)
(73.2, 100.2, 75.8)
>>> measured = partition_from_streams(feed=feed, underflow=under)
>>> fit = fit_plitt(size_um=class_sizes_um(feed.size_series), partition_frac=measured)
>>> round(fit.d50c_um, 1), round(fit.sharpness, 2), round(fit.bypass_frac, 2)
(120.0, 2.2, 0.35)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Monotonic curve with the cut at `d50c`; bypass and Kelsall correction are inverse; conservation per class and of water; partitions sum to 1; products equal `Stream.split_by_partition` with the exposed partition (H2 revalidation of `core.stream.split`); exact data fitted back by both methods; JSON round trips (hypothesis) | 1e-9 to 1e-12; fit 1e-5 relative | Pass |
| Reference | NAPIER2014 Ex. 6.14 (pp. 285–286): predicted corrected efficiencies at the printed `d50c` 17.017 µm and `m` 2.306, the Solver (non-linear) fit and the linear regression of Eq. 6.19 (slope 2.1585244, intercept −6.173562); KING2001 Ex. 4.5 (pp. 120–121): density correction of `d50c` (10.65 and 6.87 µm), bypass of 18.5 % and recovery to overflow 49.2 %; WILLS2006 Table 9.1 (p. 216): partition from the products (100.0 … 37.2 %) and water recovery `R` = 0.39 (Eq. 9.15); WILLS2016 Ex. 9.2: Kelsall correction | see below | Pass |
| Oracle | `MC3-CycloSim-001` (base case), `-002` (4 cyclones, 62 % solids), `-003` (edge: `m` = 1.31 below the typical 1.5–3.5, fines bypass 0.50, coarse bypass 0.01): class sizes, actual and corrected partition, solids, water, pulp flow, % solids and % passing of both products | rel 1e-6 | Pass |
| Validity | Impossible parameters name the argument; inputs of the fits and of the measured partition are checked | — | Pass |

Tolerances of the references. NAPIER2014 Ex. 6.14 fitted unrounded data, but prints the
efficiencies to 2 decimals (0.998 to 3) and the sizes to 0.1 µm. Each predicted point is
compared within half a printed unit plus the effect of a 0.05 µm size change (local
slope). For the fits, both rounding causes were simulated (Monte Carlo, uniform
rounding errors). At the 95th percentile, in the **non-linear fit** they move `d50c`
and `m` by 0.18 standard error through the efficiencies (the dominant cause), 0.07
through the sizes and 0.19 through both (2000 draws). In the **linearised fit** the
ln ln transform amplifies the rounding near 0 and 1: 0.55 standard error on the slope
and 0.60 on the intercept, almost all from the efficiencies (sizes: 0.09 and 0.11;
4000 draws). Both fits on the printed data are required within 0.25 standard error of
the printed estimates, with their standard errors within 5 %. For the non-linear fit
the bound is what the rounding justifies; for the linearised fit it is stricter than
the rounding justifies, and is kept because the observed deviations are small (0.06
standard error on the slope, 0.07 on the intercept; below 0.07 for the non-linear
fit). KING2001 Ex. 4.5 evaluates the partition with λ = 6.686, a slip for
its own 6.689; the test asserts the exact 0.5082 (printed 0.5079) and the printed 49.2 %.
The logistic curve of that example is `logistic_corrected_partition`; the example tests
the bypass and the density correction shared with this model.

Verification level **N2**: published worked examples reproduced (N1: NAPIER2014 Ex. 6.14,
KING2001 Ex. 4.5, WILLS2006 Table 9.1) and three Moly-Cop cases, one near the edge (N2).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- NAPIER1996, ch. 12, Eqs 12.1, 12.3, 12.5, 12.6 (pp. 276–281).
- NAPIER2014, Ex. 6.14 (pp. 285–286).
- KING2001, Eqs 4.149, 4.166 (pp. 119–122); Ex. 4.5 (pp. 120–121).
- WILLS2016, Eqs 9.18a (p. 205), 11.9 (p. 263); Ex. 9.2 (pp. 206–207).
- WILLS2006, ch. 9, Table 9.1 and Eq. 9.15 (pp. 214–216).
- MC3: Moly-Cop Tools 3.0, `Hydrocyclones/CycloSim_Single.xlsx` (oracle only).
