---
model_id: classification.partition.whiten
name: Whiten efficiency (partition) curve with bypass (JK 210/211)
family: classification
maturity: N1
sources: [NAPIER1996, NAPIER2014, JKSM6, WILLS2016]
expected_accuracy: []
oracles: []
---

# Whiten efficiency curve with bypass

## Purpose

Describes how a classifier (hydrocyclone, DSM screen, any size separator) splits each
size class between a fine product (overflow) and a coarse product (underflow), with a
fixed corrected cut size `d50c`, a sharpness `α`, an optional fish-hook `β` and the
bypass of fines with the water. Used to simulate a classifier whose curve is known and,
with the fit function, to describe a measured or reconciled partition (plant survey) by
three numbers that can be compared with a model. Implementation:
`metalurgia.units.classification.WhitenClassifier` (unit) and the functions
`whiten_corrected_partition`, `actual_partition`, `corrected_partition` and
`fit_whiten` in `metalurgia.units.classification.partition`.

## Equations

Library convention: the **partition** of a size class is the fraction of the feed of
that class that reports to the **underflow** (coarse product). JKMRC sources write the
same curves as efficiency to overflow, `Eo = 1 − partition`.

Reduced size `x = d / d50c`. Whiten corrected efficiency to overflow with fish-hook
(NAPIER1996 Eq. 12.11, p. 284; JKSM6 M200.11):

`Eoc(x) = (1 + β β* x)(e^α − 1) / (e^(α β* x) + e^α − 2)` (1)

with `β*` fixed by `Eoc(1) = 1/2` (NAPIER1996 p. 284; JKSM6 M200.13), solved
numerically; `β = 0` gives `β* = 1` and Eq. 12.9 (NAPIER1996 p. 282; JKSM6 M200.12).
Corrected partition to underflow: `c(x) = 1 − Eoc(x)` (NAPIER1996 Eq. 12.7, p. 281).

Actual partition with bypass (Kelsall; NAPIER1996 Eqs 12.3–12.4, p. 278;
NAPIER2014 Eq. 6.17, p. 272):

`P(x) = B + (1 − B) c(x)` (2)

`B` is the fraction of each size class that bypasses classification with the water to
the underflow. JK model 210 takes `B = Rf`, the water recovery to underflow (`C = 1 − Rf`
is the water split to overflow, JKSM6 model 210); model 211 sets the fines split
separately (`F`, fines to overflow, so `B = 1 − F`) and keeps `C` for the water. With
`β > 0`, Eq. (1) can exceed 1 at fine sizes; as in JKSimMet (NAPIER1996 p. 284) the
actual efficiency to overflow is truncated at 1, i.e. `P ≥ 0`, and the result reports it
as a validity issue.

Kelsall correction of a measured partition (NAPIER1996 Eq. 12.3):
`c = (P − B) / (1 − B)`.

Representative size of a size class (needed to evaluate the curve on a `Stream`):
the geometric mean of the two sieves that bound it; for the top class (above the
coarsest sieve `s₀`) the geometric mean of `s₀` and `√2*s₀`; for the pan (below the
finest sieve `sₙ₋₁`) `sₙ₋₁/2`. The same convention as Moly-Cop `CycloSim_Single` (MC3),
recorded in the result as `curves["size_um"]`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `d` | `size_um` | µm | Representative particle size of a class |
| `d50c` | `d50c_um` | µm | Corrected cut size |
| `α` | `alpha` | — | Sharpness (> 0) |
| `β` | `beta` | — | Fish-hook parameter (≥ 0) |
| `β*` | `beta_star` (quantity) | — | Computed from `α`, `β` |
| `Rf` | `water_to_underflow_frac` | — | Water recovery to underflow, in [0, 1] |
| `B` | `fines_bypass_frac` | — | Bypass of each class to underflow; `None` = `Rf` (JK 210) |
| `P` | `partition["underflow"]` | — | Actual partition to underflow, per class |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `d50c_um` | process-dependent | fitted (survey) or from a cyclone model |
| `alpha` | 0.5–4 (JKSM6, fitting of model 200); > 5 very sharp | fitted |
| `beta` | 0 (default); 0.01–0.5 if a fish-hook is seen (JKSM6) | fixed by trial |
| `water_to_underflow_frac` | measured or fitted | survey (water balance) |

## Validity range

The curve is descriptive and has no published validity range of its own: no
`ModelRangeWarning` for parameter values. The one validity issue is the truncation of
the fish-hook at an efficiency to overflow of 1 (NAPIER1996 p. 284). Impossible inputs
(`d50c_um ≤ 0`, `alpha ≤ 0`, `beta < 0`, fractions outside [0, 1]) raise `ValueError`.

## Differences from reference software

JKSimMet 6.2 (models 210/211) is the oracle; its cases are deferred to H2b
(decision record 013). JKSimMet takes `d50c` in mm and the water split in % to overflow.

## Fitting

