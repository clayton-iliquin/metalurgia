---
model_id: flotation.klimpel
name: Klimpel batch flotation kinetics
family: flotation
maturity: N0
sources: [WILLS2016, NAPIER2014]
expected_accuracy: []
oracles: []
---

# Klimpel batch flotation kinetics

## Purpose

The cumulative recovery of a floatable mineral against flotation time in a batch
laboratory test when a single rate constant does not describe every point: Klimpel's
model spreads the first-order rate constants of the mineral evenly from 0 to a maximum
`K` (a rectangular distribution). Its two parameters, `R∞` and `K`, compare reagent
schemes or ores like those of the first-order model (entry `flotation.first_order`),
but `K` is the maximum of the distribution, not a mean, and is not comparable with a
first-order `k`. Implementation: `metalurgia.calc.klimpel_recovery_pct` evaluates the
model and returns a `CalcResult`; `metalurgia.calc.fit_klimpel` fits it to the
cumulative recoveries of a test and returns the `FlotationKineticsFit` of the
first-order entry with `model="klimpel"`.

## Equations

Cumulative recovery after a flotation time `t`, with a maximum recovery `R∞` and a
maximum rate constant `K` (WILLS2016 Eq. 12.53, p. 323), in %:

`R = R∞ (1 − (1 − exp(−K t)) / (K t))` (1)

with `R = 0` at `t = 0`. Eq. (1) is the first-order recovery
`R∞ (1 − exp(−k t))` (WILLS2016 Eq. 12.51, p. 323) averaged over rate constants `k`
spread evenly between 0 and `K`; the source states the rectangular distribution and its
maximum, and the tests check the average by numerical integration. Consequences used as
checks: for small `K t`, `R ≈ R∞ K t / 2` (half the initial rate of a first-order model
with `k = K`); for large `K t`, `R∞ − R ≈ R∞ / (K t)`, a slower approach to `R∞` than the
exponential one of the first-order model; and `R` lies below the first-order recovery
with `k = K / 2`, the mean of the distribution.

The standard deviation of (1) comes from first-order propagation of independent errors
in the arguments (NAPIER2014 Eq. 3.31, p. 95): `sd² = Σ (∂R/∂x)² sd_x²`, with
`f(x) = 1 − (1 − exp(−x)) / x`, `f′(x) = (1 − (1 + x) exp(−x)) / x²`,
`∂R/∂t = R∞ K f′(K t)`, `∂R/∂K = R∞ t f′(K t)` and `∂R/∂R∞ = f(K t)`. Below
`K t = 0.1` the library sums `f` and `f′` as their power series, because the closed
forms lose digits to cancellation there. The fitted `R∞` and `K` of one test are
correlated; passing their standard errors as independent sds ignores that covariance.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `t` | `time_min` | min | Flotation time of a batch test (cumulative) |
| `K` | `rate_constant_per_min` | 1/min | Maximum rate constant of the rectangular distribution |
| `R∞` | `max_recovery_pct` | % | Maximum recovery: the recovery after an infinite flotation time (default 100) |
| `R` | `klimpel_recovery_pct(...).value`, `recovery_pct` (fit input) | % | Cumulative recovery |
| `sd_x` | `sd_time_min`, `sd_rate_constant_per_min`, `sd_max_recovery_pct` | as `x` | Standard deviations (default 0) |

## Parameters

| Parameter | Typical range | How it is obtained (fitted / measured / default) |
|---|---|---|
| `K` | — | Fitted to a batch test (`fit_klimpel`) |
| `R∞` | 0–100 % | Fitted to a batch test, or the default 100 % |

## Fitting

`fit_klimpel(time_min=, recovery_pct=)` uses the fit of `fit_first_order` (card
`flotation.first_order`) with (1) as the model: unweighted least squares on the
recovery in %, `R∞` bounded to [0, 100] % and `K > 0` (trust-region reflective, `K` as
a logarithm, from the best point of a log grid of `K` from 0.001 to 100 1/min), standard
errors `s² (JᵀJ)⁻¹` with `s² = SSE / (n − 2)` (NAPIER2014 Ex. 6.10, p. 274, and Excel
Hint 6.4, p. 275), and a maximum recovery that ends on a bound listed in `at_bound` with
no standard error. The points may be in any order and may repeat a time; at least 3
points and 2 different positive times are required. `FlotationKineticsFit.recovery_pct`
evaluates the fitted curve after its `model`, without an sd. The sum of squares is
flatter along `K` than in the first-order fit: two runs that differ only in the order
of the points agree to about 1e-9 (relative) in `K`, far below its standard error.

## Validity range

No registered source gives a validity range, so none is declared: `validity` is always
empty and `warn` never emits a warning (it is accepted like in every calculation of
`metalurgia.calc`).

