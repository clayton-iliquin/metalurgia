# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). The v2
roadmap and its milestones are in [ROADMAP.md](ROADMAP.md).

## [Unreleased]

## [0.2.0a3] - 2026-11-27

The third public alpha, installed from the tag `v0.2.0a3` on GitHub. Version
`0.2.0a3`.

The P2 family (promotion of the v0.1 Bond functions and the critical speed to the new
package `metalurgia.calc`, iterations P2a, P2b and P2c) was completed on 2026-11-27 after
the owner's review. The READMEs list its catalog entries in the alpha notice.

The P3 family (promotion of the v0.1 flotation functions to `metalurgia.calc`,
iterations P3a, P3b and P3c) was completed on 2026-11-27 after the owner's review. The
READMEs list its catalog entries in the alpha notice.

Iteration A rewrote the agent skill for the Python API (decision record 025), with the
follow-ups A-fix and A-fix2 (a flotation recipe and the preparation of this alpha).
Iteration L4 moved the example notebooks to the catalog functions and stored them
executed.

### Added

- P2a: the new package `metalurgia.calc` of scalar calculation models, and its first
  catalog entry and card `comminution.bond` (family `comminution`) at N2:
  `bond_specific_energy(work_index_kwht, f80_um, p80_um)`, `bond_power_kw(...,
  throughput_tph)`, `specific_energy_kwht(power_kw, throughput_tph)`,
  `operating_work_index(power_kw, throughput_tph, f80_um, p80_um)` and
  `work_index_efficiency_ratio(work_index_kwht, operating_work_index_kwht)`, all
  keyword-only (WILLS2016 Eq. 5.4 and Eq. 7.11; KING2001 Eqs 5.167 and 5.174). Each takes
  an optional `sd_<argument>` for every measured argument (default 0) and `warn=True`,
  and returns a new frozen `CalcResult` (`model_id`, `quantity` named with its unit
  suffix, `value`, first-order `sd`, `derivatives` and `variance_terms` keyed by argument
  name, `validity`; `to_dict`/`from_dict`; the variance terms must add up to `sd²`),
  the pattern of every function of `metalurgia.calc` (in `INFRASTRUCTURE`). The ranges
  are declared on derived variables: `p80_um` at least 75 µm (NAPIER1996 p. 61),
  `reduction_ratio` `F80/P80` at least 3 (KING2001 Eq. 5.173) and
  `f80_to_optimum_ratio` `F80/F0` at most 1, with the optimum
  ball-mill feed `F0 = 4000 √(14.3/Wi)` µm (KING2001 Eq. 5.171; at the computed `Wio`
  for the operating work index). Outside them the value is computed, the report lists
  the issues and one `ModelRangeWarning` gathers them; impossible inputs raise
  `ValueError`. The docstring of `ValidityRange.variable` now allows derived variables.
  Reference tests: WILLS2016 Ex. 7.2 (p. 163) and Ex. 5.2 (p. 119, which warns: its
  165 mm feed is far above `F0`). Oracle: six Moly-Cop `Bond_s Law` cases
  (`Bond_Op. Work Index`, `Bond_Mill Sizing`, `Bond_Mill Throughput`; three at or near
  the edges of the range, from edited copies). The description of the `list_models` tool
  of the MCP server lists the families of the catalog, `comminution` among them.
