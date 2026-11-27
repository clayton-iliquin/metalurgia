# metalurgia

<!-- badges -->

Librería de cálculos para ingeniería metalúrgica y procesamiento de minerales en Python.

**¿Es confiable mi muestreo?** El cuaderno de demostración se lo pregunta a un muestreo real
de un ciclón, publicado por Napier-Munn et al. (1996, tabla 5.4). Reconcilia el muestreo al
mismo balance que el libro calculó con JKMBal, encuentra que los datos no pasan la prueba
chi-cuadrado y cuáles mediciones son sospechosas, y muestra cuánto se mueve el reparto de
sólidos del ciclón, de 0,30 a 0,64, según en qué datos se desconfíe: una carga circulante
de 42 % a 179 % si el underflow vuelve al molino. Se ejecuta en el navegador en Colab, sin
instalar nada:

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/clayton-iliquin/metalurgia/blob/main/examples/demo_es.ipynb)

## Alfa 0.2.0a3: qué se puede probar

La versión 0.2.0a3 es una versión de prueba: la API todavía puede cambiar antes de 0.2.0.
Con modelos del catálogo ya se pueden hacer las siete tareas de ingeniería previstas para
0.2.0:

- propiedades de pulpa y P80 (`core.pulp`, `core.psd.interpolation`);
- el balance de 2 a 4 productos (`balance.two_product`, `balance.n_product`);
- la reconciliación de un muestreo de planta (`balance.reconcile.wls`);
- la carga circulante (`balance.two_product`, `balance.reconcile.wls`);
- la curva de partición de un ciclón a partir de un muestreo (ver la cadena más abajo);
- la energía, la potencia y el índice de trabajo operacional de Bond (`comminution.bond`);
- la cinética de flotación batch y la recuperación de un banco de celdas
  (`flotation.first_order`, `flotation.bank`).

También están el índice de trabajo del ensayo de laboratorio de molino de bolas de Bond, la
velocidad crítica de un molino, la cinética batch de Klimpel y el volumen de un banco de
celdas (`comminution.bond_test`, `comminution.critical_speed`, `flotation.klimpel`,
`flotation.cell_volume`); Bond y flotación están en `metalurgia.calc`. Los niveles de
verificación N0 a N2 se explican más abajo, y el catálogo da cada uno:

```pycon
>>> from metalurgia import catalog
>>> models = ["core.pulp", "core.psd.interpolation", "balance.two_product",
...           "balance.n_product", "comminution.bond", "comminution.bond_test",
...           "comminution.critical_speed", "flotation.first_order", "flotation.klimpel",
...           "flotation.bank", "flotation.cell_volume"]
>>> for model_id in models:
...     print(model_id, catalog.get(model_id).maturity)
core.pulp N2
core.psd.interpolation N2
balance.two_product N2
balance.n_product N1
comminution.bond N2
comminution.bond_test N1
comminution.critical_speed N2
flotation.first_order N1
flotation.klimpel N0
flotation.bank N1
flotation.cell_volume N1

```

