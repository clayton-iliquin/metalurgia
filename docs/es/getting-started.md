# Guía de inicio - metalurgia

Bienvenido a **metalurgia**, una biblioteca de Python para cálculos de ingeniería metalúrgica y procesamiento de minerales. Todos los ejemplos de esta página los ejecuta la suite de tests (`pytest -m docs`).

## Instalación

metalurgia todavía no está en PyPI; se publicará allí más adelante. Instale la alfa desde
su etiqueta en GitHub (Python 3.10 o posterior):

```bash
pip install "metalurgia @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

Los extras opcionales usan la misma forma: `pandas` exporta resultados a pandas
(`to_dataframe()`, `to_series()`), `excel` lee la plantilla Excel de muestreo (openpyxl) y
`mcp` instala el servidor MCP para agentes de IA:

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
pip install "metalurgia[pandas,excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

### Instalación en modo desarrollo

Si desea contribuir o modificar el código fuente, clone el repositorio e instale en modo
editable con las dependencias de desarrollo:

```bash
git clone https://github.com/clayton-iliquin/metalurgia.git
cd metalurgia
pip install -e ".[dev]"
```

---

## Corrientes de proceso (núcleo v2)

La versión 2 se construye alrededor de la **corriente de proceso**,
`metalurgia.core.Stream`. Una corriente guarda solo magnitudes primarias: sólidos secos
por clase de tamaño (t/h), agua (m3/h), densidad de sólidos (t/m3) y, opcionalmente,
leyes por clase de tamaño y por elemento. Todo lo demás (% sólidos, densidad de pulpa,
P80, leyes globales, finos) se calcula a partir de ellas, así que una corriente nunca
queda inconsistente. Las corrientes son inmutables: toda operación devuelve corrientes
nuevas.

Todas las corrientes de un circuito comparten una `SizeSeries`: aberturas de malla en
um, de mayor a menor. `n` mallas definen `n + 1` clases de tamaño; la última es el fino
bajo la malla menor.

```pycon
>>> from metalurgia.core import Assay, SizeSeries, Stream, mix
>>> mallas = SizeSeries.sqrt2(top_um=1700, n_sieves=6)
>>> print([round(malla) for malla in mallas.sizes_um])
[1700, 1202, 850, 601, 425, 301]
>>> alimentacion = Stream.from_passing(
...     size_series=mallas,
...     passing_pct=[98.0, 90.0, 78.0, 64.0, 50.0, 38.0],  # % pasante acumulado en cada malla
...     solids_tph=400.0,
...     solids_pct=65.0,
...     solids_density_tm3=2.7,
...     assays={"Cu": Assay(unit="%", values=[0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.1])},
... )
>>> print(f"agua {alimentacion.water_m3h:.1f} m3/h, pulpa {alimentacion.pulp_density_tm3:.3f} t/m3")
agua 215.4 m3/h, pulpa 1.693 t/m3
>>> print(f"P80 {alimentacion.p80_um:.0f} um, Cu {alimentacion.assay('Cu'):.3f} %, "
...       f"{alimentacion.metal_tph('Cu'):.2f} t/h de Cu")
P80 904 um, Cu 0.941 %, 3.76 t/h de Cu

```

Operaciones: mezclar corrientes, dividirlas por una fracción o por una curva de
partición (la fracción de cada clase de tamaño que va al primer producto) y agregar o
quitar agua.

```pycon
>>> division = alimentacion.split_by_partition(
...     partition_frac=[1.0, 0.95, 0.85, 0.7, 0.5, 0.3, 0.15], water_frac=0.3
... )
>>> grueso, fino = division.first, division.second
>>> print(f"grueso {grueso.total_solids_tph:.1f} t/h, fino {fino.total_solids_tph:.1f} t/h")
grueso 183.6 t/h, fino 216.4 t/h
>>> print(f"P80 del fino {fino.p80_um:.0f} um")
P80 del fino 486 um
>>> # La mezcla conserva sólidos por clase, agua y finos: deshace la división.
>>> print(mix(streams=[grueso, fino]).isclose(alimentacion))
True
>>> # Agua necesaria para llevar el fino a 35 % de sólidos.
>>> diluido = fino.with_solids_pct(solids_pct=35.0)
>>> print(f"agregar {diluido.water_m3h - fino.water_m3h:.1f} m3/h de agua")
agregar 251.1 m3/h de agua

