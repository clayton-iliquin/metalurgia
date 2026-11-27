# Getting Started with Metalurgia

Metalurgia is a Python library for metallurgical engineering and mineral processing calculations. Version 2 is built around process streams (`metalurgia.core.Stream`); the v0.1 functions for conversions, metal recovery, hydrocyclone balancing, concentration mass balances, and grinding circuit balances keep working. Every example on this page is executed by the test suite (`pytest -m docs`).

## Installation

metalurgia is not on PyPI yet; it will be published there later. Install the alpha
from its tag on GitHub (Python 3.10 or newer):

```bash
pip install "metalurgia @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

The optional extras use the same form: `pandas` exports results to pandas
(`to_dataframe()`, `to_series()`), `excel` reads the Excel survey template (openpyxl) and
`mcp` installs the MCP server for AI agents:

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
pip install "metalurgia[pandas,excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

To contribute, clone the repository and install it in editable mode with the testing and
linting dependencies:

```bash
git clone https://github.com/clayton-iliquin/metalurgia.git
cd metalurgia
pip install -e ".[dev]"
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
extra `excel`, see Installation) or as CSV files, or written as JSON.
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

### Use with an agent

A coding agent that can run Python uses the library through its Python API, guided by the
skill in `skills/metalurgia/SKILL.md` (decision record 025). The skill tells the agent to
compute only with the functions in the `api` of a catalog entry, to report the model id,
verification level and expected accuracy of each result, read at run time with
`catalog.get` (and the weakest link of a chain), to ask for missing standard deviations
instead of inventing them, to say when an input is outside a validity range, and never
to call the v0.1 functions in `catalog.LEGACY_UNCATALOGUED` or
`catalog.DEPRECATED`. Its recipes (pulp and P80, 2- and N-product balances, survey
reconciliation, circulating load, partition fit, Bond) are executed by the test suite.
The skill is plain Markdown instructions, so any agent that can run Python and read a
skill or an instructions file can use it.

Install the library in the environment the agent uses, then copy the folder
`skills/metalurgia` to the folder where the agent loads its skills, or point the agent to
its `SKILL.md`. For example, in Claude Code: `~/.claude/skills/` (every project) or
`<project>/.claude/skills/` (one project):

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
git clone --depth 1 --branch v0.2.0a3 https://github.com/clayton-iliquin/metalurgia.git
mkdir -p ~/.claude/skills && cp -r metalurgia/skills/metalurgia ~/.claude/skills/
```

On Windows (PowerShell) the last line is
`Copy-Item -Recurse metalurgia\skills\metalurgia "$HOME\.claude\skills\"`, after
`New-Item -ItemType Directory -Force "$HOME\.claude\skills"`. To check it, start the
agent in a folder with `examples/surveys/cyclone_survey.xlsx` and ask "Can I trust my
survey in cyclone_survey.xlsx?": the agent reconciles it, reports the chi-square test and
the flagged measurements, and names `balance.reconcile.wls` with its verification level.

### Use from an agent through MCP (optional)

An agent with an MCP client can also balance surveys, fit cyclone partition curves and
read the model catalog through the MCP server of the library, an optional extra that stays
as it is (six tools; decision records 018, 022 and 025):