- P2b: catalog entry and card `comminution.bond_test` at N1, the laboratory ball mill work
  index of Bond's grindability test: `metalurgia.calc.bond_ball_mill_work_index(
  closing_screen_um, grams_per_revolution, f80_um, p80_um)`, keyword-only, with optional
  `sd_grams_per_revolution`, `sd_f80_um` and `sd_p80_um`, returning a `CalcResult` with
  `quantity` `work_index_kwht` in kWh per metric tonne (NAPIER1996 Eq. 4.6, constant 49.1).
  The ranges are the conditions of the standard test: a closing screen from 45 µm
  (WILLS2016 p. 113) to 600 µm and an `F80` up to 3350 µm (NAPIER1996 p. 60); a `P80`
  at or above `F80` or the closing screen raises `ValueError`. Reference test:
  NAPIER1996 Table 4.1 (p. 62), 13.7 kWh/t and 12.4 kWh per short ton. No oracle (the
  Moly-Cop tools have no Bond test sheet).
- P2c: catalog entry and card `comminution.critical_speed` at N2, the critical speed of a
  tumbling mill: `metalurgia.calc.critical_speed_rpm(diameter_m, media_diameter_m=0.0)`,
  keyword-only, with optional `sd_diameter_m` and `sd_media_diameter_m`, returning a
  `CalcResult` with `quantity` `critical_speed_rpm`: `Nc = 42.3 / √(D − d)` with `D`
  inside the liners (KING2001 Eq. 5.61, p. 166; WILLS2016 Eq. 7.4, p. 149; WILLS2006
  Eq. 7.2, p. 148). No source gives a range: the report is always empty. A media
  diameter at or above the mill diameter raises `ValueError`. Reference test: the
  NAPIER1996 worked example (p. 270, 8 m at 0.72 of critical, 10.77 rpm). Oracle: four
  Moly-Cop cases (`Bond_Mill Sizing`, `Bond_Op. Work Index`, `Mill Power_Ball Mills`,
  `BallParam_Batch`; 0.46 to 7.9 m), 0.024 % apart from the library because the sheets
  round the constant to 76.6 rpm ft^0.5.
- P3a: catalog entry and card `flotation.first_order` (new family `flotation`) at N1,
  first-order batch flotation kinetics `R = R∞ (1 − exp(−k t))` (WILLS2016 Eq. 12.51,
  p. 323; Eq. 12.26, p. 297; NAPIER2014 Eq. 6.14, p. 267), in the new module
  `metalurgia.calc.flotation`: `metalurgia.calc.first_order_recovery_pct(time_min,
  rate_constant_per_min, max_recovery_pct=100.0)`, keyword-only, with optional
  `sd_time_min`, `sd_rate_constant_per_min` and `sd_max_recovery_pct`, returning a
  `CalcResult` with `quantity` `recovery_pct`; and `metalurgia.calc.fit_first_order(
  time_min, recovery_pct)`, unweighted least squares with `R∞` bounded to [0, 100] %,
  returning a new frozen `FlotationKineticsFit` (`model`, `max_recovery_pct`,
  `rate_constant_per_min`, `sse`, `residual_std`, `std_errors` from `s² (JᵀJ)⁻¹`,
  `n_points`, `at_bound`; `recovery_pct(time_min=)`; `to_dict`/`from_dict`). No source
  gives a range: the report is always empty. Reference tests: WILLS2016 Table 12.6
  (p. 307, plug flow at 2.3 min) and the fit of Appendix VI (pp. 487–488): `k` 0.95
  1/min as printed on p. 323, `R∞` 97.70 % against the printed 97.62 % (the card
  explains the difference). No oracle. The `metalurgia.calc` docstring states that
  calculations return a `CalcResult` and fits return their Fit class. GLOSSARY gains a
  Flotation section (rate constant, maximum recovery, residence time, cell and bank)
  and ROADMAP 3.1 the suffixes `_min`, `_per_min` and `_m3`. The `list_models` tool of
  the MCP server lists the new family.
- P3b: catalog entry and card `flotation.bank` at N1, the recovery of a bank of `N`
  perfectly mixed cells in series with a total residence time `T`,
  `R = 1 − (N / (N + k T))^N` (WILLS2016 Eqs 12.45–12.46, p. 308, from Eq. 12.28,
  p. 298): `metalurgia.calc.bank_recovery_pct(rate_constant_per_min,
  residence_time_min, n_cells=1)`, keyword-only, with optional
  `sd_rate_constant_per_min` and `sd_residence_time_min`, returning a `CalcResult` with
  `quantity` `recovery_pct`. Reference test: WILLS2016 Table 12.6 (p. 307), fully mixed
  at 9 min (0.90, 0.47, separation efficiency 0.43). And the new catalog entry and card
  `flotation.cell_volume` at N1, the effective volume of a bank `N Veff = F T E P / 60`
  (WILLS2016 Eq. 12.54, p. 324): `metalurgia.calc.bank_volume_m3(throughput_tph,
  residence_time_min, gas_holdup_pct, solids_pct, solids_density_tm3)`, keyword-only,
  with an optional `sd_` for each argument, returning a `CalcResult` with `quantity`
  `bank_volume_m3`. Reference test: WILLS2016 Example 12.2 (p. 324), 537 m³ and 77 m³
  per cell with seven cells. No source gives a range for either: the reports are always
  empty. No oracle. Neither function applies a laboratory-to-plant scale-up factor; the
  cards and docstrings state the factor 2.5 that WILLS2016 uses on the flotation time
  (p. 306, Example 12.2 on p. 324). GLOSSARY gains gas holdup.
- P3c: catalog entry and card `flotation.klimpel` at N0, Klimpel's batch flotation
  kinetics `R = R∞ (1 − (1 − exp(−K t)) / (K t))`, with the rate constants spread evenly
  from 0 to a maximum `K` (WILLS2016 Eq. 12.53, p. 323):
  `metalurgia.calc.klimpel_recovery_pct(time_min, rate_constant_per_min,
  max_recovery_pct=100.0)`, keyword-only, with the same optional sds as
  `first_order_recovery_pct`, returning a `CalcResult` with `quantity` `recovery_pct`
  (series below `K t` = 0.1, where the closed form loses digits); and
  `metalurgia.calc.fit_klimpel(time_min, recovery_pct)`, the fit of `fit_first_order`
  with this model, returning a `FlotationKineticsFit` with `model="klimpel"` (the class
  now accepts both models and evaluates each one in `recovery_pct`). N0 because the
  registered books publish the equation with no worked example; the card lists what the
  entry is checked against instead: its limits at `t → 0` and `t → ∞`, its equality with
  the first-order recovery averaged over the distribution, the fit recovering known
  parameters from synthetic data, standard errors equal to scipy's `curve_fit`, and the
  v0.1 function. No source gives a range: the report is always empty. No oracle.
  GLOSSARY: the rate constant of Klimpel's model is the maximum `K` of the distribution.
  The domain concepts pages cite Klimpel (1980) as WILLS2016 does (they said 1984) and
  drop the unsourced remark that the model often fits real data better, as decision
  record 021 did for the API pages.
- A: a "Use with an agent" section in the READMEs and in the getting-started guides (en,
  es): install the library from its GitHub tag, copy `skills/metalurgia` to the folder
  where the agent loads its skills (one agent's folders as an example, with commands for
  macOS, Linux and Windows), and check it by asking whether the example survey can be
  trusted. The skill is plain Markdown, usable by any coding agent that runs Python
  (A-fix: the sections speak of agents in general).

### Changed

- A: the agent skill `skills/metalurgia/SKILL.md` is rewritten for the Python API
  (decision record 025); the MCP server stays optional and frozen at its six tools. The
  agent computes only with the functions in the `api` of a catalog entry, never with
  `catalog.LEGACY_UNCATALOGUED` or `catalog.DEPRECATED` names (for these, the
  replacement); reports the model id, verification level and expected accuracy read at
  run time with `catalog.get` ("none reported" for an empty list, not zero error) and the
  weakest link of a chain; asks for every missing sd (the only preset is
  `napier1996_sizing`, for sizing data); says when an input is outside a validity range;
  and reads the model card on GitHub, at the tag of the installed version, when a case
  touches a model's limits (such as `balance.n_product` with three or more products;
  A-fix: if the card is not found at the tag, as in an editable install, it uses
  `blob/main/` and says so). The skill writes no verification level or accuracy figure,
  so it never disagrees with the catalog. Its recipes (pulp properties and P80, 2- and
  N-product balances, survey reconciliation, circulating load, partition fit, Bond
  energy, power and operating work index) are doctests: `skills` joins the pytest
  `testpaths`. Its install lines use the GitHub form; the PyPI form
  `pip install "metalurgia[mcp]"` of the old skill failed.
- A: `tests/test_skill.py` replaces `tests/mcp_server/test_skill.py` and needs no extra.
  It fails when the skill names a model id outside the catalog, a function outside every
  `api` (or a legacy or deprecated one) in its prose or its code, a verification level or
  an accuracy figure next to a model id, or a PyPI install form; it still checks that the
  MCP section names the six tools. A-fix hardened it against seeded edits: it reads the
  whole file, front matter included; code blocks are `pycon` or `bash` only; no legacy
  or deprecated name appears anywhere, even unquoted; a backticked dotted name is a model
  id or a catalogued path; a verification level (also "level 2") appears only in the
  legend of the levels, an accuracy (also "5 percent") never in the paragraph of a model
  id; every install command (`pip3`, `uv add`, `uv pip`) uses the GitHub form; the
  description is at most 1024 characters.
- A-fix: the Bond recipe of the skill says that `sd_f80_um` and `sd_p80_um` default to 0
  and must be asked for; the sd is reported where the result has one.
- A: the getting-started guides present the MCP server as optional.
- A-fix2: the skill gains a flotation kinetics recipe (a first-order fit of a batch test
  with its standard errors, then a bank of cells with the sd of the plant rate constant
  and residence time, the levels read from the catalog) and flotation triggers in its
  description, in English and Spanish; `tests/test_skill.py` requires them.
- A-fix2: the alpha notices of the READMEs list the seven engineering tasks planned for
  0.2.0, the other models of `metalurgia.calc` and the agent skill, with the
  verification level of each model printed from the catalog in a doctest; the install
  lines of the READMEs, guides and skill and the issue template point at `v0.2.0a3`.
- L4: the example notebooks call only catalogued functions. `comminution_workflow.ipynb`
  and `published_case_studies.ipynb` move from the v0.1 functions to `metalurgia.core`
  (interpolation and size-distribution fits) and `metalurgia.calc` (Bond, critical speed,
  flotation kinetics and bank), show the standard deviations and validity reports these
  return (the comminution workflow with assumed sd on the work index and the plant
  measurements) and print each model with its verification level from the catalog; every
  number the case studies compare with the GMG guideline, the electrum paper, the
  tanks-in-series comparison and the Gaudin-Schuhmann example still matches. What has
  no catalog replacement is removed until it enters the catalog: the mill power draw
  from the ball charge and the rod mill test of GMG Annex B.
  `streams_and_classification.ipynb` reads its verification levels from the catalog
  instead of a hand-written table.
- L4: all six notebooks are stored with their outputs, executed in a clean environment
  (a wheel built from the repository, a fresh kernel; no paths, warnings or errors in the
  outputs), and the demos print the version `0.2.0a3`. `tests/test_examples.py` runs all
  six (the demos need pandas) with the library's deprecation warnings as errors, and
  fails when a notebook reaches a function of `LEGACY_UNCATALOGUED` or `DEPRECATED`, by
  any path, or names one in its text.

### Deprecated

- P2a: `metalurgia.bond_specific_energy`, `bond_mill_power`,
  `specific_energy_from_power`, `operating_work_index` and `wi_efficiency_ratio` emit a
  `DeprecationWarning` that names their replacements in `metalurgia.calc`
  (`bond_specific_energy`, `bond_power_kw`, `specific_energy_kwht`,
  `operating_work_index`, `work_index_efficiency_ratio`); they give the same values
  (tested with hypothesis) and leave `LEGACY_UNCATALOGUED` for `catalog.DEPRECATED`. The
  card records their provenance audit. The rod mill test and the mill power per tonne of
  media stay in `metalurgia` and are not deprecated (the critical speed follows in P2c).
  The READMEs and the guides use the replacements.
- P2b: `metalurgia.bond_ball_mill_work_index` emits a `DeprecationWarning` that names
  `metalurgia.calc.bond_ball_mill_work_index` and leaves `LEGACY_UNCATALOGUED` for
  `catalog.DEPRECATED`. It keeps its constant `1.1023 × 44.5`, 0.1 % below the 49.1 of
  the replacement (tested with hypothesis); the card `comminution.bond_test` records its
  provenance audit. `bond_rod_mill_work_index` is not deprecated: no registered source
  has a worked example of the rod mill test.
- P2c: `metalurgia.mill_critical_speed` emits a `DeprecationWarning` that names
  `metalurgia.calc.critical_speed_rpm` and leaves `LEGACY_UNCATALOGUED` for
  `catalog.DEPRECATED`; it gives the same values (tested with hypothesis) and the card
  `comminution.critical_speed` records its provenance audit. The mill power per tonne of
  media and `mill_charge_level` stay v0.1 functions until H3. The READMEs and the guides
  use the replacement.
- P3a: `metalurgia.fit_garcia_zuniga` emits a `DeprecationWarning` that names
  `metalurgia.calc.fit_first_order` and leaves `LEGACY_UNCATALOGUED` for
  `catalog.DEPRECATED`; it gives the same `Rmax` and `k` (tested with hypothesis), but
  clamps `Rmax` at 100 % silently where the replacement reports it in `at_bound`. The
  card `flotation.first_order` records its provenance audit. `fit_klimpel` and
  `bank_recovery` are not deprecated yet. The READMEs and the guides use the
  replacement.
- P3b: `metalurgia.bank_recovery` emits a `DeprecationWarning` that names
  `metalurgia.calc.bank_recovery_pct` and leaves `LEGACY_UNCATALOGUED` for
  `catalog.DEPRECATED`; it gives the same recovery (tested with hypothesis), but returns a
  bare float, rejects a residence time of 0 and accepts an integral float for `n_cells`,
  where the replacement returns 0 % and requires an integer. The card `flotation.bank`
  records its provenance audit. `fit_klimpel` is not deprecated yet. The READMEs and the
  guides use the replacement; the README flotation example now scales the laboratory rate
  constant to the plant (divided by 2.5) before the bank recovery, so its result changes
  from 99.1 % to 90.7 %, the recovery of the floatable fraction (the bank model takes
  `R∞` = 100 %).
- P3c: `metalurgia.fit_klimpel` emits a `DeprecationWarning` that names
  `metalurgia.calc.fit_klimpel` and leaves `LEGACY_UNCATALOGUED` for
  `catalog.DEPRECATED`; it gives the same `Rmax` and `K` (tested with hypothesis, also
  when `Rmax` is clamped), but clamps `Rmax` at 100 % silently where the replacement
  reports it in `at_bound`, and returns `R²` and the fitted values instead of standard
  errors. The card `flotation.klimpel` records its provenance audit. No v0.1 flotation
  function is left outside the catalog. The READMEs and the guides use the replacement.

## [0.2.0a2] - 2026-11-27

L3: the second public alpha, released with a new demo (decision record 025), installed
from the tag `v0.2.0a2` on GitHub. No change to the library code. Version `0.2.0a2`.

### Changed

- L3: the demo notebooks `examples/demo_en.ipynb` and `examples/demo_es.ipynb` (same file
  names, same code, text in English and in Spanish) now answer "Can I trust my survey?"
  on a real, published survey instead of the synthetic one: the raw cyclone survey of
  NAPIER1996 Table 5.4 (p. 125), with the sizing errors of Table 5.6, the feed solids flow
  of Table 5.5 (340 t/h) taken as exact and an sd of 1 % (absolute) assumed for the
  % solids, which the book does not print (the notebook says so and shows the effect of
  2 %). They reconcile the survey to the balance that the book computed with JKMBal
  (Table 5.5) within 0.2 points of % retained and 0.7 of % solids, U/F 0.575 ± 0.023
  against 198/340; show that it fails the chi-square test (72.1 against 16.9, 9 degrees of
  freedom) and which measurements are flagged; and how far the U/F moves, from 0.30 to
  0.64, depending on the data left out, one scenario being a serial elimination written
  as a small helper in the notebook (a candidate feature for the library). The trust
  note lists the two catalog models used (`balance.reconcile.wls` N2,
  `balance.error_model.napier1996_sizing` N1). Tables are pandas DataFrames, so the docs
  tests skip the demos without pandas; the chart needs matplotlib. The outputs are stored,
  executed in a clean environment from the wheel.
- L3: the Colab badges of the READMEs and the install cell of the demos point to `main`
  (which only moves with green CI); the install lines of the READMEs and guides point to
  the tag `v0.2.0a2`. The READMEs open with the question of the demo; the Excel survey
  template (synthetic numbers) stays as the way to check one's own survey.
- The NAPIER1996 cyclone survey test of `balance.reconcile.wls` uses the -38 um class of
  Table 5.4 as printed (59.6 overflow, 21.9 underflow) instead of the experiment column
  of Table 5.5 (59.7, 22.0); its assertions are unchanged.
- L3-fix (after the review of L3): the demos open with the finding (this survey cannot
  tell whether the circulating load is 42 % or 179 % of the new feed) and show, next to
  the U/F in the reconciliation, the scenario table and the chart, the circulating load
  if the underflow returns to the mill, U/O = (U/F)/(1 − U/F) in % of the new feed, with
  its first-order sd (`metalurgia.balance.circulating_load`, part of
  `balance.reconcile.wls`). The two scenarios that pass the test are described as
  different but not conclusive (0.427 ± 0.035 against 0.297 ± 0.071, about 1.6 combined
  sd). The trust note prints the weakest link of the chain
  (`balance.error_model.napier1996_sizing`, N1). The scenarios are a list; the citation of
  Narasimhan and Jordache and the Table 5.5 reprint remark moved into the helper cell;
  the Spanish demo says that the labels of tables and charts are in English. The READMEs
  give the circulating-load range; `docs/references.md` cites NAPIER1996 Tables 5.4 to 5.6
  and NARASIMHAN2000 Algorithm 1 (p. 238); decision record 025 notes the new demo.

## [0.2.0a1] - 2026-11-27

Milestones H0 (foundations), H1 (stream core) and H2 (classification) of the v2
rewrite, all completed. H1 was completed on 2026-10-28 and H2 on 2026-10-31, each after
an approved review and the owner's review (ROADMAP 7.3). H2 has the scope of decision
record 013 and the exit criterion of record 014; the Nageswararao and CIMM cyclones and
the JKSimMet oracle moved to the new milestone H2b.
Milestone H4a-MVP (mass balance of plant surveys, decision records 015-017) was
completed on 2026-11-17 after an approved review and the owner's review (ROADMAP 7.3);
it goes ahead of H3 with its own minimal survey topology.
MCP-2 (catalog and fit tools on the MCP server and a Claude Code skill, decision record
022) was completed on 2026-11-20 after an approved review and the owner's review.
The P1 family (promotion of the v0.1 balances of 2 to 4 products and the circulating
load, iterations P1a and P1b) was completed on 2026-11-27 after the owner's review.
L1 and L2 prepare this first public alpha (decision record 025), installed from the tag
`v0.2.0a1` on GitHub; metalurgia is not on PyPI yet.
Version `0.2.0a1`.

### Added

- L2-fix: the two demo notebooks ship with their executed outputs, so that GitHub shows
  the results without running anything; they were executed in a clean environment with
  the package installed from its wheel. The other example notebooks are still stored
  without outputs. A docs test checks that the stored outputs of the demos were executed
  top to bottom and hold no error, no warning and no absolute path; the docs layer still
  runs their code cells from source.
- L2: demo notebooks `examples/demo_en.ipynb` and `examples/demo_es.ipynb` (same code,
  text in English and in Spanish), runnable on Colab from the Open in Colab badges of the
  READMEs: from the Excel survey template to a reconciled balance (chi-square test, the
  planted gross error, reconciled against measured values with their sd) and a fitted
  Plitt partition curve of the cyclone (d50c, sharpness and bypass with their standard
  errors). They print the chain of catalog models with each verification level and
  expected accuracy ("none reported" when no source reports one) and its weakest link
  (`balance.compare`, N0), and end with how to use your own survey and how to report. The
  first cell installs the alpha from its tag and downloads the example survey only on
  Colab; the docs test layer runs both notebooks without the network or matplotlib. The
  READMEs show the hook of the demo as a doctest on the local example file.
- L1 (decision record 025): an alpha notice at the top of both READMEs: what can be
  tried today with catalog models, what comes next, the Excel to partition path as a
  chain of catalog models whose result is worth its weakest link (`balance.compare`, N0;
  a doctest keeps the levels in step with the catalog), the v0.1 functions outside the
  catalog not being a source of truth, and how to report in GitHub Issues. A bilingual
  (Spanish and English) test-report issue form, and the project URLs in `pyproject.toml`.
  Decision record 025 records the launch decisions; it closes the pre-publication review
  of record 004 (the Moly-Cop oracle cases are published as they are) and frees the
  skill from the freeze of record 023 (the MCP server stays as in MCP-2).
- P1b: `balance.n_product_balance(feed, concentrates, tail, sd_feed=None,
  sd_concentrates=None, sd_tail=None)`, the balance of one node with `N` products
  (`N - 1` concentrates and a tail) from exactly `N - 1` components: mass splits and
  recoveries of each component to each product, each a `Value` with its first-order sd,
  in a new frozen `NProductBalance` (`to_dict`/`from_dict`). Splits are not clipped;
  more components than `N - 1` raise a `ValueError` that points to `reconcile`; a
  singular or nearly singular system (condition number above 1e12; both checked with each
  row scaled) raises one, and a nearly singular one names the products that are nearly a
  mixture of each other. New catalog entry and card `balance.n_product` at N1 (WILLS2016
  Eqs 3.25-3.30, NAPIER2014 Eq. 3.31): no registered source prints a worked example with three or
  more products and a tail assay, so `N = 2` reproduces the published two-product
  examples and `N >= 3` is checked by closure, finite differences of the sd and
  agreement with `reconcile` on non-redundant data, as the card states. A Cu-Pb-Zn
  case (unpublished assay data, regression only) also runs the v0.1
  `balance_3_concentrates`.
- P1a (decision record 024): `balance.two_product_circulating_load(feed, underflow,
  overflow, sd_*, quantity="component" | "percent_solids")`, the circulating load `U/O`
  of a classifier in a closed grinding circuit with its first-order sd, as
  `s / (1 - s)` over `two_product_split` (the convention of
  `balance.circulating_load`). The component is a size fraction, a cumulative % passing
  or a dilution ratio; percent solids are converted to dilution ratios. It is in the
  `api` of `balance.two_product` (no new card), which adds WILLS2006 to its sources.
  Reference tests: WILLS2016 Ex. 3.15 and 3.18, WILLS2006 Ex. 3.10 and 3.11; the
  `CycloBal_Single` oracle cases also run through it. The card records the provenance
  audit of the two v0.1 functions it replaces. `catalog.DEPRECATED` maps each
  deprecated v0.1 function to its replacement; `catalog.to_dict()` has a new key
  `"deprecated"` (`schema_version` stays 2). `GLOSSARY.md` defines the circulating load.

- MCP-2 (decision record 022): three more read-only tools on the MCP server.
  `list_models(family=None)` and `get_model(model_id)` read the model catalog (an
  unknown id or family is a tool error that lists the valid ones);
  `fit_cyclone_partition(survey | path, node, product, model="plitt", bypass_frac=None)`
  reconciles the survey and fits a Plitt or Whiten curve to a classifier node: the fit
  with its sd and `at_bound`, the unit parameters (`to_params()`, or `null` with a note
  when the feed carries no water), the node's `SplitSummary`, the catalog entries used
  (the curve, `balance.compare` and `balance.reconcile.wls`), the reconciliation's
  global test, unobservable keys and validity issues, and `warnings` (a hint when
  `product` looks like the fine output). MCP outputs name `maturity` `verification_level`. The
  descriptions say when to use each tool and that an empty expected-accuracy list means
  no reported error, not zero error. A Claude Code skill, `skills/metalurgia/SKILL.md`
  (not in the package; copied to the user's skills folder), sets the agent's rules and
  workflow. The install steps register the server at user scope
  (`claude mcp add --scope user`), like the skill. Comparison with a unit and the
  two-product tools move to MCP-3.
- CAT-3: the API reference is generated from the docstrings and the model catalog
  (decision record 021). `tools/gen_api_reference.py` (standard library only) writes
  one English page, `docs/api-reference.md`: every public function and class with
  its signature, arguments and returns, and for catalogued names the model id,
  verification level and number of expected-accuracy statements. A `docs` test fails
  when the committed page differs from the generated one and names the command. The
  generator also fails when an `Args`, `Attributes` or `Raises` section has a line
  that is not a `name: text` item, a line less indented than its first item, or no
  item at all (items written at column 0), or when a parameter of the signature is
  missing from the `Args` table; `a, b: text` documents several names in one row, and text
  after a section is rendered as a paragraph. The output does not depend on the
  Python version or on what was imported before (annotations are kept as written;
  every v0.1 submodule is imported first).
- CAT-2: verification and expected accuracy are separate (decision record 020). The
  verification level (field `maturity`) keeps N0 to N2 with the same meaning; N3 leaves
  it. `ModelInfo.expected_accuracy` lists `AccuracyStatement`s (kind `literature` or
  `plant`, metric, value as reported, conditions, source key and page/table/figure),
  only from registered sources and never estimated; empty when no source reports an
  error. It is in the catalog JSON (`schema_version` 2) and in every model card
  (front matter `expected_accuracy` and an "Expected accuracy" section; the
  "Validation" section is now "Verification"), and the catalog test compares them row
  by row. Only `classification.hydrocyclone.plitt` has statements, from ZHAO2023 (p. 8,
  Fig. 7): errors under 15 % for pressure drop, d50c and sharpness and mainly within
  ±30 % for the flow split, on laboratory data with calibrated factors.
- CAT-1: public model catalog `metalurgia.catalog` (decision record 019): `models()`,
  `get(model_id)` and `to_dict()` (JSON, `schema_version` 1). One `ModelInfo` per model,
  gathered from the unit registry, `balance.MODELS` and `catalog.CORE_MODELS`; 16
  entries. `ModelInfo` gains `api` (the public functions and classes it covers), `card`
  and `from_dict`; `ValidityRange` gains `from_dict`. A coverage test checks that every
  public function or class of the v2 modules belongs to exactly one entry (or to
  `INFRASTRUCTURE`, or to the shrinking v0.1 list `LEGACY_UNCATALOGUED`, 28 names) and
  that every entry agrees with its model card. The READMEs state what to expect:
  models faithful to their published source and verified, none validated on plant data.
  The coverage test also requires `__all__` in every public v2 module, keeps
  `LEGACY_UNCATALOGUED` within its original 28 names, and places every public `Stream`
  method in an entry or in `catalog.STREAM_CONTAINER_METHODS`. `ModelInfo` checks that
  `sources` and `products` are lists of strings. A `.xlsx` path that is a zip but not a
  workbook is a tool error naming the path and the exception type.
- MCP-1: optional MCP server `metalurgia.mcp` (extra `metalurgia[mcp]`, the official
  `mcp` SDK 2.x; console script `metalurgia-mcp`, stdio; decision record 018) with three
  tools, JSON in and out: `reconcile_survey`, `analyze_survey` and `survey_format`. A
  survey is inline JSON or a path to the `.xlsx` template, a CSV directory or a `.json`
  file; invalid input comes back as a tool error with the library's message. The rest
  of the library never imports the SDK.
  The three tools are annotated read-only, idempotent and closed-world; a file that
  cannot be opened (corrupt or non-zip workbook, locked file, no permission, wrong
  encoding) is a tool error naming the path and the exception type.
- H4a: Moly-Cop oracle cases `MC3-CycloBal-001` to `-003` (two from edited copies, one at
  the edge) and `MC3-BallBal-Reverse-001`; `balance.reconcile.wls` and
  `balance.two_product` reach N2.
- H4a: example notebook `examples/mass_balance.ipynb` (template, analysis,
  reconciliation diagnostics, balanced streams, circulating load, Plitt fit and model
  comparison on the synthetic cyclone survey), executed by `tests/test_examples.py`.
- H4a: `node_partition`, `fit_node_partition` and `compare_unit` (`balance.compare`,
  N0): the partition of a balanced classifier node with its sd, a Plitt or Whiten fit
  whose `to_params()` uses the reconciled water recovery, and a class-by-class
  comparison of a unit with the balance (`model_mismatch` issues).
- H4a: survey template readers `read_survey_csv` and `read_survey_xlsx` (optional extra
  `metalurgia[excel]`, decision record 017), with errors that name the sheet and cell
  (or the CSV file, row and column); a filled synthetic example in `examples/surveys/`
  (CSV, `.xlsx` and its JSON twin).
- H4a: `metalurgia.balance.reconcile` (`balance.reconcile.wls`): weighted least-squares
  reconciliation of a survey (flows, % solids, % retained, global assays) by successive
  linearization and projection of the unmeasured variables, with observability,
  redundancy, degrees of freedom, global chi-square and Šidák measurement tests,
  covariance of every estimate, node splits, recoveries and size partitions with sd,
  an active set for physical bounds (`bounds=False` for the unbounded optimum) and
  validity issues `inconsistent`, `gross_error`, `unobservable` and `clipped`;
  `analyze_survey` and `circulating_load`. Reference tests from Wills & Finch (2016),
  Napier-Munn (2014), Narasimhan & Jordache (2000; Examples 1-1 to 1-3, 3-1, 3-2,
  7-1 to 7-3 and the Smith-Ichiyen flotation circuit of Table 4-7) and Crowe et al.
  (1983, Example 2). Narasimhan & Jordache (2000), Crowe et al. (1983) and Crowe (1986)
  verified in `docs/references.md`.
- H4a: `metalurgia.balance.two_product_split` and `two_product_recovery` with
  first-order standard deviations (`balance.two_product`, N1: Wills & Finch 2016
  Ex. 3.8, 3.9, 3.19 and Table 3.2; Napier-Munn 2014 Ex. 3.10 and 3.13).
- H4a: `metalurgia.balance.Survey`, the survey data model (streams, measurements with
  explicit standard deviations, nodes; JSON `schema_version` 1), decision record 015.
- H4a (pre-step, decision record 016): `split_summary` / `SplitSummary` (partition,
  solids split, water recovery to underflow and closure of a classifier's streams),
  `fit_plitt_from_streams` and `fit_whiten_from_streams` (`StreamPartitionFit`),
  `PartitionFit.to_params(water_to_underflow_frac=)` and `PartitionFit.from_dict`;
  `dilution_ratio=` in `Stream.from_retained` and `Stream.from_passing`;
  `Unit.run(feed, *, warn=True)` (`warn=False` keeps the validity report and emits no
  warning).
- H2: `metalurgia.units` with the common equipment interface (decision record 012):
  `Unit` (immutable parameters, `with_params`, `run(feed)`, model registry and
  `unit_from_dict`), `UnitParams`, `UnitResult` (named products, quantities, per-class
  partition, curves, validity report), `ValidityReport` / `ValidityIssue`, declared
  `ValidityRange`s and `ModelInfo` metadata; one `ModelRangeWarning` per out-of-range run.
- H2: `metalurgia.units.classification`: Whiten (with fish-hook), Rosin-Rammler (Plitt)
  and logistic corrected curves, fines and coarse bypass and the Kelsall correction,
  the measured partition of a reconciled survey (`partition_from_streams`), minimal
  least-squares fits `fit_whiten` and `fit_plitt` with standard errors, the density
  correction of the cut size, and the units `WhitenClassifier` (JK 210/211, N1),
  `PlittClassifier` (N2) and `PlittHydrocyclone` (N0).
- H2: reference tests from Napier-Munn (2014) Ex. 6.9-6.10 and 6.14, King (2001)
  Ex. 4.5, Wills & Napier-Munn (2006) Table 9.1 and Wills & Finch (2016) Ex. 9.2;
  six Moly-Cop `CycloSim_Single` oracle cases (five from edited copies, two near the
  edge); `KING2001` verified; `FLINTOFF1987`, `SEPULVEDA1986` (the CIMM book, cited only)
  and `GARRIDO2004` (form of the CIMM correlations, no constants) registered.
- H2: `ValidityIssue.kind` (`"range"` for an extrapolation, `"clipped"` for an output
  clipped to its physical domain); `Unit.run` checks conservation of every result and
  raises `RuntimeError` for a model that breaks it; bounded partition fits (bypass in
  [0, 1)) that report parameters at a bound in `PartitionFit.at_bound`; integral floats
  accepted for integer parameters.
- H2: Zhao et al. (2023) and Pericleous & Rhodes (1986) registered; the ranges of
  Plitt's database (Zhao et al. 2023, Table 1) are the validity range of the Plitt
  cyclone. Decision record 014: H2 exit approved by the owner (Plitt curve N2, Whiten
  N1, Plitt cyclone N0); the CIMM model moves to H2b.
- H2: example notebook `examples/streams_and_classification.ipynb` (the v2 API on a
  cyclone survey from published data), executed by `tests/test_examples.py` in the
  `docs` layer; `matplotlib` added to the `dev` extra for its figure.
- H2: model cards for `classification.partition.whiten`,
  `classification.partition.plitt` and `classification.hydrocyclone.plitt`, a
  contract test between registered units and their cards, API reference in
  `docs/en` and `docs/es`, decision records 012 and 013.
- H1: `metalurgia.core` with `SizeSeries` (custom, geometric, sqrt(2) and Tyler series),
  the immutable `Stream` (solids per size class, water, solids density, optional assays
  per class and element in `%`, `g/t` or `ppm`), its derived properties (percent
  solids, pulp density and volume flow, cumulative passing, P80/P50/Pxx, global assays,
  metal flow), `mix`, splitting by fraction or partition curve, water operations,
  `to_dict()` / `from_dict()` and `isclose()`. Design in decision records 003 and 007.
- H1: `metalurgia.core.pulp` (pulp density, percent solids by weight and volume, g/L)
  and `metalurgia.core.psd` (passing-size interpolation, Rosin-Rammler and
  Gates-Gaudin-Schuhmann distributions and fits), all with keyword-only arguments.
- H1: explicit unit conversions in `metalurgia.conversions` (inches, feet, mm, Tyler
  mesh, psi, bar, US gpm, short tons per hour, hp, kWh/short ton), built from the exact
  unit definitions.
- H1: 26 Moly-Cop oracle cases from nine `Utilities` workbooks (11 generated by
  editing and recalculating copies), model cards for `core.pulp`,
  `core.psd.interpolation`, `core.psd.rosin_rammler` and `core.psd.gaudin_schuhmann`,
  and range support (`{"sheet", "range"}`) in `tools/oracle/extract_molycop.py`.
- H1: the examples of `docs/en`, `docs/es`, the model cards and the READMEs run as
  doctests (`docs` marker).
- H1: reference tests from verified published worked examples: Wills & Napier-Munn
  (2006, 7th ed.) Examples 3.1–3.4 and 3.7–3.9, Table 4.3 and the chapter 9 examples on
  pp. 215 and 218; Wills & Finch (2016, 8th ed.) Examples 3.17, 3.18, 8.1, 9.4, 12.2
  and Tables 11.1 and 11.5 (the dense-medium split reference); Napier-Munn et al. (1996)
  Tables 4.1, 5.5, A3.1 and A3.2; Napier-Munn (2014) Example 3.9 and section 13.5.
  Sources registered in `docs/references.md` (`WILLS2006`, `WILLS2016`, `NAPIER1996`,
  `NAPIER2014` verified; `KING2001`).
- H1: Moly-Cop cases from edited copies for the sieve series (`MC3-StdSieve-002`,
  `-003`) and the unit conversions (`MC3-ConvFactors-*-002`, `-003`); published tables
  count as N1 references for definitional models (decision record 009).
- H1: `core.pulp.dilution_ratio` and `Stream.dilution_ratio` (water mass per unit mass
  of solids).
- H1: `method="nonlinear"` in `fit_rosin_rammler`, `fit_gaudin_schuhmann` and
  `Stream.fit_*` (least squares on % passing, as in Napier-Munn et al. 1996, Table
  A3.2); the default `"linearized"` is unchanged. Fit results record the method.
  Decision record 008.
- Empty v2 subpackages `core`, `units`, `flowsheet`, `balance`, `fitting` and `calc`,
  each documenting its purpose and the milestone that fills it.
- `metalurgia.errors`: `ModelRangeWarning` and `ConvergenceError`, exported from the
  package.
- `scipy` as a core dependency.
- Optional extra `metalurgia[pandas]` for DataFrame export.
- Python 3.13 support (classifier and CI).
- Doctest examples in `solids_to_density` and `density_to_solids`.
- Test infrastructure: pytest layer markers (`invariants`, `reference`, `oracle`,
  `validity`, `regression`, `docs`, `slow`, `legacy`), oracle-case loader, hypothesis
  `dev` and `ci` profiles, and one example test per layer.
- `tools/oracle/extract_molycop.py` and the first Moly-Cop oracle case
  (`Utilities_Slurries.xlsx`).
- CI on `main` and `v2` with Python 3.10 to 3.13: ruff, mypy, coverage floor, and a job
  without pandas.
- Developer documentation: `docs/dev/conventions.md`, `docs/dev/oraculos.md`,
  `docs/references.md`, decision records in `docs/decisions/`, and templates for model
  cards, decision records and oracle cases.

### Changed

- L2: version `0.2.0a1`. The install hints of the optional extras (the `ImportError`
  messages of pandas, openpyxl and the MCP SDK, the survey templates README and the
  example notebooks) name `pip install "metalurgia[<extra>] @
  git+https://github.com/clayton-iliquin/metalurgia"` instead of the PyPI form, which
  failed; without a tag, so that a hint never names an old release. The alpha notice
  announces Bond energy and power next (P2); mill power from the mill geometry is H3.
