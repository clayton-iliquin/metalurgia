# API Reference

Complete reference for every public function and dataclass in the Metalurgia library.

---

## core (v2)

`metalurgia.core` holds the process stream and its basic operations (milestone H1).
Design: decision records [003](../decisions/003-especies-minerales.md) and
[007](../decisions/007-diseno-stream.md). Every argument is keyword-only; physically
impossible inputs raise `ValueError` naming the argument.

### `SizeSeries`

Sieve apertures in µm, strictly descending. `n` sieves define `n + 1` size classes:
class 0 is retained on the coarsest sieve and the last class is the pan.

| Constructor | Description |
|---|---|
| `SizeSeries(sizes_um=[...])` | Custom series |
| `SizeSeries.geometric(top_um=, ratio=, n_sieves=)` | `top_um`, `top_um / ratio`, … |
| `SizeSeries.sqrt2(top_um=, n_sieves=)` | Ratio √2, the default series |
| `SizeSeries.tyler(coarsest_mesh=, finest_mesh=, intermediate=False)` | Tyler sieves, 2.5 to 400 mesh |

Attributes and methods: `sizes_um`, `n_sieves`, `n_classes`, `as_array()`,
`class_bounds_um()`, `to_dict()`, `from_dict()`.

```pycon
>>> from metalurgia.core import SizeSeries
>>> tyler = SizeSeries.tyler(coarsest_mesh=10, finest_mesh=200)
>>> print([round(size, 1) for size in tyler.sizes_um], tyler.n_classes)
[1666.7, 1178.6, 833.4, 589.3, 416.7, 294.6, 208.3, 147.3, 104.2, 73.7] 11

```

### `Stream`

```python
Stream(*, size_series: SizeSeries, solids_tph, water_m3h: float, solids_density_tm3: float, assays: Mapping[str, Assay] = {})
```

| Field | Unit | Description |
|---|---|---|
| `size_series` | — | Sieve series shared by the circuit |
| `solids_tph` | t/h | Dry solids per size class (`n_classes` values) |
| `water_m3h` | m³/h | Water (density 1 t/m³) |
| `solids_density_tm3` | t/m³ | Density of the dry solids |
| `assays` | `%`, `g/t`, `ppm` | Optional `{element: Assay(unit=, values=[one per class])}` |

Constructors: `Stream.from_passing(size_series=, passing_pct=, solids_tph=,
solids_density_tm3=, water_m3h= | solids_pct= | dilution_ratio=, assays=)` and
`Stream.from_retained(..., retained=, ...)` (mass retained per class, any unit). Exactly
one of `water_m3h`, `solids_pct` and `dilution_ratio` (water mass per solids mass) is
given (decision record 016).

**Derived properties** (computed from the primaries, never stored):
`total_solids_tph`, `pulp_tph`, `solids_m3h`, `pulp_m3h`, `solids_pct`,
`solids_vol_pct`, `pulp_density_tm3`, `solids_concentration_gpl`, `dilution_ratio`,
`retained_frac`,
`passing_pct`, `p80_um`, `p50_um`, `passing_size_um(percent_passing=, method="loglog")`,
`elements`, `assay(element)`, `metal_tph(element)`, `metal_tph_by_class(element)`,
`fit_rosin_rammler(method=)`, `fit_gaudin_schuhmann(method=)`.

**Operations** (return new streams): `split_by_fraction(fraction=)`,
`split_by_partition(partition_frac=, water_frac=)` (both return
`StreamSplit(first=, second=)`), `add_water(water_m3h=)`, `with_water(water_m3h=)`,
`with_solids_pct(solids_pct=)`, `scaled(factor=)`, and `mix(streams=[...])`.

**Comparison and JSON:** `==` is exact equality of the primaries;
`isclose(other, rel_tol=1e-9, abs_tol=1e-12)` compares within a tolerance; `to_dict()` /
`from_dict()` use pure JSON.

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> sieves = SizeSeries(sizes_um=[1000, 500, 250])
>>> a = Stream(size_series=sieves, solids_tph=[0, 30, 40, 30], water_m3h=50,
...            solids_density_tm3=2.7, assays={"Cu": Assay(unit="%", values=[0, 0.8, 1.0, 1.4])})
>>> b = Stream(size_series=sieves, solids_tph=[0, 10, 20, 70], water_m3h=150,
...            solids_density_tm3=3.1, assays={"Cu": Assay(unit="%", values=[0, 0.5, 0.6, 0.7])})
>>> m = mix(streams=[a, b])
>>> print(m.solids_tph.tolist(), m.water_m3h, round(m.solids_density_tm3, 4))
[0.0, 40.0, 60.0, 100.0] 200.0 2.8862
>>> print(round(m.assay("Cu"), 4), round(m.metal_tph("Cu"), 4), round(m.p80_um, 1))
0.86 1.72 500.0
>>> fit = m.fit_rosin_rammler()
>>> print(round(fit.k_um, 1), round(fit.n, 3))
338.0 1.215