```

Las corrientes se serializan a JSON puro, que es como las guarda un agente o un test:

```pycon
>>> import json
>>> texto = json.dumps(alimentacion.to_dict())
>>> print(Stream.from_dict(json.loads(texto)) == alimentacion)
True

```

Una entrada físicamente imposible levanta `ValueError` con el nombre del argumento:

```pycon
>>> try:
...     alimentacion.add_water(water_m3h=-1000.0)
... except ValueError as error:
...     print(error)
...
water_m3h of -1000 would remove more water than the stream carries (215.385 m³/h)

```

### Clasificación: simular y ajustar desde las corrientes

Un clasificador divide una corriente según su curva de partición. Una curva también se
puede ajustar directamente desde una alimentación y una descarga (medidas o
reconciliadas), y el ajuste se convierte en los parámetros del equipo, con la
recuperación de agua de las corrientes:

```pycon
>>> from metalurgia.units.classification import (PlittClassifier, PlittCurveParams,
...     fit_plitt_from_streams)
>>> ciclon = PlittClassifier(params=PlittCurveParams(d50c_um=300, m=2.0,
...                                                  water_to_underflow_frac=0.3))
>>> resultado = ciclon.run(alimentacion, warn=False)  # la validez queda en resultado.validity
>>> descarga = resultado.product("underflow")
>>> ajuste = fit_plitt_from_streams(feed=alimentacion, underflow=descarga)
>>> print(round(ajuste.summary.solids_to_underflow_frac, 3))
0.729
>>> parametros = ajuste.to_params()
>>> print(round(parametros.d50c_um, 1), round(parametros.m, 2), round(parametros.water_to_underflow_frac, 2))
300.0 2.0 0.3

```

### Balance de masa de un muestreo de planta

Un muestreo (corrientes, mediciones con su desviación estándar, nodos de balance) se
llena en la plantilla `examples/surveys/cyclone_survey.xlsx` (una hoja por tabla;
extra `excel`, ver Instalación), en archivos CSV, o se escribe en JSON. `reconcile`
ajusta las mediciones lo mínimo que permiten sus errores para que cierren todos los
balances, estima lo que no se midió e informa lo que no cuadra:

```pycon
>>> from metalurgia.balance import circulating_load, read_survey_csv, reconcile
>>> muestreo = read_survey_csv("examples/surveys/cyclone_survey")  # o read_survey_xlsx(...)
>>> resultado = reconcile(muestreo)
>>> print(resultado.dof, resultado.global_test.passed)
15 False
>>> print([m.key for m in resultado.measurements if m.flagged])
['cf.retained_pct[7]', 'cu.retained_pct[7]']
>>> reparto = resultado.node("cyclone").solids_split_frac["cu"]
>>> print(f"sólidos a la descarga {reparto.value:.3f} +/- {reparto.sd:.3f}")
sólidos a la descarga 0.690 +/- 0.019
>>> cc = circulating_load(resultado, recycle="cu", product="co")
>>> print(f"carga circulante {cc.value:.2f} +/- {cc.sd:.2f}")
carga circulante 2.22 +/- 0.19

```

El ciclón balanceado da una curva de partición y los parámetros del equipo, y un modelo
se compara con el balance clase por clase:

```pycon
>>> from metalurgia.balance import compare_unit, fit_node_partition
>>> from metalurgia.units.classification import PlittClassifier
>>> ajuste = fit_node_partition(resultado, node="cyclone", product="cu")
>>> equipo = PlittClassifier(params=ajuste.to_params())
>>> comparacion = compare_unit(resultado, node="cyclone", unit=equipo,
...                            products={"underflow": "cu", "overflow": "co"})
>>> print(round(ajuste.fit.d50c_um), comparacion.flagged)
108 ()

