# metalurgia

<!-- badges -->

Libreria de calculos para ingenieria metalurgica y procesamiento de minerales en Python.

## Que esperar

Cada modelo v2 es **fiel a su fuente publicada y verificado**: sus ecuaciones se citan
por numero y pagina, y su ficha dice como se comprobo, con un nivel de verificacion: N0
(implementado, pruebas de invariantes), N1 (reproduce un ejemplo resuelto publicado) o N2
(ademas coincide con software de referencia en al menos tres casos). La verificacion dice
que el codigo reproduce su fuente, no que tan cerca esta el modelo de una planta real.
Eso es otro campo, la exactitud esperada: los errores frente a datos medidos que informan
las fuentes del modelo, copiados con sus condiciones y pagina, o vacia si ninguna fuente
los informa (la libreria nunca la estima). Ningun modelo esta validado todavia con datos
de planta: la libreria no afirma una validacion industrial. El catalogo lista cada
modelo con ambos, sus fuentes, ficha y funciones:

```pycon
>>> from metalurgia import catalog
>>> catalog.get("balance.reconcile.wls").maturity
'N2'
>>> catalog.get("balance.reconcile.wls").expected_accuracy
()
>>> [s.value for s in catalog.get("classification.hydrocyclone.plitt").expected_accuracy]
['under 15 %', 'mainly within ±30 %']

```

Las funciones de la v0.1 (en `catalog.LEGACY_UNCATALOGUED`) siguen funcionando, pero aun
no estan catalogadas: se promueven por familia, cada una con su auditoria de fuentes
([`ROADMAP.md`](ROADMAP.md), registro de decision 019). Las que ya tienen reemplazo en el
catalogo (`catalog.DEPRECATED`) siguen funcionando y emiten un `DeprecationWarning` que
nombra el reemplazo (registro de decision 023).

## Descripcion

**metalurgia** es una libreria de Python que proporciona funciones para realizar calculos comunes en ingenieria metalurgica y procesamiento de minerales, incluyendo conversiones de pulpa, recuperacion metalurgica, balance de hidrociclones, balances de concentracion y circuitos de molienda.

Todos los resultados se devuelven como dataclasses tipadas que incluyen un metodo `.to_dataframe()` para generar DataFrames de pandas (requiere el extra `pandas`).

## Instalacion

```bash
pip install metalurgia
```

La exportacion a pandas (`to_dataframe()`, `to_series()`) requiere pandas, que es una dependencia opcional. Para incluirla:

```bash
pip install "metalurgia[pandas]"
```

Leer la plantilla Excel de muestreo del balance de masa (`metalurgia.balance.read_survey_xlsx`) necesita openpyxl, también opcional:

```bash
pip install "metalurgia[excel]"
```

Para desarrollo local:

```bash
git clone <repo-url>
cd metalurgia
pip install -e ".[dev]"
```

## Inicio rapido

### Corrientes de proceso (nucleo v2)

Una `Stream` guarda solidos secos por clase de tamano, agua, densidad de solidos y leyes
opcionales; el % de solidos, la densidad de pulpa, el P80 y las leyes globales se
calculan a partir de ellas.

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> mallas = SizeSeries.sqrt2(top_um=1700, n_sieves=6)
>>> alimentacion = Stream.from_passing(
...     size_series=mallas,
...     passing_pct=[98, 90, 78, 64, 50, 38],
...     solids_tph=400,
...     solids_pct=65,
...     solids_density_tm3=2.7,
...     assays={"Cu": Assay(unit="%", values=[0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.1])},
... )
>>> print(f"P80 = {alimentacion.p80_um:.0f} um, densidad de pulpa = {alimentacion.pulp_density_tm3:.3f} t/m3")
P80 = 904 um, densidad de pulpa = 1.693 t/m3
>>> division = alimentacion.split_by_partition(partition_frac=[1, 0.95, 0.85, 0.7, 0.5, 0.3, 0.15], water_frac=0.3)
>>> print(f"producto fino: {division.second.total_solids_tph:.1f} t/h, P80 = {division.second.p80_um:.0f} um")
producto fino: 216.4 t/h, P80 = 486 um
>>> print(mix(streams=[division.first, division.second]).isclose(alimentacion))
True

