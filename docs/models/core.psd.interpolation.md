---
model_id: core.psd.interpolation
name: Passing-size interpolation between sieves (P80, P50, Pxx)
family: core
maturity: N2
sources: [NAPIER1996, WILLS2006, MC3]
expected_accuracy: []
oracles: [MC3-SizeDist, MC3-SizeFit, MC3-Mixer, MC3-Splitter, MC3-Diluter, MC3-GGSRR]
---

# Passing-size interpolation (P80, P50, Pxx)

## Purpose

Gives the size through which a given fraction of the solids passes (P80 of a product,
F80 of a feed, P50…) from a measured cumulative-passing curve. It is the size descriptor
of Bond's equations, of circuit benchmarks and of most operating reports, and what
`Stream.p80_um`, `Stream.p50_um` and `Stream.passing_size_um()` return.

Implementation: `metalurgia.core.psd.passing_size_um`.

## Equations

Let the measured points be `(xⱼ, Fⱼ)` with sizes `xⱼ` (µm) in ascending order and
cumulative percent passing `Fⱼ` non-decreasing. For a target `P` (0 < P < 100), take the
first point with `Fⱼ ≥ P`. If `Fⱼ = P`, the answer is `xⱼ`. Otherwise interpolate between
`(xⱼ₋₁, Fⱼ₋₁)` and `(xⱼ, Fⱼ)`:

- **log-log (default):**
  `ln x = ln xⱼ₋₁ + (ln P − ln Fⱼ₋₁) / (ln Fⱼ − ln Fⱼ₋₁) * (ln xⱼ − ln xⱼ₋₁)` (1)
- **semi-log:** `ln x = ln xⱼ₋₁ + (P − Fⱼ₋₁) / (Fⱼ − Fⱼ₋₁) * (ln xⱼ − ln xⱼ₋₁)` (2)
- **linear:** `x = xⱼ₋₁ + (P − Fⱼ₋₁) / (Fⱼ − Fⱼ₋₁) * (xⱼ − xⱼ₋₁)` (3)

With log-log interpolation, points at 0 % passing are dropped (their logarithm is
undefined). There is no extrapolation: if no point reaches `P`, or the finest usable
point is already above `P`, a `ValueError` asks for a wider sieve series.

### Why log-log is the default

- A Gates-Gaudin-Schuhmann distribution, `F = 100 (x/k)ᵐ`, is a straight line on log-log
  axes, so equation (1) is exact for it between any two sieves (checked by a hypothesis
  test).
- NAPIER1996, Table 4.1 (p. 62) does not settle it. It prints F80 = 2540 µm and
  P80 = 57 µm for a Bond test without stating the method. Linear interpolation gives
  2540.2 µm, log-log 2541.7 µm (2540 only if read as rounded to 10 µm), semi-log
  2531.2 µm; both linear and log-log give the printed P80. The reference test asserts
  linear within ±0.5 µm and log-log within ±5 µm.
- It is the method Moly-Cop Tools 3.0 uses for every D80 and D50 in its workbooks (MC3;
  observed behaviour, reproduced to 1e-6 in the oracle cases below). Following ROADMAP
  4.2, where the reference software implements a variant whose published source has not
  been verified, the observed behaviour is used and declared as such.
- The choice is exposed as an argument (`method`), and the default is documented here
  rather than presented as a standard.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `xⱼ` | `sizes_um` | µm | Sieve apertures |
| `Fⱼ` | `passing_pct` | % | Cumulative percent passing at each sieve |
| `P` | `percent_passing` | % | Target percent passing, in (0, 100) |
| — | `method` | — | `"loglog"`, `"semilog"` or `"linear"` |
| `x` | (result) | µm | Interpolated passing size |

## Parameters

None. The method is a choice, not a fitted parameter.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `percent_passing` | > 0 | < 100 | Definition |
| Target | bracketed by the measured points | — | No extrapolation |

Out of range there is no result: a `ValueError` says which range was measured and that
the sieve series must be extended. If several sieves share the target value (a plateau),
the smallest size is returned.

## Differences from reference software

- **Moly-Cop returns 0 when no pair of sieves strictly brackets the target**, which
  includes the case of a sieve at exactly 80 % (`MC3-Mixer-001`, input 2) and the case of
  a curve that does not reach the target (`MC3-GGSRR-25-RR-002`). The library returns the
  sieve size in the first case and raises `ValueError` in the second. The oracle tests
  check both behaviours.
- Moly-Cop's `_Fit` workbook (`MC3-SizeFit-001`) skips five rows in one of its D50
  formulas (it brackets 300 µm with 44 µm); the target is bracketed elsewhere, so the
  extracted D50 is not affected.
- `Utilities_Size Distribution` ignores any material retained on the top sieve when it
  computes the cumulative passing; in the library that material is class 0. All
  extracted cases have nothing on the top sieve.
- The double Weibull distribution fitted by `Utilities_Size Distribution_Fit` (with Excel
  Solver) is not implemented: no F1/F2 source for it is registered yet.

## Example

```pycon
>>> from metalurgia.core import passing_size_um
>>> sizes, passing = [1180, 850, 600, 425], [92.0, 81.0, 68.0, 55.0]
>>> round(passing_size_um(sizes_um=sizes, passing_pct=passing, percent_passing=80), 1)
829.2
>>> round(passing_size_um(sizes_um=sizes, passing_pct=passing, percent_passing=80,
...                       method="linear"), 1)
830.8

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Result between the bracketing sieves; monotonic in the target; independent of point order; exact on GGS curves (hypothesis) | 1e-12 / 1e-9 | Pass |
| Reference | NAPIER1996 Table 4.1 (p. 62): F80 = 2540 µm and P80 = 57 µm, method not stated (linear within ±0.5 µm, default log-log within ±5 µm: the printed F80 is ambiguous); WILLS2006 Table 4.3 (p. 94): weight % and cumulative % passing from the masses retained (the two top rows, which the book adjusted, left out). Plus equations (1)–(3) evaluated by hand | ±0.5 / ±5 µm, ±0.5 µm, ±0.05 %; 1e-12 | Pass |
| Oracle | `MC3-SizeDist-20-001`, `-20-002` (edge: D80 between the two coarsest loaded sieves), `-25-001`; `MC3-SizeFit-001`; D80 in `MC3-Mixer-001…003`, `MC3-Splitter-001…003`, `MC3-Diluter-001…003`; fitted D80/D50 in `MC3-GGSRR-*` | rel 1e-6 | Pass |
| Validity | Unbracketed target, target outside (0, 100), unknown method, non-monotonic curve, malformed curves | — | Pass |

Verification level **N2**: published examples reproduced (N1: NAPIER1996 Table 4.1 within its
printed precision, WILLS2006 Table 4.3) and more than
three Moly-Cop cases, one near the edge (N2). NAPIER1996 Table 5.5 also prints P80s, but
they come from spline interpolation (and extrapolation for the underflow) in JKMBal, so
they are not used.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- NAPIER1996: Napier-Munn, T.J., Morrell, S., Morrison, R.D., Kojovic, T. (1996).
  *Mineral Comminution Circuits: Their Operation and Optimisation*. JKMRC, Brisbane.
  Table 4.1 (p. 62). Verified.
- WILLS2006: Wills, B.A., Napier-Munn, T.J. (2006). *Wills' Mineral Processing
  Technology*, 7th ed., chapter 4, Table 4.3 (p. 94). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Size Distribution.xlsx` and related workbooks
  (oracle only).