```

Toda medición necesita una desviación estándar (dada, o de un modelo de error escrito en
el muestreo); el único modelo predefinido es el de granulometría de Napier-Munn et al.
(1996, Tabla 5.6). El recorrido completo está en el notebook
`examples/mass_balance.ipynb`.

### Uso con un agente

Un agente de programación que pueda ejecutar Python usa la librería a través de su API
Python, guiado por la skill de `skills/metalurgia/SKILL.md` (registro de decisión 025). La
skill le indica calcular solo con las funciones del `api` de una entrada del catálogo,
informar el id de modelo, el nivel de verificación y la exactitud esperada de cada
resultado, leídos al ejecutar con `catalog.get` (y el eslabón más débil de una cadena),
pedir las desviaciones estándar que falten en vez de inventarlas, avisar cuando un dato
está fuera de un rango de validez y no llamar nunca a las funciones v0.1 de
`catalog.LEGACY_UNCATALOGUED` ni de `catalog.DEPRECATED`. Sus recetas (pulpa y P80,
balances de 2 y de N productos, reconciliación de un muestreo, carga circulante, ajuste de
partición, Bond) las ejecuta la suite de pruebas. La skill son instrucciones en Markdown,
así que la puede usar cualquier agente que ejecute Python y lea una skill o un archivo de
instrucciones.

Instale la librería en el entorno que usa el agente y copie la carpeta `skills/metalurgia`
a la carpeta donde el agente carga sus skills, o indíquele al agente su `SKILL.md`. Por
ejemplo, en Claude Code: `~/.claude/skills/` (todos los proyectos) o
`<proyecto>/.claude/skills/` (un proyecto):

```bash
pip install "metalurgia[excel] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
git clone --depth 1 --branch v0.2.0a3 https://github.com/clayton-iliquin/metalurgia.git
mkdir -p ~/.claude/skills && cp -r metalurgia/skills/metalurgia ~/.claude/skills/
```

En Windows (PowerShell) la última línea es
`Copy-Item -Recurse metalurgia\skills\metalurgia "$HOME\.claude\skills\"`, después de
`New-Item -ItemType Directory -Force "$HOME\.claude\skills"`. Para comprobarlo, abra el
agente en una carpeta con `examples/surveys/cyclone_survey.xlsx` y pregunte "¿Es
confiable mi muestreo de cyclone_survey.xlsx?": el agente lo reconcilia, informa la prueba
chi-cuadrado y las mediciones marcadas, y nombra `balance.reconcile.wls` con su nivel de
verificación.

### Usar desde un agente por MCP (opcional)

Un agente con un cliente MCP también puede balancear muestreos, ajustar curvas de
partición de ciclones y leer el catálogo de modelos con el servidor MCP de la librería, un
extra opcional que queda como está (seis herramientas; registros de decisión 018, 022 y
025):

```bash
pip install "metalurgia[mcp] @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a3"
```

Funciona por stdio con el comando `metalurgia-mcp` (o `python -m metalurgia.mcp`) y tiene
seis herramientas de solo lectura, con JSON de entrada y de salida:

- `survey_format`: el esquema JSON del muestreo y la estructura de la plantilla Excel/CSV.
- `analyze_survey`: grados de libertad, observabilidad y redundancia de un muestreo, para
  revisar un plan de muestreo antes de muestrear.
- `reconcile_survey`: el muestreo reconciliado (`ReconciliationResult.to_dict()`, sin la
  covarianza salvo que `include_covariance` sea verdadero).
- `fit_cyclone_partition`: reconcilia el muestreo y ajusta una curva de partición de
  Plitt o de Whiten a un nodo clasificador (`node`, y `product` = la salida con los
  sólidos gruesos, la descarga de un ciclón): el ajuste con sus desviaciones, los
  parámetros del equipo, el reparto del nodo, las entradas del catálogo usadas y los
  problemas de validez de la reconciliación.
- `list_models` y `get_model`: el catálogo de modelos, con el nivel de verificación de
  cada modelo (qué tan fielmente el código reproduce su fuente) y su exactitud esperada
  (errores informados por una fuente; una lista vacía significa que no hay ninguno
  informado, no que el error sea cero).

El muestreo se da como JSON en la llamada o como ruta a una plantilla `.xlsx`, un
directorio de CSV o un archivo `.json` (mejor una ruta absoluta). Un muestreo inválido
vuelve como error de la herramienta con el mensaje de la librería, que nombra el campo, o
la hoja y la celda.

