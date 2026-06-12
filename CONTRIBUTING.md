# Contributing to metalurgia

## Setup

```bash
git clone <repo-url>
cd metalurgia
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Running tests

```bash
pytest
```

## Linting

```bash
ruff check metalurgia/
```

## Project structure

```
metalurgia/
├── _types.py         # Result dataclasses (StreamBalance, ConcentrateResult, etc.)
├── _solver.py        # Internal linear system solver
├── conversions.py    # Slurry property conversions
├── recovery.py       # Two-product metallurgical recovery formula
├── hydrocyclone.py   # Hydrocyclone mass balance
├── concentration.py  # Concentration circuit balances (1, 2, or 3 products)
├── grinding/         # Grinding circuit balances (direct, reverse, SAG)
└── granulometry/     # Particle size distribution analysis and plotting
```

## Domain concepts

You don't need to be a metallurgist to contribute, but this glossary helps:

- **Dry ore (tph):** The mass of solid mineral, without moisture or water. All mass balances are based on dry ore.
- **Slurry:** A mixture of ground ore and water. Described by solids % (w/w) and density (ton/m³).
- **Specific gravity (SG):** Density of the dry mineral relative to water (e.g. SG=2.7 means 2.7 ton/m³).
- **Circulating load:** In a grinding circuit, the ratio of material recycled through the classifier to the fresh feed. A circulating load of 2.5 means 2.5 tons recirculate per ton of fresh feed.
- **Hydrocyclone:** A classifier that separates coarse (underflow) from fine (overflow) particles using centrifugal force.
- **Mass balance:** Conservation of mass — what enters must exit. For grinding circuits this means: fresh feed = overflow (product).
- **Assay:** The concentration of a metal in a stream, expressed as % (e.g. 1.5% Cu).
- **Distribution:** The fraction of a metal that reports to a given product stream, expressed as %.
- **Ratio of concentration:** How many tons of feed are needed to produce one ton of concentrate.

## Conventions

- All mass flows are in **ton/hr (tph)**
- All volumes are in **m³/hr**
- Percent solids is always **weight/weight (w/w)**
- Assays are expressed in the same units used in the inputs (%, g/t, etc.) — the library does not convert units
- Functions return typed dataclasses, not raw numbers
- All public functions must have docstrings with Args and Returns sections
- Use `pytest.approx` for floating-point comparisons in tests

## Adding a new calculation module

1. Create `metalurgia/yourmodule.py`
2. Define result types in `metalurgia/_types.py` if needed
3. Export public symbols from `metalurgia/__init__.py`
4. Add tests in `tests/test_yourmodule.py`
5. Document in `docs/en/api-reference.md` and `docs/es/api-reference.md`
