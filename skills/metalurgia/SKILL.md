---
name: metalurgia
description: "Mineral processing calculations with the metalurgia Python library, each result traced to a catalogued model with its verification level and expected accuracy: pulp properties and P80, 2-product and N-product mass balances, plant survey reconciliation and gross error detection, circulating load, cyclone and classifier partition curves, Bond specific energy, mill power and operating work index, flotation kinetics (batch test fit, bank of cells). Use it when the user asks for one of these, whether a survey can be trusted, or which model to trust. Spanish triggers: 'balance de masa', 'balance metalúrgico', 'reconciliar muestreo', '¿es confiable mi muestreo?', 'muestreo de planta', 'carga circulante', 'ciclón', 'hidrociclón', 'curva de partición', 'd50', 'densidad de pulpa', 'porcentaje de sólidos', 'P80', 'Bond', 'índice de trabajo', 'Wi operativo', 'potencia del molino', 'energía específica', 'flotación', 'cinética de flotación', 'banco de celdas', 'catálogo de modelos', 'nivel de verificación'."
---

# metalurgia: mineral processing calculations you can trace

Compute with the `metalurgia` Python library, run in the user's Python environment. Every
model of the library is an entry of `metalurgia.catalog`; the entry is the only source of
its verification level, expected accuracy, validity ranges and functions (`api`).

## Setup check

Run `import metalurgia; print(metalurgia.__version__)`. If the import fails, ask the user
to install it from GitHub (it is not on PyPI; the `excel` extra reads the survey template):

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a2"
```

If a family you need is missing from `catalog.models()`, the installed version is older:
give the same command. Never compute by hand while the library is missing.

## Hard rules

1. **Compute only with functions listed in the `api` of a catalog entry.** Never improvise
   a formula. Never call a name in `catalog.LEGACY_UNCATALOGUED` (v0.1 code with no card
   or verification level) or in `catalog.DEPRECATED`; for a deprecated name use the
   replacement it maps to. If no entry covers the request, say so.
2. **State the model behind every number**: its `model_id`, verification level and
   expected accuracy, read at run time with `catalog.get(model_id)` (never from memory or
   from this file). Print "none reported" when `expected_accuracy` is empty: it means no
   source reports an error, not zero error. A chain of models is worth its weakest link;
   report it with the `report` helper below.
   - Verification level (`maturity`): how faithfully the code reproduces its published
     source. N0: implemented and tested; N1: reproduces a published worked example; N2:
     also matches reference software. It is not a measure of how well a model predicts a
     plant. No model is validated on plant data: never claim plant validation.
3. **Every measurement needs a standard deviation (sd).** Ask for it; never invent one.
   The `sd_*` arguments default to 0, which means an exact value: never leave them at the
   default for measured data without saying so. The only preset is the error model
   `napier1996_sizing` (`balance.error_model.napier1996_sizing`), for % retained sizing
   data only; offer it, do not apply it silently.
4. **Check validity ranges** (the `ranges` of the entry, and the `validity` of each
   result). Outside a range the library still returns a value (an extrapolation) with an
   issue and a `ModelRangeWarning`: say so, never extrapolate silently.
5. **Read the model card when a case touches a model's limits** (few products, a fitted
   value outside the measured sizes, a small sample). The catalog has no field for them.
   The card is on GitHub: build the URL at the tag of the installed version with
   `card_url(model_id)` below; if that page is not found (for example an unreleased or
   editable install), use `blob/main/` instead and tell the user so. For example, the card
   of `balance.n_product` states how far it is verified with three or more products.
6. Report the sd next to every computed value where the result has one (a plain number,
   such as a pulp density or a P80, has none), with units (t/h, %, µm, kWh/t, kW).

```pycon
>>> import metalurgia
>>> from metalurgia import catalog
>>> def report(model_ids):
...     """Verification level and expected accuracy of each model, then the weakest link."""
...     for model_id in model_ids:
...         entry = catalog.get(model_id)
...         accuracy = "; ".join(
...             f"{a.value} ({a.metric}; {a.conditions}; {a.source}, {a.locator})"
...             for a in entry.expected_accuracy
...         )
...         print(f"{model_id}: level {entry.maturity}, accuracy: {accuracy or 'none reported'}")
...     weakest = min(model_ids, key=lambda model_id: catalog.get(model_id).maturity)
...     print(f"weakest link: {weakest} ({catalog.get(weakest).maturity})")
>>> def card_url(model_id):
...     base = "https://github.com/clayton-iliquin/metalurgia/blob"
...     return f"{base}/v{metalurgia.__version__}/{catalog.get(model_id).card}"
>>> chain = ["balance.reconcile.wls", "balance.error_model.napier1996_sizing"]
>>> report(chain)  # doctest: +ELLIPSIS
balance.reconcile.wls: level ..., accuracy: ...
balance.error_model.napier1996_sizing: level ..., accuracy: ...
weakest link: ...
>>> card_url("balance.n_product")  # doctest: +ELLIPSIS
'https://github.com/clayton-iliquin/metalurgia/blob/v.../docs/models/balance.n_product.md'

