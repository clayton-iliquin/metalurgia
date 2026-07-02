# API Reference

Complete reference for every public function and dataclass in the Metalurgia library.

---

## conversions

Utility functions for common metallurgical unit conversions.

### `solids_to_density`

```python
solids_to_density(specific_gravity: float, percent_solids: float) -> float
```

Calculate the pulp density given the ore specific gravity and the percent solids by weight.

| Parameter | Type | Description |
|---|---|---|
| `specific_gravity` | `float` | Specific gravity of the solid material |
| `percent_solids` | `float` | Percent solids by weight (0-100) |

**Returns:** `float` -- Pulp density in t/m3.

```python
from metalurgia import solids_to_density

density = solids_to_density(2.7, 65)
```

---

### `density_to_solids`

```python
density_to_solids(specific_gravity: float, pulp_density: float) -> float
```

Calculate the percent solids by weight given the ore specific gravity and the measured pulp density.

| Parameter | Type | Description |
|---|---|---|
| `specific_gravity` | `float` | Specific gravity of the solid material |
| `pulp_density` | `float` | Measured pulp density in t/m3 |

**Returns:** `float` -- Percent solids by weight.

```python
from metalurgia import density_to_solids

solids = density_to_solids(2.7, 1.8)
```

---

### `mill_charge_level`

```python
mill_charge_level(free_height: float, diameter: float) -> float
```

Calculate the mill charge level (percent of mill volume occupied by the charge) from the free height measurement and the mill internal diameter.

| Parameter | Type | Description |
|---|---|---|
| `free_height` | `float` | Free height measured from the top of the charge to the mill shell (m) |
| `diameter` | `float` | Internal mill diameter (m) |

**Returns:** `float` -- Charge level as a percentage of mill volume.

```python
from metalurgia import mill_charge_level

level = mill_charge_level(1.2, 3.6)
```

---

## recovery

Metal recovery calculations using the two-product formula.

### `metal_recovery`

```python
metal_recovery(feed_assay: float, tail_assay: float, concentrate_assay: float) -> float
```

Calculate metal recovery using the two-product formula based on feed, tail, and concentrate assays.

| Parameter | Type | Description |
|---|---|---|
| `feed_assay` | `float` | Head grade / feed assay (%) |
| `tail_assay` | `float` | Tail assay (%) |
| `concentrate_assay` | `float` | Concentrate assay (%) |

**Returns:** `float` -- Metal recovery as a percentage.

```python
from metalurgia import metal_recovery

recovery = metal_recovery(1.5, 0.1, 25.0)
```

---

## hydrocyclone

Hydrocyclone mass balance and circulating load calculations.

### `circulating_load`

```python
circulating_load(sol_overflow: float, sol_underflow: float, sol_feed: float) -> float
```

Calculate the circulating load ratio from percent-solids readings around a hydrocyclone.

| Parameter | Type | Description |
|---|---|---|
| `sol_overflow` | `float` | Percent solids in the overflow stream |
| `sol_underflow` | `float` | Percent solids in the underflow stream |
| `sol_feed` | `float` | Percent solids in the feed stream |

**Returns:** `float` -- Circulating load as a percentage.

```python
from metalurgia import circulating_load

cl = circulating_load(30, 70, 45)
```

---

### `hydrocyclone_balance`

```python
hydrocyclone_balance(
    feed_tph: float,
    *,
    specific_gravity: float,
    sol_feed: float,
    sol_underflow: float,
    sol_overflow: float,
) -> HydrocycloneResult
```

Perform a complete mass and water balance around a hydrocyclone, returning flow rates, densities, and volumetric data for each stream.

| Parameter | Type | Description |
|---|---|---|
| `feed_tph` | `float` | Dry solids feed rate (t/h) |
| `specific_gravity` | `float` | Specific gravity of the solid material |
| `sol_feed` | `float` | Percent solids in the feed stream |
| `sol_underflow` | `float` | Percent solids in the underflow stream |
| `sol_overflow` | `float` | Percent solids in the overflow stream |

