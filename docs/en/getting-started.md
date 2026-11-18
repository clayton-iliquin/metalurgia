# Getting Started with Metalurgia

Metalurgia is a Python library for metallurgical engineering and mineral processing calculations. Version 2 is built around process streams (`metalurgia.core.Stream`); the v0.1 functions for conversions, metal recovery, hydrocyclone balancing, concentration mass balances, and grinding circuit balances keep working. Every example on this page is executed by the test suite (`pytest -m docs`).

## Installation

Install the latest release from PyPI:

```bash
pip install metalurgia
```

Exporting results to pandas (`to_dataframe()`, `to_series()`) needs pandas, which is an optional dependency:

```bash
pip install "metalurgia[pandas]"
```

For development (includes testing and linting dependencies):

```bash
pip install -e .[dev]
```

## Process streams (v2 core)

Version 2 is built around the **process stream**, `metalurgia.core.Stream`. A stream
stores only primary quantities: dry solids per size class (t/h), water (m³/h), the
solids density (t/m³) and, optionally, assays per size class and element. Everything
else (percent solids, pulp density, P80, global assays, metal flow) is computed from
them, so a stream can never be inconsistent. Streams are immutable: every operation
returns new streams.

All streams of a circuit share one `SizeSeries`: sieve apertures in µm, coarsest
first. `n` sieves define `n + 1` size classes; the last one is the pan.

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> series = SizeSeries.sqrt2(top_um=1700, n_sieves=6)
>>> print([round(size) for size in series.sizes_um])
[1700, 1202, 850, 601, 425, 301]
>>> feed = Stream.from_passing(
...     size_series=series,
...     passing_pct=[98.0, 90.0, 78.0, 64.0, 50.0, 38.0],  # cumulative % passing each sieve
...     solids_tph=400.0,
...     solids_pct=65.0,
...     solids_density_tm3=2.7,
...     assays={"Cu": Assay(unit="%", values=[0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.1])},
... )
>>> print(f"water {feed.water_m3h:.1f} m3/h, pulp {feed.pulp_density_tm3:.3f} t/m3")
water 215.4 m3/h, pulp 1.693 t/m3
>>> print(f"P80 {feed.p80_um:.0f} um, Cu {feed.assay('Cu'):.3f} %, {feed.metal_tph('Cu'):.2f} t/h Cu")
P80 904 um, Cu 0.941 %, 3.76 t/h Cu

```

Operations: mix streams, split them by a fraction or by a partition curve (the
fraction of each size class sent to the first product), add or remove water.

```pycon
>>> split = feed.split_by_partition(
...     partition_frac=[1.0, 0.95, 0.85, 0.7, 0.5, 0.3, 0.15], water_frac=0.3
... )
>>> coarse, fine = split.first, split.second
>>> print(f"coarse {coarse.total_solids_tph:.1f} t/h, fine {fine.total_solids_tph:.1f} t/h")
coarse 183.6 t/h, fine 216.4 t/h
>>> print(f"fine P80 {fine.p80_um:.0f} um")
fine P80 486 um
>>> # Mixing conserves solids per class, water and metal: the split is undone.
>>> print(mix(streams=[coarse, fine]).isclose(feed))
True
>>> # Water needed to take the fine product to 35 % solids.
>>> diluted = fine.with_solids_pct(solids_pct=35.0)
>>> print(f"add {diluted.water_m3h - fine.water_m3h:.1f} m3/h of water")
add 251.1 m3/h of water

```

Streams serialize to pure JSON, which is how an agent or a test stores them:

```pycon
>>> import json
>>> text = json.dumps(feed.to_dict())
>>> print(Stream.from_dict(json.loads(text)) == feed)
True

```

Physically impossible inputs raise `ValueError` naming the argument:

```pycon
>>> try:
...     feed.add_water(water_m3h=-1000.0)
... except ValueError as error:
...     print(error)
...
water_m3h of -1000 would remove more water than the stream carries (215.385 m³/h)