| Variable | Min | Max | Source |
|---|---|---|---|
| `t` | 0 | — | Physical |
| `K` | > 0 | — | Physical |
| `R∞` | 0 % | 100 % | Physical (the fit bounds it to the same interval) |

A value outside these limits raises `ValueError`. The choice between this model and the
first-order one (or the two-component model of WILLS2016 Eq. 12.52, p. 323, not in the
library) is the user's: the entry gives no test to compare them.

## Differences from reference software

None known: no oracle case of a registered reference software covers flotation
kinetics, so the entry has no oracle.

## Example

```pycon
>>> from metalurgia.calc import fit_klimpel, klimpel_recovery_pct
>>> times, recoveries = [0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5]
>>> fit = fit_klimpel(time_min=times, recovery_pct=recoveries)
>>> fit.model, round(fit.max_recovery_pct, 1), round(fit.rate_constant_per_min, 2)
('klimpel', 93.7, 1.53)
>>> {name: round(e, 3) for name, e in fit.std_errors.items()}
{'max_recovery_pct': 0.865, 'rate_constant_per_min': 0.051}
>>> r = klimpel_recovery_pct(time_min=3, rate_constant_per_min=1.53, max_recovery_pct=93.7,
...                          sd_rate_constant_per_min=0.05)
>>> round(r.value, 1), round(r.sd, 1), r.validity.ok
(73.5, 0.6, True)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives equal central finite differences; `sd²` equals the sum of the variance terms; `f` and `f′` equal a 50-digit evaluation of their closed forms from `K t` = 1e-12 to 1000, on both sides of the switch at 0.1; at `t = 0`, `R = 0` and `∂R/∂t = R∞ K / 2`; for `K t` = 1e-7, `R = R∞ K t / 2`; for `K t` = 10⁶, `R∞ − R = R∞ / (K t)`; (1) equals the first-order recovery averaged over `k` in [0, `K`] (numerical quadrature) and lies below the first-order recovery at `K / 2`; `R` rises with `t` up to `R∞`; doubling `K` equals doubling `t`; JSON round trip of `CalcResult` (hypothesis). The fit recovers known parameters from exact synthetic data, is the least-squares minimum on noisy data, does not depend on the order of the points, reports `R∞` at 100 % in `at_bound`, and its standard errors equal those of scipy's `curve_fit`; JSON round trip of `FlotationKineticsFit` with `model="klimpel"` | 1e-14 to 1e-6; quadrature 1e-10; derivatives 1e-5 relative; standard errors 1e-4 relative | Pass |
| Reference | None: WILLS2016 (p. 323) publishes (1) with no worked example, and no other registered source gives the model | — | — |
| Oracle | None (no reference software) | — | — |
| Validity | No range is declared and no warning is emitted, also when `K t` overflows; impossible inputs, negative sd and invalid fit points name the argument | — | Pass |
| v0.1 | `fit_klimpel` gives the same `Rmax` and `K` as the replacement (hypothesis), also when its `Rmax` is clamped to 100 %, and emits a `DeprecationWarning` naming it | 1e-6 relative | Pass |

Verification level **N0**. The model is implemented and its invariants and validity
checks pass, but it reproduces no published worked example (N1): the registered books
publish the equation only, so the code is checked against its mathematics (the limits
in `t`, its relation to the first-order model, the recovery of known parameters by the
fit) and against the v0.1 function. The owner accepted this entry at N0 (2026-11-27).
Being N0, it stays outside the set of models the agent layer exposes by default
(ROADMAP 5). Route to N1: a worked example of Klimpel's model (fitted parameters with
their data) in a registered F1/F2 source, or an oracle.

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the v0.1 function this entry replaces (module
`flotation`). It was added in version 0.1 with *Physicochem. Probl. Miner. Process.*
57(6), 2021, eq. 3, and Dowling et al. (1985) as its sources, neither registered in
`docs/references.md`; it attributes the model to Klimpel (1984), while WILLS2016 (p. 323)
cites Klimpel (1980). Its legacy tests use the Klimpel parameters of Table 5 of that
article in round trip.

- `metalurgia.fit_klimpel(times, recoveries)`: Eq. (1), confirmed by WILLS2016
  Eq. 12.53, with `k` the maximum rate constant. It minimises the same unweighted sum of
  squares by a grid and a golden-section search over `k`, with `Rmax` solved for each
  `k` and clamped to 100 % without saying so; it returns the fitted values and `R²`,
  with no standard error and no `at_bound`, and requires positive, strictly increasing
  times. Replaced by `metalurgia.calc.fit_klimpel`, which gives the same values and
  reports the bound.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Eq. 12.51 (first-order recovery with a maximum recovery), Eq. 12.52
  (two-component model) and Eq. 12.53 (Klimpel's model, rectangular distribution of the
  rate constant with maximum `K`), all on p. 323.
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors);
  Ex. 6.10 (p. 274) and Excel Hint 6.4 (p. 275, standard errors of a non-linear fit).