- L1: the READMEs and the getting-started guides install the alpha from its GitHub tag
  (`pip install "metalurgia @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a1"`,
  extras in the same form), since metalurgia is not on PyPI yet; the Spanish guide no
  longer has a placeholder repository URL. `AGENTS.md` defines the iteration codes L1, L2
  and A, and `main` becomes the published branch, fast-forwarded from `v2`.
- Documentation: the Spanish README and guides use full Spanish orthography; the README
  module tables list the v2 modules (`units`, `units.classification`, `balance`, `mcp`
  added) apart from the v0.1 ones; the ROADMAP status section keeps one entry per closed
  milestone with links to its decision records, the details being in this changelog.
- CAT-2 review: the remaining docs and notebooks use the verification-level wording
  ("verification level N0", "no plant validation", "Verification"); `ModelInfo`
  rejects a `literature` accuracy statement whose source is not in `sources`; the MCP
  tools report an unreadable `.xlsx` only for errors raised while loading the
  workbook, not while building the survey.
- CAT-3: the guides gain the worked examples that only the hand-written API pages had
  (Tyler series and Rosin-Rammler fits, Bond energy, flotation kinetics, the
  granulometric curve), in English and Spanish. Docstrings gained what only those
  pages said (issue kinds of the balance, the 100 % limit of `Rmax`, the sorting of
  `GranulometricCurve`). The pages' remark that the Klimpel model often fits batch
  data better was not kept: it had no source.
