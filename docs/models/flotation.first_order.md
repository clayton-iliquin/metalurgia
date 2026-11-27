---
model_id: flotation.first_order
name: First-order batch flotation kinetics
family: flotation
maturity: N1
sources: [WILLS2016, NAPIER2014, KING2001]
expected_accuracy: []
oracles: []
---

# First-order batch flotation kinetics

## Purpose

The cumulative recovery of a floatable mineral against flotation time in a batch
laboratory test, and the rate constant and maximum recovery that describe it. The rate
constant measures floatability: it compares reagent schemes or ores, and it is the input
of the recovery of a cell or a bank (entry `flotation.bank`). The same
equation gives the recovery of a cell in plug flow, with the residence time as the time.
Implementation: `metalurgia.calc.first_order_recovery_pct` evaluates the model and
returns a `CalcResult` (value, first-order sd, derivatives, variance terms and validity
report), the pattern of every calculation of `metalurgia.calc`;
`metalurgia.calc.fit_first_order` fits it to the cumulative recoveries of a test and
returns a `FlotationKineticsFit`, the pattern of every fit of the package.

## Equations

Cumulative recovery after a flotation time `t`, with a maximum recovery `R∞` (WILLS2016
Eq. 12.51, p. 323; NAPIER2014 Eq. 6.14, p. 267), in %:

`R = R∞ (1 − exp(−k t))` (1)

With `R∞ = 100 %` (the default) it is the batch solution of first-order kinetics
(WILLS2016 Eq. 12.26, p. 297, from Eqs 12.22–12.25; KING2001 Eqs 9.111–9.112, p. 338,
as the fraction remaining `exp(−k t)`) and the recovery of a cell in plug flow with mean
residence time `τ = t` (WILLS2016 Eq. 12.27, p. 298).

The standard deviation of (1) comes from first-order propagation of independent errors
in the arguments (NAPIER2014 Eq. 3.31, p. 95): `sd² = Σ (∂R/∂x)² sd_x²`, with
`∂R/∂t = R∞ k exp(−k t)`, `∂R/∂k = R∞ t exp(−k t)` and `∂R/∂R∞ = 1 − exp(−k t)`. The
fitted `R∞` and `k` of one test are correlated; passing their standard errors as
independent sds ignores that covariance.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `t` | `time_min` | min | Flotation time of a batch test (cumulative), or residence time in plug flow |
| `k` | `rate_constant_per_min` | 1/min | First-order flotation rate constant |
| `R∞` | `max_recovery_pct` | % | Maximum recovery: the recovery after an infinite flotation time (default 100) |
| `R` | `first_order_recovery_pct(...).value`, `recovery_pct` (fit input) | % | Cumulative recovery |
| `sd_x` | `sd_time_min`, `sd_rate_constant_per_min`, `sd_max_recovery_pct` | as `x` | Standard deviations (default 0) |

## Parameters

| Parameter | Typical range | How it is obtained (fitted / measured / default) |
|---|---|---|
| `k` | — | Fitted to a batch test (`fit_first_order`) |
| `R∞` | 0–100 % | Fitted to a batch test, or the default 100 % of the simple model |

## Fitting

`fit_first_order(time_min=, recovery_pct=)`: unweighted least squares on the recovery
in %, fitting `R∞` bounded to [0, 100] % and `k > 0` (trust-region reflective, `k` as
a logarithm, from the best point of a log grid of `k` from 0.001 to 100 1/min), as the
Solver solution of NAPIER2014 (Eq. 6.14, p. 267; the constraint `Rmax <= 100 %`,
p. 269). Standard errors from the Jacobian at the solution, `s² (JᵀJ)⁻¹` with
`s² = SSE / (n − 2)` (the linearised estimate of NAPIER2014 Ex. 6.10, p. 274, and Excel
Hint 6.4, p. 275). A maximum recovery that ends on a bound is listed in `at_bound` and
has no standard error (the standard error of `k` is then computed with `R∞` fixed): at
100 %, the data ask for a maximum recovery above 100 % and the fit is the simple model
(WILLS2016 Eq. 12.26). The points may be in any order and may repeat a time
(replicates); at least 3 points and 2 different positive times are required.
`FlotationKineticsFit.recovery_pct(time_min=)` evaluates the fitted curve, without an sd
(after its `model`: the same class holds the fits of `flotation.klimpel`).
Weights, confidence intervals and the comparison with other kinetic models are not part
of this entry.

## Validity range

No registered source gives a validity range, so none is declared: `validity` is always
empty and `warn` never emits a warning (it is accepted like in every calculation of
`metalurgia.calc`).

| Variable | Min | Max | Source |
|---|---|---|---|
| `t` | 0 | — | Physical |
| `k` | > 0 | — | Physical |
| `R∞` | 0 % | 100 % | Physical (the fit bounds it to the same interval) |

A value outside these limits raises `ValueError`. The model assumes a single rate
constant; WILLS2016 (p. 323) shows that a single `k` does not describe every point of
its test, which is why `R∞` is fitted, and gives models with a distribution of rate
constants: Klimpel's model (Eq. 12.53) is the entry `flotation.klimpel`, whose fit
returns this `FlotationKineticsFit` with `model="klimpel"`; the two-component model
(Eq. 12.52) is not in the library.

## Differences from reference software