```

### Classification: simulate, then fit from the streams

A classifier unit splits a stream by its partition curve. A curve can also be fitted
straight from a feed and an underflow (measured or reconciled), and the fit turned into
the parameters of the unit, with the water recovery of the streams:

```pycon
>>> from metalurgia.units.classification import (PlittClassifier, PlittCurveParams,
...     fit_plitt_from_streams)
>>> cyclone = PlittClassifier(params=PlittCurveParams(d50c_um=300, m=2.0,
...                                                   water_to_underflow_frac=0.3))
>>> result = cyclone.run(feed, warn=False)  # validity stays in result.validity
>>> under = result.product("underflow")
>>> fitted = fit_plitt_from_streams(feed=feed, underflow=under)
>>> print(round(fitted.summary.solids_to_underflow_frac, 3))
0.729
>>> params = fitted.to_params()
>>> print(round(params.d50c_um, 1), round(params.m, 2), round(params.water_to_underflow_frac, 2))
300.0 2.0 0.3

```

### Mass balance of a plant survey

A survey (streams, measurements with their standard deviations, balance nodes) is
filled in the template `examples/surveys/cyclone_survey.xlsx` (one sheet per table;
`pip install "metalurgia[excel]"`) or as CSV files, or written as JSON.
`reconcile` adjusts the measurements as little as their errors allow so that every
balance closes, estimates what was not measured, and reports what does not fit:

```pycon
>>> from metalurgia.balance import circulating_load, read_survey_csv, reconcile
>>> survey = read_survey_csv("examples/surveys/cyclone_survey")  # or read_survey_xlsx(...)
>>> result = reconcile(survey)
>>> print(result.dof, result.global_test.passed)
15 False
>>> print([m.key for m in result.measurements if m.flagged])
['cf.retained_pct[7]', 'cu.retained_pct[7]']
>>> split = result.node("cyclone").solids_split_frac["cu"]
>>> print(f"solids to underflow {split.value:.3f} +/- {split.sd:.3f}")
solids to underflow 0.690 +/- 0.019
>>> cl = circulating_load(result, recycle="cu", product="co")
>>> print(f"circulating load {cl.value:.2f} +/- {cl.sd:.2f}")
circulating load 2.22 +/- 0.19

```

The balanced cyclone gives a partition curve and unit parameters, and a model can be
compared with the balance class by class:

```pycon
>>> from metalurgia.balance import compare_unit, fit_node_partition
>>> from metalurgia.units.classification import PlittClassifier
>>> fitted = fit_node_partition(result, node="cyclone", product="cu")
>>> unit = PlittClassifier(params=fitted.to_params())
>>> comparison = compare_unit(result, node="cyclone", unit=unit,
...                           products={"underflow": "cu", "overflow": "co"})
>>> print(round(fitted.fit.d50c_um), comparison.flagged)
108 ()

```

Every measurement needs an sd (given, or from an error model written in the survey);
the only preset is the sizing model of Napier-Munn et al. (1996, Table 5.6). The full
walkthrough is the notebook `examples/mass_balance.ipynb`.

### Use from an agent (MCP)

An AI agent (Claude Code, Claude Desktop or any MCP client) can balance surveys through
the MCP server of the library, an optional extra (decision record 018):

```bash
pip install "metalurgia[mcp]"
```

It runs over stdio with the command `metalurgia-mcp` (or `python -m metalurgia.mcp`) and
has three tools, JSON in and JSON out:

- `survey_format`: the survey JSON schema and the layout of the Excel/CSV template.
- `analyze_survey`: degrees of freedom, observability and redundancy of a survey, to
  check a sampling plan before sampling.
- `reconcile_survey`: the reconciled survey (`ReconciliationResult.to_dict()`, without
  the covariance unless `include_covariance` is true).

A survey is given inline as JSON or as a path to a `.xlsx` template, a directory of CSV
files or a `.json` file (an absolute path is safest). An invalid survey comes back as a
tool error with the library's message, which names the field, or the sheet and cell.

Register it in Claude Code with the full path of the command in the environment where
the extra is installed (`Scripts` on Windows, `bin` on Linux and macOS):

```bash
claude mcp add metalurgia -- <path-to-venv>/Scripts/metalurgia-mcp
```

For Claude Desktop, add it to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "metalurgia": {
      "command": "<path-to-venv>/Scripts/metalurgia-mcp"
    }
  }
}
```

