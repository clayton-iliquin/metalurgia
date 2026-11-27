---
model_id: comminution.critical_speed
name: Critical speed of a tumbling mill
family: comminution
maturity: N2
sources: [KING2001, WILLS2016, WILLS2006, NAPIER1996, NAPIER2014, MC3]
expected_accuracy: []
oracles: [MC3-CriticalSpeed]
---

# Critical speed of a tumbling mill

## Purpose

The critical speed of a ball, rod or AG/SAG mill: the rotational speed at which a ball
carried up by the shell stays against it for a full turn instead of falling back onto
the charge. Above it the medium centrifuges and grinding stops. Mill speeds are given as
a fraction of it (KING2001 p. 166: usually 65 to 82 %, sometimes up to 90 %; WILLS2016
p. 149: 50 to 90 %), so it converts a speed in % of critical into rpm and back.
Implementation: `metalurgia.calc.critical_speed_rpm`. It returns a `CalcResult` (value,
first-order sd, derivatives, variance terms and validity report), the pattern of every
function of `metalurgia.calc`.

## Equations

Critical speed in rpm, with the diameters in m (WILLS2016 Eq. 7.4, p. 149; WILLS2006
Eq. 7.2, p. 148):

`Nc = 42.3 / √(D − d)` (1)

It comes from the balance of the centrifugal force and the weight of the ball at the top
of its circular path, whose radius is `(D − d)/2` (WILLS2016 Eqs 7.1–7.3, p. 149). With
`d = 0` it is the critical speed of a particle at the liner, KING2001 Eq. 5.61 (p. 166,
derived from Eqs 5.54–5.60, pp. 164–165), where the constant is `60 √(2g) / (2π)` with
`g = 9.81` m/s² (0.705 revolutions per second, 42.3 rpm). The library uses the printed
42.3. `D` is the diameter of the mill inside the liners (KING2001 p. 164); WILLS2016 and
WILLS2006 call it the mill diameter. (1) assumes that the medium does not slip on the
liner (WILLS2016 p. 149; WILLS2006 p. 148).

The standard deviation comes from first-order propagation of independent errors in `D`
and `d` (NAPIER2014 Eq. 3.31, p. 95): `sd² = Σ (∂Nc/∂x)² sd_x²`, with
`∂Nc/∂D = −Nc / (2 (D − d))` and `∂Nc/∂d = Nc / (2 (D − d))`.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `D` | `diameter_m` | m | Mill diameter inside the liners |
| `d` | `media_diameter_m` | m | Diameter of the largest ball or rod (default 0) |
| `Nc` | `critical_speed_rpm(...).value` | rpm | Critical speed |
| `sd_x` | `sd_diameter_m`, `sd_media_diameter_m` | m | Standard deviations (default 0) |

## Parameters

None: the constant 42.3 is printed in (1).

## Validity range

No registered source gives a range of mill diameters for (1), so the entry declares
none: `validity` is always empty and the function never emits a `ModelRangeWarning`
(`warn` is accepted for a uniform signature). The no-slip assumption is not checked:
WILLS2006 p. 148 reports the practice of raising the calculated value by up to 20 % as a
margin of error, and doubts that modern liners in reasonable condition need it; KING2001
p. 166 notes that the liner profile and the stickiness of
the pulp affect the actual critical speed; the library applies no such correction. A
physically impossible input (`D` not positive, `d` negative, or `d >= D`) raises
`ValueError`.

| Variable | Min | Max | Source |
|---|---|---|---|
| `D` | > 0 | — | Physical |
| `d` | 0 | < `D` | Physical |

## Differences from reference software

The Moly-Cop sheets take the effective diameter in ft and use `76.6 / √D` rpm, the 42.3 of
(1) rounded to three figures in feet (`42.3 / √0.3048 = 76.618`): the library is 0.024 %
above them for the same diameter. They omit the ball diameter (`d = 0`).

## Example

