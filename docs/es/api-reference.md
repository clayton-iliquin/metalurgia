# Referencia de API - metalurgia

Documentacion completa de todas las funciones y clases publicas de la biblioteca **metalurgia**.

---

## Tabla de contenido

- [Modulo conversions](#modulo-conversions)
- [Modulo recovery](#modulo-recovery)
- [Modulo hydrocyclone](#modulo-hydrocyclone)
- [Modulo concentration](#modulo-concentration)
- [Modulo grinding](#modulo-grinding)
  - [Circuito directo](#circuito-directo)
  - [Circuito inverso](#circuito-inverso)
  - [Circuito SAG](#circuito-sag)
- [Modulo comminution](#modulo-comminution)
- [Modulo flotation](#modulo-flotation)
- [Modulo granulometry](#modulo-granulometry)
- [Dataclasses](#dataclasses)
  - [StreamBalance](#streambalance)
  - [HydrocycloneResult](#hydrocycloneresult)
  - [ConcentrateStream](#concentratestream)
  - [ConcentrateResult](#concentrateresult)
  - [GrindingCircuitResult](#grindingcircuitresult)

---

## Modulo conversions

Funciones de conversion entre representaciones de pulpa y calculo de nivel de carga de molino.

```python
from metalurgia.conversions import solids_to_density, density_to_solids, mill_charge_level
```

### `solids_to_density`

Calcula la densidad de una pulpa a partir de la gravedad especifica del mineral y el porcentaje de solidos.

```python
def solids_to_density(specific_gravity: float, percent_solids: float) -> float
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `specific_gravity` | `float` | Gravedad especifica del mineral (adimensional) |
| `percent_solids` | `float` | Porcentaje de solidos en peso de la pulpa (%) |

**Retorno:** `float` — Densidad de la pulpa en t/m3.

**Ejemplo:**

```python
densidad = solids_to_density(2.7, 65)
```

---

### `density_to_solids`

Calcula el porcentaje de solidos de una pulpa a partir de la gravedad especifica del mineral y la densidad de la pulpa.

```python
def density_to_solids(specific_gravity: float, pulp_density: float) -> float
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `specific_gravity` | `float` | Gravedad especifica del mineral (adimensional) |
| `pulp_density` | `float` | Densidad de la pulpa (t/m3) |

**Retorno:** `float` — Porcentaje de solidos en peso (%).

**Ejemplo:**

```python
porcentaje = density_to_solids(2.7, 1.8)
```

---

### `mill_charge_level`

Calcula el nivel de carga de un molino a partir de la altura libre y el diametro interno.

```python
def mill_charge_level(free_height: float, diameter: float) -> float
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `free_height` | `float` | Altura libre medida desde la parte superior de la carga hasta la corona del molino (m) |
| `diameter` | `float` | Diametro interno del molino (m) |

**Retorno:** `float` — Nivel de carga del molino (%).

**Ejemplo:**

```python
nivel = mill_charge_level(1.2, 3.6)
```

---

## Modulo recovery

Calculo de recuperacion metalurgica.

```python
from metalurgia.recovery import metal_recovery
```

### `metal_recovery`

Calcula la recuperacion metalica mediante la formula de dos productos, utilizando las leyes de alimentacion, cola y concentrado.

```python
def metal_recovery(feed_assay: float, tail_assay: float, concentrate_assay: float) -> float
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `feed_assay` | `float` | Ley del elemento en la alimentacion (%) |
| `tail_assay` | `float` | Ley del elemento en la cola o relave (%) |
| `concentrate_assay` | `float` | Ley del elemento en el concentrado (%) |

**Retorno:** `float` — Recuperacion metalica (%).

**Ejemplo:**

```python
recuperacion = metal_recovery(1.5, 0.1, 25.0)
```

---

## Modulo hydrocyclone

Funciones para el calculo de carga circulante y balance de hidrociclones.

```python
from metalurgia.hydrocyclone import circulating_load, hydrocyclone_balance
```

### `circulating_load`

Calcula la carga circulante de un hidrociclon a partir de los porcentajes de solidos de los tres flujos.

```python
def circulating_load(sol_overflow: float, sol_underflow: float, sol_feed: float) -> float
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `sol_overflow` | `float` | Porcentaje de solidos en el overflow (%) |
| `sol_underflow` | `float` | Porcentaje de solidos en el underflow (%) |
| `sol_feed` | `float` | Porcentaje de solidos en la alimentacion (%) |

**Retorno:** `float` — Carga circulante (%).

**Ejemplo:**

```python
cc = circulating_load(30, 70, 45)
```

---

### `hydrocyclone_balance`

Realiza el balance completo de masa y agua de un hidrociclon, retornando los flujos de alimentacion, overflow y underflow con todas sus propiedades.

```python
def hydrocyclone_balance(
    feed_tph: float,
    *,
    specific_gravity: float,
    sol_feed: float,
    sol_underflow: float,
    sol_overflow: float
) -> HydrocycloneResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `feed_tph` | `float` | Tonelaje de mineral seco en la alimentacion (tph) |
| `specific_gravity` | `float` | Gravedad especifica del mineral (adimensional) |
| `sol_feed` | `float` | Porcentaje de solidos en la alimentacion (%) |
| `sol_underflow` | `float` | Porcentaje de solidos en el underflow (%) |
| `sol_overflow` | `float` | Porcentaje de solidos en el overflow (%) |

**Retorno:** [`HydrocycloneResult`](#hydrocycloneresult) — Objeto con los balances de cada flujo y la carga circulante.

**Ejemplo:**

```python
resultado = hydrocyclone_balance(
    100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
)
print(resultado.circulating_load)
df = resultado.to_dataframe()
```

---

## Modulo concentration

Funciones para realizar balances metalurgicos en plantas de concentracion con uno, dos o tres concentrados.

```python
from metalurgia.concentration import (
    balance_1_concentrate,
    balance_2_concentrates,
    balance_3_concentrates,
)
```

### `balance_1_concentrate`

Realiza el balance metalurgico para una planta que produce un solo concentrado.

```python
def balance_1_concentrate(
    feed_tons: float,
    *,
    feed_humidity: float,
    element: str,
    feed_assay: float,
    concentrate_assay: float,
    tail_assay: float
) -> ConcentrateResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `feed_tons` | `float` | Tonelaje de alimentacion humeda (t) |
| `feed_humidity` | `float` | Humedad de la alimentacion (%) |
| `element` | `str` | Simbolo del elemento (por ejemplo, `"Cu"`, `"Zn"`) |
| `feed_assay` | `float` | Ley del elemento en la alimentacion (%) |
| `concentrate_assay` | `float` | Ley del elemento en el concentrado (%) |
| `tail_assay` | `float` | Ley del elemento en la cola (%) |

**Retorno:** [`ConcentrateResult`](#concentrateresult) — Objeto con los flujos del balance y el tonelaje seco de alimentacion.

**Ejemplo:**

```python
resultado = balance_1_concentrate(
    1000, feed_humidity=8, element="Cu",
    feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
)
df = resultado.to_dataframe()
```

---

### `balance_2_concentrates`

Realiza el balance metalurgico para una planta que produce dos concentrados a partir de dos elementos.

```python
def balance_2_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str],
    feed_assays: tuple[float, float],
    conc1_assays: tuple[float, float],
    conc2_assays: tuple[float, float],
    tail_assays: tuple[float, float]
) -> ConcentrateResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `feed_tons` | `float` | Tonelaje de alimentacion humeda (t) |
| `feed_humidity` | `float` | Humedad de la alimentacion (%) |
| `elements` | `tuple[str, str]` | Tupla con los simbolos de los dos elementos (por ejemplo, `("Cu", "Zn")`) |
| `feed_assays` | `tuple[float, float]` | Leyes de los dos elementos en la alimentacion (%) |
| `conc1_assays` | `tuple[float, float]` | Leyes de los dos elementos en el concentrado 1 (%) |
| `conc2_assays` | `tuple[float, float]` | Leyes de los dos elementos en el concentrado 2 (%) |
| `tail_assays` | `tuple[float, float]` | Leyes de los dos elementos en la cola (%) |

**Retorno:** [`ConcentrateResult`](#concentrateresult) — Objeto con los flujos del balance y el tonelaje seco de alimentacion.

**Ejemplo:**

```python
resultado = balance_2_concentrates(
    feed_tons=5000,
    feed_humidity=6,
    elements=("Cu", "Zn"),
    feed_assays=(1.2, 3.5),
    conc1_assays=(28.0, 2.0),
    conc2_assays=(1.5, 55.0),
    tail_assays=(0.08, 0.3),
)
df = resultado.to_dataframe()
```

---

### `balance_3_concentrates`

Realiza el balance metalurgico para una planta que produce tres concentrados a partir de tres elementos.

```python
def balance_3_concentrates(
    feed_tons: float,
    *,
    feed_humidity: float,
    elements: tuple[str, str, str],
    feed_assays: tuple[float, float, float],
    conc1_assays: tuple[float, float, float],
    conc2_assays: tuple[float, float, float],
    conc3_assays: tuple[float, float, float],
    tail_assays: tuple[float, float, float]
) -> ConcentrateResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `feed_tons` | `float` | Tonelaje de alimentacion seca (t) |
| `elements` | `tuple[str, str, str]` | Tupla con los simbolos de los tres elementos (por ejemplo, `("Cu", "Pb", "Zn")`) |
| `feed_assays` | `tuple[float, float, float]` | Leyes de los tres elementos en la alimentacion (%) |
| `conc1_assays` | `tuple[float, float, float]` | Leyes de los tres elementos en el concentrado 1 (%) |
| `conc2_assays` | `tuple[float, float, float]` | Leyes de los tres elementos en el concentrado 2 (%) |
| `conc3_assays` | `tuple[float, float, float]` | Leyes de los tres elementos en el concentrado 3 (%) |
| `tail_assays` | `tuple[float, float, float]` | Leyes de los tres elementos en la cola (%) |

**Retorno:** [`ConcentrateResult`](#concentrateresult) — Objeto con los flujos del balance y el tonelaje seco de alimentacion.

**Ejemplo:**

```python
resultado = balance_3_concentrates(
    feed_tons=10000,
    elements=("Cu", "Pb", "Zn"),
    feed_assays=(0.8, 2.5, 5.0),
    conc1_assays=(25.0, 1.0, 2.0),
    conc2_assays=(0.5, 65.0, 3.0),
    conc3_assays=(1.0, 1.5, 55.0),
    tail_assays=(0.05, 0.2, 0.3),
)
df = resultado.to_dataframe()
```

---

## Modulo grinding

Funciones para el balance de circuitos de molienda. Se divide en tres submodulos segun el tipo de circuito.

### Circuito directo

```python
from metalurgia.grinding.direct import direct_circuit_balance
```

#### `direct_circuit_balance`

Realiza el balance de masa y agua de un circuito de molienda directo (molino de bolas con clasificacion en hidrociclon).

```python
def direct_circuit_balance(
    fresh_feed,
    *,
    moisture,
    specific_gravity,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge
) -> GrindingCircuitResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `fresh_feed` | `float` | Alimentacion fresca de mineral (tph) |
| `moisture` | `float` | Humedad de la alimentacion fresca (%) |
| `specific_gravity` | `float` | Gravedad especifica del mineral (adimensional) |
| `sol_overflow` | `float` | Porcentaje de solidos en el overflow del hidrociclon (%) |
| `sol_underflow` | `float` | Porcentaje de solidos en el underflow del hidrociclon (%) |
| `sol_feed` | `float` | Porcentaje de solidos en la alimentacion del hidrociclon (%) |
| `sol_discharge` | `float` | Porcentaje de solidos en la descarga del molino (%) |

**Retorno:** [`GrindingCircuitResult`](#grindingcircuitresult) — Objeto con los flujos del circuito y la carga circulante.

**Ejemplo:**

```python
resultado = direct_circuit_balance(
    200, moisture=5, specific_gravity=2.7,
    sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
)
print(resultado.circulating_load)
df = resultado.to_dataframe()
```

---

### Circuito inverso

```python
from metalurgia.grinding.reverse import reverse_circuit_balance
```

#### `reverse_circuit_balance`

Realiza el balance de masa y agua de un circuito de molienda inverso (clasificacion antes del molino de bolas).

```python
def reverse_circuit_balance(
    fresh_feed,
    *,
    moisture,
    specific_gravity,
    sol_overflow,
    sol_underflow,
    sol_feed,
    sol_discharge
) -> GrindingCircuitResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `fresh_feed` | `float` | Alimentacion fresca de mineral (tph) |
| `moisture` | `float` | Humedad de la alimentacion fresca (%) |
| `specific_gravity` | `float` | Gravedad especifica del mineral (adimensional) |
| `sol_overflow` | `float` | Porcentaje de solidos en el overflow del hidrociclon (%) |
| `sol_underflow` | `float` | Porcentaje de solidos en el underflow del hidrociclon (%) |
| `sol_feed` | `float` | Porcentaje de solidos en la alimentacion del hidrociclon (%) |
| `sol_discharge` | `float` | Porcentaje de solidos en la descarga del molino (%) |

**Retorno:** [`GrindingCircuitResult`](#grindingcircuitresult) — Objeto con los flujos del circuito y la carga circulante.

**Ejemplo:**

```python
resultado = reverse_circuit_balance(
    200, moisture=5, specific_gravity=2.7,
    sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
)
df = resultado.to_dataframe()
```

---

### Circuito SAG

```python
from metalurgia.grinding.sag import sag_circuit_balance
```

#### `sag_circuit_balance`

Realiza el balance de masa y agua de un circuito SAG (molino SAG + molino de bolas con clasificacion).

```python
def sag_circuit_balance(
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
    sol_discharge
) -> GrindingCircuitResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `fresh_charge` | `float` | Carga fresca al molino SAG (tph) |
| `moisture` | `float` | Humedad de la carga fresca (%) |
| `specific_gravity` | `float` | Gravedad especifica del mineral (adimensional) |
| `sag_solid_discharge` | `float` | Porcentaje de solidos en la descarga del SAG (%) |
| `cc_pebbles` | `float` | Tonelaje de pebbles recirculados al chancador (tph) |
| `moisture_pebbles` | `float` | Humedad de los pebbles (%) |
| `sol_overflow` | `float` | Porcentaje de solidos en el overflow del hidrociclon (%) |
| `sol_underflow` | `float` | Porcentaje de solidos en el underflow del hidrociclon (%) |
| `sol_feed` | `float` | Porcentaje de solidos en la alimentacion del hidrociclon (%) |
| `sol_discharge` | `float` | Porcentaje de solidos en la descarga del molino de bolas (%) |

**Retorno:** [`GrindingCircuitResult`](#grindingcircuitresult) — Objeto con los flujos del circuito y la carga circulante.

**Ejemplo:**

```python
resultado = sag_circuit_balance(
    fresh_charge=1500,
    moisture=4,
    specific_gravity=2.75,
    sag_solid_discharge=80,
    cc_pebbles=50,
    moisture_pebbles=3,
    sol_overflow=30,
    sol_underflow=70,
    sol_feed=45,
    sol_discharge=75,
)
df = resultado.to_dataframe()
```

---

## Modulo comminution

Indice de trabajo de Bond, energia de molienda y potencia de molinos. Las formulas siguen la guia GMG *Determining the Bond Efficiency of Industrial Grinding Circuits* (rev. 2021), Bond (1961) y Rowland & Kjos (Allis-Chalmers). Unidades: tamanos en micrones, energia en kWh/t (metrica), potencia en kW, tonelaje en t/h, dimensiones de molino en metros.

### `bond_specific_energy`

```python
bond_specific_energy(work_index: float, f80: float, p80: float) -> float
```

Energia especifica para moler de F80 a P80 (tercera teoria de Bond): W = Wi·(10/√P80 − 10/√F80).

| Parametro | Tipo | Descripcion |
|---|---|---|
| `work_index` | `float` | Indice de trabajo de Bond Wi (kWh/t, metrico) |
| `f80` | `float` | Tamano al 80% pasante de la alimentacion (micrones) |
| `p80` | `float` | Tamano al 80% pasante del producto (micrones) |

**Retorno:** `float` — Energia especifica W (kWh/t).

```python
from metalurgia import bond_specific_energy

w = bond_specific_energy(work_index=16.1, f80=1000, p80=212)  # 5.97 kWh/t
```

---

### `bond_mill_power`

```python
bond_mill_power(work_index: float, f80: float, p80: float, throughput_tph: float) -> float
```

Potencia de molienda requerida para un tonelaje dado: P (kW) = W (kWh/t) × T (t/h).

**Retorno:** `float` — Potencia en el pinon del molino (kW).

---

### `specific_energy_from_power`

```python
specific_energy_from_power(power_kw: float, throughput_tph: float) -> float
```

Energia especifica de un circuito en operacion (GMG ec. 1): W = P / T.

---

### `operating_work_index`

```python
operating_work_index(power_kw: float, throughput_tph: float, f80: float, p80: float) -> float
```

Indice de trabajo operativo real de un circuito (GMG ec. 2): Wio = W / (10/√P80 − 10/√F80).

```python
from metalurgia import operating_work_index

wio = operating_work_index(3150, 450, f80=2500, p80=212)  # 14.4 kWh/t
```

---

### `wi_efficiency_ratio`

```python
wi_efficiency_ratio(wi_standard: float, wi_operating: float) -> float
```

Razon de eficiencia del indice de trabajo (GMG ec. 4): WiSTD / WioACT. Una razon de 1.0 significa que el circuito rinde igual que el circuito estandar de Bond; debajo de 1.0 consume mas energia por tonelada.

---

### `bond_ball_mill_work_index`

```python
bond_ball_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Indice de trabajo de molino de bolas a partir del ensayo estandar de moliendabilidad (GMG ec. 13): WiBM = 1.1023×44.5 / (P100^0.23 · gpr^0.82 · (10/√P80 − 10/√F80)). Resultado en base tonelada metrica; dividir entre 1.1023 para toneladas cortas.

| Parametro | Tipo | Descripcion |
|---|---|---|
| `p100` | `float` | Abertura de la malla de corte del ensayo (micrones) |
| `gpr` | `float` | Gramos netos de finos producidos por revolucion en equilibrio |
| `f80` | `float` | Tamano al 80% pasante de la alimentacion del ensayo (micrones) |
| `p80` | `float` | Tamano al 80% pasante del producto del ensayo (micrones) |

```python
from metalurgia import bond_ball_mill_work_index

wi = bond_ball_mill_work_index(p100=106, gpr=1.825, f80=2946, p80=80)  # 11.0 kWh/t
```

---

### `bond_rod_mill_work_index`

```python
bond_rod_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Indice de trabajo de molino de barras a partir del ensayo estandar (GMG ec. 12): WiRM = 1.1023×62 / (P100^0.23 · gpr^0.625 · (10/√P80 − 10/√F80)).

---

### `mill_critical_speed`

```python
mill_critical_speed(diameter: float, media_diameter: float = 0.0) -> float
```

Velocidad critica de un molino rotatorio: Nc = 42.3/√(D − d) rpm. Los molinos operan tipicamente al 65–80% de la velocidad critica.

```python
from metalurgia import mill_critical_speed

nc = mill_critical_speed(diameter=0.5, media_diameter=0.04)  # 62.4 rpm
```

---

### `ball_mill_power_per_tonne_balls`

```python
ball_mill_power_per_tonne_balls(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Potencia de un molino de bolas de rebose humedo por tonelada de bolas (Bond, segun Wills / AMIT 135): PM/MB = 15.6·D^0.3·Cs·(1 − 0.937·J)·(1 − 0.1/2^(9−10·Cs)) kW/t. Multiplicar por la masa de la carga de bolas (t) para la potencia total en el pinon.

---

### `rod_mill_power_per_tonne_rods`

```python
rod_mill_power_per_tonne_rods(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Potencia de un molino de barras por tonelada de barras (Rowland & Kjos): PM/MR = 1.752·D^(1/3)·(6.3 − 5.4·J)·Cs kW/t.

---

## Modulo flotation

Modelos de cinetica de flotacion batch y recuperacion de bancos de celdas en serie. Tiempos en minutos, recuperaciones en porcentaje, constantes de velocidad en 1/min.

### `fit_garcia_zuniga`

```python
fit_garcia_zuniga(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Ajusta el modelo clasico de primer orden de Garcia-Zuniga (1935) a datos de flotacion batch: R(t) = Rmax·(1 − e^(−kt)). Rmax esta restringido al limite fisico de 100%.

| Parametro | Tipo | Descripcion |
|---|---|---|
| `times` | `list[float]` | Tiempos acumulados de flotacion (min), estrictamente crecientes |
| `recoveries` | `list[float]` | Recuperaciones acumuladas (%) en cada tiempo |

**Retorno:** [`FlotationKineticsResult`](#flotationkineticsresult)

```python
from metalurgia import fit_garcia_zuniga

ajuste = fit_garcia_zuniga([0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5])
print(f"Rmax={ajuste.r_max:.1f}%, k={ajuste.k:.2f} 1/min, R2={ajuste.r_squared:.4f}")
```

---

### `fit_klimpel`

```python
fit_klimpel(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Ajusta el modelo de Klimpel (1984) — primer orden con distribucion rectangular de constantes de velocidad: R(t) = Rmax·[1 − (1 − e^(−kt))/(kt)]. Suele ajustar mejor los datos batch que el modelo de constante unica.

---

### `bank_recovery`

```python
bank_recovery(k: float, residence_time: float, n_cells: int = 1) -> float
```

Recuperacion de un banco de N celdas de flotacion perfectamente mezcladas en serie (modelo tanks-in-series): R = 1 − (1 + k·τ/N)^(−N), donde τ es el tiempo de residencia **total** del banco. Para una celda se reduce a R = kτ/(1+kτ); al crecer N se aproxima al limite de flujo piston 1 − e^(−kτ).

```python
from metalurgia import bank_recovery

r1 = bank_recovery(k=1.0, residence_time=4.0)             # 80.0 %
r4 = bank_recovery(k=1.0, residence_time=4.0, n_cells=4)  # 93.75 %
```

---

## Dataclasses

Clases de datos utilizadas como valores de retorno por las funciones de balance.

### `StreamBalance`

Representa un flujo de pulpa con todas sus propiedades fisicas.

```python
from metalurgia._types import StreamBalance
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `ore_tph` | `float` | Tonelaje de mineral seco (tph) |
| `water_m3h` | `float` | Caudal de agua (m3/h) |
| `slurry_tph` | `float` | Tonelaje total de pulpa (tph) |
| `slurry_m3h` | `float` | Caudal volumetrico de pulpa (m3/h) |
| `density` | `float` | Densidad de la pulpa (t/m3) |
| `solids_vv` | `float` | Concentracion de solidos en volumen (%) |
| `solids_ww` | `float` | Concentracion de solidos en peso (%) |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_series(name)` | `pandas.Series` | Convierte el flujo en una Serie de pandas con el nombre indicado |

**Ejemplo:**

```python
serie = flujo.to_series("Alimentacion")
print(serie)
```

---

### `HydrocycloneResult`

Resultado del balance de un hidrociclon. Contiene los tres flujos principales y la carga circulante.

```python
from metalurgia._types import HydrocycloneResult
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `feed` | `StreamBalance` | Flujo de alimentacion al hidrociclon |
| `overflow` | `StreamBalance` | Flujo de overflow (producto fino) |
| `underflow` | `StreamBalance` | Flujo de underflow (producto grueso) |
| `circulating_load` | `float` | Carga circulante (razon adimensional) |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Retorna un DataFrame con los tres flujos como columnas |

**Ejemplo:**

```python
resultado = hydrocyclone_balance(
    100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
)
df = resultado.to_dataframe()
print(df)
```

---

### `ConcentrateStream`

Representa un flujo dentro de un balance de concentracion (alimentacion, concentrado o cola).

```python
from metalurgia._types import ConcentrateStream
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `name` | `str` | Nombre del flujo (por ejemplo, `"Feed"`, `"Concentrate 1"`, `"Tail"`) |
| `mass_tons` | `float` | Masa del flujo (toneladas secas) |
| `assays` | `dict` | Diccionario con las leyes por elemento (%) |
| `element_masses` | `dict` | Diccionario con la masa de cada elemento (toneladas) |
| `distributions` | `dict` | Diccionario con la distribucion de cada elemento (%) |
| `ratio` | `float` | Razon de concentracion respecto a la alimentacion |

**Ejemplo:**

```python
for stream in resultado.streams:
    # ratio es None para la alimentacion (Feed) y la cola (Tail)
    razon = f", Razon: {stream.ratio:.2f}" if stream.ratio is not None else ""
    print(f"{stream.name}: {stream.mass_tons:.1f} t{razon}")
    for elem, ley in stream.assays.items():
        print(f"  {elem}: {ley:.2f}% (Dist: {stream.distributions[elem]:.1f}%)")
```

---

### `ConcentrateResult`

Resultado de un balance de concentracion. Contiene la lista de flujos y el tonelaje seco de alimentacion.

```python
from metalurgia._types import ConcentrateResult
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `streams` | `list[ConcentrateStream]` | Lista de flujos del balance (alimentacion, concentrados y cola) |
| `feed_tons_dry` | `float` | Tonelaje seco de alimentacion (t) |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Retorna un DataFrame con todos los flujos y sus propiedades |

**Ejemplo:**

```python
resultado = balance_1_concentrate(
    1000, feed_humidity=8, element="Cu",
    feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
)
df = resultado.to_dataframe()
print(df)
```

---

### `GrindingCircuitResult`

Resultado del balance de un circuito de molienda. Contiene un diccionario de flujos y la carga circulante.

```python
from metalurgia._types import GrindingCircuitResult
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `streams` | `dict[str, StreamBalance]` | Diccionario de flujos del circuito, indexados por nombre (por ejemplo, `"fresh_feed"`, `"mill_discharge"`, `"cyclone_feed"`, `"overflow"`, `"underflow"`) |
| `circulating_load` | `float` | Carga circulante del circuito (razon adimensional) |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Retorna un DataFrame con todos los flujos del circuito como columnas |

**Ejemplo:**

```python
resultado = direct_circuit_balance(
    200, moisture=5, specific_gravity=2.7,
    sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
)

# Acceder a un flujo especifico
descarga = resultado.streams["Mill Discharge"]
print(f"Descarga del molino: {descarga.ore_tph:.1f} tph, Densidad: {descarga.density:.2f} t/m3")

# Balance completo
df = resultado.to_dataframe()
print(df)
```

---

## Modulo granulometry

Funciones y clases para analisis granulometrico, ajuste de modelos de distribucion de tamano de particula y generacion de graficos.

```python
from metalurgia import GranulometricCurve, fit_rosin_rammler, fit_gaudin_schumann, GranulometryPlot
```

### `GranulometricCurve`

Distribucion granulometrica representada como porcentaje acumulado pasante. Acepta de 3 a 25 mallas. Ordena automaticamente por tamano ascendente.

```python
GranulometricCurve(sizes: list[float], cum_passing: list[float])
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `sizes` | `list[float]` | Tamanos de particula en micrones |
| `cum_passing` | `list[float]` | Porcentaje acumulado pasante para cada tamano (0-100) |

Lanza `ValueError` si hay menos de 3 o mas de 25 mallas, longitudes diferentes, tamanos negativos o valores fuera de rango.

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Convierte la curva granulometrica en un DataFrame de pandas |
| `d_size(percent_passing, method="loglog")` | `float` | Tamano (micrones) al porcentaje acumulado pasante indicado, interpolado entre los dos puntos que lo encierran |
| `d80(method="loglog")` | `float` | Tamano al 80% pasante (F80 para alimentacion, P80 para producto) |
| `d50(method="loglog")` | `float` | Tamano mediano (50% pasante) |

`method` selecciona el espacio de interpolacion: `"loglog"` (por defecto — lineal en log tamano vs log porcentaje pasante, consistente con la tradicion Bond / Gaudin-Schumann de graficar las distribuciones como rectas en papel log-log), `"semilog"` (log tamano vs porcentaje) o `"linear"`. La guia GMG de Eficiencia Bond (2021) deja el metodo de interpolacion a criterio de cada laboratorio, por eso aqui la eleccion es explicita. Extrapolar fuera del rango medido lanza `ValueError`.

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

Ajusta un modelo Rosin-Rammler a una curva granulometrica: F(x) = 100 * (1 - exp(-(x/k)^n))

```python
def fit_rosin_rammler(curve: GranulometricCurve) -> RosinRammlerResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `curve` | `GranulometricCurve` | Distribucion granulometrica de entrada |

**Retorno:** [`RosinRammlerResult`](#rosinrammlerresult) — Resultado del ajuste con parametros del modelo y bondad de ajuste.

**Ejemplo:**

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

Ajusta un modelo Gaudin-Schumann a una curva granulometrica: F(x) = 100 * (x/k)^m

```python
def fit_gaudin_schumann(curve: GranulometricCurve) -> GaudinSchumannResult
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `curve` | `GranulometricCurve` | Distribucion granulometrica de entrada |

**Retorno:** [`GaudinSchumannResult`](#gaudinschumannresult) — Resultado del ajuste con parametros del modelo y bondad de ajuste.

**Ejemplo:**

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

Constructor de graficos log-log de distribucion granulometrica. Soporta multiples curvas con superposicion opcional de modelos Rosin-Rammler y Gaudin-Schumann.

```python
GranulometryPlot(title: str = "Particle Size Distribution", figsize: tuple = (10, 7))
```

**Parametros:**

| Parametro | Tipo | Descripcion |
|---|---|---|
| `title` | `str` | Titulo del grafico (por defecto `"Particle Size Distribution"`) |
| `figsize` | `tuple` | Tamano de la figura en pulgadas (por defecto `(10, 7)`) |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `add_curve(curve, label="Exp", rr=False, ggs=False, color=None, marker=None)` | `None` | Agrega una curva granulometrica al grafico, con superposicion opcional de modelos RR/GGS |
| `add_hline(y, color="blue", linestyle="-", alpha=0.7)` | `None` | Agrega una linea horizontal de referencia |
| `add_vline(x, color="blue", linestyle="-", alpha=0.7)` | `None` | Agrega una linea vertical de referencia |
| `figure()` | `matplotlib.figure.Figure` | Construye y devuelve el objeto Figure de matplotlib |

**Ejemplo:**

```python
from metalurgia import GranulometricCurve, GranulometryPlot

curve = GranulometricCurve(
    [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)
plot = GranulometryPlot()
plot.add_curve(curve, label="Muestra", rr=True, ggs=True)
fig = plot.figure()
fig.savefig("psd.png")
```

---

### `RosinRammlerResult`

Resultado del ajuste de un modelo Rosin-Rammler.

```python
from metalurgia._types import RosinRammlerResult
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `k` | `float` | Modulo de tamano (micrones) |
| `n` | `float` | Modulo de distribucion |
| `sizes` | `list[float]` | Tamanos de particula |
| `fitted_values` | `list[float]` | Porcentaje acumulado pasante ajustado |
| `r_squared` | `float` | Coeficiente de determinacion |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Convierte el resultado en un DataFrame de pandas |
| `d_size(percent_passing)` | `float` | Tamano del modelo al % pasante dado: x = k·(ln(100/(100−F)))^(1/n) |
| `d80()` | `float` | Tamano al 80% pasante del modelo: k·(ln 5)^(1/n) |
| `d50()` | `float` | Tamano mediano del modelo: k·(ln 2)^(1/n) |

---

### `GaudinSchumannResult`

Resultado del ajuste de un modelo Gaudin-Schumann.

```python
from metalurgia._types import GaudinSchumannResult
```

**Atributos:**

| Atributo | Tipo | Descripcion |
|---|---|---|
| `k` | `float` | Tamano maximo de particula (micrones) |
| `m` | `float` | Modulo de distribucion |
| `sizes` | `list[float]` | Tamanos de particula |
| `fitted_values` | `list[float]` | Porcentaje acumulado pasante ajustado |
| `r_squared` | `float` | Coeficiente de determinacion |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `to_dataframe()` | `pandas.DataFrame` | Convierte el resultado en un DataFrame de pandas |
| `d_size(percent_passing)` | `float` | Tamano del modelo al % pasante dado: x = k·(F/100)^(1/m) |
| `d80()` | `float` | Tamano al 80% pasante del modelo: k·0.8^(1/m) |
| `d50()` | `float` | Tamano mediano del modelo: k·0.5^(1/m) |

---

### `FlotationKineticsResult`

Resultado del ajuste de un modelo de cinetica de flotacion batch.

| Atributo | Tipo | Descripcion |
|---|---|---|
| `model` | `str` | Nombre del modelo ('Garcia-Zuniga (first-order)' o 'Klimpel') |
| `r_max` | `float` | Recuperacion maxima R∞ (%) |
| `k` | `float` | Constante de velocidad de flotacion (1/min) |
| `times` | `list[float]` | Tiempos de flotacion usados en el ajuste (min) |
| `fitted_values` | `list[float]` | Recuperaciones acumuladas ajustadas (%) |
| `r_squared` | `float` | Coeficiente de determinacion |

**Metodos:**

| Metodo | Retorno | Descripcion |
|---|---|---|
| `recovery_at(time)` | `float` | Recuperacion (%) predicha por el modelo ajustado a un tiempo (min) |
| `to_dataframe()` | `pandas.DataFrame` | Convierte el resultado en un DataFrame de pandas |