`fit_whiten(size_um=, partition_frac=, bypass_frac=None, beta=0.0)`: unweighted least
squares on the actual partition (Levenberg-Marquardt), fitting `d50c`, `α` and (unless
fixed) the bypass `B`, as in NAPIER2014 Ex. 6.9–6.10. Standard errors from the Jacobian
at the solution, `s² (JᵀJ)⁻¹` with `s² = SSE / (n − p)` (the linearised estimate that
Minitab and SolvStat print in NAPIER2014 Ex. 6.10 and Excel Hint 6.4). Confidence
intervals, weights and model comparison are H4b.

## Stream-level helpers

Decision record [016](../decisions/016-ayudas-desde-corrientes.md). Wrappers and
definitions on top of this model; they do not change its verification level.

- `split_summary(feed=, underflow=, overflow=None)`: see the card
  [`classification.partition.plitt`](classification.partition.plitt.md).
- `fit_whiten_from_streams(feed=, underflow=, bypass_frac=None, beta=0)` is
  `split_summary` followed by `fit_whiten`; it returns a `StreamPartitionFit`.
- `to_params()` gives `WhitenParams` in the JK 211 form: `alpha = sharpness`, the same
  `beta`, and `fines_bypass_frac = bypass_frac`, with `Rf` from the streams (or the
  value given to `PartitionFit.to_params(water_to_underflow_frac=)`).

## Example

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> from metalurgia.units.classification import (WhitenClassifier, WhitenParams,
...     class_sizes_um, fit_whiten, partition_from_streams)
>>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100, solids_pct=60,
...     solids_density_tm3=2.7)
>>> cyclone = WhitenClassifier(params=WhitenParams(d50c_um=120, alpha=3.5,
...                                                water_to_underflow_frac=0.35))
>>> result = cyclone.run(feed)
>>> round(result.product("underflow").total_solids_tph, 1)
73.6
>>> measured = partition_from_streams(feed=feed, underflow=result.product("underflow"))
>>> fit = fit_whiten(size_um=class_sizes_um(feed.size_series), partition_frac=measured)
>>> round(fit.d50c_um, 1), round(fit.sharpness, 2), round(fit.bypass_frac, 2)
(120.0, 3.5, 0.35)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Cut at `d50c` for any `α`, `β`; monotonic in [0, 1] without fish-hook; bypass and Kelsall correction are inverse; conservation of solids per class and water, partitions sum to 1; products equal `Stream.split_by_partition` with the exposed partition (H2 revalidation of `core.stream.split`); exact data are fitted back; JSON round trips (hypothesis) | 1e-9 to 1e-12; fit 1e-5 relative | Pass |
| Reference | NAPIER2014 Ex. 6.9 (p. 272): predicted efficiencies at the printed parameters; Ex. 6.9–6.10 (pp. 272–275): fitted `Rf`, `α`, `d50c` and their standard errors; WILLS2016 Ex. 9.2 (pp. 206–207): Kelsall correction with `Rf` = 0.32 | see below | Pass |
| Oracle | JKSimMet models 210/211: deferred to H2b (decision record 013) | — | Pending |
| Validity | Impossible parameters name the argument; fish-hook truncation reported with `ModelRangeWarning` | — | Pass |

Tolerances of the references (ROADMAP 6.4 allows a justified change). NAPIER2014 prints
the sizes of Ex. 6.9 to 0.1 µm but its spreadsheet used the unrounded sizes; at the
steep part of the curve a 0.05 µm change moves the efficiency by up to 0.16 %, so each
predicted point is compared within half a printed unit plus that effect, computed from
the local slope. A fit on the printed data cannot repeat the printed estimates to the
last digit (SST 23.96 instead of 24.55): the book fitted unrounded data, while the
printed sizes are rounded to 0.1 µm and the efficiencies to 0.1 %. Monte Carlo with
uniform rounding errors (1000 draws) moves the fitted parameters by at most 0.08
standard error at the 95th percentile (sizes 0.07, efficiencies 0.03); the test
requires each fitted parameter within 0.1 standard error of the printed one and the
standard errors within 5 % of the Minitab ones. WILLS2016 Ex. 9.2 corrects unrounded partitions; correcting the
printed (rounded) ones allows 0.125 points.

Verification level **N1**: published worked examples reproduced (NAPIER2014 Ex. 6.9–6.10;
WILLS2016 Ex. 9.2 for the bypass correction). N2 needs JKSimMet cases (models 210/211),
deferred to H2b.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- NAPIER1996, ch. 12, Eqs 12.3–12.4, 12.7, 12.9, 12.11 (pp. 278–284).
- NAPIER2014, Ex. 6.9 (p. 272) and Ex. 6.10 (pp. 274–275).
- JKSM6: JKSimMet 6 help, models 200/201 (M200.11–M200.13) and 210/211.
- WILLS2016, Ex. 9.2 (pp. 206–207), Kelsall correction of a measured partition.