```

## Discovery

`catalog.models()` lists every entry (`catalog.models(family="balance")` one family);
`catalog.get(model_id)` returns one, with `name`, `maturity`, `expected_accuracy`,
`ranges`, `sources`, `api` and `card`. Pick the function from `api`, then read its
docstring (`help(...)`) for arguments, units and references.

```pycon
>>> sorted({entry.family for entry in catalog.models()})
['balance', 'classification', 'comminution', 'conversions', 'core', 'flotation']
>>> "metalurgia.balance.reconcile" in catalog.get("balance.reconcile.wls").api
True

```

## Recipes

Each recipe names its models; report them with `report` (rule 2). The numbers are
examples: use the user's data and sd.

**Pulp properties and P80** (`core.pulp`, `core.psd.interpolation`; P80 interpolates
between sieves, never extrapolates):

```pycon
>>> from metalurgia.core import passing_size_um, pulp_density_tm3
>>> round(pulp_density_tm3(solids_pct=65, solids_density_tm3=2.8), 3)
1.718
>>> round(passing_size_um(sizes_um=[1000, 500, 250, 125], passing_pct=[95, 70, 40, 20],
...                       percent_passing=80), 1)
677.0

```

**Two-product balance** (`balance.two_product`): split and recovery from one component
assayed in feed, concentrate and tail.

```pycon
>>> from metalurgia.balance import two_product_recovery, two_product_split
>>> assays = dict(feed=3.93, concentrate=52.07, tail=0.49,
...               sd_feed=0.05, sd_concentrate=0.5, sd_tail=0.02)
>>> split, recovery = two_product_split(**assays), two_product_recovery(**assays)
>>> print(f"{split.value:.4f} +- {split.sd:.4f}, {recovery.value:.3f} +- {recovery.sd:.3f}")
0.0667 +- 0.0012, 0.884 +- 0.005

```

**N-product balance** (`balance.n_product`; exactly N - 1 components; read its card, rule
5). With more components, several nodes or to detect bad data, reconcile a survey instead.

```pycon
>>> from metalurgia.balance import n_product_balance
>>> b = n_product_balance(
...     feed={"Cu": 0.867, "Zn": 2.896},
...     concentrates={"Cu conc": {"Cu": 25.0, "Zn": 4.0}, "Zn conc": {"Cu": 0.5, "Zn": 50.0}},
...     tail={"Cu": 0.1, "Zn": 0.3},
...     sd_feed={"Cu": 0.02, "Zn": 0.05},
...     sd_concentrates={"Cu conc": {"Cu": 0.5, "Zn": 0.2}, "Zn conc": {"Cu": 0.05, "Zn": 0.8}},
...     sd_tail={"Cu": 0.01, "Zn": 0.02},
... )
>>> {name: round(v.value, 3) for name, v in b.splits.items()}
{'Cu conc': 0.03, 'Zn conc': 0.05, 'tail': 0.92}

```

**Survey reconciliation: "can I trust my survey?"** (`balance.reconcile.wls`, plus
`balance.error_model.napier1996_sizing` if the survey uses it). Read the survey with
`read_survey_xlsx` (the Excel template), `read_survey_csv` (a folder of CSV files) or
`Survey.from_dict` (JSON; layout in the docstring of `metalurgia.balance.survey`). Before
sampling, `analyze_survey` gives the degrees of freedom and what is redundant or
unobservable.

```pycon
>>> from metalurgia.balance import read_survey_xlsx, reconcile
>>> result = reconcile(read_survey_xlsx("examples/surveys/cyclone_survey.xlsx"))
>>> test = result.global_test
>>> print(test.passed, round(test.statistic, 1), round(test.critical, 1), test.dof)
False 45.0 25.0 15
>>> [m.key for m in result.measurements if m.flagged]
['cf.retained_pct[7]', 'cu.retained_pct[7]']
>>> sorted({issue.kind for issue in result.validity.issues}), result.unobservable
(['clipped', 'gross_error', 'inconsistent'], ())

```

Read every validity issue: `inconsistent` (the chi-square test fails: the data do not
close within their sd), `gross_error` (a suspect measurement; name it as a suspect, not as
proven wrong, and leave it out only on independent evidence), `poorly_determined` (an sd
larger than its value), `unobservable` (do not report a value) and `clipped` (held at a
physical bound).

**Circulating load** (U/O as a ratio; times 100 for a percentage). On a reconciled survey,
`circulating_load` (`balance.reconcile.wls`); from one component on three streams,
`two_product_circulating_load` (`balance.two_product`).

```pycon
>>> from metalurgia.balance import circulating_load, two_product_circulating_load
>>> load = circulating_load(result, recycle="cu", product="co")
>>> print(f"{load.value:.2f} +- {load.sd:.2f}")
2.22 +- 0.19
>>> load = two_product_circulating_load(feed=33, underflow=65, overflow=15, sd_feed=1,
...                                     sd_underflow=1, sd_overflow=1,
...                                     quantity="percent_solids")
>>> print(f"{load.value:.2f} +- {load.sd:.2f}")
2.44 +- 0.37