```

### Pulp properties (`metalurgia.core.pulp`)

| Function | Returns |
|---|---|
| `pulp_density_tm3(solids_pct=, solids_density_tm3=)` | Pulp density, t/m³ |
| `solids_pct_from_pulp_density(pulp_density_tm3=, solids_density_tm3=)` | % solids by weight; rejects a pulp density outside [1, solids density] |
| `solids_vol_pct(solids_pct=, solids_density_tm3=)` | % solids by volume |
| `solids_pct_from_vol_pct(solids_vol_pct=, solids_density_tm3=)` | % solids by weight |
| `solids_concentration_gpl(solids_pct=, solids_density_tm3=)` | g of solids per litre of pulp |
| `dilution_ratio(solids_pct=)` | Water mass per unit mass of solids, `(100 − P) / P` |
| `solids_pct_from_concentration_gpl(solids_concentration_gpl=, solids_density_tm3=)` | % solids by weight |

### Size distributions (`metalurgia.core.psd`)

| Function | Description |
|---|---|
| `passing_size_um(sizes_um=, passing_pct=, percent_passing=, method="loglog")` | Pxx by interpolation between the bracketing sieves (`"loglog"`, `"semilog"`, `"linear"`) |
| `rosin_rammler_passing_pct(size_um=, k_um=, n=)` | `100 (1 − exp(−(x/k)ⁿ))` |
| `gaudin_schuhmann_passing_pct(size_um=, k_um=, m=)` | `100 min(1, (x/k)ᵐ)` |
| `fit_rosin_rammler(sizes_um=, passing_pct=, method="linearized")` | `RosinRammlerFit(k_um, n, r_squared, n_points, method)` |
| `fit_gaudin_schuhmann(sizes_um=, passing_pct=, method="linearized")` | `GaudinSchuhmannFit(k_um, m, r_squared, n_points, method)` |

`method` is `"linearized"` (least squares on the linearised form, as Moly-Cop Tools) or
`"nonlinear"` (least squares on % passing, as the parameters printed in Napier-Munn et al.
1996, Table A3.2); see [decision 008](../decisions/008-metodo-ajuste-psd.md).

Model cards: [`core.psd.interpolation`](../models/core.psd.interpolation.md),
[`core.psd.rosin_rammler`](../models/core.psd.rosin_rammler.md),
[`core.psd.gaudin_schuhmann`](../models/core.psd.gaudin_schuhmann.md).

---

## units (v2)

`metalurgia.units` holds the equipment models (milestone H2 onwards). Design: decision
record [012](../decisions/012-interfaz-equipos.md). Every unit is built with
`Unit(params=...)`, where the parameters are an immutable dataclass, and simulated with
`unit.run(feed)`, which returns a `UnitResult`. A result outside the declared validity
range of the model is still computed; it carries the issues in `result.validity` and
`run` emits one `ModelRangeWarning` (`run(feed, warn=False)` emits nothing and keeps the
report, decision record 016).

| Name | Description |
|---|---|
| `Unit` | Base class: `params`, `with_params(**changes)` (a new unit), `run(feed)`, `to_dict()`, class attribute `info` (`ModelInfo`) |
| `UnitResult` | `model_id`, `params`, `products` (streams by name), `quantities` (scalars with unit suffix), `partition` (fraction of each feed size class to each product), `curves` (other per-class outputs), `validity`; `product(name)`, `to_dict()`, `from_dict()` |
| `ValidityReport`, `ValidityIssue` | `ok`, `issues`; each issue has `variable`, `value`, `low`, `high`, `source`, `message` |
| `ModelInfo`, `ValidityRange`, `AccuracyStatement` | Model metadata: `model_id`, `name`, `family`, `maturity` (verification level N0 to N2), `sources`, `products`, `ranges`, `api`, `expected_accuracy` (errors against measured data reported by the sources, or empty) |
| `unit_from_dict(data)`, `registered_units()` | Rebuild a unit from `Unit.to_dict()`; the registered units by `model_id` |

### Classification (`metalurgia.units.classification`)

Partition convention: the fraction of each feed size class that reports to the
**underflow**. The representative size of each class is `class_sizes_um(size_series)`.

| Unit / function | Description | Model card |
|---|---|---|
| `WhitenClassifier(params=WhitenParams(d50c_um=, alpha=, water_to_underflow_frac=, beta=0, fines_bypass_frac=None))` | Whiten efficiency curve with bypass (JK 210/211) | [`classification.partition.whiten`](../models/classification.partition.whiten.md) (N1) |
| `PlittClassifier(params=PlittCurveParams(d50c_um=, m=, water_to_underflow_frac=, fines_bypass_frac=None, coarse_bypass_frac=0))` | Plitt (Rosin-Rammler) partition curve with fines and coarse bypass | [`classification.partition.plitt`](../models/classification.partition.plitt.md) (N2) |
| `PlittHydrocyclone(params=PlittHydrocycloneParams(diameter_m=, inlet_diameter_m=, vortex_finder_diameter_m=, apex_diameter_m=, free_vortex_height_m=, n_cyclones=1, f1=1, f2=1, f3=1, f4=1, ...))` | Plitt hydrocyclone: pressure, cut size, flow split, sharpness and products from geometry and feed | [`classification.hydrocyclone.plitt`](../models/classification.hydrocyclone.plitt.md) (N0) |
| `whiten_corrected_partition`, `rosin_rammler_corrected_partition`, `logistic_corrected_partition` | Corrected curves as functions of `size_um=` | |
| `actual_partition(corrected=, fines_bypass_frac=, coarse_bypass_frac=0)`, `corrected_partition(actual=, ...)` | Bypass and Kelsall correction | |
| `partition_from_streams(feed=, underflow=)` | Measured partition of a reconciled survey, `U_i / F_i` | |
| `fit_whiten(size_um=, partition_frac=, bypass_frac=None, beta=0)`, `fit_plitt(..., method="nonlinear")` | Minimal least-squares fits; `PartitionFit` with the parameters, `sse` and standard errors; `fit.to_params(water_to_underflow_frac=)` gives the unit parameters | |
| `split_summary(feed=, underflow=, overflow=None)` | `SplitSummary`: class sizes, partition, solids split, water recovery to underflow, closure | |
| `fit_plitt_from_streams(feed=, underflow=, ...)`, `fit_whiten_from_streams(...)` | The fits straight from streams: `StreamPartitionFit(fit, summary)`; `.to_params()` uses the water recovery of the streams (decision record 016) | |
| `d50c_for_solids_density(...)`, `whiten_beta_star(...)`, `water_recovery_from_flow_split(...)` | Density correction of the cut size, the Whiten `β*`, the bypass from the flow split | |

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> from metalurgia.units.classification import (PlittClassifier, PlittCurveParams,
...     class_sizes_um, fit_plitt, partition_from_streams)
>>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100, solids_pct=60,
...     solids_density_tm3=2.7)
>>> cyclone = PlittClassifier(params=PlittCurveParams(d50c_um=120, m=2.2,
...                                                   water_to_underflow_frac=0.35))
>>> result = cyclone.run(feed)
>>> sorted(result.products), result.validity.ok
(['overflow', 'underflow'], True)
>>> round(result.product("overflow").p80_um, 1)
100.2
>>> survey = partition_from_streams(feed=feed, underflow=result.product("underflow"))
>>> fit = fit_plitt(size_um=class_sizes_um(feed.size_series), partition_frac=survey)
>>> round(fit.d50c_um, 1), round(fit.sharpness, 2), round(fit.bypass_frac, 2)
(120.0, 2.2, 0.35)
>>> from metalurgia.units.classification import fit_plitt_from_streams
>>> params = fit_plitt_from_streams(feed=feed, underflow=result.product("underflow")).to_params()
>>> refit = PlittClassifier(params=params).run(feed, warn=False)
>>> round(refit.product("overflow").p80_um, 1)
100.2

```