None known: no oracle case of a registered reference software covers flotation
kinetics, so the entry has no oracle and stays at N1 (ROADMAP 5).

## Example

```pycon
>>> from metalurgia.calc import first_order_recovery_pct, fit_first_order
>>> times = [0.5, 1, 1.5, 2, 4, 6.5, 10, 14, 20]
>>> recoveries = [37.25, 59.28, 74.38, 82.77, 95.53, 96.85, 97.47, 97.96, 98.29]
>>> fit = fit_first_order(time_min=times, recovery_pct=recoveries)
>>> round(fit.max_recovery_pct, 2), round(fit.rate_constant_per_min, 2), fit.at_bound
(97.7, 0.95, ())
>>> {name: round(e, 3) for name, e in fit.std_errors.items()}
{'max_recovery_pct': 0.209, 'rate_constant_per_min': 0.008}
>>> r = first_order_recovery_pct(time_min=2.3, rate_constant_per_min=1.0)
>>> round(r.value, 1), r.validity.ok
(90.0, True)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives equal central finite differences; `sd²` equals the sum of the variance terms; `R` rises with `t` up to `R∞`; doubling `k` equals doubling `t`; JSON round trip of `CalcResult` (hypothesis). The fit recovers exact model data, is the least-squares minimum on noisy data, does not depend on the order of the points, reports `R∞` at 100 % in `at_bound`, and its standard errors equal those of scipy's `curve_fit`; JSON round trip of `FlotationKineticsFit` | 1e-12 to 1e-6; derivatives 1e-5 relative; standard errors 1e-4 relative | Pass |
| Reference | WILLS2016 Table 12.6 (p. 307), plug flow: `kA` 1 and `kB` 0.1 1/min at 2.3 min give `RA` 0.90, `RB` 0.21 and a separation efficiency of 0.69 (no warning). WILLS2016 Appendix VI (pp. 487–488) and p. 323: see below | half a unit of the last printed digit | Pass |
| Oracle | None (no reference software) | — | — |
| Validity | No range is declared and no warning is emitted; impossible inputs, negative sd and invalid fit points name the argument; `FlotationKineticsFit.from_dict` checks | — | Pass |
| v0.1 | `fit_garcia_zuniga` gives the same `Rmax` and `k` as the replacement (hypothesis) and emits a `DeprecationWarning` naming it | 1e-6 relative | Pass |

The Appendix VI comparison: WILLS2016 p. 323 prints the best-fit parameters of (1) to
the cumulative galena recoveries of Appendix VI (p. 488) as `R∞` 97.62 % and `k`
0.95 1/min. The library fits `k` 0.95 1/min, as printed, and `R∞` 97.70 %; its sum of
squares (1.440) is below that of the printed pair (1.492), so the printed pair is not
the unweighted least-squares solution, and the objective of the book's Solver run is not
stated. With `k` held at the printed 0.95 1/min, the least-squares `R∞` is 97.64 %: the
printed pair lies on the valley of the sum of squares, along which `R∞` and `k` trade off
(their fitted correlation is −0.55), so a rounded `k` or a Solver run stopped early
explains 97.62. The test checks `k` to the printed digit and `R∞` within 0.1 %. The rate
constant 0.88 1/min of the disappearance plot (`ln(1 − R)` against `t`, WILLS2016
p. 323 and Appendix VI, p. 488, from the points up to 2 min) is not uniquely
reproducible: a straight line through those four points gives 0.868 with a free
intercept and 0.892 through the origin, and the line fitted is not stated; it is not a
test case.

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the v0.1 function this entry replaces (module
`flotation`). It was added in version 0.1 with *Physicochem. Probl. Miner. Process.*
57(6), 2021, eqs 2–3, and Dowling et al. (1985) as its sources, neither registered in
`docs/references.md`; its legacy tests use the parameters of Table 5 of that article in
round trip.

- `metalurgia.fit_garcia_zuniga(times, recoveries)`: Eq. (1), confirmed by WILLS2016
  Eq. 12.51 and NAPIER2014 Eq. 6.14. It minimises the same unweighted sum of squares by
  a grid and a golden-section search over `k`, with `Rmax` solved for each `k` and
  clamped to 100 % without saying so; it returns the fitted values and `R²`, with no
  standard error and no `at_bound`, and requires positive, strictly increasing times.
  Replaced by `fit_first_order`, which gives the same values and reports the bound.

`fit_klimpel` (WILLS2016 Eq. 12.53) and `bank_recovery` (WILLS2016 Eq. 12.46) are not
deprecated by this entry: `bank_recovery` is deprecated by `flotation.bank`, and
`fit_klimpel` by `flotation.klimpel`.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `WILLS2016`: Eqs 12.22–12.26 (p. 297, batch first-order kinetics); Eq. 12.27 (p. 298,
  plug flow); Table 12.6 (p. 307); Eq. 12.51, the best-fit parameters of Appendix VI and
  the disappearance plot (p. 323); Appendix VI (pp. 487–488, batch test data).
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors);
  Eq. 6.14 (p. 267, first-order rate equation fitted by non-linear least squares); the
  constraint `Rmax <= 100 %` of the Solver fit (p. 269); Ex. 6.10 (p. 274) and Excel
  Hint 6.4 (p. 275, standard errors of a non-linear fit).
- `KING2001`: Eqs 9.111–9.112 (p. 338, batch first-order flotation).
