# Contributing to metalurgia

metalurgia is being rewritten as **v2**, centred on process streams (`Stream`), with every
model traced to a published source, a declared validity range and a known validation
level. The plan, the conventions and the testing strategy live in
[`ROADMAP.md`](ROADMAP.md) (in Spanish). Read it before starting. Day-to-day developer
notes are in [`docs/dev/`](docs/dev/):

- [`docs/dev/conventions.md`](docs/dev/conventions.md): naming and unit suffixes, errors
  and warnings, serialization, test layout and markers, how to add a model, how to run
  each test layer.
- [`docs/dev/oraculos.md`](docs/dev/oraculos.md): how to extract oracle cases from
  reference software.
- [`docs/decisions/`](docs/decisions/): accepted decision records.
- [`docs/references.md`](docs/references.md): source keys cited in docstrings and model
  cards.

How the work is organised (the owner and the AI agents that build and review, iteration
codes, status words, commit conventions) is in [`AGENTS.md`](AGENTS.md).

## Branches

- `v2`: active development of the rewrite.
- `main` and the tag `v0.1.0`: the previous version, frozen.

## Setup

Use a virtual environment with Python 3.10 or newer, in any location (if your folder is
synced to a cloud service, create it outside that folder):

```bash
python -m venv .venv                 # or any path you prefer
source .venv/bin/activate            # Linux / macOS
.venv\Scripts\activate               # Windows (PowerShell or cmd)
pip install -e ".[dev,pandas]"       # from the repository root
```

`pandas` is optional for users (`metalurgia[pandas]`, DataFrame export only), but the v0.1
`to_dataframe()` tests need it.

## Checks

```bash
pytest                              # all tests, including doctests
pytest -m invariants                # one test layer across the library
pytest -m "not legacy"              # v2 tests only
ruff check metalurgia tests tools conftest.py
ruff format metalurgia tests tools conftest.py   # CI runs ruff format --check
mypy metalurgia
pytest --cov=metalurgia --cov-report=term-missing
```

Test layers (markers): `invariants`, `reference`, `oracle`, `validity`, `regression`,
`docs`, plus `slow` and `legacy` (v0.1 tests, applied automatically). Set
`HYPOTHESIS_PROFILE=ci` to run property tests as CI does.

## Workflow

Each iteration follows ROADMAP section 7:

1. Write the model card first (`docs/models/_template.md`, in English) and register its
   sources in `docs/references.md`.
2. Transcribe the published worked examples as `reference` tests.
3. Extract or run oracle cases into `tests/data/oracle/<tool>/` (see
   `docs/dev/oraculos.md`).
4. Implement the model following the card.
5. Add `invariants` and `validity` tests.
6. Get everything green. Explain any difference with the oracle in the card.
7. Finish the documentation: verification level (N0/N1/N2) and expected accuracy in the
   card, docstrings (regenerate `docs/api-reference.md` with
   `python tools/gen_api_reference.py`), a runnable example.
8. Open the review.

An iteration is done (ROADMAP 7.3) when:

- every model in the iteration meets the model definition of done (ROADMAP 7.2);
- CI is green (tests, ruff check, ruff format --check, mypy, coverage);
- `CHANGELOG.md` has an entry;
- the ROADMAP status table is updated;
- decisions are recorded in `docs/decisions/`;
- the iteration has been reviewed with the project owner.

## Ground rules

- **Traceability**: no equation without a cited source (F1/F2). Reference software
  (JKSimMet, Moly-Cop Tools, ModSim) is used only as a numerical oracle. Never copy its
  code, cell formulas or manual text into the repository.
- **Units in names**: `_tph`, `_m3h`, `_um`, `_m`, `_tm3`, `_kw`, `_kwht`, `_kpa`,
  `_frac`, `_pct` (ROADMAP 3.1).
- **Errors**: impossible inputs raise `ValueError` naming the argument. Out-of-range
  inputs are computed, reported in the validity report and flagged with
  `ModelRangeWarning`. A solver that does not converge raises `ConvergenceError`.
- **No plotting** in the library, and no plotting dependencies.
- Code, identifiers, docstrings (Google style) and error messages in English. Keyword-only
  arguments (`*`) in every new public function or class, typed dataclasses, ruff line
  length 100.
- Existing v0.1 code keeps working until it is ported. Do not add tests to the `legacy`
  test modules.

## Domain glossary

You don't need to be a metallurgist to contribute, but this glossary helps:

- **Dry ore / solids (t/h):** the mass of solid mineral, without water. Mass balances are
  based on dry solids.
- **Slurry (pulp):** a mixture of ground ore and water, described by percent solids
  (w/w) and pulp density (t/m³).
- **Specific gravity (SG):** density of the dry mineral relative to water (SG 2.7 means
  2.7 t/m³).
- **P80 / F80:** the size (µm) through which 80 % of the product / feed passes.
- **Circulating load:** in a closed grinding circuit, the ratio of material recycled
  through the classifier to the fresh feed.
- **Hydrocyclone:** a classifier that separates coarse (underflow) from fine (overflow)
  particles by centrifugal force.
- **Mass balance:** what enters must exit. At steady state, fresh feed = circuit product.
- **Assay (grade):** the concentration of an element in a stream (%, g/t, ppm).
- **Distribution / recovery:** the fraction of an element that reports to a product.
