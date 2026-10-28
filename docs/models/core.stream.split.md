---
model_id: core.stream.split
name: Splitting of a stream by fraction or partition curve
family: core
maturity: N0
sources: [WILLS2016, MC3]
oracles: [MC3-Splitter]
---

# Splitting of a stream

## Purpose

Divides a stream into two products: by a fixed fraction (a flow splitter, a
distributor) or by a partition curve per size class (the generic form of every
classifier; H2 cyclones and H5 screens apply their curves through it). Implementation:
`Stream.split_by_fraction(fraction=)` and `Stream.split_by_partition(partition_frac=,
water_frac=)`, both returning `StreamSplit(first=, second=)`.

## Equations

For each size class `i`, with `cᵢ` the fraction sent to `first`:

`m_first,i = cᵢ · mᵢ`, `m_second,i = mᵢ − m_first,i`; water: `W_first = w · W`,
`W_second = (1 − w) · W`.

`split_by_fraction(fraction=f)` is the special case `cᵢ = w = f`. Assays by class are
unchanged in both products (a size split does not change the composition of a size
class), and so is the solids density.

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `cᵢ` | `partition_frac` | — | Fraction of class `i` to `first`, in [0, 1] |
| `w` | `water_frac` | — | Fraction of the water to `first`, in [0, 1] |
| `f` | `fraction` | — | Fraction of everything to `first`, in [0, 1] |

## Parameters

None (the partition curve is an input; the models that produce it come in H2).

## Validity range

Fractions outside [0, 1] or a partition curve with a length other than `n_classes`
raise `ValueError`. A product may be empty; its size distribution and global assays are
then undefined and raise `ValueError` if requested.

## Differences from reference software

`Utilities_Flow Splitter.xlsx` (MC3) splits by a fixed fraction only. For an empty
output it reports pulp density and % solids by volume as 0 and copies the feed size
distribution; the library reports water density (1 t/m³), 0 %, and no size
distribution (`MC3-Splitter-003`).

## Classes other than sizes

The tin-ore references of WILLS2016 (Tables 11.1 and 11.5) are split by **density**
fractions, not size classes. The test maps the nine density fractions onto placeholder
size classes: the per-class split arithmetic (mass × partition, assays unchanged) does
not depend on what the classes mean. A stream with density classes as a first-class
concept belongs to dense-medium separation (ROADMAP H5) and is not built in H1.

## Validation

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Conservation of solids per class, water and metal per class; mixing the products restores the feed (hypothesis) | 1e-12 / 1e-9 | Pass |
| Reference | WILLS2016 Table 11.5 (p. 262): a published dense-medium partition curve applied class by class to a tin-ore feed with Sn assays (sinks 40.26 % at 2.65 % Sn, 95.29 % Sn recovery; floats 0.09 % Sn); Table 11.1 (p. 255): ideal cut at 2.75; Example 8.1 (p. 182): screen of given efficiency. Plus a hand-computed split (docstring) | ±0.02 on masses, ±0.03 on distributions (Table 11.5, see the test); half a unit of the printed digit otherwise | Pass |
| Oracle | `MC3-Splitter-001` (40 %), `-002` (5 %), `-003` (edge: 100 % to output 1, output 2 empty): flows, pulp properties, % passing, D80 | rel 1e-6, PSD abs 1e-9 | Pass |
| Validity | Fractions outside [0, 1], wrong partition length | — | Pass |

Maturity **N0**: the N2 oracle requirement is met, but none of the verified books has a
worked example of a split by fraction or by partition curve, so N1 is not reached.
Levels are cumulative (ROADMAP 5).

NAPIER1996 Table 5.5 (p. 126) was considered and rejected. It gives balanced cyclone
feed, underflow and overflow (340, 198 and 142 t/h) with % retained per size class.
Deriving the partition `cᵢ = U uᵢ / (F fᵢ)` from the feed and underflow and applying
`split_by_partition` reproduces the published overflow only within about 0.14 points
(the rounding of the one-decimal columns allows up to about 0.19). But the predicted
overflow is just `(F fᵢ − U uᵢ) / O`: the test would check that JKMBal's balanced data
close by size, not anything the split computes, so it would be circular. The cyclone
examples of WILLS2006 are water balances (milestone H4).

## References

- WILLS2016: Wills, B.A., Finch, J.A. (2016). *Wills' Mineral Processing Technology*,
  8th ed. Table 11.1 (p. 255), Table 11.5 (p. 262), Example 8.1 (p. 182). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Flow Splitter.xlsx` (oracle only).
- Decision record `docs/decisions/007-diseno-stream.md`, section 5.