Esta alfa incluye además una skill para que un agente de programación use la librería a
través de su API Python ([Uso con un agente](#uso-con-un-agente)). Después viene una
iteración que alinea los nombres públicos con el glosario, y luego 0.2.0.

El camino de un muestreo en Excel a la curva de partición de un ciclón es una cadena de
modelos, y el resultado vale lo que su eslabón más débil: el muestreo se reconcilia
(`balance.reconcile.wls`, N2), luego se ajusta una curva al nodo reconciliado
(`balance.compare`, N0, el eslabón más débil), la curva de partición de Plitt
(`classification.partition.plitt`, N2) o la de Whiten (`classification.partition.whiten`,
N1). El catálogo da cada nivel:

```pycon
>>> from metalurgia import catalog
>>> chain = ["balance.reconcile.wls", "balance.compare", "classification.partition.plitt"]
>>> for model_id in chain:
...     print(model_id, catalog.get(model_id).maturity)
balance.reconcile.wls N2
balance.compare N0
classification.partition.plitt N2

```

Las funciones de la v0.1 fuera del catálogo (`catalog.LEGACY_UNCATALOGUED`) siguen
funcionando, pero no son fuente de verdad: todavía no tienen ficha ni nivel de
verificación.

Informe lo que falle, o lo que le sorprenda, en
[GitHub Issues](https://github.com/clayton-iliquin/metalurgia/issues), con la versión
(`metalurgia.__version__`) y el id del modelo en el catálogo.

Para revisar su propio muestreo, llene la plantilla Excel
[`examples/surveys/cyclone_survey.xlsx`](examples/surveys/README.md) (un ejemplo con números
sintéticos) y reconcílielo; luego se puede ajustar una curva de partición al ciclón (aquí
desde la raíz del repositorio, con el extra `excel`):

```pycon
>>> from metalurgia.balance import fit_node_partition, read_survey_xlsx, reconcile
>>> result = reconcile(read_survey_xlsx("examples/surveys/cyclone_survey.xlsx"))
>>> print(result.global_test.passed, [m.key for m in result.measurements if m.flagged])
False ['cf.retained_pct[7]', 'cu.retained_pct[7]']
>>> fit = fit_node_partition(result, node="cyclone", product="cu").fit
>>> print(f"d50c {fit.d50c_um:.0f} um, sharpness {fit.sharpness:.2f}")
d50c 108 um, sharpness 2.26

```

La prueba chi-cuadrado falla y señala la clase de 104 um: la plantilla trae un error grueso
puesto a propósito, que el ajuste de arriba todavía incluye. Deje fuera un valor señalado
(una celda en blanco) solo con evidencia independiente, como una nueva muestra o un nuevo
análisis, y reconcilie de nuevo.

## Qué esperar

Cada modelo v2 es **fiel a su fuente publicada y verificado**: sus ecuaciones se citan
por número y página, y su ficha dice cómo se comprobó, con un nivel de verificación: N0
(implementado, pruebas de invariantes), N1 (reproduce un ejemplo resuelto publicado) o N2
(además coincide con software de referencia en al menos tres casos). La verificación dice
que el código reproduce su fuente, no qué tan cerca está el modelo de una planta real.
Eso es otro campo, la exactitud esperada: los errores frente a datos medidos que informan
las fuentes del modelo, copiados con sus condiciones y página, o vacía si ninguna fuente
los informa (la librería nunca la estima). Ningún modelo está validado todavía con datos
de planta: la librería no afirma una validación industrial. El catálogo lista cada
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

Las funciones de la v0.1 (en `catalog.LEGACY_UNCATALOGUED`) siguen funcionando, pero aún
no están catalogadas: se promueven por familia, cada una con su auditoría de fuentes
([`ROADMAP.md`](ROADMAP.md), registro de decisión 019). Las que ya tienen reemplazo en el
catálogo (`catalog.DEPRECATED`) siguen funcionando y emiten un `DeprecationWarning` que
nombra el reemplazo (registro de decisión 023).

## Descripción

**metalurgia** es una librería de Python que proporciona funciones para realizar cálculos comunes en ingeniería metalúrgica y procesamiento de minerales, incluyendo conversiones de pulpa, recuperación metalúrgica, balance de hidrociclones, balances de concentración y circuitos de molienda.

Todos los resultados se devuelven como dataclasses tipadas que incluyen un método `.to_dataframe()` para generar DataFrames de pandas (requiere el extra `pandas`).

## Instalación

metalurgia todavía no está en PyPI; se publicará allí más adelante. Instale la alfa desde
su etiqueta en GitHub (Python 3.10 o posterior):

```bash
pip install "metalurgia @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

Los extras opcionales usan la misma forma:

- `pandas`: exportar resultados a pandas (`to_dataframe()`, `to_series()`);
- `excel`: leer la plantilla Excel de muestreo del balance de masa
  (`metalurgia.balance.read_survey_xlsx`, con openpyxl);
- `mcp`: el servidor MCP para agentes de IA (comando `metalurgia-mcp`).

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
pip install "metalurgia[pandas,excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

Para contribuir, clone el repositorio e instálelo en modo editable con las herramientas de
desarrollo:

```bash
git clone https://github.com/clayton-iliquin/metalurgia.git
cd metalurgia
pip install -e ".[dev]"
```

## Uso con un agente

Un agente de programación que pueda ejecutar Python puede hacer estos cálculos por usted
con la skill de [`skills/metalurgia/`](skills/metalurgia/SKILL.md). La skill le indica
calcular solo con modelos del catálogo, informar cada resultado con su id de modelo, su
nivel de verificación y su exactitud esperada leídos del catálogo (y el eslabón más débil
de una cadena), pedir las desviaciones estándar que falten en vez de inventarlas y
rechazar las funciones v0.1 que están fuera del catálogo. La skill son instrucciones en
Markdown, así que la puede usar cualquier agente que ejecute Python y lea una skill o un
archivo de instrucciones.

1. Instale la librería en el entorno de Python que usa el agente (`excel` lee la plantilla
   de muestreo):

   ```bash
   pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
   ```

2. Copie la carpeta `skills/metalurgia` a la carpeta donde su agente carga sus skills, o
   indíquele al agente su `SKILL.md`. Por ejemplo, en Claude Code: la carpeta personal de
   skills `~/.claude/skills/` (todos los proyectos) o `<proyecto>/.claude/skills/` (un
   proyecto). En macOS y Linux:

   ```bash
   git clone --depth 1 --branch v0.2.0a3 https://github.com/clayton-iliquin/metalurgia.git
   mkdir -p ~/.claude/skills
   cp -r metalurgia/skills/metalurgia ~/.claude/skills/
   ```

   En Windows (PowerShell):

   ```powershell
   git clone --depth 1 --branch v0.2.0a3 https://github.com/clayton-iliquin/metalurgia.git
   New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
   Copy-Item -Recurse metalurgia\skills\metalurgia "$HOME\.claude\skills\"
   ```

3. Compruébelo: abra el agente en una carpeta con el muestreo de ejemplo
   [`examples/surveys/cyclone_survey.xlsx`](examples/surveys/README.md) y pregunte
   "¿Es confiable mi muestreo de cyclone_survey.xlsx?". El agente debería reconciliarlo con
   `metalurgia.balance.reconcile`, informar que la prueba chi-cuadrado falla y qué
   mediciones quedan marcadas, y nombrar el modelo `balance.reconcile.wls` con su nivel de
   verificación.

El servidor MCP (extra `mcp`) sigue disponible como opción; ver la
[guía de inicio](docs/es/getting-started.md).

## Inicio rápido

### Corrientes de proceso (núcleo v2)

Una `Stream` guarda sólidos secos por clase de tamaño, agua, densidad de sólidos y leyes
opcionales; el % de sólidos, la densidad de pulpa, el P80 y las leyes globales se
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

### Conversión de porcentaje de sólidos a densidad de pulpa

```pycon
>>> from metalurgia.conversions import solids_to_density
>>> densidad = solids_to_density(specific_gravity=2.7, percent_solids=45)
>>> print(densidad)
1.3953488372093024

```

### Recuperación metalúrgica

La fórmula de dos productos del catálogo (reemplaza a `metal_recovery` de la v0.1) da
una fracción y su desviación estándar:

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

### P80 / D50 de una curva granulométrica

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

### Energía Bond y potencia de molino

Las funciones de Bond y la velocidad crítica del catálogo (`comminution.bond` y
`comminution.critical_speed`, en `metalurgia.calc`) devuelven el valor con su desviación
estándar y su informe de validez:

```pycon
>>> from metalurgia.calc import bond_power_kw, bond_specific_energy, critical_speed_rpm
>>> # Energía para moler de F80 = 2500 um a P80 = 212 um con Wi = 14.4 kWh/t
>>> energia = bond_specific_energy(work_index_kwht=14.4, f80_um=2500, p80_um=212)
>>> potencia = bond_power_kw(work_index_kwht=14.4, f80_um=2500, p80_um=212, throughput_tph=450)
>>> nc = critical_speed_rpm(diameter_m=4.5)  # diámetro interior de los revestimientos
>>> print(f"W = {energia.value:.1f} kWh/t, P = {potencia.value:.0f} kW, Nc = {nc.value:.1f} rpm")
W = 7.0 kWh/t, P = 3154 kW, Nc = 19.9 rpm

```

### Cinética de flotación

```pycon
>>> from metalurgia.calc import bank_recovery_pct, fit_first_order
>>> tiempos = [0.5, 1, 2, 4, 8, 12]              # min
>>> recuperaciones = [28, 45, 65, 80, 86, 87.5]  # % acumulado
>>> ajuste = fit_first_order(time_min=tiempos, recovery_pct=recuperaciones)
>>> k, sd_k = ajuste.rate_constant_per_min, ajuste.std_errors["rate_constant_per_min"]
>>> print(f"Rinf = {ajuste.max_recovery_pct:.1f} %, k = {k:.2f} ± {sd_k:.2f} 1/min")
Rinf = 86.2 %, k = 0.73 ± 0.03 1/min
>>> # Banco de 6 celdas en serie con 10 min de residencia en planta; la k de
>>> # laboratorio se divide por 2.5, el factor de escalamiento habitual de WILLS2016 (p. 306).
>>> # El modelo del banco toma Rinf = 100 %: su recuperación es la de la fracción flotable
>>> planta = bank_recovery_pct(rate_constant_per_min=k / 2.5, residence_time_min=10, n_cells=6)
>>> print(f"Recuperación de la fracción flotable = {planta.value:.1f} %")
Recuperación de la fracción flotable = 90.7 %

```

## Módulos disponibles

Los módulos v2, construidos alrededor de las corrientes de proceso y del catálogo de modelos:

| Módulo | Descripción | Funciones principales |
|---|---|---|
| `catalog` | El catálogo de modelos: cada modelo con su nivel de verificación, exactitud esperada, fuentes, ficha y funciones | `models`, `get`, `to_dict` |
| `core` | Corrientes de proceso: serie de mallas, `Stream`, mezcla y división, propiedades de pulpa, interpolación de P80, ajustes Rosin-Rammler y Gaudin-Schuhmann | `SizeSeries`, `Stream`, `Assay`, `mix`, `pulp_density_tm3`, `passing_size_um`, `fit_rosin_rammler` |
| `units` | La interfaz común de los equipos: un equipo recibe una `Stream` y devuelve los productos, la partición y un informe de validez | `Unit`, `UnitResult`, `ValidityReport`, `ModelInfo`, `unit_from_dict` |
| `units.classification` | Curvas de partición e hidrociclones: clasificadores de Whiten y de Plitt, el hidrociclón de Plitt, partición medida y ajuste de curvas | `WhitenClassifier`, `PlittClassifier`, `PlittHydrocyclone`, `partition_from_streams`, `fit_whiten`, `fit_plitt` |
| `balance` | Balance de masa de muestreos de planta: modelo del muestreo y plantillas, reconciliación por mínimos cuadrados ponderados, carga circulante, ajuste de partición y comparación con modelos en nodos balanceados, fórmulas de dos y de N productos | `Survey`, `read_survey_xlsx`, `analyze_survey`, `reconcile`, `circulating_load`, `fit_node_partition`, `compare_unit`, `two_product_recovery`, `n_product_balance` |
| `calc` | Modelos de cálculo escalares, cada resultado con su desviación estándar de primer orden y su informe de validez: energía, potencia e índice de trabajo operacional de Bond, el índice de trabajo del ensayo de laboratorio de molino de bolas, la velocidad crítica de un molino, la cinética de flotación de primer orden y de Klimpel con sus ajustes, y la recuperación y el volumen de un banco de flotación | `bond_specific_energy`, `bond_power_kw`, `operating_work_index`, `work_index_efficiency_ratio`, `bond_ball_mill_work_index`, `critical_speed_rpm`, `first_order_recovery_pct`, `fit_first_order`, `klimpel_recovery_pct`, `fit_klimpel`, `bank_recovery_pct`, `bank_volume_m3`, `CalcResult` |
| `mcp` | Servidor MCP con herramientas de muestreo, catálogo y ajuste de partición, con JSON de entrada y de salida (extra `metalurgia[mcp]`, comando `metalurgia-mcp`) | `survey_format`, `analyze_survey`, `reconcile_survey`, `fit_cyclone_partition`, `list_models`, `get_model` |
| `conversions` | Conversiones explícitas de unidades (pulgadas, pies, mallas Tyler, psi, gpm, toneladas cortas, hp); también contiene las funciones de pulpa de la v0.1 | `inches_to_um`, `tyler_mesh_to_um`, `psi_to_kpa`, `solids_to_density`, `density_to_solids`, `mill_charge_level` |
| `errors` | Avisos y excepciones comunes a toda la librería: un modelo evaluado fuera de su rango de validez igual devuelve un resultado y emite un aviso; un solver o ajuste iterativo que no converge (por ejemplo `reconcile` o `fit_rosin_rammler`) lanza una excepción | `ModelRangeWarning`, `ConvergenceError` |

Los módulos de la v0.1, que siguen funcionando hasta que cada familia se promueva al catálogo
([`ROADMAP.md`](ROADMAP.md)):

| Módulo | Descripción | Funciones principales |
|---|---|---|
| `recovery` | Recuperación metalúrgica (obsoleta: usar `balance.two_product_recovery`) | `metal_recovery` |
| `hydrocyclone` | Balance de hidrociclones; su `circulating_load` es obsoleta (usar `balance.two_product_circulating_load`) | `hydrocyclone_balance` |
| `comminution` | Ensayo de índice de trabajo de Bond en molino de barras y potencia por tonelada de medios; sus funciones de energía de Bond, su ensayo de molino de bolas y su velocidad crítica son obsoletos (usar `calc`) | `bond_rod_mill_work_index`, `ball_mill_power_per_tonne_balls`, `rod_mill_power_per_tonne_rods` |
| `concentration` | Balances de concentración (obsoletos: usar `balance.n_product_balance`) | `balance_1_concentrate`, `balance_2_concentrates`, `balance_3_concentrates` |
| `grinding` | Circuitos de molienda | `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance` |
| `flotation` | Cinética de flotación batch y recuperación de bancos, todo obsoleto (usar `calc.fit_first_order`, `calc.fit_klimpel` y `calc.bank_recovery_pct`) | — |
| `granulometry` | Curva granulométrica (P80, D50) y ajustes Rosin-Rammler y Gaudin-Schuhmann | `GranulometricCurve`, `fit_rosin_rammler`, `fit_gaudin_schumann` |

### Tipos de resultado

Los resultados se devuelven como dataclasses que incluyen el método `.to_dataframe()` (requiere el extra `pandas`):

- `HydrocycloneResult` - Resultado de balance de hidrociclones
- `ConcentrateResult` - Resultado de balance de concentración
- `GrindingCircuitResult` - Resultado de circuito de molienda

`StreamBalance` (balance de un flujo de pulpa) se exporta con `.to_series()`.

## Documentación

Las guías están en [`docs/es/`](docs/es/) (y [en inglés](docs/en/)). La
[referencia de API](docs/api-reference.md), generada desde los docstrings (en
inglés), lista cada función y clase pública con su entrada del catálogo de modelos;
las fichas de modelo están en [`docs/models/`](docs/models/).

## Ejemplos

Seis notebooks de Jupyter en [`examples/`](examples/):

- [`demo_es.ipynb`](examples/demo_es.ipynb) — la demostración de tres minutos, ejecutable en Colab: ¿es confiable mi muestreo? Un muestreo real de un ciclón (Napier-Munn et al. 1996, tabla 5.4) reconciliado y comparado con el balance JKMBal del libro, su prueba chi-cuadrado y sus mediciones sospechosas, cuánto se mueve el reparto de sólidos según los datos en que se desconfíe, los modelos del catálogo detrás del resultado y cómo probar un muestreo propio ([`demo_en.ipynb`](examples/demo_en.ipynb) en inglés). Los dos se ejecutan en la capa `docs` de los tests.
- [`mass_balance.ipynb`](examples/mass_balance.ipynb) — el balance de masa de un muestreo de ciclón desde la plantilla de [`examples/surveys/`](examples/surveys/) (datos sintéticos): análisis del muestreo, reconciliación por mínimos cuadrados ponderados y sus diagnósticos (chi-cuadrado, mediciones sospechosas), corrientes balanceadas y carga circulante con su desviación estándar, ajuste de Plitt del ciclón balanceado y comparación del modelo con el balance. Se ejecuta en la capa `docs` de los tests.
- [`streams_and_classification.ipynb`](examples/streams_and_classification.ipynb) — la API v2 sobre un muestreo de hidrociclón con datos publicados: corrientes (% sólidos, P80, ajustes, mezcla, división, agua, leyes), la partición medida y los ajustes de Whiten y de Plitt comparados con los libros, los equipos clasificadores con su informe de validez, el ciclón de Plitt (nivel de verificación N0, sin validación con planta) y la serialización a JSON. Se ejecuta en la capa `docs` de los tests (en inglés, como los demás notebooks).
- [`comminution_workflow.ipynb`](examples/comminution_workflow.ipynb) — un flujo de trabajo con las funciones del catálogo: análisis granulométrico → F80/P80 → ajuste de modelos de distribución → energía y potencia de Bond con su desviación estándar → velocidad crítica → benchmark de eficiencia del índice de trabajo, con el nivel de verificación de cada modelo leído del catálogo. Se ejecuta en la capa `docs` de los tests.
- [`published_case_studies.ipynb`](examples/published_case_studies.ipynb) — reproduce casos de estudio publicados con las funciones del catálogo: los ejemplos resueltos y el reporte del ensayo de laboratorio de molino de bolas de la guía GMG de eficiencia de Bond, el artículo de cinética de flotación de electrum (PPMP 57(6), 2021), la comparación de bancos de celdas en serie, y el ejemplo clásico de P80 de Gaudin-Schuhmann, con el nivel de verificación de cada modelo leído del catálogo. Se ejecuta en la capa `docs` de los tests.

## Contribuciones

Las contribuciones son bienvenidas. Por favor, abre un issue para reportar errores o sugerir mejoras, y envía un pull request con tus cambios.

## Licencia

MIT

---

[English documentation](README.md)
