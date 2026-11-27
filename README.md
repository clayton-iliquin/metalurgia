# metalurgia

<!-- Badges -->
<!-- [![PyPI version](https://badge.fury.io/py/metalurgia.svg)](https://pypi.org/project/metalurgia/) -->
<!-- [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) -->

Metallurgical engineering and mineral processing calculations library for Python.

**Can I trust my survey?** The demo notebook asks it of a real cyclone survey, published by
Napier-Munn et al. (1996, Table 5.4). It reconciles the survey to the same balance that the
book computed with JKMBal, finds that the data fail the chi-square test and which
measurements are suspect, and shows how far the solids split of the cyclone moves, from
0.30 to 0.64, depending on which data you distrust: a circulating load from 42 % to 179 %
if the underflow returns to the mill. It runs in the browser on Colab, with nothing to
install:

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/clayton-iliquin/metalurgia/blob/main/examples/demo_en.ipynb)

## Alpha 0.2.0a3: what you can try

Version 0.2.0a3 is a test release: the API may still change before 0.2.0. With models of
the catalog you can already do the seven engineering tasks planned for 0.2.0:

- pulp properties and P80 (`core.pulp`, `core.psd.interpolation`);
- the balance of 2 to 4 products (`balance.two_product`, `balance.n_product`);
- the reconciliation of a plant survey (`balance.reconcile.wls`);
- the circulating load (`balance.two_product`, `balance.reconcile.wls`);
- the partition curve of a cyclone from a survey (see the chain below);
- Bond energy, power and operating work index (`comminution.bond`);
- batch flotation kinetics and the recovery of a bank of cells (`flotation.first_order`,
  `flotation.bank`).

The work index of Bond's laboratory ball mill test, the critical speed of a mill, Klimpel's
batch kinetics and the volume of a bank of cells are there too (`comminution.bond_test`,
`comminution.critical_speed`, `flotation.klimpel`, `flotation.cell_volume`); Bond and
flotation live in `metalurgia.calc`. The verification levels N0 to N2 are explained below,
and the catalog gives each one:

```pycon
>>> from metalurgia import catalog
>>> models = ["core.pulp", "core.psd.interpolation", "balance.two_product",
...           "balance.n_product", "comminution.bond", "comminution.bond_test",
...           "comminution.critical_speed", "flotation.first_order", "flotation.klimpel",
...           "flotation.bank", "flotation.cell_volume"]
>>> for model_id in models:
...     print(model_id, catalog.get(model_id).maturity)
core.pulp N2
core.psd.interpolation N2
balance.two_product N2
balance.n_product N1
comminution.bond N2
comminution.bond_test N1
comminution.critical_speed N2
flotation.first_order N1
flotation.klimpel N0
flotation.bank N1
flotation.cell_volume N1

```

This alpha also ships a skill so that a coding agent uses the library through its Python
API ([Use with an agent](#use-with-an-agent)). Next comes an iteration that aligns the
public names with the glossary, then 0.2.0.

The path from an Excel survey to a cyclone partition curve is a chain of models, and the
result is only worth its weakest link: the survey is reconciled (`balance.reconcile.wls`,
N2), then a curve is fitted to the reconciled node (`balance.compare`, N0, the weakest
link), the Plitt partition curve (`classification.partition.plitt`, N2) or Whiten's
(`classification.partition.whiten`, N1). The catalog gives each level:

```pycon
>>> from metalurgia import catalog
>>> chain = ["balance.reconcile.wls", "balance.compare", "classification.partition.plitt"]
>>> for model_id in chain:
...     print(model_id, catalog.get(model_id).maturity)
balance.reconcile.wls N2
balance.compare N0
classification.partition.plitt N2

```

The v0.1 functions outside the catalog (`catalog.LEGACY_UNCATALOGUED`) keep working, but
they are not a source of truth: they have no model card or verification level yet.

Please report what fails, or what surprises you, in
[GitHub Issues](https://github.com/clayton-iliquin/metalurgia/issues), with the version
(`metalurgia.__version__`) and the model id from the catalog.

To check your own survey, fill in the Excel template
[`examples/surveys/cyclone_survey.xlsx`](examples/surveys/README.md) (an example with
synthetic numbers) and reconcile it; a partition curve can then be fitted to the cyclone
(here from the repository root, with the `excel` extra):

```pycon
>>> from metalurgia.balance import fit_node_partition, read_survey_xlsx, reconcile
>>> result = reconcile(read_survey_xlsx("examples/surveys/cyclone_survey.xlsx"))
>>> print(result.global_test.passed, [m.key for m in result.measurements if m.flagged])
False ['cf.retained_pct[7]', 'cu.retained_pct[7]']
>>> fit = fit_node_partition(result, node="cyclone", product="cu").fit
>>> print(f"d50c {fit.d50c_um:.0f} um, sharpness {fit.sharpness:.2f}")
d50c 108 um, sharpness 2.26

```

The chi-square test fails and flags the 104 um class: the template carries a planted gross
error, which the fit above still includes. Leave a flagged value out (a blank cell) only on
independent evidence, such as a resample or a re-assay, and reconcile again.

## What to expect

Each v2 model is **faithful to its published source and verified**: its equations are
cited by equation and page, and its model card states how it was checked, as a
verification level: N0 (implemented, invariant tests), N1 (reproduces a published
worked example) or N2 (also matches reference software in at least three cases).
Verification says that the code reproduces its source, not how close the model is to a
real plant. That is a separate field, the expected accuracy: the errors against
measured data reported by the model's sources, copied with their conditions and page,
or empty when no source reports one (the library never estimates it). No model is
validated against plant data yet, so the library makes no claim of industrial
validation. The catalog lists every model with both, its sources, card and functions:

```pycon
>>> from metalurgia import catalog
>>> catalog.get("balance.reconcile.wls").maturity
'N2'
>>> catalog.get("balance.reconcile.wls").expected_accuracy
()
>>> [s.value for s in catalog.get("classification.hydrocyclone.plitt").expected_accuracy]
['under 15 %', 'mainly within ±30 %']

```

The v0.1 functions (listed in `catalog.LEGACY_UNCATALOGUED`) keep working but are not
catalogued yet: they are promoted family by family, each with its source audit
([`ROADMAP.md`](ROADMAP.md), decision record 019). Those already replaced by a catalog
entry (`catalog.DEPRECATED`) still work and emit a `DeprecationWarning` that names the
replacement (decision record 023).

## Installation

metalurgia is not on PyPI yet; it will be published there later. Install the alpha
from its tag on GitHub (Python 3.10 or newer):

```bash
pip install "metalurgia @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

The optional extras use the same form:

- `pandas`: export results to pandas (`to_dataframe()`, `to_series()`);
- `excel`: read the Excel survey template of the mass balance
  (`metalurgia.balance.read_survey_xlsx`, with openpyxl);
- `mcp`: the MCP server for AI agents (command `metalurgia-mcp`).

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
pip install "metalurgia[pandas,excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

To contribute, clone the repository and install it in editable mode with the development
tools:

```bash
git clone https://github.com/clayton-iliquin/metalurgia.git
cd metalurgia
pip install -e ".[dev]"
```

## Use with an agent

A coding agent that can run Python can do these calculations for you with the skill in
[`skills/metalurgia/`](skills/metalurgia/SKILL.md). The skill tells it to compute only with
catalogued models, to report each result with its model id, verification level and
expected accuracy read from the catalog (and the weakest link of a chain), to ask for
missing standard deviations instead of inventing them, and to refuse the v0.1 functions
outside the catalog. The skill is plain Markdown instructions, so any agent that can run
Python and read a skill or an instructions file can use it.

1. Install the library in the Python environment the agent uses (`excel` reads the survey
   template):

   ```bash
   pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
   ```

2. Copy the folder `skills/metalurgia` to the folder where your agent loads its skills, or
   point the agent to its `SKILL.md`. For example, in Claude Code: the personal skills
   folder `~/.claude/skills/` (every project) or `<project>/.claude/skills/` (one
   project). On macOS and Linux:

   ```bash
   git clone --depth 1 --branch v0.2.0a3 https://github.com/clayton-iliquin/metalurgia.git
   mkdir -p ~/.claude/skills
   cp -r metalurgia/skills/metalurgia ~/.claude/skills/
   ```

   On Windows (PowerShell):

   ```powershell
   git clone --depth 1 --branch v0.2.0a3 https://github.com/clayton-iliquin/metalurgia.git
   New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
   Copy-Item -Recurse metalurgia\skills\metalurgia "$HOME\.claude\skills\"
   ```

3. Check it: start the agent in a folder with the example survey
   [`examples/surveys/cyclone_survey.xlsx`](examples/surveys/README.md) and ask "Can I
   trust my survey in cyclone_survey.xlsx?". The agent should reconcile it with
   `metalurgia.balance.reconcile`, report the failed chi-square test and the flagged
   measurements, and name the model `balance.reconcile.wls` with its verification level.

The MCP server (extra `mcp`) stays available as an option; see the
[getting-started guide](docs/en/getting-started.md).

## Quick Start

### Process streams (v2 core)

A `Stream` stores dry solids per size class, water, the solids density and optional
assays; percent solids, pulp density, P80 and global assays are derived from them.

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> sieves = SizeSeries.sqrt2(top_um=1700, n_sieves=6)
>>> feed = Stream.from_passing(
...     size_series=sieves,
...     passing_pct=[98, 90, 78, 64, 50, 38],
...     solids_tph=400,
...     solids_pct=65,
...     solids_density_tm3=2.7,
...     assays={"Cu": Assay(unit="%", values=[0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.1])},
... )
>>> print(f"P80 = {feed.p80_um:.0f} um, pulp density = {feed.pulp_density_tm3:.3f} t/m3")
P80 = 904 um, pulp density = 1.693 t/m3
>>> split = feed.split_by_partition(partition_frac=[1, 0.95, 0.85, 0.7, 0.5, 0.3, 0.15], water_frac=0.3)
>>> print(f"fine product: {split.second.total_solids_tph:.1f} t/h, P80 = {split.second.p80_um:.0f} um")
fine product: 216.4 t/h, P80 = 486 um
>>> print(mix(streams=[split.first, split.second]).isclose(feed))
True

```

See [`docs/en/getting-started.md`](docs/en/getting-started.md) for the full tour.

The examples below use v0.1 functions, which keep working until they are ported to the v2 subpackages ([`ROADMAP.md`](ROADMAP.md)).

### Solids-to-density conversion

```pycon
>>> from metalurgia.conversions import solids_to_density
>>> density = solids_to_density(specific_gravity=2.7, percent_solids=45)
>>> print(density)
1.3953488372093024

```

### Metal recovery

The two-product formula of the catalog (it replaces the v0.1 `metal_recovery`) gives a
fraction and its standard deviation:

```pycon
>>> from metalurgia.balance import two_product_recovery
>>> recovery = two_product_recovery(feed=1.5, concentrate=30.0, tail=0.15)
>>> round(100 * recovery.value, 2)
90.45

```

### Hydrocyclone balance with DataFrame output

```pycon
>>> from metalurgia.hydrocyclone import hydrocyclone_balance
>>> result = hydrocyclone_balance(
...     feed_tph=500,
...     specific_gravity=2.7,
...     sol_feed=65,
...     sol_underflow=75,
...     sol_overflow=35,
... )
>>> df = result.to_dataframe()
>>> df.shape
(7, 3)

```

### P80 / D50 from a granulometric curve

```pycon
>>> from metalurgia import GranulometricCurve
>>> curve = GranulometricCurve(
...     sizes=[9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     cum_passing=[99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> print(f"P80 = {curve.d80():.0f} um")
P80 = 2235 um
>>> print(f"D50 = {curve.d50():.0f} um")
D50 = 711 um

```

### Bond energy and mill power

The Bond functions and the critical speed of the catalog (`comminution.bond` and
`comminution.critical_speed`, in `metalurgia.calc`) return the value with its standard
deviation and validity report:

```pycon
>>> from metalurgia.calc import bond_power_kw, bond_specific_energy, critical_speed_rpm
>>> # Energy to grind from F80 = 2500 um to P80 = 212 um with Wi = 14.4 kWh/t
>>> energy = bond_specific_energy(work_index_kwht=14.4, f80_um=2500, p80_um=212)
>>> power = bond_power_kw(work_index_kwht=14.4, f80_um=2500, p80_um=212, throughput_tph=450)
>>> nc = critical_speed_rpm(diameter_m=4.5)  # diameter inside the liners
>>> print(f"W = {energy.value:.1f} kWh/t, P = {power.value:.0f} kW, Nc = {nc.value:.1f} rpm")
W = 7.0 kWh/t, P = 3154 kW, Nc = 19.9 rpm

```

### Flotation kinetics

```pycon
>>> from metalurgia.calc import bank_recovery_pct, fit_first_order
>>> times = [0.5, 1, 2, 4, 8, 12]            # min
>>> recoveries = [28, 45, 65, 80, 86, 87.5]  # cumulative %
>>> fit = fit_first_order(time_min=times, recovery_pct=recoveries)
>>> k, sd_k = fit.rate_constant_per_min, fit.std_errors["rate_constant_per_min"]
>>> print(f"Rinf = {fit.max_recovery_pct:.1f} %, k = {k:.2f} ± {sd_k:.2f} 1/min")
Rinf = 86.2 %, k = 0.73 ± 0.03 1/min
>>> # A bank of 6 cells in series with 10 min of plant residence time; the lab k is
>>> # scaled down by 2.5, the common scale-up factor of WILLS2016 (p. 306). The bank
>>> # model takes Rinf = 100 %: its recovery is that of the floatable fraction
>>> plant = bank_recovery_pct(rate_constant_per_min=k / 2.5, residence_time_min=10, n_cells=6)
>>> print(f"Bank recovery of the floatable fraction = {plant.value:.1f} %")
Bank recovery of the floatable fraction = 90.7 %

```

Results are typed dataclasses. `HydrocycloneResult`, `ConcentrateResult` and `GrindingCircuitResult` have a `.to_dataframe()` method that returns a pandas DataFrame, and `StreamBalance` has `.to_series()` (both require the `pandas` extra).

## Available Modules

The v2 modules, built around process streams and the model catalog:

| Module | Description | Key Functions |
|--------|-------------|---------------|
| `catalog` | The model catalog: every model with its verification level, expected accuracy, sources, card and functions | `models`, `get`, `to_dict` |
| `core` | Process streams: size series, `Stream`, mixing and splitting, pulp properties, P80 interpolation, Rosin-Rammler and Gaudin-Schuhmann fits | `SizeSeries`, `Stream`, `Assay`, `mix`, `pulp_density_tm3`, `passing_size_um`, `fit_rosin_rammler` |
| `units` | The common equipment interface: a unit takes a `Stream` and returns the products, the partition and a validity report | `Unit`, `UnitResult`, `ValidityReport`, `ModelInfo`, `unit_from_dict` |
| `units.classification` | Partition curves and hydrocyclones: Whiten and Plitt classifiers, the Plitt hydrocyclone, measured partition and curve fits | `WhitenClassifier`, `PlittClassifier`, `PlittHydrocyclone`, `partition_from_streams`, `fit_whiten`, `fit_plitt` |
| `balance` | Mass balance of plant surveys: survey model and templates, weighted least-squares reconciliation, circulating load, partition fits and model comparison on balanced nodes, two-product and N-product formulas | `Survey`, `read_survey_xlsx`, `analyze_survey`, `reconcile`, `circulating_load`, `fit_node_partition`, `compare_unit`, `two_product_recovery`, `n_product_balance` |
| `calc` | Scalar calculation models, each result with its first-order sd and validity report: Bond energy, power and operating work index, the work index of the laboratory ball mill test, the critical speed of a mill, first-order and Klimpel flotation kinetics and their fits, and the recovery and volume of a flotation bank | `bond_specific_energy`, `bond_power_kw`, `operating_work_index`, `work_index_efficiency_ratio`, `bond_ball_mill_work_index`, `critical_speed_rpm`, `first_order_recovery_pct`, `fit_first_order`, `klimpel_recovery_pct`, `fit_klimpel`, `bank_recovery_pct`, `bank_volume_m3`, `CalcResult` |
| `mcp` | MCP server with survey, catalog and partition-fit tools, JSON in and out (extra `metalurgia[mcp]`, command `metalurgia-mcp`) | `survey_format`, `analyze_survey`, `reconcile_survey`, `fit_cyclone_partition`, `list_models`, `get_model` |
| `conversions` | Explicit unit conversions (inches, feet, Tyler mesh, psi, US gpm, short tons, hp); it also holds the v0.1 slurry functions | `inches_to_um`, `tyler_mesh_to_um`, `psi_to_kpa`, `solids_to_density`, `density_to_solids`, `mill_charge_level` |
| `errors` | Warnings and exceptions shared by the whole library: a model evaluated outside its validity range still returns a result and warns; an iterative solver or fit that does not converge (for example `reconcile` or `fit_rosin_rammler`) raises | `ModelRangeWarning`, `ConvergenceError` |

The v0.1 modules, which keep working until each family is promoted to the catalog
([`ROADMAP.md`](ROADMAP.md)):

| Module | Description | Key Functions |
|--------|-------------|---------------|
| `recovery` | Metallurgical recovery (deprecated: use `balance.two_product_recovery`) | `metal_recovery` |
| `hydrocyclone` | Hydrocyclone mass balance; its `circulating_load` is deprecated (use `balance.two_product_circulating_load`) | `hydrocyclone_balance` |
| `comminution` | Bond rod mill work index test and mill power per tonne of media; its Bond energy functions, its ball mill test and its critical speed are deprecated (use `calc`) | `bond_rod_mill_work_index`, `ball_mill_power_per_tonne_balls`, `rod_mill_power_per_tonne_rods` |
| `concentration` | Concentrate mass balance for single and multi-product circuits (deprecated: use `balance.n_product_balance`) | `balance_1_concentrate`, `balance_2_concentrates`, `balance_3_concentrates` |
| `grinding` | Grinding circuit mass balances | `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance` |
| `flotation` | Batch flotation kinetics and bank recovery, all deprecated (use `calc.fit_first_order`, `calc.fit_klimpel` and `calc.bank_recovery_pct`) | — |
| `granulometry` | Granulometric curve (P80, D50) and Rosin-Rammler and Gaudin-Schuhmann fits | `GranulometricCurve`, `fit_rosin_rammler`, `fit_gaudin_schumann` |

## Documentation

The guides are in [`docs/en/`](docs/en/) (also [in Spanish](docs/es/)). The
[API reference](docs/api-reference.md), generated from the docstrings, lists every
public function and class with its model catalog entry; the model cards are in
[`docs/models/`](docs/models/).

## Examples

Six Jupyter notebooks in [`examples/`](examples/):

- [`demo_en.ipynb`](examples/demo_en.ipynb) — the three-minute demo, runnable on Colab: can I trust my survey? A real cyclone survey (Napier-Munn et al. 1996, Table 5.4) reconciled and compared with the book's JKMBal balance, its chi-square test and suspect measurements, how far the solids split moves with the data you distrust, the catalog models behind the result and how to try your own survey ([`demo_es.ipynb`](examples/demo_es.ipynb) in Spanish). Both run as part of the `docs` test layer.
- [`streams_and_classification.ipynb`](examples/streams_and_classification.ipynb) — the v2 API on a hydrocyclone survey from published data: streams (percent solids, P80, fits, mixing, splitting, water, assays), the measured partition and the Whiten and Plitt fits compared with the books, the classifier units with their validity report, the Plitt cyclone (verification level N0, no plant validation) and JSON serialization. It runs as part of the `docs` test layer.
- [`mass_balance.ipynb`](examples/mass_balance.ipynb) — the mass balance of a cyclone survey from the template in [`examples/surveys/`](examples/surveys/) (synthetic data): survey analysis, weighted least-squares reconciliation and its diagnostics (chi-square, suspect measurements), balanced streams and circulating load with their standard deviations, a Plitt fit of the balanced cyclone and the comparison of the model with the balance. It runs as part of the `docs` test layer.
- [`comminution_workflow.ipynb`](examples/comminution_workflow.ipynb) — an engineering workflow with the catalog functions: sieve analysis → F80/P80 → distribution model fits → Bond energy and power with their standard deviation → critical speed → work index efficiency benchmark, with the verification level of each model read from the catalog. It runs as part of the `docs` test layer.
- [`published_case_studies.ipynb`](examples/published_case_studies.ipynb) — reproduces published case studies with the catalog functions: the GMG Bond-efficiency worked examples and the ball mill laboratory test report, the electrum flotation kinetics paper (PPMP 57(6), 2021), the tanks-in-series bank recovery comparison, and the classic Gaudin-Schuhmann P80 example, with the verification level of each model read from the catalog. It runs as part of the `docs` test layer.

## Contributing

Contributions are welcome. Please open an issue or submit a pull request. Make sure to add or update tests for any new functionality.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

[Documentación en español](README.es.md)