Se registra en el cliente MCP del agente con la ruta completa del comando en el entorno
donde está instalado el extra (`Scripts` en Windows, `bin` en Linux y macOS). Por
ejemplo, en Claude Code, en el ámbito de usuario (disponible en todos los proyectos):

```bash
claude mcp add --scope user metalurgia -- <ruta-al-venv>/Scripts/metalurgia-mcp
```

O, en Claude Desktop, se agrega en `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "metalurgia": {
      "command": "<ruta-al-venv>/Scripts/metalurgia-mcp"
    }
  }
}
```

La skill de arriba aplica las mismas reglas a las herramientas; una sesión nueva del
agente carga el servidor. En Claude Code, si el servidor ya estaba registrado, con una
versión anterior o en el ámbito local por defecto (un solo proyecto), se quita
(`claude mcp remove metalurgia`, con `--scope local` o `--scope user` para elegir uno) y se
agrega de nuevo con el comando de arriba, para que las herramientas aparezcan en todos los
proyectos.

Luego se pide, por ejemplo: "Reconcilia el muestreo de `<ruta>/cyclone_survey.xlsx`, dime
qué mediciones son sospechosas y ajusta una curva de Plitt al ciclón".

### Series de mallas y ajuste de distribuciones

Además de una lista propia de aberturas y de la serie √2, una serie puede seguir las
mallas Tyler. La distribución de Rosin-Rammler (o de Gates-Gaudin-Schuhmann) se ajusta
sobre las mallas con 0 < % pasante < 100, sobre la forma linealizada, como Moly-Cop
Tools (por defecto), o por mínimos cuadrados no lineales sobre el % pasante, como los
parámetros impresos en Napier-Munn et al. (1996, Tabla A3.2); ver la decisión 008.

```pycon
>>> tyler = SizeSeries.tyler(coarsest_mesh=10, finest_mesh=200)
>>> print([round(malla, 1) for malla in tyler.sizes_um], tyler.n_classes)
[1666.7, 1178.6, 833.4, 589.3, 416.7, 294.6, 208.3, 147.3, 104.2, 73.7] 11
>>> for metodo in ("linearized", "nonlinear"):
...     ajuste = alimentacion.fit_rosin_rammler(method=metodo)
...     print(f"{metodo}: k {ajuste.k_um:.0f} um, n {ajuste.n:.3f}, R2 {ajuste.r_squared:.4f}")
...
linearized: k 578 um, n 1.196, R2 0.9960
nonlinear: k 584 um, n 1.145, R2 0.9990

```

### Mediciones puntuales: propiedades de pulpa y unidades

```pycon
>>> from metalurgia.core import pulp_density_tm3, solids_pct_from_pulp_density
>>> from metalurgia.conversions import inches_to_um, psi_to_kpa, tyler_mesh_to_um
>>> print(round(pulp_density_tm3(solids_pct=65, solids_density_tm3=2.7), 4))
1.6928
>>> print(round(solids_pct_from_pulp_density(pulp_density_tm3=1.8, solids_density_tm3=2.7), 2))
70.59
>>> print(inches_to_um(inches=0.5), round(psi_to_kpa(psi=12), 2), round(tyler_mesh_to_um(mesh=200), 2))
12700.0 82.74 73.66

```

## Funciones de v0.1

Las funciones siguientes vienen de la versión 0.1. Siguen funcionando hasta que se
porten a los subpaquetes v2 (ver `ROADMAP.md`); las de pulpa y granulometría ya
funcionan sobre el núcleo v2. Las que ya tienen reemplazo en el catálogo emiten un
`DeprecationWarning` que nombra el reemplazo (`metalurgia.catalog.DEPRECATED`).

### Conversiones

El módulo `conversions` proporciona funciones para convertir entre distintas representaciones de pulpa y calcular el nivel de carga de un molino.