- CAT-3 review: `UnitComparison` and the stream-level helper notes of the Plitt and
  Whiten partition cards say "verification level" instead of "maturity".
- H4a review: `ReconciliationResult.to_dict()` leaves out the covariance matrix unless
  `covariance=True`; `fit_node_partition(..., product=)` (was `underflow=`), like
  `node_partition`; fixed measurements appear only in `measurements`; ratios with a
  negligible denominator (empty size classes) are `null`; fixed values or a basis that
  contradict a balance raise a `ValueError` naming it (structural contradictions only:
  all-fixed balances or linear constraints; a bilinear one is named in the
  `ConvergenceError` message); new validity kind `poorly_determined` (sd larger than the
  value; `validity.ok` then means "read the issues").
- H2: the `docs` marker of the doctests is applied by a root `conftest.py`, so
  `pytest -m docs docs/models` selects the Markdown examples (it deselected them).
- H1: `solids_to_density`, `density_to_solids`, `GranulometricCurve`,
  `fit_rosin_rammler` and `fit_gaudin_schumann` keep their v0.1 signatures and result
  types and now delegate to `metalurgia.core` (decision 007, section 9). Valid inputs
  give the same results, with these exceptions:
  - `density_to_solids` raises `ValueError` for a pulp density outside
    [1, specific gravity] instead of returning percent solids outside [0, 100].
  - On a plateau of the curve (several sieves at the same percent passing),
    `GranulometricCurve.d_size` returns the smallest size that reaches the target; v0.1
    returned the largest. Example: passing [20, 20, 90] at [277, 521, 1000] µm gives a
    D20 of 277 µm (v0.1: 521 µm).
  - Degenerate fits (every point at the same percent passing, or a curve so flat that
    the size modulus is not finite) raise `ValueError`; v0.1 returned `k = inf` or
    meaningless parameters.
  - Booleans are no longer accepted as numbers (e.g. `solids_to_density(True, 50)`
    raises `ValueError`).
