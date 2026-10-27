# Getting Started with Metalurgia

Metalurgia is a Python library for metallurgical engineering and mineral processing calculations. It covers conversions, metal recovery, hydrocyclone balancing, concentration mass balances, and grinding circuit balances.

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

## Quick Examples

### Conversions

```python
from metalurgia import solids_to_density, density_to_solids, mill_charge_level

# Calculate pulp density from specific gravity and percent solids
pulp_density = solids_to_density(specific_gravity=2.7, percent_solids=65)
print(f"Pulp density: {pulp_density:.3f} t/m3")

# Calculate percent solids from specific gravity and measured pulp density
percent_solids = density_to_solids(specific_gravity=2.7, pulp_density=1.8)
print(f"Percent solids: {percent_solids:.1f}%")

# Calculate mill charge level from free height measurement and mill diameter
charge_level = mill_charge_level(free_height=1.2, diameter=3.6)
print(f"Mill charge level: {charge_level:.1f}%")
```

### Metal Recovery

```python
from metalurgia import metal_recovery

# Two-product formula: calculate recovery from feed, tail, and concentrate assays
recovery = metal_recovery(feed_assay=1.5, tail_assay=0.1, concentrate_assay=25.0)
print(f"Metal recovery: {recovery:.2f}%")
```

### Hydrocyclone Balance

```python
from metalurgia import hydrocyclone_balance

# Full hydrocyclone mass and water balance
result = hydrocyclone_balance(
    feed_tph=100,
    specific_gravity=2.7,
    sol_feed=45,
    sol_underflow=70,
    sol_overflow=30,
)

# Access individual stream balances
print(f"Feed slurry: {result.feed.slurry_tph:.1f} tph")
print(f"Overflow slurry: {result.overflow.slurry_tph:.1f} tph")
print(f"Underflow slurry: {result.underflow.slurry_tph:.1f} tph")
# Circulating load is a dimensionless ratio (e.g. 2.5 means the underflow
# carries 2.5 tons per ton of overflow product), not a percentage.
print(f"Circulating load: {result.circulating_load:.2f}")

# Export all streams to a pandas DataFrame
df = result.to_dataframe()
print(df)
```

### Concentration Mass Balance

```python
from metalurgia import balance_1_concentrate

# Single-element, single-concentrate mass balance
result = balance_1_concentrate(
    feed_tons=1000,
    feed_humidity=8,
    element="Cu",
    feed_assay=1.5,
    concentrate_assay=25.0,
    tail_assay=0.1,
)

# Export to a pandas DataFrame with streams as rows
df = result.to_dataframe()
print(df)

# Access individual streams (ratio is None for the Feed and Tail streams)
for stream in result.streams:
    ratio = f", ratio {stream.ratio:.2f}" if stream.ratio is not None else ""
    print(f"{stream.name}: {stream.mass_tons:.1f} dry tons{ratio}")
```

### Grinding Circuit Balance

```python
from metalurgia import direct_circuit_balance

# Direct grinding circuit (ball mill with hydrocyclone classification)
result = direct_circuit_balance(
    fresh_feed=200,
    moisture=5,
    specific_gravity=2.7,
    sol_overflow=30,
    sol_underflow=70,
    sol_feed=45,
    sol_discharge=75,
)

# Access streams by name
for name, stream in result.streams.items():
    print(f"{name}: {stream.ore_tph:.1f} tph ore, {stream.water_m3h:.1f} m3/h water")

# Circulating load is a dimensionless ratio (e.g. 2.5 means the underflow
# carries 2.5 tons per ton of overflow product), not a percentage.
print(f"Circulating load: {result.circulating_load:.2f}")

# Export to DataFrame
df = result.to_dataframe()
print(df)
```

## Working with Results

Most high-level functions return structured result objects that share common patterns.

### Accessing Attributes

Every `StreamBalance` object exposes the following properties:

```python
result = hydrocyclone_balance(
    feed_tph=100, specific_gravity=2.7,
    sol_feed=45, sol_underflow=70, sol_overflow=30,
)

stream = result.feed
print(stream.ore_tph)     # Dry ore flow rate (t/h)
print(stream.water_m3h)   # Water flow rate (m3/h)
print(stream.slurry_tph)  # Total slurry mass flow (t/h)
print(stream.slurry_m3h)  # Total slurry volume flow (m3/h)
print(stream.density)     # Slurry density (t/m3)
print(stream.solids_vv)   # Solids concentration by volume (%)
print(stream.solids_ww)   # Solids concentration by weight (%)
```

### Exporting to DataFrames

All result objects provide a `to_dataframe()` method that returns a `pandas.DataFrame` (install the `pandas` extra), making it easy to display, filter, or export data:

```python
df = result.to_dataframe()

# Save to Excel
df.to_excel("circuit_balance.xlsx")

# Save to CSV
df.to_csv("circuit_balance.csv")
```

Individual `StreamBalance` objects can also be converted to a `pandas.Series`:

```python
series = result.feed.to_series(name="Feed")
print(series)
```