```pycon
>>> from metalurgia.conversions import solids_to_density, density_to_solids, mill_charge_level
>>> # Calcular la densidad de una pulpa con 65% de sólidos y gravedad específica 2.7
>>> densidad = solids_to_density(2.7, 65)
>>> print(f"Densidad de la pulpa: {densidad:.3f} t/m3")
Densidad de la pulpa: 1.693 t/m3
>>> # Calcular el porcentaje de sólidos a partir de la densidad de pulpa
>>> porcentaje = density_to_solids(2.7, 1.8)
>>> print(f"Porcentaje de sólidos: {porcentaje:.1f}%")
Porcentaje de sólidos: 70.6%
>>> # Calcular el nivel de carga del molino
>>> # Altura libre: 1.2 m, Diámetro del molino: 3.6 m
>>> nivel = mill_charge_level(1.2, 3.6)
>>> print(f"Nivel de carga del molino: {nivel:.1f}%")
Nivel de carga del molino: 71.0%

```

---

### Recuperación metálica

`metal_recovery` y `circulating_load` de la v0.1 son obsoletas: el balance de dos
productos del catálogo (`balance.two_product`) da los mismos valores como fracción o
razón, con su desviación estándar.

```pycon
>>> from metalurgia.balance import two_product_circulating_load, two_product_recovery
>>> # Ley de alimentación: 1.5% Cu, de concentrado: 25.0% Cu, de cola: 0.1% Cu
>>> recuperacion = two_product_recovery(feed=1.5, concentrate=25.0, tail=0.1)
>>> print(f"Recuperación metálica: {100 * recuperacion.value:.2f}%")
Recuperación metálica: 93.71%
>>> # Carga circulante U/O de un circuito cerrado desde el % de sólidos del ciclón
>>> cc = two_product_circulating_load(
...     feed=45, underflow=70, overflow=30, sd_feed=1, quantity="percent_solids"
... )
>>> print(f"Carga circulante: {cc.value:.2f} +/- {cc.sd:.2f}")
Carga circulante: 1.40 +/- 0.15

```

---

### Hidrociclón

El módulo `hydrocyclone` permite realizar el balance completo de un hidrociclón.

```pycon
>>> from metalurgia.hydrocyclone import hydrocyclone_balance
>>> # Balance completo del hidrociclón
>>> # Alimentación: 100 tph, Gravedad específica: 2.7
>>> # Sólidos alimentación: 45%, Sólidos underflow: 70%, Sólidos overflow: 30%
>>> resultado = hydrocyclone_balance(
...     100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
... )
>>> # Acceder a la carga circulante
>>> # La carga circulante es una razón adimensional (p. ej. 2.5 significa que
>>> # recirculan 2.5 toneladas por cada tonelada de producto), no un porcentaje.
>>> print(f"Carga circulante: {resultado.circulating_load:.2f}")
Carga circulante: 1.40
>>> # Acceder a los flujos individuales
>>> print(f"Alimentación - Mineral seco: {resultado.feed.ore_tph:.1f} tph")
Alimentación - Mineral seco: 100.0 tph
>>> print(f"Overflow - Mineral seco: {resultado.overflow.ore_tph:.1f} tph")
Overflow - Mineral seco: 41.7 tph
>>> print(f"Underflow - Mineral seco: {resultado.underflow.ore_tph:.1f} tph")
Underflow - Mineral seco: 58.3 tph
>>> # Ver el balance completo como DataFrame
>>> df = resultado.to_dataframe()
>>> df.shape
(7, 3)

```

---

### Concentración

`balance_1_concentrate`, `balance_2_concentrates` y `balance_3_concentrates` de la
v0.1 son obsoletas: el balance de N productos del catálogo (`balance.n_product`) resuelve
un nodo con `N` productos a partir de `N - 1` leyes y da los repartos de masa
(`splits`) y las recuperaciones como fracción, con su desviación estándar. Los tonelajes
son los repartos por la alimentación seca.

