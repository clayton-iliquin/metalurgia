---
model_id: classification.hydrocyclone.plitt
name: Plitt hydrocyclone model (Flintoff et al. 1987 form)
family: classification
maturity: N0
sources: [PLITT1976, FLINTOFF1987, NAPIER1996, KING2001, WILLS2016, ZHAO2023]
expected_accuracy: [ZHAO2023]
oracles: [MC3-CycloSim]
---

# Plitt hydrocyclone model

## Purpose

Predicts a hydrocyclone (or a battery of identical ones) from its geometry and the feed:
pressure drop, corrected cut size, flow split, sharpness and the products. Used to answer
"what if I change the apex, the vortex finder, the number of cyclones or the feed?".
Implementation: `metalurgia.units.classification.PlittHydrocyclone`.

## Equations

Plitt (1976) as modified by Flintoff, Plitt and Turak (1987), in the form of NAPIER1996,
Eqs 12.36–12.39 (p. 315), in Plitt's units (lengths in cm, flow in L/min per cyclone,
pressure in kPa, densities in g/cm³, `Cv` in %):

`d50c = F1 * 39.7 Dc^0.46 Di^0.6 Do^1.21 η^0.5 exp(0.063 Cv) / (Du^0.71 h^0.38 Q^0.45 ((ρs − 1)/1.6)^k)` (12.36)

`P = F3 * 1.88 Q^1.8 exp(0.0055 Cv) / (Dc^0.37 Di^0.94 h^0.28 (Du² + Do²)^0.87)` (12.38)

`S = F4 * 18.62 ρp^0.24 (Du/Do)^3.31 h^0.54 (Du² + Do²)^0.36 exp(0.0054 Cv) / (Dc^1.11 P^0.24)` (12.39)

`m = F2 * 1.94 exp(−1.58 S/(1 + S)) (Dc² h / Q)^0.15` (12.37; see note)

Note on Eq. 12.37: the printed equation in NAPIER1996 places `(Dc h/Q)^0.15` inside the
exponential bracket. KING2001 Eq. 4.169 (p. 123) and Plitt's form use the power outside
it and `Dc² h`; the library follows KING2001. KING2001 writes the constant as 2.96 for
the flow in cm³/s; with the flow in L/min (1 L/min = 16.67 cm³/s) it is
`2.96 * 16.67^−0.15 = 1.94`, the constant of NAPIER1996 and Plitt used here.
ZHAO2023 Eq. 2 (p. 3) prints the same form (power outside the exponential, `Dc² h`).

Note on Eq. 12.39: ZHAO2023 Eq. 4 (p. 3) prints the flow split with `exp(0.0055 Cv)`;
NAPIER1996 Eq. 12.39 has `exp(0.0054 Cv)`, which the library uses. The difference is
0.2 % in `S` at `Cv` = 20 %.

Note on Eq. 12.36: WILLS2006 Eq. 9.17 (p. 216) prints the same equation with
`exp(0.063 Cv)`; WILLS2016 Eq. 9.22 (p. 211) prints `exp(0.06 Cv)`. The library uses
0.063 (NAPIER1996, WILLS2006).

Products (KING2001 Eqs 4.162–4.167, pp. 121–122): the volumetric recovery of pulp to the
underflow is `Rv = S/(1 + S)`; the bypass equals the water recovery to underflow `Rf`;
with `E = Σ c(dᵢ) pᵢ` (feed mass fractions `pᵢ`, corrected Rosin-Rammler curve of
`classification.partition.plitt`) and `φ` the solids volume fraction of the feed,

`Rf = (Rv − φ E) / (1 − φ E)` (4.167)

and each class goes to the underflow with `P = Rf + (1 − Rf) c(d)` (4.166). The water
split is `Rf`.

Units conversion is internal: the public arguments are in m, m³/h, kPa and t/m³
(ROADMAP 3.1). `Q` is the feed pulp flow divided by `n_cyclones`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `Dc` | `diameter_m` | m | Cyclone diameter |
| `Di` | `inlet_diameter_m` | m | Inlet diameter (circle of the same area) |
| `Do` | `vortex_finder_diameter_m` | m | Vortex finder diameter |
| `Du` | `apex_diameter_m` | m | Apex (spigot) diameter |
| `h` | `free_vortex_height_m` | m | Distance from the end of the vortex finder to the apex |
| `n` | `n_cyclones` | — | Cyclones in parallel |
| `η` | `liquid_viscosity_cp` | cP | Liquid viscosity (default 1, water) |
| `k` | `hydrodynamic_exponent` | — | Default 0.5 (laminar) |
| `F1`–`F4` | `f1`–`f4` | — | Calibration factors (default 1) |
| `P` | `pressure_kpa` (quantity) | kPa | Pressure drop |
| `S` | `flow_split` (quantity) | — | Underflow / overflow volumetric flow |

