# metalurgia

<!-- Badges -->
<!-- [![PyPI version](https://badge.fury.io/py/metalurgia.svg)](https://pypi.org/project/metalurgia/) -->
<!-- [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) -->

Metallurgical engineering and mineral processing calculations library for Python.

## Installation

Install from PyPI:

```bash
pip install metalurgia
```

Exporting results to pandas (`to_dataframe()`, `to_series()`) needs pandas, which is an optional dependency. To include it:

```bash
pip install "metalurgia[pandas]"
```

For development (editable install):

```bash
pip install -e ".[dev]"
```

## Quick Start

### Solids-to-density conversion

```python
from metalurgia.conversions import solids_to_density

density = solids_to_density(specific_gravity=2.7, percent_solids=45)
print(density)
```

### Metal recovery

```python
from metalurgia.recovery import metal_recovery

recovery = metal_recovery(feed_assay=1.5, tail_assay=0.15, concentrate_assay=30.0)
print(recovery)
```

### Hydrocyclone balance with DataFrame output

```python
from metalurgia.hydrocyclone import hydrocyclone_balance

result = hydrocyclone_balance(
    feed_tph=500,
    specific_gravity=2.7,
    sol_feed=65,
    sol_underflow=75,
    sol_overflow=35,
)

df = result.to_dataframe()
print(df)
```

### P80 / D50 from a granulometric curve

```python
from metalurgia import GranulometricCurve

curve = GranulometricCurve(
    sizes=[9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    cum_passing=[99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)

print(f"P80 = {curve.d80():.0f} um")
print(f"D50 = {curve.d50():.0f} um")
```

### Bond energy and mill power

```python
from metalurgia import bond_specific_energy, bond_mill_power, mill_critical_speed

# Energy to grind from F80 = 2500 um to P80 = 212 um with Wi = 14.4 kWh/t
energy = bond_specific_energy(work_index=14.4, f80=2500, p80=212)   # kWh/t
power = bond_mill_power(14.4, 2500, 212, throughput_tph=450)        # kW

nc = mill_critical_speed(diameter=4.5)  # rpm
print(f"W = {energy:.1f} kWh/t, P = {power:.0f} kW, Nc = {nc:.1f} rpm")
```

### Flotation kinetics

```python
from metalurgia import fit_garcia_zuniga, bank_recovery

times = [0.5, 1, 2, 4, 8, 12]            # min
recoveries = [28, 45, 65, 80, 86, 87.5]  # cumulative %

fit = fit_garcia_zuniga(times, recoveries)
print(f"Rmax = {fit.r_max:.1f} %, k = {fit.k:.2f} 1/min, R2 = {fit.r_squared:.4f}")

# Recovery of a bank of 6 cells in series, 10 min total residence time
plant = bank_recovery(fit.k, residence_time=10, n_cells=6)
print(f"Bank recovery = {plant:.1f} %")
```

Results are typed dataclasses. `HydrocycloneResult`, `ConcentrateResult` and `GrindingCircuitResult` have a `.to_dataframe()` method that returns a pandas DataFrame, and `StreamBalance` has `.to_series()` (both require the `pandas` extra).

## Available Modules

| Module | Description | Key Functions |
|--------|-------------|---------------|
| `conversions` | Unit conversions for pulp density, solids content, and mill geometry | `solids_to_density`, `density_to_solids`, `mill_charge_level` |
| `recovery` | Metallurgical recovery calculations | `metal_recovery` |
| `hydrocyclone` | Hydrocyclone mass balance and circulating load | `circulating_load`, `hydrocyclone_balance` |
| `comminution` | Bond work index, grinding energy, and mill power | `bond_specific_energy`, `bond_mill_power`, `operating_work_index`, `bond_ball_mill_work_index`, `mill_critical_speed` |
| `concentration` | Concentrate mass balance for single and multi-product circuits | `balance_1_concentrate`, `balance_2_concentrates`, `balance_3_concentrates` |
| `grinding` | Grinding circuit mass balances | `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance` |
| `flotation` | Batch flotation kinetics and bank recovery | `fit_garcia_zuniga`, `fit_klimpel`, `bank_recovery` |

## Documentation

Detailed documentation is available in the [`docs/en/`](docs/en/) directory.

## Examples

Two Jupyter notebooks in [`examples/`](examples/):

- [`comminution_workflow.ipynb`](examples/comminution_workflow.ipynb) — a complete engineering workflow: sieve analysis → F80/P80 → distribution model fits → Bond energy → mill power and throughput → GMG efficiency benchmark.
- [`published_case_studies.ipynb`](examples/published_case_studies.ipynb) — reproduces the published case studies the library is validated against: the GMG Bond-efficiency worked examples and laboratory test reports, the electrum flotation kinetics paper (PPMP 57(6), 2021), the tanks-in-series bank recovery comparison, and the classic Gaudin-Schuhmann P80 example.

## Contributing

Contributions are welcome. Please open an issue or submit a pull request. Make sure to add or update tests for any new functionality.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

[Documentacion en espanol](README.es.md)