- H1: several v0.1 examples in the API reference were wrong (inconsistent reverse and
  SAG circuit inputs, a missing `feed_humidity`, undefined variables) and are fixed.
- `pandas` is no longer installed by default: install `metalurgia[pandas]` to use
  `to_dataframe()` / `to_series()`. Calling them without pandas raises an `ImportError`
  that names the extra. `import metalurgia` no longer imports pandas.
- The sdist and wheel contain only the library, without tests, tools, docs or examples.

### Deprecated

- P1b: `metalurgia.balance_1_concentrate`, `balance_2_concentrates` and
  `balance_3_concentrates` (module `concentration`) emit a `DeprecationWarning` that
  names the replacement, `balance.n_product_balance`, whose splits times the dry feed
  tonnage give their dry tonnages and whose recoveries (fractions) are their
  distributions (%); tested with hypothesis. They leave `LEGACY_UNCATALOGUED` (23 names
  left) for `catalog.DEPRECATED`. The v0.1 functions refused a condition number above
  1e12 and returned a distribution of 0 for a zero feed assay; the replacement refuses
  the same condition number, measured with each row of the system scaled to a largest
  value of 1 (so the unit of a component does not matter), names the products that are
  nearly a mixture of each other, and requires feed values > 0. The README and the
  guides use the replacement.