```pycon
>>> from metalurgia.balance import n_product_balance
>>> # Concentrados de Cu y de Zn y una cola, con las leyes de Cu y Zn (%)
>>> b = n_product_balance(
...     feed={"Cu": 0.867, "Zn": 2.896},
...     concentrates={"Conc Cu": {"Cu": 25.0, "Zn": 4.0},
...                   "Conc Zn": {"Cu": 0.5, "Zn": 50.0}},
...     tail={"Cu": 0.1, "Zn": 0.3},
... )
>>> seco_t = 1000 * (1 - 8 / 100)  # 1000 t de alimentación húmeda con 8 % de humedad
>>> for nombre, reparto in b.splits.items():
...     print(f"{nombre}: {reparto.value * seco_t:.1f} t secas")
...
Conc Cu: 27.6 t secas
Conc Zn: 46.0 t secas
tail: 846.4 t secas
>>> r = b.recoveries["Conc Cu"]["Cu"]
>>> print(f"Recuperación de Cu al concentrado de Cu: {100 * r.value:.1f}%")
Recuperación de Cu al concentrado de Cu: 86.5%

```

---

### Molienda

El módulo de molienda ofrece balances para circuitos directos, inversos y SAG. Cada función retorna un objeto `GrindingCircuitResult` con los flujos del circuito y la carga circulante.

```pycon
>>> from metalurgia.grinding.direct import direct_circuit_balance
>>> # Balance de circuito directo de molienda
>>> # Alimentación fresca: 200 tph, Humedad: 5%, Gravedad específica: 2.7
>>> # Sólidos overflow: 30%, Sólidos underflow: 70%
>>> # Sólidos alimentación ciclón: 45%, Sólidos descarga molino: 75%
>>> resultado = direct_circuit_balance(
...     200, moisture=5, specific_gravity=2.7,
...     sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
... )
>>> # Carga circulante del circuito
>>> # La carga circulante es una razón adimensional (p. ej. 2.5 significa que
>>> # recirculan 2.5 toneladas por cada tonelada de producto), no un porcentaje.
>>> print(f"Carga circulante: {resultado.circulating_load:.2f}")
Carga circulante: 1.40
>>> # Acceder a flujos individuales
>>> for nombre, flujo in resultado.streams.items():
...     print(f"{nombre}: {flujo.ore_tph:.1f} tph mineral, {flujo.water_m3h:.1f} m3/h agua")
...
Fresh Feed: 190.0 tph mineral, 10.0 m3/h agua
Mill Feed: 456.0 tph mineral, 124.0 m3/h agua
Water to Mill: 0.0 tph mineral, 28.0 m3/h agua
Mill Discharge: 456.0 tph mineral, 152.0 m3/h agua
Water to Discharge: 0.0 tph mineral, 405.3 m3/h agua
Cyclone Feed: 456.0 tph mineral, 557.3 m3/h agua
Cyclone Underflow: 266.0 tph mineral, 114.0 m3/h agua
Cyclone Overflow: 190.0 tph mineral, 443.3 m3/h agua
>>> # Ver el balance completo como DataFrame
>>> df = resultado.to_dataframe()
>>> df.shape
(7, 8)

```

### Energía de Bond y potencia de molinos

Tamaños en um, energía en kWh por tonelada métrica, potencia en kW, tonelaje en t/h y
dimensiones del molino en m. La energía, la potencia y el índice de trabajo operacional
de Bond son la entrada `comminution.bond` del catálogo, en `metalurgia.calc`: cada
función devuelve un `CalcResult` con el valor, su desviación estándar de primer orden (a
partir de los argumentos opcionales `sd_*`) y un informe de validez, y emite un aviso
fuera de los rangos del modelo. `bond_specific_energy`, `bond_mill_power`,
`specific_energy_from_power`, `operating_work_index` y `wi_efficiency_ratio` de la v0.1
son obsoletas. El índice de trabajo de molino de bolas del ensayo de laboratorio de Bond
es la entrada `comminution.bond_test` (`bond_ball_mill_work_index` de `metalurgia.calc`);
la función de la v0.1 con el mismo nombre es obsoleta. La velocidad crítica de un molino
es la entrada `comminution.critical_speed` (`critical_speed_rpm`); `mill_critical_speed`
de la v0.1 es obsoleta. El ensayo de molino de barras sigue siendo una función de la v0.1;
sigue la guía GMG *Determining the Bond Efficiency of Industrial Grinding Circuits* (2021)
y Bond (1961).