```bash
pip install "metalurgia[mcp] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

It runs over stdio with the command `metalurgia-mcp` (or `python -m metalurgia.mcp`) and
has six read-only tools, JSON in and JSON out:

- `survey_format`: the survey JSON schema and the layout of the Excel/CSV template.
- `analyze_survey`: degrees of freedom, observability and redundancy of a survey, to
  check a sampling plan before sampling.
- `reconcile_survey`: the reconciled survey (`ReconciliationResult.to_dict()`, without
  the covariance unless `include_covariance` is true).
- `fit_cyclone_partition`: reconciles a survey and fits a Plitt or Whiten partition
  curve to a classifier node (`node`, and `product` = the output with the coarse
  solids, the underflow of a cyclone): the fit with its sd, the unit parameters, the
  node split, the catalog entries used and the reconciliation's validity issues.
- `list_models` and `get_model`: the model catalog, with each model's verification
  level (how faithfully the code reproduces its source) and expected accuracy (errors
  reported by a source; an empty list means none reported, not zero error).

A survey is given inline as JSON or as a path to a `.xlsx` template, a directory of CSV
files or a `.json` file (an absolute path is safest). An invalid survey comes back as a
tool error with the library's message, which names the field, or the sheet and cell.

Register it in the agent's MCP client with the full path of the command in the
environment where the extra is installed (`Scripts` on Windows, `bin` on Linux and
macOS). For example, in Claude Code at user scope (available in every project):

```bash
claude mcp add --scope user metalurgia -- <path-to-venv>/Scripts/metalurgia-mcp
```

Or, in Claude Desktop, add it to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "metalurgia": {
      "command": "<path-to-venv>/Scripts/metalurgia-mcp"
    }
  }
}
```

The skill above applies the same rules to the tools; a new agent session loads the server.
In Claude Code, if the server was registered before, with an earlier version or at the
default local scope (one project only), remove it (`claude mcp remove metalurgia`, with
`--scope local` or `--scope user` to pick one) and add it again with the command above,
so the tools are listed in every project.

Then ask, for example: "Reconcile the survey in `<path>/cyclone_survey.xlsx`, tell me
which measurements are suspect and fit a Plitt curve to the cyclone".

### Sieve series and size distribution fits

Besides a custom list of apertures and the √2 series, a series can follow the Tyler
sieves. A Rosin-Rammler (or Gates-Gaudin-Schuhmann) distribution is fitted on the sieves
with 0 < % passing < 100, either on the linearised form, as Moly-Cop Tools does (the
default), or by non-linear least squares on % passing, as the parameters printed in
Napier-Munn et al. (1996, Table A3.2); see decision record 008.

```pycon
>>> tyler = SizeSeries.tyler(coarsest_mesh=10, finest_mesh=200)
>>> print([round(size, 1) for size in tyler.sizes_um], tyler.n_classes)
[1666.7, 1178.6, 833.4, 589.3, 416.7, 294.6, 208.3, 147.3, 104.2, 73.7] 11
>>> for method in ("linearized", "nonlinear"):
...     fit = feed.fit_rosin_rammler(method=method)
...     print(f"{method}: k {fit.k_um:.0f} um, n {fit.n:.3f}, R2 {fit.r_squared:.4f}")
...
linearized: k 578 um, n 1.196, R2 0.9960
nonlinear: k 584 um, n 1.145, R2 0.9990

```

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
the v2 core. Those already replaced by a catalog entry emit a `DeprecationWarning` that
names the replacement (`metalurgia.catalog.DEPRECATED`).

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

### Metal Recovery and Circulating Load

The v0.1 `metal_recovery` and `circulating_load` are deprecated: the two-product balance
of the catalog (`balance.two_product`) gives the same values as a fraction or ratio, with
a standard deviation.