- `metalurgia.circulating_load` (module `hydrocyclone`) and `metalurgia.metal_recovery`
  emit a `DeprecationWarning` that names the replacement:
  `balance.two_product_circulating_load(..., quantity="percent_solids")` and
  `balance.two_product_recovery` (a fraction, not %). Both give the same values (tested
  with hypothesis); they leave `LEGACY_UNCATALOGUED` (26 names left). Their removal date
  is not decided (decision record 023). The v0.1 circuit balances
  (`hydrocyclone_balance`, direct, reverse and SAG) are not deprecated and do not warn.
  The README and the guides use the replacements. One behaviour differs: the v0.1
  `circulating_load` raised a `ValueError` unless the percent solids satisfied
  `overflow <= feed < underflow`; the replacement accepts any order and returns a
  negative load when the component does not discriminate (documented in its docstring
  and in the card `balance.two_product`).

### Removed

- L1: the empty subpackages `metalurgia.calc`, `metalurgia.fitting` and
  `metalurgia.flowsheet` (a docstring only, since H0). Their work stays planned in the
  ROADMAP.
- P1a: the implicit re-export `metalurgia.grinding.common.circulating_load` (an import
  of the v0.1 `circulating_load` into that module). The circuit balances use a private
  copy; `metalurgia.circulating_load` itself stays, deprecated.
