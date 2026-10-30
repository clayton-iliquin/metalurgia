---
model_id: classification.hydrocyclone.plitt
name: Plitt hydrocyclone model (Flintoff et al. 1987 form)
family: classification
maturity: N0
sources: [PLITT1976, FLINTOFF1987, NAPIER1996, KING2001, WILLS2016]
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

`d50c = F1 · 39.7 Dc^0.46 Di^0.6 Do^1.21 η^0.5 exp(0.063 Cv) / (Du^0.71 h^0.38 Q^0.45 ((ρs − 1)/1.6)^k)` (12.36)

`P = F3 · 1.88 Q^1.8 exp(0.0055 Cv) / (Dc^0.37 Di^0.94 h^0.28 (Du² + Do²)^0.87)` (12.38)

`S = F4 · 18.62 ρp^0.24 (Du/Do)^3.31 h^0.54 (Du² + Do²)^0.36 exp(0.0054 Cv) / (Dc^1.11 P^0.24)` (12.39)

`m = F2 · 1.94 exp(−1.58 S/(1 + S)) (Dc² h / Q)^0.15` (12.37; see note)

Note on Eq. 12.37: the printed equation in NAPIER1996 places `(Dc h/Q)^0.15` inside the
exponential bracket. KING2001 Eq. 4.169 (p. 123) and Plitt's form use the power outside
it and `Dc² h`; the library follows KING2001.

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
| `diameter_m` | 0.102 | 0.381 | NAPIER1996 p. 319 (range of the databases of the empirical models) |

Outside the range the result is computed and flagged. A flow split too small to carry
the classified solids (`Rf < 0`) is clipped to 0 and flagged.

## Differences from reference software

To be completed with the oracle cases.

## Validation

(Draft: filled in when the tests exist.)

## References

- PLITT1976, FLINTOFF1987 (pending verification; not read).
- NAPIER1996, Eqs 12.36–12.39 (p. 315), range p. 319.
- KING2001, Eqs 4.161–4.169 (pp. 121–123).
- WILLS2016, Eqs 9.22–9.23 (p. 211).