```pycon
>>> from metalurgia.calc import (bond_ball_mill_work_index, bond_specific_energy,
...                              critical_speed_rpm, operating_work_index)
>>> # Energía de F80 a P80 (tercera teoría de Bond), con la desviación estándar de Wi
>>> w = bond_specific_energy(work_index_kwht=16.1, f80_um=1000, p80_um=212,
...                          sd_work_index_kwht=0.5)
>>> print(f"{w.value:.2f} ± {w.sd:.2f} kWh/t")
5.97 ± 0.19 kWh/t
>>> # Índice de trabajo operacional de un circuito: potencia, tonelaje, F80 y P80
>>> wio = operating_work_index(power_kw=3150, throughput_tph=450, f80_um=2500, p80_um=212)
>>> print(f"{wio.value:.1f} kWh/t")
14.4 kWh/t
>>> # Índice de trabajo de molino de bolas del ensayo estándar (toneladas métricas)
>>> wi = bond_ball_mill_work_index(closing_screen_um=75, grams_per_revolution=1.22,
...                                f80_um=2540, p80_um=57)
>>> print(f"{wi.value:.1f} kWh/t")
13.7 kWh/t
>>> # Velocidad crítica de un molino de 0.5 m con bolas de 40 mm
>>> nc = critical_speed_rpm(diameter_m=0.5, media_diameter_m=0.04)
>>> print(f"{nc.value:.1f} rpm")
62.4 rpm

```

### Cinética de flotación

Tiempos en minutos, recuperaciones en %, constantes cinéticas en 1/min. El modelo de
primer orden del catálogo (`flotation.first_order`, en `metalurgia.calc`) ajusta la
recuperación máxima y la constante cinética con sus errores estándar; una recuperación
máxima que termina en su límite de 100 % aparece en `at_bound`. `fit_garcia_zuniga` de la
v0.1 es obsoleta en su favor. El modelo de Klimpel (`flotation.klimpel`, N0: las fuentes
publican su ecuación sin un ejemplo resuelto) reparte las constantes cinéticas por igual
entre 0 y un máximo `K`; `fit_klimpel` lo ajusta del mismo modo y devuelve el mismo
`FlotationKineticsFit` con `model="klimpel"`, y `fit_klimpel` de la v0.1 es obsoleta en su
favor. `bank_recovery_pct` (`flotation.bank`) da la recuperación de un banco de celdas
perfectamente mezcladas en serie a partir del tiempo de residencia del banco completo, y
`bank_volume_m3` (`flotation.cell_volume`) el volumen efectivo de las celdas que lo
contienen; ambas reciben valores de planta, sin aplicar un factor de escalamiento de
laboratorio. `bank_recovery` de la v0.1 es obsoleta en favor de `bank_recovery_pct`.

```pycon
>>> from metalurgia.calc import bank_recovery_pct, bank_volume_m3
>>> from metalurgia.calc import first_order_recovery_pct, fit_first_order, fit_klimpel
>>> tiempos, recuperaciones = [0.5, 1, 2, 4, 8, 12], [28, 45, 65, 80, 86, 87.5]
>>> ajuste = fit_first_order(time_min=tiempos, recovery_pct=recuperaciones)
>>> print(f"primer orden: Rinf={ajuste.max_recovery_pct:.1f}%, "
...       f"k={ajuste.rate_constant_per_min:.2f} 1/min, at_bound={ajuste.at_bound}")
primer orden: Rinf=86.2%, k=0.73 1/min, at_bound=()
>>> r = first_order_recovery_pct(time_min=3, rate_constant_per_min=0.73,
...                              max_recovery_pct=86.2, sd_rate_constant_per_min=0.03)
>>> print(f"R(3 min) = {r.value:.1f} ± {r.sd:.1f} %")
R(3 min) = 76.6 ± 0.9 %
>>> klimpel = fit_klimpel(time_min=tiempos, recovery_pct=recuperaciones)
>>> print(f"{klimpel.model}: Rinf={klimpel.max_recovery_pct:.1f}%, "
...       f"K={klimpel.rate_constant_per_min:.2f} 1/min")
klimpel: Rinf=93.7%, K=1.53 1/min
>>> una = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0)
>>> cuatro = bank_recovery_pct(rate_constant_per_min=1.0, residence_time_min=4.0, n_cells=4)
>>> print(round(una.value, 2), round(cuatro.value, 2))
80.0 93.75
>>> v = bank_volume_m3(throughput_tph=1000, residence_time_min=12.5, gas_holdup_pct=15,
...                    solids_pct=35, solids_density_tm3=3)
>>> print(f"volumen del banco = {v.value:.0f} m3, {v.value / 7:.0f} m3 por celda con 7 celdas")
volumen del banco = 537 m3, 77 m3 por celda con 7 celdas

```