- CAT-3: the hand-written `docs/en/api-reference.md` and `docs/es/api-reference.md`,
  replaced by the generated `docs/api-reference.md` (decision record 021).
- `GranulometryPlot`, the `granulometry.plotting` module, the `plot` extra and the
  matplotlib dependency. The library no longer plots; the example notebook now draws its
  chart with matplotlib directly.

### Fixed

- L1: fitting a Whiten curve to a partition that falls with size (for example a cyclone
  overflow given as the product) no longer emits NumPy's "invalid value encountered in
  divide". The nan of a rejected trial step is expected; fit results are unchanged.
- H4a review: `reconcile` converges on surveys with unobservable parts (e.g. two nodes in
  series whose second outputs are not sampled): unobservable variables are held during
  the iterations, the convergence test ignores them, unmeasured flows start off zero and
  negligible Jacobian columns make a variable unobservable. Consistent recycle surveys
  are no longer refused as contradictory.
- H4a: `PlittHydrocyclone` no longer fails on a feed whose corrected solids recovery
  rounds one ulp above 1 (found by the hypothesis CI profile).
- H1: the v0.1 gap in `density_to_solids` (pulp density outside [1, specific gravity]
  not rejected), documented in H0 as a strict xfail, is fixed; the xfail is now a normal
  validity test.