Then ask, for example: "Reconcile the survey in `<path>/cyclone_survey.xlsx` and tell me
which measurements are suspect".

### Single measurements: pulp properties and units

```pycon
>>> from metalurgia.core import pulp_density_tm3, solids_pct_from_pulp_density
>>> from metalurgia.conversions import inches_to_um, psi_to_kpa, tyler_mesh_to_um
>>> print(round(pulp_density_tm3(solids_pct=65, solids_density_tm3=2.7), 4))
1.6928
>>> print(round(solids_pct_from_pulp_density(pulp_density_tm3=1.8, solids_density_tm3=2.7), 2))
70.59
>>> print(inches_to_um(inches=0.5), round(psi_to_kpa(psi=12), 2), round(tyler_mesh_to_um(mesh=200), 2))
12700.0 82.74 73.66

```

## v0.1 functions

The functions below come from version 0.1. They keep working until they are ported to
the v2 subpackages (see `ROADMAP.md`); the slurry and granulometry ones already run on
the v2 core.

### Conversions

```pycon
>>> from metalurgia import solids_to_density, density_to_solids, mill_charge_level
>>> # Calculate pulp density from specific gravity and percent solids
>>> pulp_density = solids_to_density(specific_gravity=2.7, percent_solids=65)
>>> print(f"Pulp density: {pulp_density:.3f} t/m3")
Pulp density: 1.693 t/m3
>>> # Calculate percent solids from specific gravity and measured pulp density
>>> percent_solids = density_to_solids(specific_gravity=2.7, pulp_density=1.8)
>>> print(f"Percent solids: {percent_solids:.1f}%")
Percent solids: 70.6%
>>> # Calculate mill charge level from free height measurement and mill diameter
>>> charge_level = mill_charge_level(free_height=1.2, diameter=3.6)
>>> print(f"Mill charge level: {charge_level:.1f}%")
Mill charge level: 71.0%

```

### Metal Recovery

```pycon
>>> from metalurgia import metal_recovery
>>> # Two-product formula: calculate recovery from feed, tail, and concentrate assays
>>> recovery = metal_recovery(feed_assay=1.5, tail_assay=0.1, concentrate_assay=25.0)
>>> print(f"Metal recovery: {recovery:.2f}%")
Metal recovery: 93.71%

```

### Hydrocyclone Balance

```pycon
>>> from metalurgia import hydrocyclone_balance
>>> # Full hydrocyclone mass and water balance
>>> result = hydrocyclone_balance(
...     feed_tph=100,
...     specific_gravity=2.7,
...     sol_feed=45,
...     sol_underflow=70,
...     sol_overflow=30,
... )
>>> # Access individual stream balances
>>> print(f"Feed slurry: {result.feed.slurry_tph:.1f} tph")
Feed slurry: 222.2 tph
>>> print(f"Overflow slurry: {result.overflow.slurry_tph:.1f} tph")
Overflow slurry: 138.9 tph
>>> print(f"Underflow slurry: {result.underflow.slurry_tph:.1f} tph")
Underflow slurry: 83.3 tph
>>> # Circulating load is a dimensionless ratio (e.g. 2.5 means the underflow
>>> # carries 2.5 tons per ton of overflow product), not a percentage.
>>> print(f"Circulating load: {result.circulating_load:.2f}")
Circulating load: 1.40
>>> # Export all streams to a pandas DataFrame
>>> df = result.to_dataframe()
>>> df.shape
(7, 3)

```

### Concentration Mass Balance

