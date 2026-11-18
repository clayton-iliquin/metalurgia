---
model_id: core.stream.split
name: Splitting of a stream by fraction or partition curve
family: core
maturity: N2
sources: [WILLS2016, MC3]
expected_accuracy: []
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

`m_first,i = cᵢ * mᵢ`, `m_second,i = mᵢ − m_first,i`; water: `W_first = w * W`,
`W_second = (1 − w) * W`.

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

## Example

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream
>>> feed = Stream(size_series=SizeSeries(sizes_um=[1000, 500]), solids_tph=[20, 50, 30],
...               water_m3h=100, solids_density_tm3=2.7,
...               assays={"Cu": Assay(unit="%", values=[0.4, 0.8, 1.5])})
>>> split = feed.split_by_partition(partition_frac=[0.95, 0.6, 0.1], water_frac=0.3)
>>> coarse, fine = split.first, split.second
>>> print(round(coarse.total_solids_tph, 1), round(fine.total_solids_tph, 1))
52.0 48.0
>>> print(round(coarse.assay("Cu"), 3), round(fine.assay("Cu"), 3))
0.694 1.185

```

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Invariants | Conservation of solids per class, water and metal per class; mixing the products restores the feed (hypothesis) | 1e-12 / 1e-9 | Pass |
| Reference | WILLS2016 Table 11.5 (p. 262): a published dense-medium partition curve applied class by class to a tin-ore feed with Sn assays (sinks 40.26 % at 2.65 % Sn, 95.29 % Sn recovery; floats 0.09 % Sn); Table 11.1 (pp. 254–255): ideal cut at 2.75. Consistency check (not an independent reference, its partition comes from the same givens): Example 8.1 (p. 182), screen of given efficiency. Plus a hand-computed split (docstring) | ±0.02 on masses, ±0.03 on distributions (Table 11.5, see the test); half a unit of the printed digit otherwise | Pass |
| Oracle | `MC3-Splitter-001` (40 %), `-002` (5 %), `-003` (edge: 100 % to output 1, output 2 empty): flows, pulp properties, % passing, D80 | rel 1e-6, PSD abs 1e-9 | Pass |
| Validity | Fractions outside [0, 1], wrong partition length | — | Pass |

Verification level **N2**: published examples reproduced (N1: WILLS2016 Table 11.5, the
independent reference, and Table 11.1; Example 8.1 is a consistency check) and three
Moly-Cop cases, one near the edge (N2). Decision record 011.

**H2 revalidation** (decision record 011, light task). The classification units of H2
apply their partition curves through `split_by_partition`. For random feeds and
parameters, their products are exactly (`==`) the two products of `split_by_partition`
with the partition the unit exposes and its water recovery
(`TestSplitRevalidation` in `tests/units/classification/test_partition.py`, and the
same check in `test_hydrocyclone_plitt.py`). The six `MC3-CycloSim-*` cases split a
21-class feed through it to rel 1e-6. WILLS2006 Table 9.1 (p. 216) reproduces the
partition rebuilt from the products of a cyclone (`partition_from_streams`).

NAPIER1996 Table 5.5 (p. 126) was considered and rejected as a reference: deriving the
partition `cᵢ = U uᵢ / (F fᵢ)` from its balanced feed and underflow and applying it gives
an overflow that is just `(F fᵢ − U uᵢ) / O`, so the test would only check that the
book's balanced data close by size. WILLS2016 Example 9.2 is rejected for the same
reason (its partition is computed from the same products).

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- WILLS2016: Wills, B.A., Finch, J.A. (2016). *Wills' Mineral Processing Technology*,
  8th ed. Table 11.1 (pp. 254–255), Table 11.5 (p. 262), Example 8.1 (p. 182). Verified.
- MC3: Moly-Cop Tools 3.0, `Utilities_Flow Splitter.xlsx` (oracle only).
- Decision record `docs/decisions/007-diseno-stream.md`, section 5.