```

Ver [`docs/es/getting-started.md`](docs/es/getting-started.md) para el recorrido completo.

Los ejemplos siguientes usan funciones de v0.1, que siguen funcionando hasta que se porten a los subpaquetes v2 ([`ROADMAP.md`](ROADMAP.md)).

### Conversion de porcentaje de solidos a densidad de pulpa

```pycon
>>> from metalurgia.conversions import solids_to_density
>>> densidad = solids_to_density(specific_gravity=2.7, percent_solids=45)
>>> print(densidad)
1.3953488372093024

```

### Recuperacion metalurgica

La formula de dos productos del catalogo (reemplaza a `metal_recovery` de la v0.1) da
una fraccion y su desviacion estandar:

```pycon
>>> from metalurgia.balance import two_product_recovery
>>> rec = two_product_recovery(feed=1.5, concentrate=30.0, tail=0.15)
>>> round(100 * rec.value, 2)
90.45

```

### Balance de hidrociclones

```pycon
>>> from metalurgia.hydrocyclone import hydrocyclone_balance
>>> resultado = hydrocyclone_balance(
...     feed_tph=500,
...     specific_gravity=2.7,
...     sol_feed=65,
...     sol_underflow=75,
...     sol_overflow=35,
... )
>>> print(resultado)
HydrocycloneResult(feed=StreamBalance(ore_tph=500, water_m3h=269.23076923076917, slurry_tph=769.230769230769, slurry_m3h=454.41595441595433, density=1.6927899686520376, solids_vv=40.75235109717868, solids_ww=65), overflow=StreamBalance(ore_tph=67.3076923076923, water_m3h=125.00000000000001, slurry_tph=192.30769230769232, slurry_m3h=149.92877492877494, density=1.2826603325415677, solids_vv=16.627078384798097, solids_ww=35), underflow=StreamBalance(ore_tph=432.6923076923076, water_m3h=144.23076923076917, slurry_tph=576.9230769230768, slurry_m3h=304.4871794871794, density=1.8947368421052633, solids_vv=52.63157894736843, solids_ww=75), circulating_load=6.428571428571428)
>>> # Exportar a DataFrame de pandas
>>> df = resultado.to_dataframe()
>>> df.shape
(7, 3)

