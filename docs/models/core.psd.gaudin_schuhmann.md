---
model_id: core.psd.gaudin_schuhmann
name: Gates-Gaudin-Schuhmann size distribution and fit
family: core
maturity: N2
sources: [GAUDIN1926, SCHUHMANN1940, NAPIER1996, MC3]
expected_accuracy: []
oracles: [MC3-GGSRR-GGS]
---

# Gates-Gaudin-Schuhmann size distribution

## Purpose

Power-law description of the fine end of a particle size distribution: a straight line
on log-log axes. Used to summarise crushing and grinding products and as the reference
case of the log-log P80 interpolation. Implementation:
`metalurgia.core.psd.gaudin_schuhmann_passing_pct`, `fit_gaudin_schuhmann`,
`GaudinSchuhmannFit`; on a stream, `Stream.fit_gaudin_schuhmann()`.

## Equations

Cumulative percent passing (GAUDIN1926; SCHUHMANN1940; NAPIER1996, Appendix 3, Eq. A3.3,
p. 385):

`F(x) = 100 * min(1, (x / k)ᵐ)` (1)

`k` is the size modulus (the size at which 100 % passes) and `m` the slope on log-log
axes. Inverse: `x_P = k * (P/100)^(1/m)` (2), e.g. `x₈₀ = k * 0.8^(1/m)`.

**Fit.** `ln F = m * ln x + ln 100 − m * ln k` (3) is fitted by ordinary least squares on
the points given (0 < F ≤ 100); `R²` is that of the linearised regression.

**Fitting methods** (decision 008), chosen with `method=`:

| Method | Minimises | Reproduces |
|---|---|---|
| `"linearized"` (default) | Squared error of equation (3) | Moly-Cop Tools 3.0 (`MC3-GGSRR-*-GGS-*`), v0.1 results |
| `"nonlinear"` | Squared error in % passing of the power law `100 (x/k)ᵐ` (not capped at 100 %), unweighted, all points; started from the linearised fit | NAPIER1996, Table A3.2 (crusher product) |

On the crusher product of NAPIER1996 the linearised fit gives m = 0.764 and the nonlinear
fit m = 0.715 (printed). `r_squared` is computed where the fit was made, and the result
records `method`. A nonlinear fit that does not converge raises `ConvergenceError`.

`Stream.fit_gaudin_schuhmann()` uses the sieves with 0 < F < 100. A sieve at 100 %
passing only says that `k` is below it; including it in the untruncated regression (3)
pulls the slope down. The low-level function fits whatever points it is given, so
callers who want to include them (as Moly-Cop and v0.1 do) can.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `x` | `size_um` / `sizes_um` | µm | Particle size |
| `F` | `passing_pct` | % | Cumulative percent passing |
| `k` | `k_um` | µm | Size modulus (100 % passing) |
| `m` | `m` | — | Distribution slope on log-log axes |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `k_um` | 10 µm – 1 m | Fitted |
| `m` | 0.5 – 1.2 for crushing and grinding products | Fitted |

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `F` used in the fit | > 0 % | ≤ 100 % | Domain of equation (3) |
| `k_um`, `m` | > 0 | — | Definition |

A fit with a non-positive slope raises `ValueError`. The model is an empirical summary;
`r_squared` measures how well it fits, and no range warning is emitted.

## Differences from reference software

`Utilities_Size Distribution GGS-RR.xlsx` (MC3):

- pairs the cumulative passing at sieve `i` with the geometric mean of sieves `i−1` and
  `i` (the coarsest with itself) instead of with sieve `i`; the oracle test rebuilds that
  pairing to compare the regression.
- regresses every point, including those at 100 % passing, in log₁₀ space with Excel's
  SLOPE/INTERCEPT, and caps the fitted values at 100 %. The library's low-level fit does
  the same with the points it is given; `Stream.fit_gaudin_schuhmann()` leaves the 100 %
  points out (see above).
- The workbook's cumulative sums reach 100.00000000000004 %; the oracle test clips that
  rounding to 100 %.

## Example

```pycon
>>> from metalurgia.core import fit_gaudin_schuhmann, gaudin_schuhmann_passing_pct
>>> sizes = [850, 600, 425, 300, 212]
>>> passing = gaudin_schuhmann_passing_pct(size_um=sizes, k_um=2000.0, m=0.85).tolist()
>>> fit = fit_gaudin_schuhmann(sizes_um=sizes, passing_pct=passing)
>>> round(fit.k_um, 6), round(fit.m, 6), round(fit.passing_size_um(percent_passing=80), 1)
(2000.0, 0.85, 1538.2)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Exact parameters recovered from model data by both methods; the nonlinear fit is never worse in % passing than the linearised one; equation (2) inverts (1); monotonic, capped at 100; JSON round trip (hypothesis) | 1e-9 / 1e-7 | Pass |
| Reference | NAPIER1996 Table A3.2, pp. 384–385 (nonlinear method): crusher product k = 22.9 mm, m = 0.715. Plus the power law, size modulus, analytic P80 and exact log-log interpolation (definition-based) | half a unit of the printed digit; 1e-12 / 1e-9 | Pass |
| Oracle | `MC3-GGSRR-25-GGS-001`, `MC3-GGSRR-25-GGS-002`, `MC3-GGSRR-20-GGS-001` (edge: half the points at 100 %, 78 % in the pan): slope, intercept, fitted curve, fitted P80/P50 | rel 1e-6 | Pass |
| Validity | Fewer than two points, points at 0 %, decreasing curve, invalid parameters | — | Pass |

Verification level **N2**: the published parameters of NAPIER1996 Table A3.2 (crusher product)
are reproduced (N1) and three Moly-Cop cases, one near the edge, agree (N2). As for
Rosin-Rammler, the reference validates the `"nonlinear"` method and the oracle cases the
default `"linearized"` one (decision 008). The v0.1 tests cited a web example
(k = 2000 µm, m = 0.85, P80 ≈ 1540 µm) that could not be verified and is not used.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- GAUDIN1926: Gaudin, A.M. (1926). An investigation of crushing phenomena. *Transactions
  AIME* 73, 253–316. Pending verification.
- SCHUHMANN1940: Schuhmann, R. (1940). Principles of comminution, I: size distribution
  and surface calculations. *AIME Technical Publication* 1189. Pending verification.
- NAPIER1996: Napier-Munn, T.J., Morrell, S., Morrison, R.D., Kojovic, T. (1996).
  *Mineral Comminution Circuits: Their Operation and Optimisation*. JKMRC, Brisbane.
  Appendix 3, Eqs A3.3–A3.4 (p. 385) and Table A3.2 (p. 384). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Size Distribution GGS-RR.xlsx` (oracle only).