```pycon
>>> from metalurgia.balance import two_product_circulating_load, two_product_recovery
>>> # Two-product formula: recovery from feed, concentrate and tail assays
>>> recovery = two_product_recovery(feed=1.5, concentrate=25.0, tail=0.1)
>>> print(f"Metal recovery: {100 * recovery.value:.2f}%")
Metal recovery: 93.71%
>>> # Circulating load U/O of a closed circuit from the % solids of the cyclone streams
>>> cl = two_product_circulating_load(
...     feed=45, underflow=70, overflow=30, sd_feed=1, quantity="percent_solids"
... )
>>> print(f"Circulating load: {cl.value:.2f} +/- {cl.sd:.2f}")
Circulating load: 1.40 +/- 0.15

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

The v0.1 `balance_1_concentrate`, `balance_2_concentrates` and `balance_3_concentrates`
are deprecated: the N-product balance of the catalog (`balance.n_product`) balances one
node with `N` products from `N - 1` assays and gives the splits and recoveries as
fractions, with their standard deviations. The tonnages are the splits times the dry
feed.

```pycon
>>> from metalurgia.balance import n_product_balance
>>> # Cu and Zn concentrates and a tail, from the Cu and Zn assays (%)
>>> b = n_product_balance(
...     feed={"Cu": 0.867, "Zn": 2.896},
...     concentrates={"Cu conc": {"Cu": 25.0, "Zn": 4.0},
...                   "Zn conc": {"Cu": 0.5, "Zn": 50.0}},
...     tail={"Cu": 0.1, "Zn": 0.3},
... )
>>> dry_t = 1000 * (1 - 8 / 100)  # 1000 t of wet feed at 8 % moisture
>>> for name, split in b.splits.items():
...     print(f"{name}: {split.value * dry_t:.1f} dry t")
...
Cu conc: 27.6 dry t
Zn conc: 46.0 dry t
tail: 846.4 dry t
>>> r = b.recoveries["Cu conc"]["Cu"]
>>> print(f"Cu recovery to the Cu concentrate: {100 * r.value:.1f}%")
Cu recovery to the Cu concentrate: 86.5%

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

### Bond energy and mill power

Sizes in µm, energy in kWh per metric tonne, power in kW, throughput in t/h, mill
dimensions in m. The Bond energy, power and operating work index are the catalog entry
`comminution.bond`, in `metalurgia.calc`: each function returns a `CalcResult` with the
value, its first-order standard deviation (from the optional `sd_*` arguments) and a
validity report, and warns outside the ranges of the model. The v0.1
`bond_specific_energy`, `bond_mill_power`, `specific_energy_from_power`,
`operating_work_index` and `wi_efficiency_ratio` are deprecated. The ball mill work index
of Bond's laboratory test is the entry `comminution.bond_test` (`bond_ball_mill_work_index`
of `metalurgia.calc`); the v0.1 function of the same name is deprecated. The critical
speed of a mill is the entry `comminution.critical_speed` (`critical_speed_rpm`); the
v0.1 `mill_critical_speed` is deprecated. The rod mill test is still a v0.1 function; it
follows the GMG guideline *Determining the Bond Efficiency of Industrial Grinding
Circuits* (2021) and Bond (1961).

```pycon
>>> from metalurgia.calc import (bond_ball_mill_work_index, bond_specific_energy,
...                              critical_speed_rpm, operating_work_index)
>>> # Energy from F80 to P80 (Bond's third theory), with the sd from that of Wi
>>> w = bond_specific_energy(work_index_kwht=16.1, f80_um=1000, p80_um=212,
...                          sd_work_index_kwht=0.5)
>>> print(f"{w.value:.2f} ± {w.sd:.2f} kWh/t")
5.97 ± 0.19 kWh/t
>>> # Operating work index of a circuit from its power, throughput, F80 and P80
>>> wio = operating_work_index(power_kw=3150, throughput_tph=450, f80_um=2500, p80_um=212)
>>> print(f"{wio.value:.1f} kWh/t")
14.4 kWh/t
>>> # Ball mill work index from the standard grindability test (metric tonnes)
>>> wi = bond_ball_mill_work_index(closing_screen_um=75, grams_per_revolution=1.22,
...                                f80_um=2540, p80_um=57)
>>> print(f"{wi.value:.1f} kWh/t")
13.7 kWh/t
>>> # Critical speed of a 0.5 m mill with 40 mm balls
>>> nc = critical_speed_rpm(diameter_m=0.5, media_diameter_m=0.04)
>>> print(f"{nc.value:.1f} rpm")
62.4 rpm

```

### Flotation kinetics