### Curva granulométrica

`GranulometricCurve` recibe de 3 a 25 tamaños (um) con su % pasante acumulado, en
cualquier orden. Los tamaños se interpolan entre los dos puntos que encierran el valor,
en log-log por defecto (también `method="semilog"` o `"linear"`); fuera del rango medido
lanza `ValueError`. El código nuevo puede usar `Stream` y `metalurgia.core.psd`.

```pycon
>>> from metalurgia import GranulometricCurve, fit_gaudin_schumann, fit_rosin_rammler
>>> curva = GranulometricCurve(
...     [9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
...     [99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
... )
>>> print(f"P80 = {curva.d80():.0f} um, D50 = {curva.d50():.0f} um, D25 = {curva.d_size(25):.0f} um")
P80 = 2235 um, D50 = 711 um, D25 = 249 um
>>> rr = fit_rosin_rammler(curva)
>>> print(f"Rosin-Rammler: k={rr.k:.1f}, n={rr.n:.3f}, R2={rr.r_squared:.4f}")
Rosin-Rammler: k=1297.2, n=0.896, R2=0.9854
>>> gs = fit_gaudin_schumann(curva)
>>> print(f"Gaudin-Schumann: k={gs.k:.1f}, m={gs.m:.3f}, R2={gs.r_squared:.4f}")
Gaudin-Schumann: k=4028.2, m=0.638, R2=0.9128

```

---

## Trabajando con resultados

Todas las funciones de balance retornan objetos con estructura consistente que facilitan el análisis posterior.

### Convertir a DataFrame

Todos los objetos de resultado incluyen el método `.to_dataframe()` que retorna un `pandas.DataFrame` listo para análisis o exportación (requiere el extra `pandas`):

```pycon
>>> resultado = hydrocyclone_balance(
...     100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
... )
>>> df = resultado.to_dataframe()
>>> # Exportar a Excel
>>> df.to_excel("balance_hidrociclon.xlsx")  # doctest: +SKIP
>>> # Exportar a CSV
>>> df.to_csv("balance_hidrociclon.csv")  # doctest: +SKIP

```

### Acceder a atributos individuales

Cada flujo del balance (`StreamBalance`) contiene los siguientes atributos:

```pycon
>>> flujo = resultado.feed
>>> print(f"Mineral seco: {flujo.ore_tph} tph")
Mineral seco: 100 tph
>>> print(f"Agua: {flujo.water_m3h} m3/h")
Agua: 122.22222222222223 m3/h
>>> print(f"Pulpa: {flujo.slurry_tph} tph")
Pulpa: 222.22222222222226 tph
>>> print(f"Volumen de pulpa: {flujo.slurry_m3h} m3/h")
Volumen de pulpa: 159.25925925925927 m3/h
>>> print(f"Densidad: {flujo.density} t/m3")
Densidad: 1.3953488372093026 t/m3
>>> print(f"Sólidos v/v: {flujo.solids_vv}%")
Sólidos v/v: 23.25581395348837%
>>> print(f"Sólidos w/w: {flujo.solids_ww}%")
Sólidos w/w: 45%

```

### Convertir un flujo a pandas Series

Cada `StreamBalance` puede convertirse en una `pandas.Series` con el método `.to_series()`:

```pycon
>>> serie = resultado.feed.to_series("Alimentacion")
>>> serie.shape
(7,)

```

---

## Siguiente paso

Para conocer todos los parámetros y opciones disponibles, consulte la
[referencia de API](../api-reference.md), generada desde los docstrings (en inglés): la
firma, los argumentos y la entrada del catálogo de modelos (nivel de verificación y
exactitud esperada) de cada función y clase pública. Las fichas de modelo en
[`docs/models/`](../models/) dan las ecuaciones y las fuentes.