---

## balance (v2)

`metalurgia.balance` balances plant surveys (milestone H4a; decision records
[015](../decisions/015-balance-reconciliacion.md), [016](../decisions/016-ayudas-desde-corrientes.md)
and [017](../decisions/017-plantilla-excel.md)). Everything is keyword-only and
round-trips through JSON.

| Name | Description | Model card |
|---|---|---|
| `Survey`, `SurveyStream`, `SurveyNode`, `Conservation`, `Measurement`, `ErrorModel`, `SurveyErrorModel`, `Basis` | The survey: streams with measurements (`value` with `sd`, `rel_sd` or `fixed`), balance nodes and what they conserve, error models (`NAPIER1996_SIZING` is the only preset). `Survey.from_dict` (JSON `schema_version` 1), `Survey.from_streams` (noise-free survey of simulated streams) | [`balance.error_model.napier1996_sizing`](../models/balance.error_model.napier1996_sizing.md) (N1) |
| `read_survey_csv(directory)`, `read_survey_xlsx(path)` | The template (one table per CSV file or sheet; `.xlsx` needs `metalurgia[excel]`); errors name the file, row and column or the sheet and cell | |
| `reconcile(survey, *, alpha=0.05, max_iterations=100, bounds=True)` | Weighted least-squares reconciliation: `ReconciliationResult` with `measurements` (adjustments and tests), `estimates`, `streams`, `nodes` (splits, recoveries, size partitions, each with sd), `global_test`, `unobservable`, `validity`, `covariance`; `balanced_stream(id)`, `balanced_streams()`, `values`, `sd_of(gradient)`, `to_dict(covariance=False)` (the covariance matrix only on request) | [`balance.reconcile.wls`](../models/balance.reconcile.wls.md) (N2) |
| `analyze_survey(survey)` | Degrees of freedom, redundant measurements and observable quantities, before reconciling | |
| `circulating_load(result, *, recycle, product)` | `S_recycle / S_product` with its sd | |
| `two_product_split(*, feed, concentrate, tail, sd_feed=0, ...)`, `two_product_recovery(...)` | Two-product balance with first-order sd (`TwoProductEstimate`) | [`balance.two_product`](../models/balance.two_product.md) (N2) |
| `node_partition(result, *, node, product)`, `fit_node_partition(result, *, node, product, model="plitt")`, `compare_unit(result, *, node, unit, products, alpha=0.05)` | The partition of a balanced node (`SplitSummary` with `partition_sd`), a Plitt or Whiten fit whose `to_params()` uses the reconciled water recovery, and a class-by-class comparison of a unit with the balance (`UnitComparison`) | [`balance.compare`](../models/balance.compare.md) (N0) |

Validity issue kinds of the balance: `inconsistent` (global chi-square test fails),
`gross_error` (suspect measurement), `unobservable` (undetermined quantities, reported as
`null`), `poorly_determined` (sd larger than the value), `clipped` (an estimate held at a
bound) and `model_mismatch` (`compare_unit`).
No warning is emitted.

```pycon
>>> from metalurgia.balance import Survey, reconcile
>>> survey = Survey.from_dict({"schema_version": 1, "name": "meters",
...     "solids_density_tm3": 2.7,
...     "streams": [{"id": "f1", "solids_tph": {"value": 10, "sd": 1}},
...                 {"id": "f2", "solids_tph": {"value": 20, "sd": 1}},
...                 {"id": "q", "solids_tph": {"value": 33, "sd": 1}}],
...     "nodes": [{"id": "join", "inputs": ["f1", "f2"], "outputs": ["q"]}]})
>>> result = reconcile(survey)
>>> [round(result.values[k], 2) for k in ("f1.solids_tph", "f2.solids_tph", "q.solids_tph")]
[11.0, 21.0, 32.0]
>>> round(result.measurement("q.solids_tph").reconciled_sd ** 2, 4)
0.6667

```

---

## conversions (units)

Explicit unit conversions (keyword-only), with factors built from the exact unit
definitions (NIST SP 811): `inches_to_um`, `um_to_inches`, `inches_to_m`, `m_to_inches`,
`feet_to_m`, `m_to_feet`, `mm_to_um`, `um_to_mm`, `tyler_mesh_to_um`, `um_to_tyler_mesh`,
`psi_to_kpa`, `kpa_to_psi`, `bar_to_kpa`, `kpa_to_bar`, `usgpm_to_m3h`, `m3h_to_usgpm`,
`short_tph_to_tph`, `tph_to_short_tph`, `hp_to_kw`, `kw_to_hp`,
`kwh_per_short_ton_to_kwht`, `kwht_to_kwh_per_short_ton`.

