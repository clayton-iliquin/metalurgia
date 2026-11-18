# Referencia de API - metalurgia

Documentacion completa de todas las funciones y clases publicas de la biblioteca **metalurgia**.

---

## Tabla de contenido

- [Modulo core (v2)](#modulo-core-v2)
- [Modulo units (v2)](#modulo-units-v2)
- [Modulo conversions (unidades)](#modulo-conversions-unidades)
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

## Modulo core (v2)

`metalurgia.core` contiene la corriente de proceso y sus operaciones basicas (hito H1).
Diseno: registros de decision [003](../decisions/003-especies-minerales.md) y
[007](../decisions/007-diseno-stream.md). Todos los argumentos van por nombre; una
entrada fisicamente imposible levanta `ValueError` con el nombre del argumento.

### `SizeSeries`

Aberturas de malla en um, estrictamente descendentes. `n` mallas definen `n + 1` clases
de tamano: la clase 0 es lo retenido sobre la malla mayor y la ultima es el fino bajo
la malla menor.

| Constructor | Descripcion |
|---|---|
| `SizeSeries(sizes_um=[...])` | Serie personalizada |
| `SizeSeries.geometric(top_um=, ratio=, n_sieves=)` | `top_um`, `top_um / ratio`, … |
| `SizeSeries.sqrt2(top_um=, n_sieves=)` | Razon raiz de 2, la serie por defecto |
| `SizeSeries.tyler(coarsest_mesh=, finest_mesh=, intermediate=False)` | Mallas Tyler de 2,5 a 400 |

Atributos y metodos: `sizes_um`, `n_sieves`, `n_classes`, `as_array()`,
`class_bounds_um()`, `to_dict()`, `from_dict()`.

```pycon
>>> from metalurgia.core import SizeSeries
>>> tyler = SizeSeries.tyler(coarsest_mesh=10, finest_mesh=200)
>>> print([round(malla, 1) for malla in tyler.sizes_um], tyler.n_classes)
[1666.7, 1178.6, 833.4, 589.3, 416.7, 294.6, 208.3, 147.3, 104.2, 73.7] 11

```

### `Stream`

```python
Stream(*, size_series: SizeSeries, solids_tph, water_m3h: float, solids_density_tm3: float, assays: Mapping[str, Assay] = {})
```

| Campo | Unidad | Descripcion |
|---|---|---|
| `size_series` | — | Serie de mallas comun al circuito |
| `solids_tph` | t/h | Solidos secos por clase de tamano (`n_classes` valores) |
| `water_m3h` | m3/h | Agua (densidad 1 t/m3) |
| `solids_density_tm3` | t/m3 | Densidad de los solidos secos |
| `assays` | `%`, `g/t`, `ppm` | Opcional: `{elemento: Assay(unit=, values=[una por clase])}` |

Constructores: `Stream.from_passing(size_series=, passing_pct=, solids_tph=,
solids_density_tm3=, water_m3h= | solids_pct= | dilution_ratio=, assays=)` y
`Stream.from_retained(..., retained=, ...)` (masa retenida por clase, en cualquier
unidad). Se da exactamente uno de `water_m3h`, `solids_pct` y `dilution_ratio` (masa de
agua por masa de solidos; registro de decision 016).

**Propiedades derivadas** (se calculan desde las primarias, nunca se guardan):
`total_solids_tph`, `pulp_tph`, `solids_m3h`, `pulp_m3h`, `solids_pct`,
`solids_vol_pct`, `pulp_density_tm3`, `solids_concentration_gpl`, `dilution_ratio`,
`retained_frac`,
`passing_pct`, `p80_um`, `p50_um`, `passing_size_um(percent_passing=, method="loglog")`,
`elements`, `assay(element)`, `metal_tph(element)`, `metal_tph_by_class(element)`,
`fit_rosin_rammler(method=)`, `fit_gaudin_schuhmann(method=)`.

**Operaciones** (devuelven corrientes nuevas): `split_by_fraction(fraction=)`,
`split_by_partition(partition_frac=, water_frac=)` (ambas devuelven
`StreamSplit(first=, second=)`), `add_water(water_m3h=)`, `with_water(water_m3h=)`,
`with_solids_pct(solids_pct=)`, `scaled(factor=)` y `mix(streams=[...])`.

**Comparacion y JSON:** `==` es igualdad exacta de las primarias;
`isclose(other, rel_tol=1e-9, abs_tol=1e-12)` compara con tolerancia; `to_dict()` /
`from_dict()` usan JSON puro.

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> mallas = SizeSeries(sizes_um=[1000, 500, 250])
>>> a = Stream(size_series=mallas, solids_tph=[0, 30, 40, 30], water_m3h=50,
...            solids_density_tm3=2.7, assays={"Cu": Assay(unit="%", values=[0, 0.8, 1.0, 1.4])})
>>> b = Stream(size_series=mallas, solids_tph=[0, 10, 20, 70], water_m3h=150,
...            solids_density_tm3=3.1, assays={"Cu": Assay(unit="%", values=[0, 0.5, 0.6, 0.7])})
>>> m = mix(streams=[a, b])
>>> print(m.solids_tph.tolist(), m.water_m3h, round(m.solids_density_tm3, 4))
[0.0, 40.0, 60.0, 100.0] 200.0 2.8862
>>> print(round(m.assay("Cu"), 4), round(m.metal_tph("Cu"), 4), round(m.p80_um, 1))
0.86 1.72 500.0
>>> ajuste = m.fit_rosin_rammler()
>>> print(round(ajuste.k_um, 1), round(ajuste.n, 3))
338.0 1.215

```

### Propiedades de pulpa (`metalurgia.core.pulp`)

| Funcion | Devuelve |
|---|---|
| `pulp_density_tm3(solids_pct=, solids_density_tm3=)` | Densidad de pulpa, t/m3 |
| `solids_pct_from_pulp_density(pulp_density_tm3=, solids_density_tm3=)` | % solidos en peso; rechaza una densidad de pulpa fuera de [1, densidad de solidos] |
| `solids_vol_pct(solids_pct=, solids_density_tm3=)` | % solidos en volumen |
| `solids_pct_from_vol_pct(solids_vol_pct=, solids_density_tm3=)` | % solidos en peso |
| `solids_concentration_gpl(solids_pct=, solids_density_tm3=)` | g de solidos por litro de pulpa |
| `dilution_ratio(solids_pct=)` | Masa de agua por unidad de masa de solidos, `(100 − P) / P` |
| `solids_pct_from_concentration_gpl(solids_concentration_gpl=, solids_density_tm3=)` | % solidos en peso |

### Granulometria (`metalurgia.core.psd`)

| Funcion | Descripcion |
|---|---|
| `passing_size_um(sizes_um=, passing_pct=, percent_passing=, method="loglog")` | Pxx por interpolacion entre las mallas que lo encierran (`"loglog"`, `"semilog"`, `"linear"`) |
| `rosin_rammler_passing_pct(size_um=, k_um=, n=)` | `100 (1 − exp(−(x/k)ⁿ))` |
| `gaudin_schuhmann_passing_pct(size_um=, k_um=, m=)` | `100 min(1, (x/k)ᵐ)` |
| `fit_rosin_rammler(sizes_um=, passing_pct=, method="linearized")` | `RosinRammlerFit(k_um, n, r_squared, n_points, method)` |
| `fit_gaudin_schuhmann(sizes_um=, passing_pct=, method="linearized")` | `GaudinSchuhmannFit(k_um, m, r_squared, n_points, method)` |

`method` es `"linearized"` (minimos cuadrados sobre la forma linealizada, como Moly-Cop
Tools) o `"nonlinear"` (minimos cuadrados sobre el % pasante, como los parametros impresos
en Napier-Munn et al. 1996, Tabla A3.2); ver [decision 008](../decisions/008-metodo-ajuste-psd.md).

Fichas de modelo (en ingles): [`core.psd.interpolation`](../models/core.psd.interpolation.md),
[`core.psd.rosin_rammler`](../models/core.psd.rosin_rammler.md),
[`core.psd.gaudin_schuhmann`](../models/core.psd.gaudin_schuhmann.md).

---

## Modulo units (v2)

`metalurgia.units` contiene los modelos de equipos (desde el hito H2). Diseno: registro
de decision [012](../decisions/012-interfaz-equipos.md). Cada equipo se construye con
`Unit(params=...)`, donde los parametros son una dataclass inmutable, y se simula con
`unit.run(feed)`, que devuelve un `UnitResult`. Un resultado fuera del rango de validez
declarado del modelo se calcula igual: trae los problemas en `result.validity` y `run`
emite una `ModelRangeWarning` (`run(feed, warn=False)` no emite nada y conserva el
informe; registro de decision 016).

| Nombre | Descripcion |
|---|---|
| `Unit` | Clase base: `params`, `with_params(**cambios)` (otro equipo), `run(feed)`, `to_dict()`, atributo de clase `info` (`ModelInfo`) |
| `UnitResult` | `model_id`, `params`, `products` (corrientes por nombre), `quantities` (escalares con sufijo de unidad), `partition` (fraccion de cada clase de tamano de la alimentacion que va a cada producto), `curves` (otras salidas por clase), `validity`; `product(nombre)`, `to_dict()`, `from_dict()` |
| `ValidityReport`, `ValidityIssue` | `ok`, `issues`; cada problema tiene `variable`, `value`, `low`, `high`, `source`, `message` |
| `ModelInfo`, `ValidityRange`, `AccuracyStatement` | Metadatos del modelo: `model_id`, `name`, `family`, `maturity` (nivel de verificacion N0 a N2), `sources`, `products`, `ranges`, `api`, `expected_accuracy` (errores frente a datos medidos que informan las fuentes, o vacia) |
| `unit_from_dict(data)`, `registered_units()` | Reconstruye un equipo desde `Unit.to_dict()`; los equipos registrados por `model_id` |

### Clasificacion (`metalurgia.units.classification`)

Convencion de particion: la fraccion de cada clase de tamano de la alimentacion que va a
la **descarga** (underflow). El tamano representativo de cada clase es
`class_sizes_um(size_series)`.

| Equipo / funcion | Descripcion | Ficha |
|---|---|---|
| `WhitenClassifier(params=WhitenParams(d50c_um=, alpha=, water_to_underflow_frac=, beta=0, fines_bypass_frac=None))` | Curva de eficiencia de Whiten con bypass (JK 210/211) | [`classification.partition.whiten`](../models/classification.partition.whiten.md) (N1) |
| `PlittClassifier(params=PlittCurveParams(d50c_um=, m=, water_to_underflow_frac=, fines_bypass_frac=None, coarse_bypass_frac=0))` | Curva de particion de Plitt (Rosin-Rammler) con bypass de finos y de gruesos | [`classification.partition.plitt`](../models/classification.partition.plitt.md) (N2) |
| `PlittHydrocyclone(params=PlittHydrocycloneParams(diameter_m=, inlet_diameter_m=, vortex_finder_diameter_m=, apex_diameter_m=, free_vortex_height_m=, n_cyclones=1, f1=1, f2=1, f3=1, f4=1, ...))` | Hidrociclon de Plitt: presion, tamano de corte, reparto de flujo, nitidez y productos desde la geometria y la alimentacion | [`classification.hydrocyclone.plitt`](../models/classification.hydrocyclone.plitt.md) (N0) |
| `whiten_corrected_partition`, `rosin_rammler_corrected_partition`, `logistic_corrected_partition` | Curvas corregidas como funciones de `size_um=` | |
| `actual_partition(corrected=, fines_bypass_frac=, coarse_bypass_frac=0)`, `corrected_partition(actual=, ...)` | Bypass y correccion de Kelsall | |
| `partition_from_streams(feed=, underflow=)` | Particion medida de un muestreo reconciliado, `U_i / F_i` | |
| `fit_whiten(size_um=, partition_frac=, bypass_frac=None, beta=0)`, `fit_plitt(..., method="nonlinear")` | Ajustes minimos por minimos cuadrados; `PartitionFit` con los parametros, `sse` y errores estandar; `fit.to_params(water_to_underflow_frac=)` da los parametros del equipo | |
| `split_summary(feed=, underflow=, overflow=None)` | `SplitSummary`: tamanos de clase, particion, reparto de solidos, recuperacion de agua a la descarga, cierre | |
| `fit_plitt_from_streams(feed=, underflow=, ...)`, `fit_whiten_from_streams(...)` | Los ajustes directamente desde corrientes: `StreamPartitionFit(fit, summary)`; `.to_params()` usa la recuperacion de agua de las corrientes (registro de decision 016) | |
| `d50c_for_solids_density(...)`, `whiten_beta_star(...)`, `water_recovery_from_flow_split(...)` | Correccion del corte por densidad, el `β*` de Whiten, el bypass desde el reparto de flujo | |

```pycon
>>> from metalurgia.core import SizeSeries, Stream
>>> from metalurgia.units.classification import (PlittClassifier, PlittCurveParams,
...     class_sizes_um, fit_plitt, partition_from_streams)
>>> feed = Stream.from_passing(size_series=SizeSeries.sqrt2(top_um=600, n_sieves=8),
...     passing_pct=[95, 85, 72, 60, 48, 38, 30, 23], solids_tph=100, solids_pct=60,
...     solids_density_tm3=2.7)
>>> cyclone = PlittClassifier(params=PlittCurveParams(d50c_um=120, m=2.2,
...                                                   water_to_underflow_frac=0.35))
>>> result = cyclone.run(feed)
>>> sorted(result.products), result.validity.ok
(['overflow', 'underflow'], True)
>>> round(result.product("overflow").p80_um, 1)
100.2
>>> survey = partition_from_streams(feed=feed, underflow=result.product("underflow"))
>>> fit = fit_plitt(size_um=class_sizes_um(feed.size_series), partition_frac=survey)
>>> round(fit.d50c_um, 1), round(fit.sharpness, 2), round(fit.bypass_frac, 2)
(120.0, 2.2, 0.35)
>>> from metalurgia.units.classification import fit_plitt_from_streams
>>> params = fit_plitt_from_streams(feed=feed, underflow=result.product("underflow")).to_params()
>>> refit = PlittClassifier(params=params).run(feed, warn=False)
>>> round(refit.product("overflow").p80_um, 1)
100.2

```

---

## Modulo balance (v2)

`metalurgia.balance` balancea muestreos de planta (hito H4a; registros de decision
[015](../decisions/015-balance-reconciliacion.md), [016](../decisions/016-ayudas-desde-corrientes.md)
y [017](../decisions/017-plantilla-excel.md)). Todo es por nombre y va y vuelve de JSON.

| Nombre | Descripcion | Ficha |
|---|---|---|
| `Survey`, `SurveyStream`, `SurveyNode`, `Conservation`, `Measurement`, `ErrorModel`, `SurveyErrorModel`, `Basis` | El muestreo: corrientes con mediciones (`value` con `sd`, `rel_sd` o `fixed`), nodos de balance y lo que conservan, modelos de error (`NAPIER1996_SIZING` es el unico predefinido). `Survey.from_dict` (JSON `schema_version` 1), `Survey.from_streams` (muestreo sin ruido de corrientes simuladas) | [`balance.error_model.napier1996_sizing`](../models/balance.error_model.napier1996_sizing.md) (N1) |
| `read_survey_csv(directorio)`, `read_survey_xlsx(ruta)` | La plantilla (una tabla por archivo CSV o por hoja; `.xlsx` necesita `metalurgia[excel]`); los errores indican archivo, fila y columna, u hoja y celda | |
| `reconcile(survey, *, alpha=0.05, max_iterations=100, bounds=True)` | Reconciliacion por minimos cuadrados ponderados: `ReconciliationResult` con `measurements` (ajustes y pruebas), `estimates`, `streams`, `nodes` (repartos, recuperaciones, particiones por tamano, todos con desviacion estandar), `global_test`, `unobservable`, `validity`, `covariance`; `balanced_stream(id)`, `balanced_streams()`, `values`, `sd_of(gradiente)`, `to_dict(covariance=False)` (la matriz de covarianza solo si se pide) | [`balance.reconcile.wls`](../models/balance.reconcile.wls.md) (N2) |
| `analyze_survey(survey)` | Grados de libertad, mediciones redundantes y magnitudes observables, antes de reconciliar | |
| `circulating_load(result, *, recycle, product)` | `S_recirculacion / S_producto` con su desviacion estandar | |
| `two_product_split(*, feed, concentrate, tail, sd_feed=0, ...)`, `two_product_recovery(...)` | Balance de dos productos con desviacion estandar de primer orden (`TwoProductEstimate`) | [`balance.two_product`](../models/balance.two_product.md) (N2) |
| `node_partition(result, *, node, product)`, `fit_node_partition(result, *, node, product, model="plitt")`, `compare_unit(result, *, node, unit, products, alpha=0.05)` | La particion de un nodo balanceado (`SplitSummary` con `partition_sd`), un ajuste de Plitt o Whiten cuyo `to_params()` usa la recuperacion de agua reconciliada, y la comparacion clase por clase de un equipo con el balance (`UnitComparison`) | [`balance.compare`](../models/balance.compare.md) (N0) |

Tipos de problema de validez del balance: `inconsistent` (falla la prueba chi-cuadrado
global), `gross_error` (medicion sospechosa), `unobservable` (magnitudes no determinadas,
informadas como `null`), `poorly_determined` (desviacion estandar mayor que el valor),
`clipped` (una estimacion fijada en una cota) y
`model_mismatch` (`compare_unit`). No se emiten advertencias.

```pycon
>>> from metalurgia.balance import Survey, reconcile
>>> muestreo = Survey.from_dict({"schema_version": 1, "name": "medidores",
...     "solids_density_tm3": 2.7,
...     "streams": [{"id": "f1", "solids_tph": {"value": 10, "sd": 1}},
...                 {"id": "f2", "solids_tph": {"value": 20, "sd": 1}},
...                 {"id": "q", "solids_tph": {"value": 33, "sd": 1}}],
...     "nodes": [{"id": "union", "inputs": ["f1", "f2"], "outputs": ["q"]}]})
>>> resultado = reconcile(muestreo)
>>> [round(resultado.values[k], 2) for k in ("f1.solids_tph", "f2.solids_tph", "q.solids_tph")]
[11.0, 21.0, 32.0]

```

---

## Modulo conversions (unidades)

Conversiones explicitas de unidades (argumentos por nombre), con factores construidos
desde las definiciones exactas de cada unidad (NIST SP 811): `inches_to_um`,
`um_to_inches`, `inches_to_m`, `m_to_inches`, `feet_to_m`, `m_to_feet`, `mm_to_um`,
`um_to_mm`, `tyler_mesh_to_um`, `um_to_tyler_mesh`, `psi_to_kpa`, `kpa_to_psi`,
`bar_to_kpa`, `kpa_to_bar`, `usgpm_to_m3h`, `m3h_to_usgpm`, `short_tph_to_tph`,
`tph_to_short_tph`, `hp_to_kw`, `kw_to_hp`, `kwh_per_short_ton_to_kwht`,
`kwht_to_kwh_per_short_ton`.

```pycon
>>> from metalurgia import conversions
>>> print(conversions.feet_to_m(feet=18), round(conversions.usgpm_to_m3h(usgpm=5000), 1))
5.486400000000001 1135.6
>>> print(conversions.um_to_tyler_mesh(size_um=147), round(conversions.kwh_per_short_ton_to_kwht(kwh_per_short_ton=13), 3))
100.0 14.33

```

Las funciones de pulpa de v0.1 que siguen (`solids_to_density`, `density_to_solids`)
son envoltorios delgados sobre `metalurgia.core.pulp`, con su firma posicional de
siempre.

## Modulo conversions

Funciones de conversion entre representaciones de pulpa y calculo de nivel de carga de molino.

```pycon
>>> from metalurgia.conversions import solids_to_density, density_to_solids, mill_charge_level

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

```pycon
>>> densidad = solids_to_density(2.7, 65)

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

```pycon
>>> porcentaje = density_to_solids(2.7, 1.8)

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

```pycon
>>> nivel = mill_charge_level(1.2, 3.6)

```

---

## Modulo recovery

Calculo de recuperacion metalurgica.

```pycon
>>> from metalurgia.recovery import metal_recovery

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

```pycon
>>> recuperacion = metal_recovery(1.5, 0.1, 25.0)

```

---

## Modulo hydrocyclone

Funciones para el calculo de carga circulante y balance de hidrociclones.

```pycon
>>> from metalurgia.hydrocyclone import circulating_load, hydrocyclone_balance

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

```pycon
>>> cc = circulating_load(30, 70, 45)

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

```pycon
>>> resultado = hydrocyclone_balance(
...     100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
... )
>>> print(resultado.circulating_load)
1.3999999999999997
>>> df = resultado.to_dataframe()

```

---

## Modulo concentration

Funciones para realizar balances metalurgicos en plantas de concentracion con uno, dos o tres concentrados.

```pycon
>>> from metalurgia.concentration import (
...     balance_1_concentrate,
...     balance_2_concentrates,
...     balance_3_concentrates,
... )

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

```pycon
>>> resultado = balance_1_concentrate(
...     1000, feed_humidity=8, element="Cu",
...     feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
... )
>>> df = resultado.to_dataframe()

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

```pycon
>>> resultado = balance_2_concentrates(
...     feed_tons=5000,
...     feed_humidity=6,
...     elements=("Cu", "Zn"),
...     feed_assays=(1.2, 3.5),
...     conc1_assays=(28.0, 2.0),
...     conc2_assays=(1.5, 55.0),
...     tail_assays=(0.08, 0.3),
... )
>>> df = resultado.to_dataframe()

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

```pycon
>>> resultado = balance_3_concentrates(
...     feed_tons=10000,
...     feed_humidity=8,
...     elements=("Cu", "Pb", "Zn"),
...     feed_assays=(0.8, 2.5, 5.0),
...     conc1_assays=(25.0, 1.0, 2.0),
...     conc2_assays=(0.5, 65.0, 3.0),
...     conc3_assays=(1.0, 1.5, 55.0),
...     tail_assays=(0.05, 0.2, 0.3),
... )
>>> df = resultado.to_dataframe()

```

---

## Modulo grinding

Funciones para el balance de circuitos de molienda. Se divide en tres submodulos segun el tipo de circuito.

### Circuito directo

```pycon
>>> from metalurgia.grinding.direct import direct_circuit_balance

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

```pycon
>>> resultado = direct_circuit_balance(
...     200, moisture=5, specific_gravity=2.7,
...     sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
... )
>>> print(resultado.circulating_load)
1.3999999999999997
>>> df = resultado.to_dataframe()

```

---

### Circuito inverso

```pycon
>>> from metalurgia.grinding.reverse import reverse_circuit_balance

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

```pycon
>>> resultado = reverse_circuit_balance(
...     200, moisture=5, specific_gravity=2.7,
...     sol_overflow=30, sol_underflow=70, sol_feed=50, sol_discharge=68,
... )
>>> df = resultado.to_dataframe()

```

---

### Circuito SAG

```pycon
>>> from metalurgia.grinding.sag import sag_circuit_balance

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

```pycon
>>> resultado = sag_circuit_balance(
...     fresh_charge=1500,
...     moisture=4,
...     specific_gravity=2.75,
...     sag_solid_discharge=80,
...     cc_pebbles=50,
...     moisture_pebbles=3,
...     sol_overflow=30,
...     sol_underflow=70,
...     sol_feed=50,
...     sol_discharge=68,
... )
>>> df = resultado.to_dataframe()

```

---

## Modulo comminution

Indice de trabajo de Bond, energia de molienda y potencia de molinos. Las formulas siguen la guia GMG *Determining the Bond Efficiency of Industrial Grinding Circuits* (rev. 2021), Bond (1961) y Rowland & Kjos (Allis-Chalmers). Unidades: tamanos en micrones, energia en kWh/t (metrica), potencia en kW, tonelaje en t/h, dimensiones de molino en metros.

### `bond_specific_energy`

```python
bond_specific_energy(work_index: float, f80: float, p80: float) -> float
```

Energia especifica para moler de F80 a P80 (tercera teoria de Bond): W = Wi×(10/√P80 − 10/√F80).

| Parametro | Tipo | Descripcion |
|---|---|---|
| `work_index` | `float` | Indice de trabajo de Bond Wi (kWh/t, metrico) |
| `f80` | `float` | Tamano al 80% pasante de la alimentacion (micrones) |
| `p80` | `float` | Tamano al 80% pasante del producto (micrones) |

**Retorno:** `float` — Energia especifica W (kWh/t).

```pycon
>>> from metalurgia import bond_specific_energy
>>> w = bond_specific_energy(work_index=16.1, f80=1000, p80=212)  # 5.97 kWh/t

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

```pycon
>>> from metalurgia import operating_work_index
>>> wio = operating_work_index(3150, 450, f80=2500, p80=212)  # 14.4 kWh/t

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

Indice de trabajo de molino de bolas a partir del ensayo estandar de moliendabilidad (GMG ec. 13): WiBM = 1.1023×44.5 / (P100^0.23 × gpr^0.82 × (10/√P80 − 10/√F80)). Resultado en base tonelada metrica; dividir entre 1.1023 para toneladas cortas.

| Parametro | Tipo | Descripcion |
|---|---|---|
| `p100` | `float` | Abertura de la malla de corte del ensayo (micrones) |
| `gpr` | `float` | Gramos netos de finos producidos por revolucion en equilibrio |
| `f80` | `float` | Tamano al 80% pasante de la alimentacion del ensayo (micrones) |
| `p80` | `float` | Tamano al 80% pasante del producto del ensayo (micrones) |

```pycon
>>> from metalurgia import bond_ball_mill_work_index
>>> wi = bond_ball_mill_work_index(p100=106, gpr=1.825, f80=2946, p80=80)  # 11.0 kWh/t

```

---

### `bond_rod_mill_work_index`

```python
bond_rod_mill_work_index(p100: float, gpr: float, f80: float, p80: float) -> float
```

Indice de trabajo de molino de barras a partir del ensayo estandar (GMG ec. 12): WiRM = 1.1023×62 / (P100^0.23 × gpr^0.625 × (10/√P80 − 10/√F80)).

---

### `mill_critical_speed`

```python
mill_critical_speed(diameter: float, media_diameter: float = 0.0) -> float
```

Velocidad critica de un molino rotatorio: Nc = 42.3/√(D − d) rpm. Los molinos operan tipicamente al 65–80% de la velocidad critica.

```pycon
>>> from metalurgia import mill_critical_speed
>>> nc = mill_critical_speed(diameter=0.5, media_diameter=0.04)  # 62.4 rpm

```

---

### `ball_mill_power_per_tonne_balls`

```python
ball_mill_power_per_tonne_balls(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Potencia de un molino de bolas de rebose humedo por tonelada de bolas (Bond, segun Wills / AMIT 135): PM/MB = 15.6×D^0.3×Cs×(1 − 0.937×J)×(1 − 0.1/2^(9−10×Cs)) kW/t. Multiplicar por la masa de la carga de bolas (t) para la potencia total en el pinon.

---

### `rod_mill_power_per_tonne_rods`

```python
rod_mill_power_per_tonne_rods(diameter: float, charge_fraction: float, fraction_critical: float) -> float
```

Potencia de un molino de barras por tonelada de barras (Rowland & Kjos): PM/MR = 1.752×D^(1/3)×(6.3 − 5.4×J)×Cs kW/t.

---

## Modulo flotation

Modelos de cinetica de flotacion batch y recuperacion de bancos de celdas en serie. Tiempos en minutos, recuperaciones en porcentaje, constantes de velocidad en 1/min.

### `fit_garcia_zuniga`

```python
fit_garcia_zuniga(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Ajusta el modelo clasico de primer orden de Garcia-Zuniga (1935) a datos de flotacion batch: R(t) = Rmax×(1 − e^(−kt)). Rmax esta restringido al limite fisico de 100%.

| Parametro | Tipo | Descripcion |
|---|---|---|
| `times` | `list[float]` | Tiempos acumulados de flotacion (min), estrictamente crecientes |
| `recoveries` | `list[float]` | Recuperaciones acumuladas (%) en cada tiempo |

**Retorno:** [`FlotationKineticsResult`](#flotationkineticsresult)

```pycon
>>> from metalurgia import fit_garcia_zuniga
>>> ajuste = fit_garcia_zuniga([0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5])
>>> print(f"Rmax={ajuste.r_max:.1f}%, k={ajuste.k:.2f} 1/min, R2={ajuste.r_squared:.4f}")
Rmax=86.2%, k=0.73 1/min, R2=0.9972

```

---

### `fit_klimpel`

```python
fit_klimpel(times: list[float], recoveries: list[float]) -> FlotationKineticsResult
```

Ajusta el modelo de Klimpel (1984) — primer orden con distribucion rectangular de constantes de velocidad: R(t) = Rmax×[1 − (1 − e^(−kt))/(kt)]. Suele ajustar mejor los datos batch que el modelo de constante unica.

---

### `bank_recovery`

```python
bank_recovery(k: float, residence_time: float, n_cells: int = 1) -> float
```

Recuperacion de un banco de N celdas de flotacion perfectamente mezcladas en serie (modelo tanks-in-series): R = 1 − (1 + k×τ/N)^(−N), donde τ es el tiempo de residencia **total** del banco. Para una celda se reduce a R = kτ/(1+kτ); al crecer N se aproxima al limite de flujo piston 1 − e^(−kτ).

```pycon
>>> from metalurgia import bank_recovery
>>> r1 = bank_recovery(k=1.0, residence_time=4.0)             # 80.0 %
>>> r4 = bank_recovery(k=1.0, residence_time=4.0, n_cells=4)  # 93.75 %

```

---

## Dataclasses

Clases de datos utilizadas como valores de retorno por las funciones de balance.

### `StreamBalance`

Representa un flujo de pulpa con todas sus propiedades fisicas.

```pycon
>>> from metalurgia._types import StreamBalance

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

```pycon
>>> from metalurgia import hydrocyclone_balance
>>> flujo = hydrocyclone_balance(
...     feed_tph=100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
... ).feed
>>> serie = flujo.to_series("Alimentacion")
>>> print(serie.shape)
(7,)

```

---

### `HydrocycloneResult`

Resultado del balance de un hidrociclon. Contiene los tres flujos principales y la carga circulante.

```pycon
>>> from metalurgia._types import HydrocycloneResult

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

```pycon
>>> resultado = hydrocyclone_balance(
...     100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
... )
>>> df = resultado.to_dataframe()
>>> df.shape
(7, 3)

```

---

### `ConcentrateStream`

Representa un flujo dentro de un balance de concentracion (alimentacion, concentrado o cola).

```pycon
>>> from metalurgia._types import ConcentrateStream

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

```pycon
>>> from metalurgia import balance_1_concentrate
>>> resultado = balance_1_concentrate(
...     feed_tons=1000, feed_humidity=8, element="Cu",
...     feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
... )
>>> for stream in resultado.streams:
...     # ratio es None para la alimentacion (Feed) y la cola (Tail)
...     razon = f", Razon: {stream.ratio:.2f}" if stream.ratio is not None else ""
...     print(f"{stream.name}: {stream.mass_tons:.1f} t{razon}")
...     for elem, ley in stream.assays.items():
...         print(f"  {elem}: {ley:.2f}% (Dist: {stream.distributions[elem]:.1f}%)")
...
Feed: 920.0 t
  Cu: 1.50% (Dist: 100.0%)
Concentrate: 51.7 t, Razon: 17.79
  Cu: 25.00% (Dist: 93.7%)
Tail: 868.3 t
  Cu: 0.10% (Dist: 6.3%)

```

---

### `ConcentrateResult`

Resultado de un balance de concentracion. Contiene la lista de flujos y el tonelaje seco de alimentacion.

```pycon
>>> from metalurgia._types import ConcentrateResult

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

```pycon
>>> resultado = balance_1_concentrate(
...     1000, feed_humidity=8, element="Cu",
...     feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
... )
>>> df = resultado.to_dataframe()
>>> df.shape
(3, 6)

```

---

### `GrindingCircuitResult`

Resultado del balance de un circuito de molienda. Contiene un diccionario de flujos y la carga circulante.

```pycon
>>> from metalurgia._types import GrindingCircuitResult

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

```pycon
>>> resultado = direct_circuit_balance(
...     200, moisture=5, specific_gravity=2.7,
...     sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
... )
>>> # Acceder a un flujo especifico
>>> descarga = resultado.streams["Mill Discharge"]
>>> print(f"Descarga del molino: {descarga.ore_tph:.1f} tph, Densidad: {descarga.density:.2f} t/m3")
Descarga del molino: 456.0 tph, Densidad: 1.89 t/m3
>>> # Balance completo
>>> df = resultado.to_dataframe()
>>> df.shape
(7, 8)

```

---

## Modulo granulometry

Funciones y clases para analisis granulometrico, ajuste de modelos de distribucion de tamano de particula. La libreria no genera graficos (ver ROADMAP seccion 1); los datos de la curva se grafican con herramientas propias.

```pycon
>>> from metalurgia import GranulometricCurve, fit_rosin_rammler, fit_gaudin_schumann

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

`method` selecciona el espacio de interpolacion: `"loglog"` (por defecto — lineal en log tamano vs log porcentaje pasante, consistente con la tradicion Bond / Gaudin-Schumann de graficar las distribuciones como rectas en papel log-log), `"semilog"` (log tamano vs porcentaje) o `"linear"`. El metodo por defecto y su justificacion estan en la ficha [`core.psd.interpolation`](../models/core.psd.interpolation.md). Extrapolar fuera del rango medido lanza `ValueError`.

```pycon
>>> from metalurgia import GranulometricCurve
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> print(f"P80 = {curve.d80():.0f} um")
P80 = 2235 um
>>> print(f"D50 = {curve.d50():.0f} um")
D50 = 711 um
>>> print(f"D25 = {curve.d_size(25):.0f} um")
D25 = 249 um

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

```pycon
>>> from metalurgia import GranulometricCurve, fit_rosin_rammler
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> result = fit_rosin_rammler(curve)
>>> print(f"k={result.k:.1f}, n={result.n:.3f}, R²={result.r_squared:.4f}")
k=1297.2, n=0.896, R²=0.9854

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

```pycon
>>> from metalurgia import GranulometricCurve, fit_gaudin_schumann
>>> curve = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> result = fit_gaudin_schumann(curve)
>>> print(f"k={result.k:.1f}, m={result.m:.3f}, R²={result.r_squared:.4f}")
k=4028.2, m=0.638, R²=0.9128

```

---

### `RosinRammlerResult`

Resultado del ajuste de un modelo Rosin-Rammler.

```pycon
>>> from metalurgia._types import RosinRammlerResult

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
| `d_size(percent_passing)` | `float` | Tamano del modelo al % pasante dado: x = k×(ln(100/(100−F)))^(1/n) |
| `d80()` | `float` | Tamano al 80% pasante del modelo: k×(ln 5)^(1/n) |
| `d50()` | `float` | Tamano mediano del modelo: k×(ln 2)^(1/n) |

---

### `GaudinSchumannResult`

Resultado del ajuste de un modelo Gaudin-Schumann.

```pycon
>>> from metalurgia._types import GaudinSchumannResult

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
| `d_size(percent_passing)` | `float` | Tamano del modelo al % pasante dado: x = k×(F/100)^(1/m) |
| `d80()` | `float` | Tamano al 80% pasante del modelo: k×0.8^(1/m) |
| `d50()` | `float` | Tamano mediano del modelo: k×0.5^(1/m) |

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