```

**Partition curve of a cyclone** from a reconciled survey: chain `balance.reconcile.wls`,
`balance.compare`, then `classification.partition.plitt` (`model="plitt"`) or
`classification.partition.whiten` (`model="whiten"`). `product` is the output with the
coarse solids (the underflow). The reconciliation issues carry over to the curve; report
`at_bound` (a bypass held at 0 means the curve does not describe the fines).

```pycon
>>> from metalurgia.balance import fit_node_partition
>>> fit = fit_node_partition(result, node="cyclone", product="cu", model="plitt").fit
>>> print(f"d50c {fit.d50c_um:.0f} +- {fit.std_errors['d50c_um']:.0f} um, "
...       f"sharpness {fit.sharpness:.2f}, bypass {fit.bypass_frac:.3f}, {fit.at_bound}")
d50c 108 +- 4 um, sharpness 2.26, bypass 0.334, ()

```

**Bond energy, power and operating work index** (`metalurgia.calc`; each result carries
its `model_id`, `sd` and `validity`):

```pycon
>>> from metalurgia.calc import bond_power_kw, bond_specific_energy, operating_work_index
>>> # sd_f80_um and sd_p80_um default to 0 (exact sizes): ask the user for them (rule 3).
>>> energy = bond_specific_energy(work_index_kwht=12.0, f80_um=2500, p80_um=150,
...                               sd_work_index_kwht=0.5)
>>> power = bond_power_kw(work_index_kwht=12.0, f80_um=2500, p80_um=150,
...                       throughput_tph=400, sd_work_index_kwht=0.5, sd_throughput_tph=8)
>>> wio = operating_work_index(power_kw=3800, throughput_tph=400, f80_um=2500, p80_um=150,
...                            sd_power_kw=40, sd_throughput_tph=8)
>>> for r in (energy, power, wio):
...     print(f"{r.model_id} {r.quantity} {r.value:.1f} +- {r.sd:.1f} {r.validity.ok}")
comminution.bond specific_energy_kwht 7.4 +- 0.3 True
comminution.bond power_kw 2959.2 +- 136.8 True
comminution.bond operating_work_index_kwht 15.4 +- 0.3 True
>>> fine = bond_specific_energy(work_index_kwht=12.0, f80_um=2500, p80_um=40, warn=False)
>>> [(issue.kind, issue.variable) for issue in fine.validity.issues]
[('range', 'p80_um')]

```

**Flotation kinetics** (`flotation.first_order`, or `flotation.klimpel` with `fit_klimpel`):
fit the cumulative recoveries of a batch test; the fit gives standard errors. A bank of
cells in series (`flotation.bank`) takes plant values of `k` and of the residence time: a
laboratory `k` is not the plant one (read the card, rule 5).

```pycon
>>> from metalurgia.calc import bank_recovery_pct, fit_first_order
>>> fit = fit_first_order(time_min=[0.5, 1, 2, 4, 8, 12],
...                       recovery_pct=[28, 45, 65, 80, 86, 87.5])
>>> errors = fit.std_errors
>>> print(f"max_recovery_pct {fit.max_recovery_pct:.1f} +- {errors['max_recovery_pct']:.1f}, "
...       f"k {fit.rate_constant_per_min:.2f} +- {errors['rate_constant_per_min']:.2f} 1/min, "
...       f"{fit.at_bound}")
max_recovery_pct 86.2 +- 0.9, k 0.73 +- 0.03 1/min, ()
>>> # sd_* default to 0 (exact values): ask the user for the sd of k and time (rule 3).
>>> bank = bank_recovery_pct(rate_constant_per_min=0.4, residence_time_min=12, n_cells=8,
...                          sd_rate_constant_per_min=0.04, sd_residence_time_min=1)
>>> print(f"{bank.quantity} {bank.value:.1f} +- {bank.sd:.1f}")
recovery_pct 97.7 +- 0.9
>>> report(["flotation.first_order", "flotation.bank"])  # doctest: +ELLIPSIS
flotation.first_order: level ..., accuracy: ...
flotation.bank: level ..., accuracy: ...
weakest link: ...

```

## MCP server (optional)

For agents that use MCP, the library also ships an MCP server, frozen at six read-only
tools (`survey_format`, `analyze_survey`, `reconcile_survey`, `fit_cyclone_partition`,
`list_models`, `get_model`); the Python API above covers more models. Install the extra,
then register the command `metalurgia-mcp` of that environment (`Scripts` on Windows,
`bin` elsewhere) with the agent's MCP client:

```bash
pip install "metalurgia[mcp] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a2"
```

For example, in Claude Code:

```bash
claude mcp add --scope user metalurgia -- <path-to-venv>/Scripts/metalurgia-mcp
```

The same rules apply to the tools; their outputs name the field `verification_level`.
