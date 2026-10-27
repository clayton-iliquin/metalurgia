# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). The v2
roadmap and its milestones are in [ROADMAP.md](ROADMAP.md).

## [Unreleased]

Milestone H0 (foundations) of the v2 rewrite. Version `0.2.0.dev0`.

### Added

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

- `pandas` is no longer installed by default: install `metalurgia[pandas]` to use
  `to_dataframe()` / `to_series()`. Calling them without pandas raises an `ImportError`
  that names the extra. `import metalurgia` no longer imports pandas.
- The sdist and wheel contain only the library, without tests, tools, docs or examples.

### Removed

- `GranulometryPlot`, the `granulometry.plotting` module, the `plot` extra and the
  matplotlib dependency. The library no longer plots; the example notebook now draws its
  chart with matplotlib directly.

### Known issues

- `density_to_solids` does not reject a pulp density outside [1, specific gravity]
  and then returns percent solids outside [0, 100]. Inherited from 0.1.0; documented by
  a strict xfail in `tests/test_conversions_slurry.py` and scheduled for H1 (pulp
  properties of `Stream`).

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