```pycon
>>> from metalurgia import conversions
>>> print(conversions.feet_to_m(feet=18), round(conversions.usgpm_to_m3h(usgpm=5000), 1))
5.486400000000001 1135.6
>>> print(conversions.um_to_tyler_mesh(size_um=147), round(conversions.kwh_per_short_ton_to_kwht(kwh_per_short_ton=13), 3))
100.0 14.33

```

The v0.1 slurry functions below (`solids_to_density`, `density_to_solids`) are thin
wrappers over `metalurgia.core.pulp`, kept with their positional signature.

## conversions

Utility functions for common metallurgical unit conversions.

### `solids_to_density`

```python
solids_to_density(specific_gravity: float, percent_solids: float) -> float
```

Calculate the pulp density given the ore specific gravity and the percent solids by weight.

| Parameter | Type | Description |
|---|---|---|
| `specific_gravity` | `float` | Specific gravity of the solid material |
| `percent_solids` | `float` | Percent solids by weight (0-100) |

**Returns:** `float` -- Pulp density in t/m3.

```pycon
>>> from metalurgia import solids_to_density
>>> density = solids_to_density(2.7, 65)

```

---

### `density_to_solids`

```python
density_to_solids(specific_gravity: float, pulp_density: float) -> float
```

Calculate the percent solids by weight given the ore specific gravity and the measured pulp density.

| Parameter | Type | Description |
|---|---|---|
| `specific_gravity` | `float` | Specific gravity of the solid material |
| `pulp_density` | `float` | Measured pulp density in t/m3 |

**Returns:** `float` -- Percent solids by weight.

```pycon
>>> from metalurgia import density_to_solids
>>> solids = density_to_solids(2.7, 1.8)

```

---

### `mill_charge_level`

```python
mill_charge_level(free_height: float, diameter: float) -> float
```

Calculate the mill charge level (percent of mill volume occupied by the charge) from the free height measurement and the mill internal diameter.

| Parameter | Type | Description |
|---|---|---|
| `free_height` | `float` | Free height measured from the top of the charge to the mill shell (m) |
| `diameter` | `float` | Internal mill diameter (m) |

**Returns:** `float` -- Charge level as a percentage of mill volume.

```pycon
>>> from metalurgia import mill_charge_level
>>> level = mill_charge_level(1.2, 3.6)

```

---

## recovery

Metal recovery calculations using the two-product formula.

### `metal_recovery`

```python
metal_recovery(feed_assay: float, tail_assay: float, concentrate_assay: float) -> float
```

Calculate metal recovery using the two-product formula based on feed, tail, and concentrate assays.

| Parameter | Type | Description |
|---|---|---|
| `feed_assay` | `float` | Head grade / feed assay (%) |
| `tail_assay` | `float` | Tail assay (%) |
| `concentrate_assay` | `float` | Concentrate assay (%) |

**Returns:** `float` -- Metal recovery as a percentage.

```pycon
>>> from metalurgia import metal_recovery
>>> recovery = metal_recovery(1.5, 0.1, 25.0)

```

---

## hydrocyclone

Hydrocyclone mass balance and circulating load calculations.

### `circulating_load`

```python
circulating_load(sol_overflow: float, sol_underflow: float, sol_feed: float) -> float
```

Calculate the circulating load ratio from percent-solids readings around a hydrocyclone.

| Parameter | Type | Description |
|---|---|---|
| `sol_overflow` | `float` | Percent solids in the overflow stream |
| `sol_underflow` | `float` | Percent solids in the underflow stream |
| `sol_feed` | `float` | Percent solids in the feed stream |

**Returns:** `float` -- Circulating load as a percentage.

```pycon
>>> from metalurgia import circulating_load
>>> cl = circulating_load(30, 70, 45)

```

---

### `hydrocyclone_balance`

```python
hydrocyclone_balance(
    feed_tph: float,
    *,
    specific_gravity: float,
    sol_feed: float,
    sol_underflow: float,
    sol_overflow: float,
) -> HydrocycloneResult
```

Perform a complete mass and water balance around a hydrocyclone, returning flow rates, densities, and volumetric data for each stream.

| Parameter | Type | Description |
|---|---|---|
| `feed_tph` | `float` | Dry solids feed rate (t/h) |
| `specific_gravity` | `float` | Specific gravity of the solid material |
| `sol_feed` | `float` | Percent solids in the feed stream |
| `sol_underflow` | `float` | Percent solids in the underflow stream |
| `sol_overflow` | `float` | Percent solids in the overflow stream |

