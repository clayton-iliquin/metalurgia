---
model_id: core.psd.rosin_rammler
name: Rosin-Rammler size distribution and fit
family: core
maturity: N2
sources: [ROSIN1933, NAPIER1996, NAPIER2014, MC3]
expected_accuracy: []
oracles: [MC3-GGSRR-RR]
---

# Rosin-Rammler size distribution

## Purpose

Two-parameter description of a particle size distribution, used to summarise sieve
analyses, to smooth them, and to estimate sizes outside the measured sieves (with
care). Implementation: `metalurgia.core.psd.rosin_rammler_passing_pct`,
`fit_rosin_rammler`, `RosinRammlerFit`; on a stream, `Stream.fit_rosin_rammler()`.

## Equations

Cumulative percent passing (ROSIN1933; NAPIER1996, Appendix 3, Eq. A3.5, p. 385, written
there for % retained, with `a` = k and `b` = n):

`F(x) = 100 * (1 − exp(−(x / k)ⁿ))` (1)

At `x = k`, `F = 100 (1 − 1/e) = 63.21 %`. Inverse (passing size at `P` %):

`x_P = k * (−ln(1 − P/100))^(1/n)` (2), e.g. `x₈₀ = k (ln 5)^(1/n)`.

**Fit.** Equation (1) is linearised as

`ln(−ln(1 − F/100)) = n * ln x − n * ln k` (3)

and fitted by ordinary least squares on the points given; `R²` is that of the linearised
regression. Every point must satisfy 0 < F < 100 (equation (3) is undefined at 0 % and
100 %).

**Fitting methods** (decision 008), chosen with `method=`:

| Method | Minimises | Reproduces |
|---|---|---|
| `"linearized"` (default) | Squared error of equation (3) | Moly-Cop Tools 3.0 (`MC3-GGSRR-*-RR-*`), v0.1 results |
| `"nonlinear"` | Squared error in % passing, unweighted, all points; started from the linearised fit | NAPIER1996, Table A3.2 (crusher and AG mill products) |

The two criteria give different parameters on the same data (crusher product of
NAPIER1996: k = 9.06 mm linearised, 10.4 mm nonlinear). `r_squared` is computed where the
fit was made, and the result records `method`. A nonlinear fit that does not converge
raises `ConvergenceError`. `Stream.fit_rosin_rammler()` uses the sieves with 0 < F < 100 and pairs each
cumulative passing with its sieve aperture (the definition of cumulative passing).

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `x` | `size_um` / `sizes_um` | µm | Particle size |
| `F` | `passing_pct` | % | Cumulative percent passing |
| `k` | `k_um` | µm | Size modulus: size at 63.2 % passing |
| `n` | `n` | — | Distribution spread (uniformity) |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `k_um` | 10 µm – 100 mm | Fitted |
| `n` | 0.5 – 1.5 for ground products | Fitted |

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `F` used in the fit | > 0 % | < 100 % | Domain of equation (3) |
| `k_um`, `n` | > 0 | — | Definition |

A fit with a non-positive spread (a curve that decreases with size) raises
`ValueError`. The model is an empirical summary; how well it represents a product is
measured by `r_squared`, and it does not report a range warning.

## Differences from reference software

`Utilities_Size Distribution GGS-RR.xlsx` (MC3):

- pairs the cumulative passing at sieve `i` with the geometric mean of sieves `i−1` and
  `i` (the coarsest sieve with itself), instead of with sieve `i`; and evaluates the
  fitted curve at those mid-sizes. The library pairs with the sieve aperture. The oracle
  test rebuilds the Moly-Cop pairing to compare the regression itself.
- regresses in log₁₀ space with Excel's SLOPE/INTERCEPT; the slope is the same `n` and the
  intercept is `−n log₁₀ k`.
- leaves out the points with nothing retained (100 % passing), as the library does.
- interpolates the fitted P80/P50 log-log on the fitted column at the sieve sizes, and
  writes 0 when the fitted column does not reach the target (`MC3-GGSRR-25-RR-002`); the
  library raises `ValueError` there.

## Example

```pycon
>>> from metalurgia.core import fit_rosin_rammler, rosin_rammler_passing_pct
>>> sizes = [1180, 850, 600, 425, 300, 212]
>>> passing = rosin_rammler_passing_pct(size_um=sizes, k_um=600.0, n=1.1).tolist()
>>> fit = fit_rosin_rammler(sizes_um=sizes, passing_pct=passing)
>>> round(fit.k_um, 6), round(fit.n, 6), round(fit.passing_size_um(percent_passing=80), 1)
(600.0, 1.1, 924.8)

```

### Example left out

NAPIER1996, Table A3.2 also gives a hydrocyclone overflow (a = 50.5 µm, b = 0.893). Neither
method reproduces it at the printed precision: the nonlinear fit gives a = 50.84 µm,
b = 0.893, and the linearised fit a = 50.38 µm, b = 0.896. No weighting, point removal or
fitting space tried reproduces 50.5, so it may be a misprint. A test with a 1 % tolerance
would not check anything the two other examples do not, so it is not used.

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Exact parameters recovered from model data by both methods; the nonlinear fit is never worse in % passing than the linearised one; equation (2) inverts (1); monotonic and bounded; JSON round trip (hypothesis) | 1e-9 / 1e-7 | Pass |
| Reference | NAPIER1996 Table A3.2, pp. 384–386 (nonlinear method): crusher product a = 10.4 mm, b = 1.289; AG mill product a = 190.7 µm, b = 0.820. NAPIER2014 section 13.5 (pp. 553, 558–559): P80 = 86.0 µm and P50 = 33.5 µm from a = 50.5 µm, b = 0.893 (model inverse). Plus 63.21 % at `x = k` and the analytic P80 (definition-based) | half a unit of the printed digit; 1e-12 | Pass |
| Oracle | `MC3-GGSRR-25-RR-001`, `MC3-GGSRR-25-RR-002` (edge: fitted curve does not reach 80 %), `MC3-GGSRR-20-RR-001` (edge: 78 % of the sample in the pan): slope, intercept, fitted curve, fitted P80/P50 | rel 1e-6 | Pass |
| Validity | Fewer than two points, points at 0 % or 100 %, decreasing curve, invalid parameters | — | Pass |

Verification level **N2**: the published parameters of NAPIER1996 Table A3.2 are reproduced (N1)
and three Moly-Cop cases, two near the edges, agree (N2). Each layer validates a
different fitting method: the reference examples the `"nonlinear"` method, the oracle
cases the default `"linearized"` one (decision 008); the distribution itself is common
to both.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- NAPIER2014: Napier-Munn, T.J. (2014). *Statistical Methods for Mineral Engineers*.
  JKMRC, Brisbane. Section 13.5 (pp. 553–559). Verified.
- ROSIN1933: Rosin, P., Rammler, E. (1933). The laws governing the fineness of powdered
  coal. *Journal of the Institute of Fuel* 7, 29–36. Pending verification.
- NAPIER1996: Napier-Munn, T.J., Morrell, S., Morrison, R.D., Kojovic, T. (1996).
  *Mineral Comminution Circuits: Their Operation and Optimisation*. JKMRC, Brisbane.
  Appendix 3, Eqs A3.5–A3.6 (p. 385) and Table A3.2 (pp. 384–386). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Size Distribution GGS-RR.xlsx` (oracle only).