### Known issues

- H4a: maturity after H4a-MVP: `balance.reconcile.wls` N2, `balance.two_product` N2,
  `balance.error_model.napier1996_sizing` N1, `balance.compare` N0. Not in the MVP
  (H4b): splitter nodes with equal outlet composition, the nodal (constraint) test and
  leak detection, serial gross-error elimination and GLR, assays by size, pulp density
  and dilution ratio as measurements, weighted partition fits.
- H4a: the reconciliation compares with Moly-Cop `CycloBal_Single` at the workbook's
  own split; Moly-Cop adjusts the reciprocal of the % solids and the library the % solids
  (agreement to 5e-4 relative or better, tolerance 1e-3, documented in the card).

- H2: `classification.hydrocyclone.plitt` is at N0 and declared not validated, outside
  the agent layer's default set: no published worked example of the model was found,
  and Moly-Cop `CycloSim_Single` implements the CIMM variant of Plitt's model (other
  correlations), so it validates only the bypass from the flow split and the
  products. The owner accepted H2 on these terms (record 014).
- H2: the CIMM model is not implemented and moves to H2b: the only public source
  found (Garrido 2004) gives the form of its correlations without the constants.
- H2: the Whiten curve stays at N1 until the JKSimMet cases of H2b.
- Maturity after H1 (model cards): N2 for every H1 model with an oracle:
  `core.pulp`, `core.psd.interpolation`, `core.psd.rosin_rammler`,
  `core.psd.gaudin_schuhmann`, `core.stream.mix`, `core.stream.water`,
  `core.stream.split`, `core.size_series` and `conversions.units`. `core.stream.split`
  reached N2 with the dense-medium and screen examples of Wills & Finch (2016); decision
  record 011 replaces the N0 exception of record 010.
- Wills & Napier-Munn (2006) contains printed values inconsistent with its own
  equations (Example 3.2, stream 2: 1.82 t/h where Eq. 3.8 gives 2.95 t/h) or rounded
  from rounded intermediates; the reference tests assert the first-principles values
  and say so.

## [0.1.0] - 2026-10-27

First release.

### Added

- `conversions`: `solids_to_density`, `density_to_solids`, `mill_charge_level`.
- `recovery`: `metal_recovery`.
- `hydrocyclone`: `circulating_load`, `hydrocyclone_balance`.
- `concentration`: `balance_1_concentrate`, `balance_2_concentrates`,
  `balance_3_concentrates`.
- `grinding`: `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance`.
- `granulometry`: `GranulometricCurve` with P80/F80/D50 interpolation,
  `fit_rosin_rammler`, `fit_gaudin_schumann`, `GranulometryPlot`.
- `comminution`: Bond work index, specific energy, mill power and critical speed.
- `flotation`: García-Zúñiga and Klimpel batch kinetics, bank recovery.
- Typed result dataclasses with `to_dataframe()`; keyword-only balance APIs with input
  validation.
- English and Spanish documentation and example notebooks.
