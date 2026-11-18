---
model_id: core.size_series
name: Sieve size series (custom, geometric, sqrt(2), Tyler)
family: core
maturity: N2
sources: [WILLS2016, NAPIER1996, MC3]
expected_accuracy: []
oracles: [MC3-StdSieve]
---

# Sieve size series

## Purpose

Defines the size classes shared by every stream of a circuit (ROADMAP 3.2, decision
007): `n` sieve apertures in µm, strictly descending, give `n + 1` classes (class 0 on
the coarsest sieve, the pan last). Implementation: `metalurgia.core.SizeSeries` and
`metalurgia.core.sizes.tyler_opening_um`; `metalurgia.conversions.tyler_mesh_to_um` and
`um_to_tyler_mesh` use the same table.

## Equations

- Geometric series: `sᵢ = s₀ / rⁱ`, `i = 0 … n−1` (`SizeSeries.geometric`); the default
  series has `r = √2` (`SizeSeries.sqrt2`).
- Tyler series (WILLS2016, chapter 4, pending verification): anchored at 200 mesh =
  0.0029 in = 73.66 µm, `s = 73.66 µm * 2^(k/4)`, where `k` counts fourth-root-of-2 steps
  from 200 mesh. Even `k` is the basic √2 series (… 65, 100, 150, 200 …); odd `k` the
  intermediate sieves (… 80, 115, 170 …). Supported designations: 2.5 to 400 mesh.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `sᵢ` | `sizes_um` | µm | Sieve apertures, coarsest first |
| `s₀` | `top_um` | µm | Coarsest aperture |
| `r` | `ratio` | — | Ratio between consecutive apertures, > 1 |
| — | `coarsest_mesh`, `finest_mesh` | mesh | Tyler designations |

## Parameters

None.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `sizes_um` | > 0, strictly descending, ≥ 1 sieve | — | Definition |
| Tyler designation | 2.5 mesh | 400 mesh | Table of `core.sizes` |

Invalid input raises `ValueError` naming the argument. Real woven-wire apertures differ
from the geometric Tyler values by up to about 1 % (commercial tables round them); the
library uses the geometric definition.

Tables of "Tyler equivalents", such as NAPIER1996 Table A3.1 (p. 378), pair each ISO 565
or ASTM E11 aperture with the nearest Tyler designation. That is a different quantity
from the nominal Tyler opening: the two differ by up to 3.2 % (400 mesh: 36.83 µm nominal
against the 38 µm sieve paired with it). `um_to_tyler_mesh` keeps its 1 % default for
nominal openings; with `rel_tol=0.035` it returns the table's designation for every
aperture in Table A3.1 (reference test in `tests/test_conversions.py`).

## Differences from reference software

`Utilities_Std Sieve Series.xlsx` (MC3) computes the Tyler and ISO columns with the
same geometric definition; they agree to 1e-6. The workbook's ASTM E11 column and its
inch-designated sieves above 2.5 mesh are not implemented.

## Example

```pycon
>>> from metalurgia.core import SizeSeries
>>> tyler = SizeSeries.tyler(coarsest_mesh=65, finest_mesh=200)
>>> print([round(size, 1) for size in tyler.sizes_um], tyler.n_classes)
[208.3, 147.3, 104.2, 73.7] 5
>>> root2 = SizeSeries.sqrt2(top_um=1000, n_sieves=4)
>>> print([round(size, 1) for size in root2.sizes_um])
[1000.0, 707.1, 500.0, 353.6]
>>> print(root2.class_bounds_um()[0], root2.class_bounds_um()[-1])
(inf, 1000.0) (353.55339059327366, 0.0)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Descending with constant ratio; class bounds cover 0 to ∞ without gaps; JSON round trip; Tyler intermediate ratio (hypothesis) | 1e-9 / 1e-12 | Pass |
| Reference | NAPIER1996 Table A3.1 (p. 378): the Tyler designation paired with each of the 32 ISO/ASTM apertures is recovered with `rel_tol=0.035` (`tests/test_conversions.py`). Plus the Tyler anchor and ratios and the √2 series (definition-based) | 3.5 %; 1e-15 / default | Pass |
| Oracle | `MC3-StdSieve-001`, `-002`, `-003`: 32 Tyler openings (2.5–400 mesh) and 19 fourth-root-of-2 openings below a reference of 1 mm, 5.6 mm and 20 µm (edge: the series reaches 0.74 µm) | rel 1e-6 | Pass |
| Validity | Empty, repeated, ascending, non-positive, infinite or text sizes; bad constructor arguments; immutability | — | Pass |

Verification level **N2**: the Tyler equivalents of a verified published table (NAPIER1996, Table
A3.1) are reproduced, which counts as the N1 reference for a definitional model
(decision 009), and three Moly-Cop cases, one near the edge, agree (N2).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- WILLS2016: Wills, B.A., Finch, J.A. (2016). *Wills' Mineral Processing Technology*,
  8th ed., chapter 4. Pending verification.
- NAPIER1996: Napier-Munn, T.J., Morrell, S., Morrison, R.D., Kojovic, T. (1996).
  *Mineral Comminution Circuits*. JKMRC, Brisbane. Table A3.1 (p. 378). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Std Sieve Series.xlsx` (oracle only).