```

### P80 / D50 de una curva granulometrica

```pycon
>>> from metalurgia import GranulometricCurve
>>> curva = GranulometricCurve(
...     sizes=[9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     cum_passing=[99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> print(f"P80 = {curva.d80():.0f} um")
P80 = 2235 um
>>> print(f"D50 = {curva.d50():.0f} um")
D50 = 711 um

```

### Energia Bond y potencia de molino

```pycon
>>> from metalurgia import bond_specific_energy, bond_mill_power, mill_critical_speed
>>> # Energia para moler de F80 = 2500 um a P80 = 212 um con Wi = 14.4 kWh/t
>>> energia = bond_specific_energy(work_index=14.4, f80=2500, p80=212)   # kWh/t
>>> potencia = bond_mill_power(14.4, 2500, 212, throughput_tph=450)      # kW
>>> nc = mill_critical_speed(diameter=4.5)  # rpm
>>> print(f"W = {energia:.1f} kWh/t, P = {potencia:.0f} kW, Nc = {nc:.1f} rpm")
W = 7.0 kWh/t, P = 3154 kW, Nc = 19.9 rpm

```

### Cinetica de flotacion

```pycon
>>> from metalurgia import fit_garcia_zuniga, bank_recovery
>>> tiempos = [0.5, 1, 2, 4, 8, 12]              # min
>>> recuperaciones = [28, 45, 65, 80, 86, 87.5]  # % acumulado
>>> ajuste = fit_garcia_zuniga(tiempos, recuperaciones)
>>> print(f"Rmax = {ajuste.r_max:.1f} %, k = {ajuste.k:.2f} 1/min, R2 = {ajuste.r_squared:.4f}")
Rmax = 86.2 %, k = 0.73 1/min, R2 = 0.9972
>>> # Recuperacion de un banco de 6 celdas en serie, 10 min de residencia total
>>> planta = bank_recovery(ajuste.k, residence_time=10, n_cells=6)
>>> print(f"Recuperacion del banco = {planta:.1f} %")
Recuperacion del banco = 99.1 %

```

## Modulos disponibles

| Modulo | Descripcion | Funciones principales |
|---|---|---|
| `catalog` | El catalogo de modelos (v2): cada modelo con su nivel de verificacion, exactitud esperada, fuentes, ficha y funciones | `models`, `get`, `to_dict` |
| `core` | Corrientes de proceso (v2): serie de mallas, `Stream`, mezcla y division, propiedades de pulpa, interpolacion de P80, ajustes Rosin-Rammler y Gaudin-Schuhmann | `SizeSeries`, `Stream`, `Assay`, `mix`, `pulp_density_tm3`, `passing_size_um`, `fit_rosin_rammler` |
| `conversions` | Conversiones explicitas de unidades (pulgadas, pies, mallas Tyler, psi, gpm, toneladas cortas, hp) y las funciones de pulpa de v0.1 | `inches_to_um`, `tyler_mesh_to_um`, `psi_to_kpa`, `solids_to_density`, `density_to_solids`, `mill_charge_level` |
| `recovery` | Recuperacion metalurgica (obsoleta: usar `balance.two_product_recovery`) | `metal_recovery` |
| `hydrocyclone` | Balance de hidrociclones; su `circulating_load` es obsoleta (usar `balance.two_product_circulating_load`) | `hydrocyclone_balance` |
| `comminution` | Indice de trabajo de Bond, energia de molienda y potencia de molinos | `bond_specific_energy`, `bond_mill_power`, `operating_work_index`, `bond_ball_mill_work_index`, `mill_critical_speed` |
| `concentration` | Balances de concentracion | `balance_1_concentrate`, `balance_2_concentrates`, `balance_3_concentrates` |
| `grinding` | Circuitos de molienda | `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance` |
| `flotation` | Cinetica de flotacion batch y recuperacion de bancos | `fit_garcia_zuniga`, `fit_klimpel`, `bank_recovery` |

### Tipos de resultado

Los resultados se devuelven como dataclasses que incluyen el metodo `.to_dataframe()` (requiere el extra `pandas`):

- `HydrocycloneResult` - Resultado de balance de hidrociclones
- `ConcentrateResult` - Resultado de balance de concentracion
- `GrindingCircuitResult` - Resultado de circuito de molienda

`StreamBalance` (balance de un flujo de pulpa) se exporta con `.to_series()`.

## Documentacion

Las guias estan en [`docs/es/`](docs/es/) (y [en ingles](docs/en/)). La
[referencia de API](docs/api-reference.md), generada desde los docstrings (en
ingles), lista cada funcion y clase publica con su entrada del catalogo de modelos;
las fichas de modelo estan en [`docs/models/`](docs/models/).

## Ejemplos

Cuatro notebooks de Jupyter en [`examples/`](examples/):

- [`mass_balance.ipynb`](examples/mass_balance.ipynb) — el balance de masa de un muestreo de ciclón desde la plantilla de [`examples/surveys/`](examples/surveys/) (datos sintéticos): análisis del muestreo, reconciliación por mínimos cuadrados ponderados y sus diagnósticos (chi-cuadrado, mediciones sospechosas), corrientes balanceadas y carga circulante con su desviación estándar, ajuste de Plitt del ciclón balanceado y comparación del modelo con el balance. Se ejecuta en la capa `docs` de los tests.
- [`streams_and_classification.ipynb`](examples/streams_and_classification.ipynb) — la API v2 sobre un muestreo de hidrociclón con datos publicados: corrientes (% sólidos, P80, ajustes, mezcla, división, agua, leyes), la partición medida y los ajustes de Whiten y de Plitt comparados con los libros, los equipos clasificadores con su informe de validez, el ciclón de Plitt (nivel de verificación N0, sin validación con planta) y la serialización a JSON. Se ejecuta en la capa `docs` de los tests (en inglés, como los demás notebooks).

- [`comminution_workflow.ipynb`](examples/comminution_workflow.ipynb) — un flujo de trabajo completo: analisis granulometrico → F80/P80 → ajuste de modelos de distribucion → energia de Bond → potencia del molino y tonelaje → benchmark de eficiencia GMG.
- [`published_case_studies.ipynb`](examples/published_case_studies.ipynb) — reproduce casos de estudio publicados con las funciones de la v0.1: los ejemplos resueltos y reportes de laboratorio de la guia GMG de eficiencia de Bond, el articulo de cinetica de flotacion de electrum (PPMP 57(6), 2021), la comparacion de bancos de celdas en serie, y el ejemplo clasico de P80 de Gaudin-Schuhmann.

## Contribuciones

Las contribuciones son bienvenidas. Por favor, abre un issue para reportar errores o sugerir mejoras, y envia un pull request con tus cambios.

## Licencia

MIT

---

[English documentation](README.md)