## Parameters

Calibration factors `F1`–`F4` default to 1 (NAPIER1996 p. 315) and are fitted to a plant
survey (fitting infrastructure: H4b).

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `diameter_m` | 0.031 | 0.508 | ZHAO2023 Table 1 (p. 6): range of Plitt's database |
| `inlet_diameter_m / diameter_m` | 0.14 | 0.30 | ZHAO2023 Table 1 |
| `vortex_finder_diameter_m / diameter_m` | 0.12 | 0.53 | ZHAO2023 Table 1 |
| `apex_diameter_m / diameter_m` | 0.06 | 0.40 | ZHAO2023 Table 1 |
| `free_vortex_height_m / diameter_m` | 0.95 | 5.52 | ZHAO2023 Table 1 |
| Feed solids by volume (fraction) | 0 | 0.47 | ZHAO2023 Table 1 |
| `pressure_kpa` (computed) | 17 | 200 | ZHAO2023 Table 1 |

The ratios are reported in `validity.issues` as `inlet_to_diameter_ratio`,
`vortex_finder_to_diameter_ratio`, `apex_to_diameter_ratio`,
`free_vortex_height_to_diameter_ratio` and `feed_solids_vol_frac` (kind `"range"`).
ZHAO2023 Table 1 lists a single solids density, 2.60 g/cm³, for Plitt's database.
Any other density is therefore an extrapolation of the density term of Eq. 12.36,
`((ρs − 1)/1.6)^k`. It is not declared as a range: a range of one value would flag
nearly every feed and make the warning meaningless, so this note documents it.

NAPIER1996 p. 319 gives only a general caution for the empirical cyclone models
(about 102–380 mm); ZHAO2023 tabulates the ranges of Plitt's own database, which the
library uses.

Outside the range the result is computed and flagged. A flow split too small to carry
the classified solids (`Rf < 0`) is clipped to 0 and flagged.

## Differences from reference software

Moly-Cop `CycloSim_Single` (MC3), the oracle planned for this model in ROADMAP 8, does
**not** implement Plitt's correlations. Its own documentation (the About sheet of the
workbook) says it implements the CIMM model (`SEPULVEDA1986`), which it
describes as a variation of Plitt's model fitted in Chile in 1983. The structure is the
same (pressure from flow, corrected cut size, flow split and sharpness from geometry,
Rosin-Rammler corrected curve, bypass from the flow split), but:

- the pressure, cut-size and flow-split correlations have different exponents and a
  different dependence on the feed solids concentration, and work in inches, m³/h and
  feet of slurry head; each has its own calibration constant;
- the fines bypass is a fitted multiple of the water bypass, and an optional coarse
  bypass to the overflow is added;
- the corrected curve uses the rounded constant 0.693 for ln 2 (see
  `classification.partition.plitt`).

The CIMM correlations are not implemented: their published source (`SEPULVEDA1986`) is
not available to the project, the one public source found (`GARRIDO2004`) gives only
their functional form without constants, and ROADMAP 4.2 does not allow taking the
formulas from the workbook. The CIMM model is in H2b (decision record 014). What the two models share is checked against the workbook: the water
bypass computed from the flow split (KING2001 Eq. 4.167) and the products, on edited
copies with the fines bypass equal to the water bypass and no coarse bypass
(`MC3-CycloSim-Bypass-*`). The pressure, cut size, flow split and sharpness of this
model have no oracle.