**Returns:** [`HydrocycloneResult`](#hydrocycloneresult)

```python
from metalurgia import hydrocyclone_balance

result = hydrocyclone_balance(
    100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
)
print(result.circulating_load)
df = result.to_dataframe()
```

---

## concentration

Mass balance calculations for single and multi-element concentration circuits with one, two, or three concentrate products.

### `balance_1_concentrate`

```python
balance_1_concentrate(
    feed_tons: float,
    *,
    feed_humidity: float,
    element: str,
    feed_assay: float,
    concentrate_assay: float,
    tail_assay: float,
) -> ConcentrateResult
```

Compute a single-element mass balance for a circuit producing one concentrate and one tail stream.

| Parameter | Type | Description |
|---|---|---|
| `feed_tons` | `float` | Wet feed tonnage |
| `feed_humidity` | `float` | Feed moisture content (%) |
| `element` | `str` | Element symbol (e.g. `"Cu"`, `"Zn"`) |
| `feed_assay` | `float` | Feed assay for the element (%) |
| `concentrate_assay` | `float` | Concentrate assay for the element (%) |
| `tail_assay` | `float` | Tail assay for the element (%) |

**Returns:** [`ConcentrateResult`](#concentrateresult)

```python
from metalurgia import balance_1_concentrate

result = balance_1_concentrate(
    1000, feed_humidity=8, element="Cu",
    feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
)
df = result.to_dataframe()
```

---

### `balance_2_concentrates`

```python
balance_2_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str],
    feed_assays: tuple[float, float],
    conc1_assays: tuple[float, float],
    conc2_assays: tuple[float, float],
    tail_assays: tuple[float, float],
) -> ConcentrateResult
```

Compute a two-element mass balance for a circuit producing two concentrates and one tail stream. Each tuple is ordered to match the two elements.

| Parameter | Type | Description |
|---|---|---|
| `feed_tons` | `float` | Wet feed tonnage |
| `feed_humidity` | `float` | Feed moisture content (%) |
| `elements` | `tuple[str, str]` | Pair of element symbols |
| `feed_assays` | `tuple[float, float]` | Feed assays for each element (%) |
| `conc1_assays` | `tuple[float, float]` | Concentrate 1 assays for each element (%) |
| `conc2_assays` | `tuple[float, float]` | Concentrate 2 assays for each element (%) |
| `tail_assays` | `tuple[float, float]` | Tail assays for each element (%) |

**Returns:** [`ConcentrateResult`](#concentrateresult)

```python
from metalurgia import balance_2_concentrates

result = balance_2_concentrates(
    feed_tons=5000,
    feed_humidity=6,
    elements=("Cu", "Zn"),
    feed_assays=(1.2, 3.5),
    conc1_assays=(25.0, 2.0),
    conc2_assays=(1.0, 52.0),
    tail_assays=(0.1, 0.3),
)
df = result.to_dataframe()
```

---

### `balance_3_concentrates`

```python
balance_3_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str, str],
    feed_assays: tuple[float, float, float],
    conc1_assays: tuple[float, float, float],
    conc2_assays: tuple[float, float, float],
    conc3_assays: tuple[float, float, float],
    tail_assays: tuple[float, float, float],
) -> ConcentrateResult
```

Compute a three-element mass balance for a circuit producing three concentrates and one tail stream. Each tuple is ordered to match the three elements.

| Parameter | Type | Description |
|---|---|---|
| `feed_tons` | `float` | Dry feed tonnage |
| `elements` | `tuple[str, str, str]` | Triple of element symbols |
| `feed_assays` | `tuple[float, float, float]` | Feed assays for each element (%) |
| `conc1_assays` | `tuple[float, float, float]` | Concentrate 1 assays for each element (%) |
| `conc2_assays` | `tuple[float, float, float]` | Concentrate 2 assays for each element (%) |
| `conc3_assays` | `tuple[float, float, float]` | Concentrate 3 assays for each element (%) |
| `tail_assays` | `tuple[float, float, float]` | Tail assays for each element (%) |

**Returns:** [`ConcentrateResult`](#concentrateresult)

```python
from metalurgia import balance_3_concentrates

result = balance_3_concentrates(
    feed_tons=10000,
    elements=("Cu", "Pb", "Zn"),
    feed_assays=(0.8, 2.5, 5.0),
    conc1_assays=(22.0, 1.5, 3.0),
    conc2_assays=(0.5, 65.0, 4.0),
    conc3_assays=(1.0, 2.0, 55.0),
    tail_assays=(0.05, 0.2, 0.3),
)
df = result.to_dataframe()
```

---

## grinding

Mass and water balances for grinding circuits: direct, reverse, and SAG configurations.

### `direct_circuit_balance`

```python
direct_circuit_balance(
    fresh_feed,
    *,
    moisture,
    specific_gravity,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge,
) -> GrindingCircuitResult
```

Compute the mass and water balance for a direct grinding circuit (ball mill discharging into a hydrocyclone, with underflow returning to the mill).

| Parameter | Type | Description |
|---|---|---|
| `fresh_feed` | `float` | Wet fresh feed rate (t/h); moisture is deducted internally |
| `moisture` | `float` | Feed moisture content (%) |
| `specific_gravity` | `float` | Specific gravity of the ore |
| `sol_overflow` | `float` | Percent solids in hydrocyclone overflow |
| `sol_underflow` | `float` | Percent solids in hydrocyclone underflow |
| `sol_feed` | `float` | Percent solids in hydrocyclone feed |
| `sol_discharge` | `float` | Percent solids in ball mill discharge |

**Returns:** [`GrindingCircuitResult`](#grindingcircuitresult)

```python
from metalurgia import direct_circuit_balance

result = direct_circuit_balance(
    200, moisture=5, specific_gravity=2.7,
    sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
)
df = result.to_dataframe()
# Circulating load is a dimensionless ratio (e.g. 2.5 means the underflow
# carries 2.5 tons per ton of overflow product), not a percentage.
print(f"Circulating load: {result.circulating_load:.2f}")
```

---

### `reverse_circuit_balance`

```python
reverse_circuit_balance(
    fresh_feed,
    *,
    moisture,
    specific_gravity,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge,
) -> GrindingCircuitResult
```

Compute the mass and water balance for a reverse grinding circuit (fresh feed goes to the hydrocyclone first, with underflow feeding the ball mill).

| Parameter | Type | Description |
|---|---|---|
| `fresh_feed` | `float` | Wet fresh feed rate (t/h); moisture is deducted internally |
| `moisture` | `float` | Feed moisture content (%) |
| `specific_gravity` | `float` | Specific gravity of the ore |
| `sol_overflow` | `float` | Percent solids in hydrocyclone overflow |
| `sol_underflow` | `float` | Percent solids in hydrocyclone underflow |
| `sol_feed` | `float` | Percent solids in hydrocyclone feed |
| `sol_discharge` | `float` | Percent solids in ball mill discharge |

**Returns:** [`GrindingCircuitResult`](#grindingcircuitresult)

```python
from metalurgia import reverse_circuit_balance

result = reverse_circuit_balance(
    200, moisture=5, specific_gravity=2.7,
    sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
)
df = result.to_dataframe()
```

---

### `sag_circuit_balance`

```python
sag_circuit_balance(
    fresh_charge,
    *,
    moisture,
    specific_gravity,
    sag_solid_discharge,
    cc_pebbles,
    moisture_pebbles,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge,
) -> GrindingCircuitResult
```

Compute the mass and water balance for a SAG mill circuit (SAG mill followed by a ball mill with hydrocyclone classification and a pebble crusher recycle).

| Parameter | Type | Description |
|---|---|---|
| `fresh_charge` | `float` | Wet fresh charge to the SAG mill (t/h); moisture is deducted internally |
| `moisture` | `float` | Feed moisture content (%) |
| `specific_gravity` | `float` | Specific gravity of the ore |
| `sag_solid_discharge` | `float` | Percent solids in SAG mill discharge |
| `cc_pebbles` | `float` | Pebble recycle rate (t/h) |
| `moisture_pebbles` | `float` | Pebble moisture content (%) |
| `sol_overflow` | `float` | Percent solids in hydrocyclone overflow |
| `sol_underflow` | `float` | Percent solids in hydrocyclone underflow |
| `sol_feed` | `float` | Percent solids in hydrocyclone feed |
| `sol_discharge` | `float` | Percent solids in ball mill discharge |

**Returns:** [`GrindingCircuitResult`](#grindingcircuitresult)

```python
from metalurgia import sag_circuit_balance

result = sag_circuit_balance(
    fresh_charge=500,
    moisture=6,
    specific_gravity=2.8,
    sag_solid_discharge=80,
    cc_pebbles=50,
    moisture_pebbles=3,
    sol_overflow=30,
    sol_underflow=70,
    sol_feed=45,
    sol_discharge=75,
)
df = result.to_dataframe()
```

---

## comminution

Bond work index, grinding energy, and mill power calculations. Formulas follow the GMG guideline *Determining the Bond Efficiency of Industrial Grinding Circuits* (rev. 2021), Bond (1961), and Rowland & Kjos (Allis-Chalmers). Units: sizes in microns, energy in kWh/t (metric), power in kW, throughput in t/h, mill dimensions in meters.

### `bond_specific_energy`

```python
bond_specific_energy(work_index: float, f80: float, p80: float) -> float
```

Specific energy to grind from F80 to P80 (Bond's third theory): W = Wi·(10/√P80 − 10/√F80).

| Parameter | Type | Description |
|---|---|---|
| `work_index` | `float` | Bond work index Wi (kWh/t, metric) |
| `f80` | `float` | 80% passing size of the feed (microns) |
| `p80` | `float` | 80% passing size of the product (microns) |

**Returns:** `float` — Specific energy W (kWh/t).

```python
from metalurgia import bond_specific_energy

w = bond_specific_energy(work_index=16.1, f80=1000, p80=212)  # 5.97 kWh/t
```

---

### `bond_mill_power`

```python
bond_mill_power(work_index: float, f80: float, p80: float, throughput_tph: float) -> float
```

Grinding power required for a given throughput: P (kW) = W (kWh/t) × T (t/h).

**Returns:** `float` — Power at the mill pinion (kW).

---

### `specific_energy_from_power`

```python
specific_energy_from_power(power_kw: float, throughput_tph: float) -> float
```

Specific energy input of an operating circuit (GMG eq. 1): W = P / T.

---

### `operating_work_index`

```python
operating_work_index(power_kw: float, throughput_tph: float, f80: float, p80: float) -> float
```

Actual operating Bond work index of a circuit (GMG eq. 2): Wio = W / (10/√P80 − 10/√F80).

```python
from metalurgia import operating_work_index

wio = operating_work_index(3150, 450, f80=2500, p80=212)  # 14.4 kWh/t
```

---

### `wi_efficiency_ratio`

```python
wi_efficiency_ratio(wi_standard: float, wi_operating: float) -> float
```

Bond work index efficiency ratio (GMG eq. 4): WiSTD / WioACT. A ratio of 1.0 means the circuit performs like the Bond standard circuit; below 1.0 it consumes more energy per tonne.

---

### `bond_ball_mill_work_index`

```python
bond_ball_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Bond ball mill work index from the standard grindability test (GMG eq. 13): WiBM = 1.1023×44.5 / (P100^0.23 · gpr^0.82 · (10/√P80 − 10/√F80)). Result on metric tonne basis; divide by 1.1023 for short tons.

| Parameter | Type | Description |
|---|---|---|
| `p100` | `float` | Closing screen aperture of the test (microns) |
| `gpr` | `float` | Equilibrium net grams of undersize per mill revolution |
| `f80` | `float` | 80% passing size of the test feed (microns) |
| `p80` | `float` | 80% passing size of the test product (microns) |

```python
from metalurgia import bond_ball_mill_work_index

wi = bond_ball_mill_work_index(p100=106, gpr=1.825, f80=2946, p80=80)  # 11.0 kWh/t
```

---

### `bond_rod_mill_work_index`

```python
bond_rod_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Bond rod mill work index from the standard grindability test (GMG eq. 12): WiRM = 1.1023×62 / (P100^0.23 · gpr^0.625 · (10/√P80 − 10/√F80)).

---

### `mill_critical_speed`

```python
mill_critical_speed(diameter: float, media_diameter: float = 0.0) -> float
```

Critical rotational speed of a tumbling mill: Nc = 42.3/√(D − d) rpm. Mills typically operate at 65–80% of critical speed.

```python
from metalurgia import mill_critical_speed

nc = mill_critical_speed(diameter=0.5, media_diameter=0.04)  # 62.4 rpm
```

---

### `ball_mill_power_per_tonne_balls`

```python
ball_mill_power_per_tonne_balls(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Power draw of a wet overflow ball mill per tonne of grinding balls (Bond, as presented in Wills / AMIT 135): PM/MB = 15.6·D^0.3·Cs·(1 − 0.937·J)·(1 − 0.1/2^(9−10·Cs)) kW/t. Multiply by the ball charge mass (t) for total pinion power.

---

### `rod_mill_power_per_tonne_rods`

```python
rod_mill_power_per_tonne_rods(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Power draw of a rod mill per tonne of rods (Rowland & Kjos): PM/MR = 1.752·D^(1/3)·(6.3 − 5.4·J)·Cs kW/t.

---

## flotation

Batch flotation kinetics models and flotation bank (cells-in-series) recovery. Times in minutes, recoveries in percent, rate constants in 1/min.

### `fit_garcia_zuniga`

```python
fit_garcia_zuniga(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Fit the Garcia-Zuniga (1935) classical first-order model to batch flotation data: R(t) = Rmax·(1 − e^(−kt)). Rmax is constrained to the physical limit of 100%.

| Parameter | Type | Description |
|---|---|---|
| `times` | `list[float]` | Cumulative flotation times (min), strictly increasing |
| `recoveries` | `list[float]` | Cumulative recoveries (%) at each time |

**Returns:** [`FlotationKineticsResult`](#flotationkineticsresult)

```python
from metalurgia import fit_garcia_zuniga

fit = fit_garcia_zuniga([0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5])
print(f"Rmax={fit.r_max:.1f}%, k={fit.k:.2f} 1/min, R2={fit.r_squared:.4f}")
```

---

### `fit_klimpel`

```python
fit_klimpel(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Fit the Klimpel (1984) model — first-order with a rectangular distribution of rate constants: R(t) = Rmax·[1 − (1 − e^(−kt))/(kt)]. Often fits batch data better than the single-rate-constant model.

---

### `bank_recovery`

```python
bank_recovery(k: float, residence_time: float, n_cells: int = 1) -> float
```

Recovery of a bank of N perfectly mixed flotation cells in series (tanks-in-series model): R = 1 − (1 + k·τ/N)^(−N), where τ is the **total** bank residence time. For one cell this reduces to R = kτ/(1+kτ); as N grows it approaches the plug-flow limit 1 − e^(−kτ).

```python
from metalurgia import bank_recovery

r1 = bank_recovery(k=1.0, residence_time=4.0)            # 80.0 %
r4 = bank_recovery(k=1.0, residence_time=4.0, n_cells=4)  # 93.75 %
```

---

## Dataclasses

### `StreamBalance`

Represents the mass and volumetric balance of a single process stream.

| Attribute | Type | Description |
|---|---|---|
| `ore_tph` | `float` | Dry ore flow rate (t/h) |
| `water_m3h` | `float` | Water flow rate (m3/h) |
| `slurry_tph` | `float` | Total slurry mass flow rate (t/h) |
| `slurry_m3h` | `float` | Total slurry volumetric flow rate (m3/h) |
| `density` | `float` | Slurry density (t/m3) |
| `solids_vv` | `float` | Solids concentration by volume (%) |
| `solids_ww` | `float` | Solids concentration by weight (%) |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_series(name: str)` | `pandas.Series` | Convert the stream to a named pandas Series |

---

### `HydrocycloneResult`

Result of a hydrocyclone mass balance calculation.

| Attribute | Type | Description |
|---|---|---|
| `feed` | `StreamBalance` | Feed stream balance |
| `overflow` | `StreamBalance` | Overflow stream balance |
| `underflow` | `StreamBalance` | Underflow stream balance |
| `circulating_load` | `float` | Circulating load (dimensionless ratio) |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | All streams as rows in a DataFrame |

---

### `ConcentrateStream`

Represents a single stream (feed, concentrate, or tail) in a concentration mass balance.

| Attribute | Type | Description |
|---|---|---|
| `name` | `str` | Stream name (e.g. `"Feed"`, `"Concentrate 1"`, `"Tail"`) |
| `mass_tons` | `float` | Dry mass (tons) |
| `assays` | `dict` | Assay values keyed by element symbol |
| `element_masses` | `dict` | Contained element mass (tons) keyed by element symbol |
| `distributions` | `dict` | Distribution percentages keyed by element symbol |
| `ratio` | `float` | Concentration ratio relative to feed |

---

### `ConcentrateResult`

Result of a concentration mass balance calculation.

| Attribute | Type | Description |
|---|---|---|
| `streams` | `list[ConcentrateStream]` | All streams (feed, concentrates, tail) |
| `feed_tons_dry` | `float` | Dry feed tonnage |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | All streams and element data as a DataFrame |

---

### `GrindingCircuitResult`

Result of a grinding circuit mass balance calculation.

| Attribute | Type | Description |
|---|---|---|
| `streams` | `dict[str, StreamBalance]` | Named streams in the circuit |
| `circulating_load` | `float` | Circulating load (dimensionless ratio) |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | All streams as rows in a DataFrame |

---

## granulometry

Particle size distribution analysis: curve representation, Rosin-Rammler and Gaudin-Schumann model fitting, and log-log PSD plotting.

### `GranulometricCurve`

```python
GranulometricCurve(sizes: list[float], cum_passing: list[float])
```

Particle size distribution as cumulative percent passing. Accepts 3-25 mesh sizes. Auto-sorts by size ascending.

| Parameter | Type | Description |
|---|---|---|
| `sizes` | `list[float]` | Particle sizes in microns |
| `cum_passing` | `list[float]` | Cumulative percent passing for each size (0-100) |

Raises `ValueError` if fewer than 3 or more than 25 meshes, mismatched lengths, negative sizes, or values out of range.

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Sizes and cumulative passing as a DataFrame |
| `d_size(percent_passing, method="loglog")` | `float` | Size (microns) at the given cumulative percent passing, interpolated between the two bracketing data points |
| `d80(method="loglog")` | `float` | 80% passing size (F80 for a feed stream, P80 for a product stream) |
| `d50(method="loglog")` | `float` | Median size (50% passing) |

`method` selects the interpolation space: `"loglog"` (default — linear in log size vs log percent passing, consistent with the Bond / Gaudin-Schumann tradition of PSDs plotting as straight lines on log-log paper), `"semilog"` (log size vs percent), or `"linear"`. The GMG Bond Efficiency guideline (2021) leaves the interpolation method to each laboratory, so the choice is explicit here. Extrapolation outside the measured range raises `ValueError`.

```python
from metalurgia import GranulometricCurve

curve = GranulometricCurve(
    [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)
print(f"P80 = {curve.d80():.0f} um")
print(f"D50 = {curve.d50():.0f} um")
print(f"D25 = {curve.d_size(25):.0f} um")
```

---

### `fit_rosin_rammler`

```python
fit_rosin_rammler(curve: GranulometricCurve) -> RosinRammlerResult
```

Fit a Rosin-Rammler model: F(x) = 100 * (1 - exp(-(x/k)^n))

| Parameter | Type | Description |
|---|---|---|
| `curve` | `GranulometricCurve` | Input particle size distribution |

**Returns:** [`RosinRammlerResult`](#rosinrammlerresult)

```python
from metalurgia import GranulometricCurve, fit_rosin_rammler

curve = GranulometricCurve(
    [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)
result = fit_rosin_rammler(curve)
print(f"k={result.k:.1f}, n={result.n:.3f}, R²={result.r_squared:.4f}")
```

---

### `fit_gaudin_schumann`

```python
fit_gaudin_schumann(curve: GranulometricCurve) -> GaudinSchumannResult
```

Fit a Gaudin-Schumann model: F(x) = 100 * (x/k)^m

| Parameter | Type | Description |
|---|---|---|
| `curve` | `GranulometricCurve` | Input particle size distribution |

**Returns:** [`GaudinSchumannResult`](#gaudinschumannresult)

```python
from metalurgia import GranulometricCurve, fit_gaudin_schumann

curve = GranulometricCurve(
    [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)
result = fit_gaudin_schumann(curve)
print(f"k={result.k:.1f}, m={result.m:.3f}, R²={result.r_squared:.4f}")
```

---

### `GranulometryPlot`

```python
GranulometryPlot(title: str = "Particle Size Distribution", figsize: tuple = (10, 7))
```

Builder for log-log PSD plots. Supports multiple curves with optional RR/GGS overlays.

#### Methods

| Method | Returns | Description |
|---|---|---|
| `add_curve(curve, label="Exp", rr=False, ggs=False, color=None, marker=None)` | `self` | Add a curve |
| `add_hline(y, color="blue", linestyle="-", alpha=0.7)` | `self` | Add horizontal reference line |
| `add_vline(x, color="blue", linestyle="-", alpha=0.7)` | `self` | Add vertical reference line |
| `figure()` | `matplotlib.Figure` | Build and return matplotlib Figure |

```python
from metalurgia import GranulometricCurve, GranulometryPlot

curve = GranulometricCurve(
    [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)
plot = GranulometryPlot()
plot.add_curve(curve, label="Sample", rr=True, ggs=True)
fig = plot.figure()
fig.savefig("psd.png")
```

---

### `RosinRammlerResult`

Result of a Rosin-Rammler model fit.

| Attribute | Type | Description |
|---|---|---|
| `k` | `float` | Size modulus (microns) |
| `n` | `float` | Distribution modulus |
| `sizes` | `list[float]` | Particle sizes |
| `fitted_values` | `list[float]` | Fitted cumulative % passing |
| `r_squared` | `float` | Coefficient of determination |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Fit results as a DataFrame |
| `d_size(percent_passing)` | `float` | Model size at a given % passing: x = k·(ln(100/(100−F)))^(1/n) |
| `d80()` | `float` | Model 80% passing size: k·(ln 5)^(1/n) |
| `d50()` | `float` | Model median size: k·(ln 2)^(1/n) |

---

### `GaudinSchumannResult`

Result of a Gaudin-Schumann model fit.

| Attribute | Type | Description |
|---|---|---|
| `k` | `float` | Maximum particle size (microns) |
| `m` | `float` | Distribution modulus |
| `sizes` | `list[float]` | Particle sizes |
| `fitted_values` | `list[float]` | Fitted cumulative % passing |
| `r_squared` | `float` | Coefficient of determination |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Fit results as a DataFrame |
| `d_size(percent_passing)` | `float` | Model size at a given % passing: x = k·(F/100)^(1/m) |
| `d80()` | `float` | Model 80% passing size: k·0.8^(1/m) |
| `d50()` | `float` | Model median size: k·0.5^(1/m) |

---

### `FlotationKineticsResult`

Result of fitting a batch flotation kinetics model.

| Attribute | Type | Description |
|---|---|---|
| `model` | `str` | Model name ('Garcia-Zuniga (first-order)' or 'Klimpel') |
| `r_max` | `float` | Ultimate recovery R∞ (%) |
| `k` | `float` | Flotation rate constant (1/min) |
| `times` | `list[float]` | Flotation times used for fitting (min) |
| `fitted_values` | `list[float]` | Fitted cumulative recovery values (%) |
| `r_squared` | `float` | Coefficient of determination |

#### Methods

| Method | Returns | Description |
|---|---|---|
| `recovery_at(time)` | `float` | Recovery (%) predicted by the fitted model at a time (min) |
| `to_dataframe()` | `pandas.DataFrame` | Fit results as a DataFrame |