**Returns:** [`HydrocycloneResult`](#hydrocycloneresult)

```pycon
>>> from metalurgia import hydrocyclone_balance
>>> result = hydrocyclone_balance(
...     100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
... )
>>> print(result.circulating_load)
1.3999999999999997
>>> df = result.to_dataframe()

```

---

## concentration

Mass balance calculations for single and multi-element concentration circuits with one, two, or three concentrate products.

### `balance_1_concentrate`

```python
balance_1_concentrate(
    feed_tons: float,
    *,
    feed_humidity: float,
    element: str,
    feed_assay: float,
    concentrate_assay: float,
    tail_assay: float,
) -> ConcentrateResult
```

Compute a single-element mass balance for a circuit producing one concentrate and one tail stream.

| Parameter | Type | Description |
|---|---|---|
| `feed_tons` | `float` | Wet feed tonnage |
| `feed_humidity` | `float` | Feed moisture content (%) |
| `element` | `str` | Element symbol (e.g. `"Cu"`, `"Zn"`) |
| `feed_assay` | `float` | Feed assay for the element (%) |
| `concentrate_assay` | `float` | Concentrate assay for the element (%) |
| `tail_assay` | `float` | Tail assay for the element (%) |

**Returns:** [`ConcentrateResult`](#concentrateresult)

```pycon
>>> from metalurgia import balance_1_concentrate
>>> result = balance_1_concentrate(
...     1000, feed_humidity=8, element="Cu",
...     feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
... )
>>> df = result.to_dataframe()

```

---

### `balance_2_concentrates`

```python
balance_2_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str],
    feed_assays: tuple[float, float],
    conc1_assays: tuple[float, float],
    conc2_assays: tuple[float, float],
    tail_assays: tuple[float, float],
) -> ConcentrateResult
```

Compute a two-element mass balance for a circuit producing two concentrates and one tail stream. Each tuple is ordered to match the two elements.

| Parameter | Type | Description |
|---|---|---|
| `feed_tons` | `float` | Wet feed tonnage |
| `feed_humidity` | `float` | Feed moisture content (%) |
| `elements` | `tuple[str, str]` | Pair of element symbols |
| `feed_assays` | `tuple[float, float]` | Feed assays for each element (%) |
| `conc1_assays` | `tuple[float, float]` | Concentrate 1 assays for each element (%) |
| `conc2_assays` | `tuple[float, float]` | Concentrate 2 assays for each element (%) |
| `tail_assays` | `tuple[float, float]` | Tail assays for each element (%) |

**Returns:** [`ConcentrateResult`](#concentrateresult)

```pycon
>>> from metalurgia import balance_2_concentrates
>>> result = balance_2_concentrates(
...     feed_tons=5000,
...     feed_humidity=6,
...     elements=("Cu", "Zn"),
...     feed_assays=(1.2, 3.5),
...     conc1_assays=(25.0, 2.0),
...     conc2_assays=(1.0, 52.0),
...     tail_assays=(0.1, 0.3),
... )
>>> df = result.to_dataframe()

```

---

### `balance_3_concentrates`

```python
balance_3_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str, str],
    feed_assays: tuple[float, float, float],
    conc1_assays: tuple[float, float, float],
    conc2_assays: tuple[float, float, float],
    conc3_assays: tuple[float, float, float],
    tail_assays: tuple[float, float, float],
) -> ConcentrateResult
```

Compute a three-element mass balance for a circuit producing three concentrates and one tail stream. Each tuple is ordered to match the three elements.

| Parameter | Type | Description |
|---|---|---|
| `feed_tons` | `float` | Dry feed tonnage |
| `elements` | `tuple[str, str, str]` | Triple of element symbols |
| `feed_assays` | `tuple[float, float, float]` | Feed assays for each element (%) |
| `conc1_assays` | `tuple[float, float, float]` | Concentrate 1 assays for each element (%) |
| `conc2_assays` | `tuple[float, float, float]` | Concentrate 2 assays for each element (%) |
| `conc3_assays` | `tuple[float, float, float]` | Concentrate 3 assays for each element (%) |
| `tail_assays` | `tuple[float, float, float]` | Tail assays for each element (%) |

**Returns:** [`ConcentrateResult`](#concentrateresult)

```pycon
>>> from metalurgia import balance_3_concentrates
>>> result = balance_3_concentrates(
...     feed_tons=10000,
...     feed_humidity=8,
...     elements=("Cu", "Pb", "Zn"),
...     feed_assays=(0.8, 2.5, 5.0),
...     conc1_assays=(22.0, 1.5, 3.0),
...     conc2_assays=(0.5, 65.0, 4.0),
...     conc3_assays=(1.0, 2.0, 55.0),
...     tail_assays=(0.05, 0.2, 0.3),
... )
>>> df = result.to_dataframe()

```

---

## grinding

Mass and water balances for grinding circuits: direct, reverse, and SAG configurations.

### `direct_circuit_balance`

```python
direct_circuit_balance(
    fresh_feed,
    *,
    moisture,
    specific_gravity,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge,
) -> GrindingCircuitResult
```

Compute the mass and water balance for a direct grinding circuit (ball mill discharging into a hydrocyclone, with underflow returning to the mill).

| Parameter | Type | Description |
|---|---|---|
| `fresh_feed` | `float` | Wet fresh feed rate (t/h); moisture is deducted internally |
| `moisture` | `float` | Feed moisture content (%) |
| `specific_gravity` | `float` | Specific gravity of the ore |
| `sol_overflow` | `float` | Percent solids in hydrocyclone overflow |
| `sol_underflow` | `float` | Percent solids in hydrocyclone underflow |
| `sol_feed` | `float` | Percent solids in hydrocyclone feed |
| `sol_discharge` | `float` | Percent solids in ball mill discharge |

**Returns:** [`GrindingCircuitResult`](#grindingcircuitresult)

```pycon
>>> from metalurgia import direct_circuit_balance
>>> result = direct_circuit_balance(
...     200, moisture=5, specific_gravity=2.7,
...     sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
... )
>>> df = result.to_dataframe()
>>> # Circulating load is a dimensionless ratio (e.g. 2.5 means the underflow
>>> # carries 2.5 tons per ton of overflow product), not a percentage.
>>> print(f"Circulating load: {result.circulating_load:.2f}")
Circulating load: 1.40

```

---

### `reverse_circuit_balance`

```python
reverse_circuit_balance(
    fresh_feed,
    *,
    moisture,
    specific_gravity,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge,
) -> GrindingCircuitResult
```

Compute the mass and water balance for a reverse grinding circuit (fresh feed goes to the hydrocyclone first, with underflow feeding the ball mill).

| Parameter | Type | Description |
|---|---|---|
| `fresh_feed` | `float` | Wet fresh feed rate (t/h); moisture is deducted internally |
| `moisture` | `float` | Feed moisture content (%) |
| `specific_gravity` | `float` | Specific gravity of the ore |
| `sol_overflow` | `float` | Percent solids in hydrocyclone overflow |
| `sol_underflow` | `float` | Percent solids in hydrocyclone underflow |
| `sol_feed` | `float` | Percent solids in hydrocyclone feed |
| `sol_discharge` | `float` | Percent solids in ball mill discharge |

**Returns:** [`GrindingCircuitResult`](#grindingcircuitresult)

```pycon
>>> from metalurgia import reverse_circuit_balance
>>> result = reverse_circuit_balance(
...     200, moisture=5, specific_gravity=2.7,
...     sol_overflow=30, sol_underflow=70, sol_feed=50, sol_discharge=68,
... )
>>> df = result.to_dataframe()

```

---

### `sag_circuit_balance`

```python
sag_circuit_balance(
    fresh_charge,
    *,
    moisture,
    specific_gravity,
    sag_solid_discharge,
    cc_pebbles,
    moisture_pebbles,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge,
) -> GrindingCircuitResult
```

Compute the mass and water balance for a SAG mill circuit (SAG mill followed by a ball mill with hydrocyclone classification and a pebble crusher recycle).

| Parameter | Type | Description |
|---|---|---|
| `fresh_charge` | `float` | Wet fresh charge to the SAG mill (t/h); moisture is deducted internally |
| `moisture` | `float` | Feed moisture content (%) |
| `specific_gravity` | `float` | Specific gravity of the ore |
| `sag_solid_discharge` | `float` | Percent solids in SAG mill discharge |
| `cc_pebbles` | `float` | Pebble recycle rate (t/h) |
| `moisture_pebbles` | `float` | Pebble moisture content (%) |
| `sol_overflow` | `float` | Percent solids in hydrocyclone overflow |
| `sol_underflow` | `float` | Percent solids in hydrocyclone underflow |
| `sol_feed` | `float` | Percent solids in hydrocyclone feed |
| `sol_discharge` | `float` | Percent solids in ball mill discharge |

**Returns:** [`GrindingCircuitResult`](#grindingcircuitresult)

```pycon
>>> from metalurgia import sag_circuit_balance
>>> result = sag_circuit_balance(
...     fresh_charge=500,
...     moisture=6,
...     specific_gravity=2.8,
...     sag_solid_discharge=80,
...     cc_pebbles=50,
...     moisture_pebbles=3,
...     sol_overflow=30,
...     sol_underflow=70,
...     sol_feed=50,
...     sol_discharge=68,
... )
>>> df = result.to_dataframe()

```

---

## comminution

Bond work index, grinding energy, and mill power calculations. Formulas follow the GMG guideline *Determining the Bond Efficiency of Industrial Grinding Circuits* (rev. 2021), Bond (1961), and Rowland & Kjos (Allis-Chalmers). Units: sizes in microns, energy in kWh/t (metric), power in kW, throughput in t/h, mill dimensions in meters.

### `bond_specific_energy`

```python
bond_specific_energy(work_index: float, f80: float, p80: float) -> float
```

Specific energy to grind from F80 to P80 (Bond's third theory): W = Wi×(10/√P80 − 10/√F80).

| Parameter | Type | Description |
|---|---|---|
| `work_index` | `float` | Bond work index Wi (kWh/t, metric) |
| `f80` | `float` | 80% passing size of the feed (microns) |
| `p80` | `float` | 80% passing size of the product (microns) |

**Returns:** `float` — Specific energy W (kWh/t).

```pycon
>>> from metalurgia import bond_specific_energy
>>> w = bond_specific_energy(work_index=16.1, f80=1000, p80=212)  # 5.97 kWh/t

```

---

### `bond_mill_power`

```python
bond_mill_power(work_index: float, f80: float, p80: float, throughput_tph: float) -> float
```

Grinding power required for a given throughput: P (kW) = W (kWh/t) × T (t/h).

**Returns:** `float` — Power at the mill pinion (kW).

---

### `specific_energy_from_power`

```python
specific_energy_from_power(power_kw: float, throughput_tph: float) -> float
```

Specific energy input of an operating circuit (GMG eq. 1): W = P / T.

---

### `operating_work_index`

```python
operating_work_index(power_kw: float, throughput_tph: float, f80: float, p80: float) -> float
```

Actual operating Bond work index of a circuit (GMG eq. 2): Wio = W / (10/√P80 − 10/√F80).

```pycon
>>> from metalurgia import operating_work_index
>>> wio = operating_work_index(3150, 450, f80=2500, p80=212)  # 14.4 kWh/t

```

---

### `wi_efficiency_ratio`

```python
wi_efficiency_ratio(wi_standard: float, wi_operating: float) -> float
```

Bond work index efficiency ratio (GMG eq. 4): WiSTD / WioACT. A ratio of 1.0 means the circuit performs like the Bond standard circuit; below 1.0 it consumes more energy per tonne.

---

### `bond_ball_mill_work_index`

```python
bond_ball_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Bond ball mill work index from the standard grindability test (GMG eq. 13): WiBM = 1.1023×44.5 / (P100^0.23 × gpr^0.82 × (10/√P80 − 10/√F80)). Result on metric tonne basis; divide by 1.1023 for short tons.

| Parameter | Type | Description |
|---|---|---|
| `p100` | `float` | Closing screen aperture of the test (microns) |
| `gpr` | `float` | Equilibrium net grams of undersize per mill revolution |
| `f80` | `float` | 80% passing size of the test feed (microns) |
| `p80` | `float` | 80% passing size of the test product (microns) |

```pycon
>>> from metalurgia import bond_ball_mill_work_index
>>> wi = bond_ball_mill_work_index(p100=106, gpr=1.825, f80=2946, p80=80)  # 11.0 kWh/t

```

---

### `bond_rod_mill_work_index`

```python
bond_rod_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Bond rod mill work index from the standard grindability test (GMG eq. 12): WiRM = 1.1023×62 / (P100^0.23 × gpr^0.625 × (10/√P80 − 10/√F80)).

---

### `mill_critical_speed`

```python
mill_critical_speed(diameter: float, media_diameter: float = 0.0) -> float
```

Critical rotational speed of a tumbling mill: Nc = 42.3/√(D − d) rpm. Mills typically operate at 65–80% of critical speed.

```pycon
>>> from metalurgia import mill_critical_speed
>>> nc = mill_critical_speed(diameter=0.5, media_diameter=0.04)  # 62.4 rpm

```

---

### `ball_mill_power_per_tonne_balls`

```python
ball_mill_power_per_tonne_balls(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Power draw of a wet overflow ball mill per tonne of grinding balls (Bond, as presented in Wills / AMIT 135): PM/MB = 15.6×D^0.3×Cs×(1 − 0.937×J)×(1 − 0.1/2^(9−10×Cs)) kW/t. Multiply by the ball charge mass (t) for total pinion power.

---

### `rod_mill_power_per_tonne_rods`

```python
rod_mill_power_per_tonne_rods(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Power draw of a rod mill per tonne of rods (Rowland & Kjos): PM/MR = 1.752×D^(1/3)×(6.3 − 5.4×J)×Cs kW/t.

---

## flotation

Batch flotation kinetics models and flotation bank (cells-in-series) recovery. Times in minutes, recoveries in percent, rate constants in 1/min.

### `fit_garcia_zuniga`

```python
fit_garcia_zuniga(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Fit the Garcia-Zuniga (1935) classical first-order model to batch flotation data: R(t) = Rmax×(1 − e^(−kt)). Rmax is constrained to the physical limit of 100%.

| Parameter | Type | Description |
|---|---|---|
| `times` | `list[float]` | Cumulative flotation times (min), strictly increasing |
| `recoveries` | `list[float]` | Cumulative recoveries (%) at each time |

**Returns:** [`FlotationKineticsResult`](#flotationkineticsresult)

```pycon
>>> from metalurgia import fit_garcia_zuniga
>>> fit = fit_garcia_zuniga([0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5])
>>> print(f"Rmax={fit.r_max:.1f}%, k={fit.k:.2f} 1/min, R2={fit.r_squared:.4f}")
Rmax=86.2%, k=0.73 1/min, R2=0.9972

```

---

### `fit_klimpel`

```python
fit_klimpel(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Fit the Klimpel (1984) model — first-order with a rectangular distribution of rate constants: R(t) = Rmax×[1 − (1 − e^(−kt))/(kt)]. Often fits batch data better than the single-rate-constant model.

---

### `bank_recovery`

```python
bank_recovery(k: float, residence_time: float, n_cells: int = 1) -> float
```

Recovery of a bank of N perfectly mixed flotation cells in series (tanks-in-series model): R = 1 − (1 + k×τ/N)^(−N), where τ is the **total** bank residence time. For one cell this reduces to R = kτ/(1+kτ); as N grows it approaches the plug-flow limit 1 − e^(−kτ).

```pycon
>>> from metalurgia import bank_recovery
>>> r1 = bank_recovery(k=1.0, residence_time=4.0)            # 80.0 %
>>> r4 = bank_recovery(k=1.0, residence_time=4.0, n_cells=4)  # 93.75 %

```

---

## Dataclasses

### `StreamBalance`

Represents the mass and volumetric balance of a single process stream.

| Attribute | Type | Description |
|---|---|---|
| `ore_tph` | `float` | Dry ore flow rate (t/h) |
| `water_m3h` | `float` | Water flow rate (m3/h) |
| `slurry_tph` | `float` | Total slurry mass flow rate (t/h) |
| `slurry_m3h` | `float` | Total slurry volumetric flow rate (m3/h) |
| `density` | `float` | Slurry density (t/m3) |
| `solids_vv` | `float` | Solids concentration by volume (%) |
| `solids_ww` | `float` | Solids concentration by weight (%) |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_series(name: str)` | `pandas.Series` | Convert the stream to a named pandas Series |

---

### `HydrocycloneResult`

Result of a hydrocyclone mass balance calculation.

| Attribute | Type | Description |
|---|---|---|
| `feed` | `StreamBalance` | Feed stream balance |
| `overflow` | `StreamBalance` | Overflow stream balance |
| `underflow` | `StreamBalance` | Underflow stream balance |
| `circulating_load` | `float` | Circulating load (dimensionless ratio) |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | All streams as rows in a DataFrame |

---

### `ConcentrateStream`

Represents a single stream (feed, concentrate, or tail) in a concentration mass balance.

| Attribute | Type | Description |
|---|---|---|
| `name` | `str` | Stream name (e.g. `"Feed"`, `"Concentrate 1"`, `"Tail"`) |
| `mass_tons` | `float` | Dry mass (tons) |
| `assays` | `dict` | Assay values keyed by element symbol |
| `element_masses` | `dict` | Contained element mass (tons) keyed by element symbol |
| `distributions` | `dict` | Distribution percentages keyed by element symbol |
| `ratio` | `float` | Concentration ratio relative to feed |

---

### `ConcentrateResult`

Result of a concentration mass balance calculation.

| Attribute | Type | Description |
|---|---|---|
| `streams` | `list[ConcentrateStream]` | All streams (feed, concentrates, tail) |
| `feed_tons_dry` | `float` | Dry feed tonnage |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | All streams and element data as a DataFrame |

---

### `GrindingCircuitResult`

Result of a grinding circuit mass balance calculation.

| Attribute | Type | Description |
|---|---|---|
| `streams` | `dict[str, StreamBalance]` | Named streams in the circuit |
| `circulating_load` | `float` | Circulating load (dimensionless ratio) |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | All streams as rows in a DataFrame |

---

## granulometry

Particle size distribution analysis: curve representation, Rosin-Rammler and Gaudin-Schumann model fitting. The library does not plot (see ROADMAP section 1); plot the curve data with your own tools.

### `GranulometricCurve`

```python
GranulometricCurve(sizes: list[float], cum_passing: list[float])
```

Particle size distribution as cumulative percent passing. Accepts 3-25 mesh sizes. Auto-sorts by size ascending.

| Parameter | Type | Description |
|---|---|---|
| `sizes` | `list[float]` | Particle sizes in microns |
| `cum_passing` | `list[float]` | Cumulative percent passing for each size (0-100) |

Raises `ValueError` if fewer than 3 or more than 25 meshes, mismatched lengths, negative sizes, or values out of range.

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Sizes and cumulative passing as a DataFrame |
| `d_size(percent_passing, method="loglog")` | `float` | Size (microns) at the given cumulative percent passing, interpolated between the two bracketing data points |
| `d80(method="loglog")` | `float` | 80% passing size (F80 for a feed stream, P80 for a product stream) |
| `d50(method="loglog")` | `float` | Median size (50% passing) |

`method` selects the interpolation space: `"loglog"` (default — linear in log size vs log percent passing, consistent with the Bond / Gaudin-Schumann tradition of PSDs plotting as straight lines on log-log paper), `"semilog"` (log size vs percent), or `"linear"`. The default and its justification are in the model card [`core.psd.interpolation`](../models/core.psd.interpolation.md). Extrapolation outside the measured range raises `ValueError`.

```pycon
>>> from metalurgia import GranulometricCurve
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> print(f"P80 = {curve.d80():.0f} um")
P80 = 2235 um
>>> print(f"D50 = {curve.d50():.0f} um")
D50 = 711 um
>>> print(f"D25 = {curve.d_size(25):.0f} um")
D25 = 249 um

```

---

### `fit_rosin_rammler`

```python
fit_rosin_rammler(curve: GranulometricCurve) -> RosinRammlerResult
```

Fit a Rosin-Rammler model: F(x) = 100 * (1 - exp(-(x/k)^n))

| Parameter | Type | Description |
|---|---|---|
| `curve` | `GranulometricCurve` | Input particle size distribution |

**Returns:** [`RosinRammlerResult`](#rosinrammlerresult)

```pycon
>>> from metalurgia import GranulometricCurve, fit_rosin_rammler
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> result = fit_rosin_rammler(curve)
>>> print(f"k={result.k:.1f}, n={result.n:.3f}, R²={result.r_squared:.4f}")
k=1297.2, n=0.896, R²=0.9854

```

---

### `fit_gaudin_schumann`

```python
fit_gaudin_schumann(curve: GranulometricCurve) -> GaudinSchumannResult
```

Fit a Gaudin-Schumann model: F(x) = 100 * (x/k)^m

| Parameter | Type | Description |
|---|---|---|
| `curve` | `GranulometricCurve` | Input particle size distribution |

**Returns:** [`GaudinSchumannResult`](#gaudinschumannresult)

```pycon
>>> from metalurgia import GranulometricCurve, fit_gaudin_schumann
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> result = fit_gaudin_schumann(curve)
>>> print(f"k={result.k:.1f}, m={result.m:.3f}, R²={result.r_squared:.4f}")
k=4028.2, m=0.638, R²=0.9128

```

---

### `RosinRammlerResult`

Result of a Rosin-Rammler model fit.

| Attribute | Type | Description |
|---|---|---|
| `k` | `float` | Size modulus (microns) |
| `n` | `float` | Distribution modulus |
| `sizes` | `list[float]` | Particle sizes |
| `fitted_values` | `list[float]` | Fitted cumulative % passing |
| `r_squared` | `float` | Coefficient of determination |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Fit results as a DataFrame |
| `d_size(percent_passing)` | `float` | Model size at a given % passing: x = k×(ln(100/(100−F)))^(1/n) |
| `d80()` | `float` | Model 80% passing size: k×(ln 5)^(1/n) |
| `d50()` | `float` | Model median size: k×(ln 2)^(1/n) |

---

### `GaudinSchumannResult`

Result of a Gaudin-Schumann model fit.

| Attribute | Type | Description |
|---|---|---|
| `k` | `float` | Maximum particle size (microns) |
| `m` | `float` | Distribution modulus |
| `sizes` | `list[float]` | Particle sizes |
| `fitted_values` | `list[float]` | Fitted cumulative % passing |
| `r_squared` | `float` | Coefficient of determination |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Fit results as a DataFrame |
| `d_size(percent_passing)` | `float` | Model size at a given % passing: x = k×(F/100)^(1/m) |
| `d80()` | `float` | Model 80% passing size: k×0.8^(1/m) |
| `d50()` | `float` | Model median size: k×0.5^(1/m) |

---

### `FlotationKineticsResult`

Result of fitting a batch flotation kinetics model.

| Attribute | Type | Description |
|---|---|---|
| `model` | `str` | Model name ('Garcia-Zuniga (first-order)' or 'Klimpel') |
| `r_max` | `float` | Ultimate recovery R∞ (%) |
| `k` | `float` | Flotation rate constant (1/min) |
| `times` | `list[float]` | Flotation times used for fitting (min) |
| `fitted_values` | `list[float]` | Fitted cumulative recovery values (%) |
| `r_squared` | `float` | Coefficient of determination |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `recovery_at(time)` | `float` | Recovery (%) predicted by the fitted model at a time (min) |
| `to_dataframe()` | `pandas.DataFrame` | Fit results as a DataFrame |
