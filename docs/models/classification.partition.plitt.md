---
model_id: classification.partition.plitt
name: Plitt (Reid / Rosin-Rammler) partition curve with bypass
family: classification
maturity: N0
sources: [NAPIER1996, NAPIER2014, KING2001, WILLS2016, WILLS2006]
oracles: [MC3-CycloSim]
---

# Plitt (Rosin-Rammler) partition curve with bypass

## Purpose

The Rosin-Rammler form of the corrected classification curve used by Plitt's
hydrocyclone model, by Moly-Cop Tools and by many plant studies, with a fines bypass to
the underflow and an optional coarse bypass to the overflow. Used to simulate a
classifier with a known curve and, through `fit_plitt`, to describe a measured or
reconciled partition by `d50c`, `m` and the bypass. Implementation:
`metalurgia.units.classification.PlittClassifier` and the functions
`rosin_rammler_corrected_partition`, `actual_partition`, `corrected_partition`,
`partition_from_streams` and `fit_plitt` in
`metalurgia.units.classification.partition`.

## Equations

Corrected partition to underflow (Reid/Plitt; NAPIER1996 Eq. 12.5, p. 280;
KING2001 Eq. 4.149, p. 119; WILLS2016 Eq. 9.18a, p. 205; NAPIER2014 Eq. 6.18, p. 285):

`c(d) = 1 − exp(−ln 2 · (d / d50c)^m)` (1)

Linearised form (NAPIER1996 Eq. 12.6, p. 281; NAPIER2014 Eq. 6.19):
`ln[ln(1/(1 − c)) / ln 2] = m ln d − m ln d50c`.

Actual partition with a fines bypass `Bf` to underflow and a coarse bypass `Bc` to
overflow (the two short-circuit fractions of King and Juckes, WILLS2016 Eq. 11.9,
p. 263; with `Bc = 0` it is Kelsall's form, NAPIER1996 Eq. 12.3, KING2001 Eq. 4.166):

`P(d) = Bf + (1 − Bf − Bc) c(d)` (2)

The water recovery to underflow `Rf` is a separate parameter; by default
`Bf = Rf` (Kelsall's assumption, NAPIER1996 p. 278).

Measured partition from a reconciled balance (NAPIER1996 Eq. 12.1, p. 276):
`P_i = U_i / F_i`, the underflow solids of class `i` over the feed solids of class `i`.

Representative size of each class: as in `classification.partition.whiten` (geometric
mean of the bounding sieves, `s₀·2^(1/4)` for the top class, `sₙ₋₁/2` for the pan).

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `d50c` | `d50c_um` | µm | Corrected cut size |
| `m` | `m` | — | Sharpness (> 0) |
| `Rf` | `water_to_underflow_frac` | — | Water recovery to underflow |
| `Bf` | `fines_bypass_frac` | — | Fines bypass to underflow; `None` = `Rf` |
| `Bc` | `coarse_bypass_frac` | — | Coarse bypass to overflow (default 0) |

## Parameters

| Parameter | Typical range | How it is obtained |
|---|---|---|
| `d50c_um` | process-dependent | fitted or from a cyclone model |
| `m` | about 1.5–3.5 for most hydrocyclones (NAPIER1996 p. 281) | fitted |
| bypasses | 0–0.5 | water balance and fit |

## Validity range

Descriptive curve without a published validity range: no `ModelRangeWarning` for
parameter values. `Bf + Bc ≤ 1` and all fractions in [0, 1], else `ValueError`.

## Differences from reference software

Moly-Cop `CycloSim_Single` (MC3) evaluates Eq. (2) with `Bf = λ·Bpw` and a coarse
bypass `Bpc`; given its `d50c`, `m`, `Bf`, `Bc` and water bypass, the library curve is
the same calculation (see Validation). Its class sizes use the convention above.

## Fitting

`fit_plitt(size_um=, partition_frac=, bypass_frac=None, method="nonlinear")`:
unweighted least squares on the actual partition, fitting `d50c`, `m` and (unless fixed)
`Bf`; `method="linearized"` applies the Kelsall correction with the given bypass and
regresses Eq. 12.6 (NAPIER2014 Ex. 6.14 shows both). Standard errors as in
`fit_whiten`.

## Validation

(Draft: filled in when the tests exist.)

## References

- NAPIER1996, ch. 12, Eqs 12.1, 12.3, 12.5, 12.6 (pp. 276–281).
- NAPIER2014, Ex. 6.14 (pp. 285–286).
- KING2001, Eqs 4.149, 4.166 (pp. 119–122); Ex. 4.5 (pp. 120–121).
- WILLS2016, Eqs 9.18a (p. 205), 11.9 (p. 263); Ex. 9.2 (pp. 206–207).
- WILLS2006, ch. 9, Table 9.1 and Eq. 9.15 (pp. 214–216).
- MC3: Moly-Cop Tools 3.0, `Hydrocyclones/CycloSim_Single.xlsx` (oracle only).
