---
model_id: conversions.units
name: Explicit unit conversions
family: conversions
maturity: N2
sources: [NIST811, MC3]
expected_accuracy: []
oracles: [MC3-ConvFactors]
---

# Explicit unit conversions

## Purpose

Converts inputs measured in other units to the library units (ROADMAP 3.1, decision
005), always explicitly: inches, feet and mm to µm or m, Tyler mesh to µm, psi and bar
to kPa, US gpm to m³/h, short tons per hour to t/h, hp to kW, kWh per short ton to
kWh/t, and back. Implementation: `metalurgia.conversions`.

## Equations

Each factor is built from the exact unit definitions listed in NIST811 (appendix B):
inch = 0.0254 m, foot = 0.3048 m, avoirdupois pound = 0.45359237 kg, standard gravity =
9.80665 m/s², US gallon = 231 in³, horsepower = 550 ft-lbf/s, bar = 100 kPa. Derived:
1 psi = 6.894 757 kPa, 1 US gpm = 0.227 124 7 m³/h, 1 short ton = 0.907 184 74 t,
1 hp = 0.745 699 9 kW. Tyler mesh uses the Tyler series (card `core.size_series`).

## Symbols and units

| Function | Argument | From | To |
|---|---|---|---|
| `inches_to_um`, `um_to_inches` | `inches`, `size_um` | in | µm |
| `inches_to_m`, `m_to_inches` | `inches`, `length_m` | in | m |
| `feet_to_m`, `m_to_feet` | `feet`, `length_m` | ft | m |
| `mm_to_um`, `um_to_mm` | `size_mm`, `size_um` | mm | µm |
| `tyler_mesh_to_um`, `um_to_tyler_mesh` | `mesh`, `size_um` | mesh | µm |
| `psi_to_kpa`, `kpa_to_psi` | `psi`, `pressure_kpa` | psi | kPa |
| `bar_to_kpa`, `kpa_to_bar` | `bar`, `pressure_kpa` | bar | kPa |
| `usgpm_to_m3h`, `m3h_to_usgpm` | `usgpm`, `flow_m3h` | US gpm | m³/h |
| `short_tph_to_tph`, `tph_to_short_tph` | `short_tph`, `solids_tph` | st/h | t/h |
| `hp_to_kw`, `kw_to_hp` | `hp`, `power_kw` | hp | kW |
| `kwh_per_short_ton_to_kwht`, `kwht_to_kwh_per_short_ton` | `kwh_per_short_ton`, `specific_energy_kwht` | kWh/st | kWh/t |

## Parameters

None.

## Validity range

Magnitudes that cannot be negative (lengths, flows, power, energy) must be ≥ 0;
pressures may be negative (gauge). Non-finite values, booleans and text raise
`ValueError`. `um_to_tyler_mesh` accepts a size within `rel_tol` (default 1 %) of a
Tyler opening and raises otherwise.

## Differences from reference software

`Utilities_Conv. Factors.xlsx` (MC3) prints rounded factors. Length factors and the
psi factors (7 significant figures) agree with the library to within 3e-7
(`MC3-ConvFactors-Exact-*`, tolerance rel 1e-6). The flow, mass, power and
specific-energy factors are printed with 4 to 6 significant figures
(`MC3-ConvFactors-Rounded-*`). Their tolerance is half a unit of the last printed
digit, the ROADMAP 6.4 rule for printed values: 0.2271 (US gpm to m³/h) has four
significant figures, so 0.00005 / 0.2271 = 2.2e-4, rounded up to rel 2.5e-4 for the
whole case. The difference comes from Moly-Cop's rounding, not from the library, whose
factors match NIST811 to every printed digit.

## Example

```pycon
>>> from metalurgia import conversions
>>> print(round(conversions.psi_to_kpa(psi=12), 3), conversions.inches_to_um(inches=0.5))
82.737 12700.0
>>> print(conversions.um_to_tyler_mesh(size_um=147), round(conversions.usgpm_to_m3h(usgpm=5000), 1))
100.0 1135.6
>>> print(conversions.um_to_tyler_mesh(size_um=75, rel_tol=0.035))
200.0

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Round trips and linearity of every pair; Tyler round trip (hypothesis) | 1e-12 | Pass |
| Reference | NIST811 appendix B.8 factors (inch, foot, bar, psi, US gallon, short ton, horsepower), verified 2026-10-27 | half a unit of the last printed digit | Pass |
| Oracle | `MC3-ConvFactors-Exact-001` … `-003`, `MC3-ConvFactors-Rounded-001` … `-003`: the factors applied to 1 (base), to plant values (`-002`) and to range edges (`-003`: zero, −14.5 psi gauge, 0.001 in, 10⁵ kPa, t/h and kW) | rel 1e-6; rel 2.5e-4 (above) | Pass |
| Validity | Negative magnitudes, non-numbers, unknown mesh, size that is not a Tyler sieve, positional call | — | Pass |

Verification level **N2**: the factors reproduce a verified published table (NIST811, appendix
B.8), which counts as the N1 reference for a definitional model (decision 009), and six
Moly-Cop cases, two at the range edges, agree (N2).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- NIST811: Thompson, A., Taylor, B.N. (2008). *Guide for the Use of the International
  System of Units (SI)*. NIST Special Publication 811, appendix B.8. Verified
  2026-10-27.
- MC3: Moly-Cop Tools 3.0, `Utilities_Conv. Factors.xlsx` (oracle only).