```pycon
>>> from metalurgia.calc import critical_speed_rpm
>>> nc = critical_speed_rpm(diameter_m=8.0, sd_diameter_m=0.05)
>>> round(nc.value, 2), round(0.72 * nc.value, 2), round(nc.sd, 3)
(14.96, 10.77, 0.047)
>>> round(critical_speed_rpm(diameter_m=0.5, media_diameter_m=0.04).value, 1)
62.4

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Derivatives equal finite differences; `sd²` equals the sum of the variance terms; `Nc` depends on `D − d` alone and halves when it quadruples; JSON round trip of `CalcResult` (hypothesis) | 1e-9 to 1e-12; derivatives 1e-5 relative | Pass |
| Reference | NAPIER1996 worked example of section 11.3.11 (p. 270): a mill of 8 m inside the liners at 0.72 of critical speed turns at 10.77 rpm, which (1) reproduces. KING2001 Eq. 5.61 (p. 166): 0.705 revolutions per second and 42.3 rpm over `√D`. No registered source has a worked example with `d > 0`: that term is checked by the invariants and against the v0.1 function only | half a unit of the last printed digit | Pass |
| Oracle | `MC3-CriticalSpeed-001` (`Bond_Mill Sizing`, 26.0 ft, 73 %), `-002` (`Bond_Op. Work Index`, 23.3 ft, 78 %), `-003` (`Mill Power_Ball Mills`, 8.9 ft, 74 %) and `-004` (`BallParam_Batch`, a 1.5 ft laboratory mill, 79 %): the mill speed in rpm. The entry declares no range, so no case is at its edge; the cases span 0.46 to 7.9 m | rel 3e-4 (the rounded constant, see above) | Pass |
| Validity | No ranges and no warning; `warn=False` gives the same result; impossible inputs and negative sd name the argument | — | Pass |
| v0.1 | The v0.1 function gives the same value (hypothesis) and emits a `DeprecationWarning` naming the replacement | 1e-12 | Pass |

The reference case is the only published worked example found in the registered
sources: the input data of the NAPIER1996 power-model example give the mill speed both as
a fraction of critical (0.72) and in rpm (10.77) for an 8 m mill, and (1) links the two.
The owner accepted this data pair as the N1 reference on 2026-11-27: a published worked
example whose table of inputs and results ties the values only through the model equation
counts as a reference, as a verified published table does for a definition model
(decision record 009).

## Provenance audit of the v0.1 functions

Rule 4.2 audit (decision record 024) of the v0.1 function this entry replaces (module
`comminution`).

- `metalurgia.mill_critical_speed(diameter, media_diameter=0.0)`: Eq. (1) with the same
  constant and the same checks. It was added in version 0.1 with a worked example from
  web pages that are not registered sources (`D` 0.5 m, `d` 0.04 m, 62.4 rpm); its legacy
  test keeps it. The equation is confirmed by WILLS2016 Eq. 7.4, WILLS2006 Eq. 7.2 and,
  with `d = 0`, KING2001 Eq. 5.61. It gives the same values with no sd and no validity
  report. Replaced by `critical_speed_rpm`.

The mill power per tonne of media (`ball_mill_power_per_tonne_balls`,
`rod_mill_power_per_tonne_rods`) and `mill_charge_level` stay v0.1 functions until H3.

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `KING2001`: Eq. 5.54 and the diameter inside the liners (p. 164); Eqs 5.55–5.60
  (p. 165); Eq. 5.61 and the operating range (p. 166).
- `WILLS2016`: Eqs 7.1–7.4, the no-slip assumption and the operating range (p. 149).
- `WILLS2006`: Eqs 7.1–7.2, the no-slip assumption and the margin of up to 20 % (p. 148).
- `NAPIER1996`: worked example of section 11.3.11 (p. 270; diameter inside the liners,
  fraction of critical speed and mill rpm).
- `NAPIER2014`: Eq. 3.31 (p. 95, first-order propagation of independent errors).
- `MC3`: `Bond_s Law/Bond_Mill Sizing.xlsx`, `Bond_Op. Work Index.xlsx`, `Ball
  Mills/Mill Power_Ball Mills.xlsx` and `BallParam_Batch.xlsx` (oracle only).