```pycon
>>> from metalurgia import balance_1_concentrate
>>> # Single-element, single-concentrate mass balance
>>> result = balance_1_concentrate(
...     feed_tons=1000,
...     feed_humidity=8,
...     element="Cu",
...     feed_assay=1.5,
...     concentrate_assay=25.0,
...     tail_assay=0.1,
... )
>>> # Export to a pandas DataFrame with streams as rows
>>> df = result.to_dataframe()
>>> df.shape
(3, 6)
>>> # Access individual streams (ratio is None for the Feed and Tail streams)
>>> for stream in result.streams:
...     ratio = f", ratio {stream.ratio:.2f}" if stream.ratio is not None else ""
...     print(f"{stream.name}: {stream.mass_tons:.1f} dry tons{ratio}")
...
Feed: 920.0 dry tons
Concentrate: 51.7 dry tons, ratio 17.79
Tail: 868.3 dry tons

```

### Grinding Circuit Balance

```pycon
>>> from metalurgia import direct_circuit_balance
>>> # Direct grinding circuit (ball mill with hydrocyclone classification)
>>> result = direct_circuit_balance(
...     fresh_feed=200,
...     moisture=5,
...     specific_gravity=2.7,
...     sol_overflow=30,
...     sol_underflow=70,
...     sol_feed=45,
...     sol_discharge=75,
... )
>>> # Access streams by name
>>> for name, stream in result.streams.items():
...     print(f"{name}: {stream.ore_tph:.1f} tph ore, {stream.water_m3h:.1f} m3/h water")
...
Fresh Feed: 190.0 tph ore, 10.0 m3/h water
Mill Feed: 456.0 tph ore, 124.0 m3/h water
Water to Mill: 0.0 tph ore, 28.0 m3/h water
Mill Discharge: 456.0 tph ore, 152.0 m3/h water
Water to Discharge: 0.0 tph ore, 405.3 m3/h water
Cyclone Feed: 456.0 tph ore, 557.3 m3/h water
Cyclone Underflow: 266.0 tph ore, 114.0 m3/h water
Cyclone Overflow: 190.0 tph ore, 443.3 m3/h water
>>> # Circulating load is a dimensionless ratio (e.g. 2.5 means the underflow
>>> # carries 2.5 tons per ton of overflow product), not a percentage.
>>> print(f"Circulating load: {result.circulating_load:.2f}")
Circulating load: 1.40
>>> # Export to DataFrame
>>> df = result.to_dataframe()
>>> df.shape
(7, 8)

```

## Working with Results

Most high-level functions return structured result objects that share common patterns.

### Accessing Attributes

Every `StreamBalance` object exposes the following properties:

```pycon
>>> result = hydrocyclone_balance(
...     feed_tph=100, specific_gravity=2.7,
...     sol_feed=45, sol_underflow=70, sol_overflow=30,
... )
>>> stream = result.feed
>>> print(stream.ore_tph)     # Dry ore flow rate (t/h)
100
>>> print(stream.water_m3h)   # Water flow rate (m3/h)
122.22222222222223
>>> print(stream.slurry_tph)  # Total slurry mass flow (t/h)
222.22222222222226
>>> print(stream.slurry_m3h)  # Total slurry volume flow (m3/h)
159.25925925925927
>>> print(stream.density)     # Slurry density (t/m3)
1.3953488372093026
>>> print(stream.solids_vv)   # Solids concentration by volume (%)
23.25581395348837
>>> print(stream.solids_ww)   # Solids concentration by weight (%)
45

```

### Exporting to DataFrames

All result objects provide a `to_dataframe()` method that returns a `pandas.DataFrame` (install the `pandas` extra), making it easy to display, filter, or export data:

```pycon
>>> df = result.to_dataframe()
>>> # Save to Excel
>>> df.to_excel("circuit_balance.xlsx")  # doctest: +SKIP
>>> # Save to CSV
>>> df.to_csv("circuit_balance.csv")  # doctest: +SKIP

```

Individual `StreamBalance` objects can also be converted to a `pandas.Series`:

```pycon
>>> series = result.feed.to_series(name="Feed")
>>> series.shape
(7,)

```