## Example

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> from metalurgia.units.classification import PlittHydrocyclone, PlittHydrocycloneParams
>>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=850, n_sieves=10),
...     passing_pct=[97, 90, 80, 68, 56, 46, 37, 30, 24, 19], solids_tph=150,
...     solids_pct=55, solids_density_tm3=2.7)
>>> battery = PlittHydrocyclone(params=PlittHydrocycloneParams(diameter_m=0.381,
...     inlet_diameter_m=0.1, vortex_finder_diameter_m=0.13, apex_diameter_m=0.07,
...     free_vortex_height_m=1.2, n_cyclones=2))
>>> result = battery.run(feed)
>>> q = result.quantities
>>> round(q["pressure_kpa"], 1), round(q["d50c_um"], 1), round(q["flow_split"], 2)
(82.5, 197.6, 1.77)
>>> round(result.product("overflow").p80_um, 1)
175.7
>>> wider_apex = battery.with_params(apex_diameter_m=0.09).run(feed)
>>> round(wider_apex.quantities["d50c_um"], 1), round(wider_apex.quantities["flow_split"], 2)
(165.3, 4.39)

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Conservation of solids per class and water; products equal `Stream.split_by_partition` with the exposed partition; each calibration factor scales its correlation (and `F3` the flow split as `P^−0.24`); more cyclones lower the pressure as `Q^1.8` and raise the cut as `Q^−0.45`; design trends of the exponents (vortex finder, apex); JSON round trips (hypothesis) | 1e-12 | Pass |
| Reference | None: no published worked example of the Plitt hydrocyclone model was found. NAPIER1996, KING2001, WILLS2006, WILLS2016, NAPIER2014 and ZHAO2023 give the equations without a reproducible numerical example (ZHAO2023 shows its 70 laboratory runs only as figures and keeps the data in online supplementary material); KING2001 Ex. 10.2 shows results only as graphs; PERICLEOUS1986 Table 2 (p. 41) prints Plitt-predicted flow rate, flow split and corrected cut size for Kelsall's 3-inch cyclone at 2.76 bar, but not the inlet, vortex finder, apex and free-vortex dimensions or the feed those predictions need, so they cannot be reproduced | — | Missing |
| Oracle | `MC3-CycloSim-Bypass-001` (base geometry), `-002` (4 cyclones, 62 % solids), `-003` (edge: water bypass 0.083, underflow at 95 % solids): water bypass from the flow split and products. The correlations themselves have no oracle (see above) | rel 1e-6 | Pass (partial) |
| Validity | Geometry, feed solids and pressure outside the ranges of Plitt's database (ZHAO2023 Table 1) are reported (kind `"range"`), and a flow split that cannot carry the solids is clipped and reported (kind `"clipped"`), with `ModelRangeWarning`; impossible geometry and feeds name the argument | — | Pass |

Verification level **N0**. The model is implemented and its invariants and validity
checks pass, but it reproduces no published worked example (N1) and no reference software with the
same correlations (N2): the Moly-Cop workbook implements the CIMM variant. The owner
accepted H2 with this model at N0 (decision record 014). It has no plant validation
(see Expected accuracy below) and, being N0, stays outside the set of models the agent layer exposes by
default (ROADMAP 5). Routes to a higher level: a worked example from PLITT1976 or
FLINTOFF1987 (not available to the project), and ModSim, which implements Plitt's
model (KING2001, KING2012), as an oracle.

## Expected accuracy

Errors of the model against measured data reported in the literature, copied from the
source and not estimated (decision record 020; the same statements are in
`ModelInfo.expected_accuracy`):

| Kind | Metric | Value | Conditions | Source |
|---|---|---|---|---|
| literature | Relative error of the predicted pressure drop, corrected cut size d50c and sharpness m against the measured ones | under 15 % | ZHAO2023 laboratory hydrocyclone tests with quartz feed sample F1; Flintoff calibration factors fitted on one base run (No. 1). With other feed size distributions and the same factors the errors are larger (not quantified) | ZHAO2023 (p. 8, Section 4 and Fig. 7) |
| literature | Relative error of the predicted flow split S against the measured one | mainly within ±30 % | ZHAO2023 laboratory hydrocyclone tests with quartz feed sample F1; Flintoff calibration factors fitted on one base run (No. 1). With other feed size distributions and the same factors the errors are larger (not quantified) | ZHAO2023 (p. 8, Section 4 and Fig. 7) |

ZHAO2023 evaluates its Eqs 1–4, the form implemented here (see the notes on Eqs 12.37
and 12.39), and states these errors in the text on its Fig. 7; the individual runs are in its
online supplementary material, not printed. With the factors of the F1 base run, the
other feed size distributions (F0, F2 to F4) give overestimated pressure drop and cut
size and underestimated flow split and sharpness; recalibrating the factors for each
feed brings the predictions back near the measurements (p. 9). Without calibration,
the errors of Plitt's original flow-split equation are "quite large" (p. 9), not
quantified. No plant validation is recorded.

## References

- PLITT1976, FLINTOFF1987 (pending verification; not read).
- SEPULVEDA1986: source of the CIMM variant implemented by MC3 (cited, not consulted).
- GARRIDO2004: functional form of the CIMM correlations, without constants (not
  consulted; pending verification).
- NAPIER1996, Eqs 12.36–12.39 (p. 315), range p. 319.
- KING2001, Eqs 4.161–4.169 (pp. 121–123).
- WILLS2006, Eq. 9.17 (p. 216): Eq. 12.36 with `exp(0.063 Cv)`.
- WILLS2016, Eq. 9.22 (p. 211): Eq. 12.36 printed with `exp(0.06 Cv)` (see the note).
- MC3: Moly-Cop Tools 3.0, `Hydrocyclones/CycloSim_Single.xlsx` (oracle only).
