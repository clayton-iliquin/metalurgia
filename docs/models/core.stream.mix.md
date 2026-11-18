---
model_id: core.stream.mix
name: Mixing of process streams
family: core
maturity: N2
sources: [WILLS2006, MC3]
expected_accuracy: []
oracles: [MC3-Mixer]
---

# Mixing of process streams

## Purpose

Combines streams that share a sieve series into one: a sump, a launder junction, a
blend of ores. Implementation: `metalurgia.core.mix(streams=[...])`. Design: decision
records 003 and 007, section 5.

## Equations

Mass conservation, class by class (`i`) over the mixed streams (`k`):

- Solids: `Mᵢ = Σₖ mₖ,ᵢ`; water: `W = Σₖ Wₖ`.
- Assays: `aᵢ = Σₖ (mₖ,ᵢ / Mᵢ) aₖ,ᵢ` for each element; where `Mᵢ = 0` (no solids in that
  class in any stream) the plain mean of the declared assays is used by convention.
- Solids density (decision 003): `ρ = 1 / Σₖ (wₖ / ρₖ)` with `wₖ = mₖ / Σ m`, the value
  that conserves the solids volume; with no solids at all, the unweighted harmonic mean.

Every stream with solids must declare the same elements and units. Streams without
solids carry no assayed mass: their assays are used only if they match that declaration
and ignored otherwise; if no stream has solids, the first one that declares assays sets
the elements.

## Symbols and units

| Symbol | Argument / attribute | Unit | Description |
|---|---|---|---|
| `mₖ,ᵢ` | `solids_tph` | t/h | Solids of stream `k` in class `i` |
| `Wₖ` | `water_m3h` | m³/h | Water of stream `k` |
| `ρₖ` | `solids_density_tm3` | t/m³ | Solids density of stream `k` |
| `aₖ,ᵢ` | `assays[element].values` | `%`, `g/t`, `ppm` | Assay of stream `k` in class `i` |

## Parameters

None.

## Validity range

All streams must share the same `SizeSeries`; otherwise `ValueError`. Incompatible
assay declarations among streams with solids raise `ValueError`. After mixing different
ores, all size classes share the volume-conserving average density (decision 003).

## Differences from reference software

`Utilities_Mixer.xlsx` (MC3) has one ore density for all inputs and no assays. It
reports a D80 of 0 when a sieve sits exactly at 80 % passing (`MC3-Mixer-001`, input 2);
the library returns that sieve size (see `core.psd.interpolation`).

## Example

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> sieves = SizeSeries(sizes_um=[1.0])
>>> one = Stream.from_retained(size_series=sieves, retained=[1, 0], solids_tph=2.73,
...                            solids_pct=40, solids_density_tm3=3.0)
>>> two = Stream.from_retained(size_series=sieves, retained=[1, 0], solids_tph=1.82,
...                            solids_pct=55, solids_density_tm3=3.0)
>>> mixed = mix(streams=[one, two])
>>> print(round(mixed.solids_pct, 1), round(mixed.pulp_tph, 2))
44.9 10.13

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Conservation of solids per class, water, solids volume and metal; commutative; associative; independent of assay key order (hypothesis) | 1e-9 | Pass |
| Reference | WILLS2006 Example 3.4 (pp. 53–54): two slurries mixed, 44.9 % solids (inputs as printed). Plus the volume-conserving density of a two-ore mix, zero-mass class assays and water streams in both orders (definition-based) | half a unit of the printed digit; 1e-12 | Pass |
| Oracle | `MC3-Mixer-001`, `-002`, `-003` (edge: dry solids at 100 % solids into a slurry at 15 %): flows, pulp properties, % passing, D80 | rel 1e-6, PSD abs 1e-9 | Pass |
| Validity | Empty list, non-streams, different size series, incompatible assays | — | Pass |

Verification level **N2**: a published example reproduced (N1: WILLS2006 Example 3.4) and three
Moly-Cop cases, one near the edge (N2).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- WILLS2006: Wills, B.A., Napier-Munn, T.J. (2006). *Wills' Mineral Processing
  Technology*, 7th ed. Example 3.4, pp. 53–54. Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Mixer.xlsx` (oracle only).
- Decision records `docs/decisions/003-especies-minerales.md` and
  `docs/decisions/007-diseno-stream.md`.