Times in minutes, recoveries in %, rate constants in 1/min. The first-order model of the
catalog (`flotation.first_order`, in `metalurgia.calc`) fits the maximum recovery and the
rate constant with their standard errors; a maximum recovery that ends on its 100 % bound
is listed in `at_bound`. The v0.1 `fit_garcia_zuniga` is deprecated in its favour.
Klimpel's model (`flotation.klimpel`, N0: the books publish its equation with no worked
example) spreads the rate constants evenly from 0 to a maximum `K`; `fit_klimpel` fits it
the same way and returns the same `FlotationKineticsFit` with `model="klimpel"`, and the
v0.1 `fit_klimpel` is deprecated in its favour. `bank_recovery_pct` (`flotation.bank`)
gives the recovery of a bank of perfectly mixed cells in series from the residence time of
the whole bank, and `bank_volume_m3` (`flotation.cell_volume`) the effective volume of the
cells that hold it; both take plant values, with no laboratory scale-up factor applied.
The v0.1 `bank_recovery` is deprecated in favour of `bank_recovery_pct`.

```pycon
>>> from metalurgia.calc import bank_recovery_pct, bank_volume_m3
>>> from metalurgia.calc import first_order_recovery_pct, fit_first_order, fit_klimpel
>>> times, recoveries = [0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5]
>>> fit = fit_first_order(time_min=times, recovery_pct=recoveries)
>>> print(f"first order: Rinf={fit.max_recovery_pct:.1f}%, "
...       f"k={fit.rate_constant_per_min:.2f} 1/min, at_bound={fit.at_bound}")
first order: Rinf=86.2%, k=0.73 1/min, at_bound=()
>>> r = first_order_recovery_pct(time_min=3, rate_constant_per_min=0.73,
...                              max_recovery_pct=86.2, sd_rate_constant_per_min=0.03)
>>> print(f"R(3 min) = {r.value:.1f} ± {r.sd:.1f} %")
R(3 min) = 76.6 ± 0.9 %
>>> klimpel = fit_klimpel(time_min=times, recovery_pct=recoveries)
>>> print(f"{klimpel.model}: Rinf={klimpel.max_recovery_pct:.1f}%, "
...       f"K={klimpel.rate_constant_per_min:.2f} 1/min")
klimpel: Rinf=93.7%, K=1.53 1/min
>>> one = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0)
>>> four = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0, n_cells=4)
>>> print(round(one.value, 2), round(four.value, 2))
80.0 93.75
>>> v = bank_volume_m3(throughput_tph=1000, residence_time_min=12.5, gas_holdup_pct=15,
...                    solids_pct=35, solids_density_tm3=3)
>>> print(f"bank volume = {v.value:.0f} m3, {v.value / 7:.0f} m3 per cell for 7 cells")
bank volume = 537 m3, 77 m3 per cell for 7 cells

```

### Granulometric curve

`GranulometricCurve` takes 3 to 25 sizes (µm) with their cumulative % passing, in any
order. Sizes are interpolated between the two bracketing points, log-log by default
(`method="semilog"` or `"linear"` also work); outside the measured range it raises
`ValueError`. New code can use `Stream` and `metalurgia.core.psd` instead.

```pycon
>>> from metalurgia import GranulometricCurve, fit_gaudin_schumann, fit_rosin_rammler
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> print(f"P80 = {curve.d80():.0f} um, D50 = {curve.d50():.0f} um, D25 = {curve.d_size(25):.0f} um")
P80 = 2235 um, D50 = 711 um, D25 = 249 um
>>> rr = fit_rosin_rammler(curve)
>>> print(f"Rosin-Rammler: k={rr.k:.1f}, n={rr.n:.3f}, R2={rr.r_squared:.4f}")
Rosin-Rammler: k=1297.2, n=0.896, R2=0.9854
>>> gs = fit_gaudin_schumann(curve)
>>> print(f"Gaudin-Schumann: k={gs.k:.1f}, m={gs.m:.3f}, R2={gs.r_squared:.4f}")
Gaudin-Schumann: k=4028.2, m=0.638, R2=0.9128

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

## Next step

Every public function and class, with its signature, arguments and model catalog
entry (verification level and expected accuracy), is in the
[API reference](../api-reference.md), generated from the docstrings. The model cards in
[`docs/models/`](../models/) give the equations and the sources.
