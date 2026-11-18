---
model_id: core.pulp
name: Pulp (slurry) properties
family: core
maturity: N2
sources: [WILLS2006, WILLS2016, NAPIER1996, NAPIER2014, MC3]
expected_accuracy: []
oracles: [MC3-Slurries]
---

# Pulp (slurry) properties

## Purpose

Relates the pulp density, the percent solids by weight and by volume, and the solids
concentration (g/L) of a mixture of dry solids and water. Used to turn a Marcy-scale or
densimeter reading into percent solids, to size pumps (pulp volumetric flow), and inside
every `Stream` (`solids_pct`, `pulp_density_tm3`, `pulp_m3h`, …). Implementation:
`metalurgia.core.pulp` and the derived properties of `metalurgia.core.Stream`.

## Equations

Per tonne of pulp with solids mass fraction `w`, the volumes of solids and water add up
(definition of a mixture without volume change; WILLS2006, chapter 3, Eqs 3.6–3.9,
pp. 52–53):

`1 / ρp = w / ρs + (1 − w) / ρw` (1)

`φ = (w / ρs) * ρp` (2) (volume fraction of solids)

`C = 1000 * ρp * w` (3) (g of solids per litre of pulp)

`R = (1 − w) / w` (4) (dilution ratio: water mass per unit mass of solids; WILLS2006,
Eq. 3.11, p. 53)

Inversions: `w = (1/ρp − 1/ρw) / (1/ρs − 1/ρw)` from (1);
`w = φ ρs / (φ ρs + (1 − φ) ρw)` from (2); `w = c / (ρw + c (1 − ρw/ρs))` with
`c = C/1000` from (3). For a stream, `ρp = (Ms + Mw) / (Ms/ρs + Mw/ρw)` with the mass
flows of solids and water.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `ρp` | `pulp_density_tm3` | t/m³ | Pulp density |
| `ρs` | `solids_density_tm3` | t/m³ | Density of the dry solids |
| `ρw` | `WATER_DENSITY_TM3` | t/m³ | Water density, fixed at 1 |
| `w` | `solids_pct` / 100 | — | Solids by weight |
| `φ` | `solids_vol_pct` / 100 | — | Solids by volume |
| `C` | `solids_concentration_gpl` | g/L | Solids concentration |
| `R` | `dilution_ratio` | — | Water mass per unit mass of solids |

## Parameters

None (definitions). Water density is fixed at 1 t/m³ (ROADMAP 3.1); process water with
dissolved salts is out of scope.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `solids_pct`, `solids_vol_pct` | 0 | 100 | Definition |
| `pulp_density_tm3` | 1 (water) | `solids_density_tm3` | Equation (1) with 0 ≤ w ≤ 1 |
| `solids_concentration_gpl` | 0 | 1000 × `solids_density_tm3` | Equation (3) |
| `solids_density_tm3` for inverting (1) | > 1 | — | Solids lighter than water do not determine `w` |

Values outside these ranges are physically impossible and raise `ValueError` naming the
argument. The pulp-density bound fixes the v0.1 gap (H0 strict xfail): v0.1 returned
percent solids outside [0, 100] for densities outside [1, SG]. A relative slack of
1e-12 lets values computed at the bounds themselves pass.

## Differences from reference software

`Utilities_Slurries.xlsx` (MC3) uses the same definitions and agrees to 1e-6 (in
practice to the last digit). `Utilities_Flow Splitter.xlsx` reports pulp density and
volume percent as 0 for an empty output; the library reports water density (1 t/m³)
and 0 % for a stream without solids, and 1 t/m³ for a stream without solids or water.

## Example

```pycon
>>> from metalurgia.core import pulp_density_tm3, solids_pct_from_pulp_density, solids_vol_pct
>>> round(pulp_density_tm3(solids_pct=58.8235, solids_density_tm3=2.8), 4)
1.6081
>>> round(solids_pct_from_pulp_density(pulp_density_tm3=1.35, solids_density_tm3=2.8), 2)
40.33
>>> round(solids_vol_pct(solids_pct=40.0, solids_density_tm3=2.8), 2)
19.23
>>> solids_pct_from_pulp_density(pulp_density_tm3=3.0, solids_density_tm3=2.8)
Traceback (most recent call last):
  ...
ValueError: pulp_density_tm3 must be in [1, 2.8] (between water and the dry solids), got 3.0

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Round trips weight↔density, weight↔volume, weight↔g/L; density between water and solids; volume % ≤ weight %; monotonic (hypothesis) | 1e-9 | Pass |
| Reference | WILLS2006 Examples 3.1, 3.2, 3.3, 3.7, 3.8, 3.9 (pp. 52–53, 68–69) and the chapter 9 text examples on pp. 215 and 218; WILLS2016 Examples 3.17, 3.18 (p. 86), 9.4 (p. 216) and 12.2 (p. 324); NAPIER1996 Table 5.5 (p. 126); NAPIER2014 Example 3.9 (pp. 96–97, Marcy scale). Where the book's figure is inconsistent with its own equation (Ex. 3.2, stream 2) or comes from rounded intermediates (Ex. 3.1, 3.7, 3.9, p. 215), the first-principles value is asserted and the test says why. Plus one definition-based case in exact rational arithmetic | half a unit of the printed digit; 1e-12 | Pass |
| Oracle | `MC3-Slurries-Intensive-001`, `-002` (edge: 4.6 t/m³ solids, pulp at 1.02 t/m³), `-003` (edge: 1.5 t/m³ solids, pulp at 1.49 t/m³, 99 % solids, 1400 g/L), `MC3-Slurries-Extensive-001` | rel 1e-6 | Pass |
| Validity | Impossible densities and percentages, non-numbers | — | Pass |

Verification level **N2**: published worked examples reproduced (N1: WILLS2006, WILLS2016,
NAPIER1996, NAPIER2014) and
four Moly-Cop cases, two near the edges of the range (N2).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- WILLS2016: Wills, B.A., Finch, J.A. (2016). *Wills' Mineral Processing Technology*,
  8th ed. Examples 3.17, 3.18 (p. 86), 9.4 (p. 216), 12.2 (p. 324). Verified.
- NAPIER2014: Napier-Munn, T.J. (2014). *Statistical Methods for Mineral Engineers*.
  JKMRC, Brisbane. Example 3.9 (pp. 96–97). Verified.
- WILLS2006: Wills, B.A., Napier-Munn, T.J. (2006). *Wills' Mineral Processing
  Technology*, 7th ed. Butterworth-Heinemann. Chapter 3, Eqs 3.6–3.11 (pp. 52–53).
  Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Slurries.xlsx` (oracle only).
