# Hoja de ruta — metalurgia v2

> Estado: **vigente**, actualizada el 2026-11-27
>
> Este documento es la guía de desarrollo de la librería. Toda iteración parte de aquí y
> termina actualizándolo (tabla de estado, decisiones). Si algo de lo que se implementa
> contradice este documento, se corrige primero el documento.
>
> Los roles del proyecto (el responsable y los agentes de IA que asesoran, construyen y
> revisan), los códigos de iteración y las palabras de estado de este documento se definen
> en [AGENTS.md](AGENTS.md) (en inglés).

## Estado de hitos

| Hito | Nombre | Iteraciones | Estado |
|---|---|---|---|
| H0 | Fundaciones | 0 | Completado |
| H1 | Núcleo de corrientes | 1 | Completado (2026-10-28) |
| H2 | Clasificación (curvas de partición, ciclón de Plitt) | 2 | Completado (2026-10-31) |
| H2b | Ciclones de Nageswararao y CIMM, oráculo JKSimMet | 2b | Pendiente |
| H3 | Molienda y circuitos | 3a, 3b | Pendiente |
| H4a-MVP | Balance de muestreos: reconciliación, dos productos, comparación con modelos (registro 015) | 4a-MVP | Completado (2026-11-17) |
| H4 | Balance y calibración (resto de 4a; 4b) | 4a, 4b | Pendiente |
| CAT | Catálogo de modelos (registros 019 a 021) | CAT-1, CAT-2, CAT-3 | Completado: CAT-1 a CAT-3 aprobados |
| MCP-2 | Skill y herramientas de catálogo y de ajuste (adelanto de H6, registro 022) | MCP-2 | Completado (2026-11-20) |
| MCP-3 | Herramientas de comparación con modelos y de balance de dos productos | MCP-3 | Pendiente |
| L | Lanzamiento de la alfa pública `0.2.0a1` y su demostración `0.2.0a2` (registro 025); cuadernos de ejemplo | L1, L2, L3, L4 | L1 a L3 completados (2026-11-27; L1, L2, L2-fix, L2-fix2, L3 y L3-fix aprobados; alfas `0.2.0a1` y `0.2.0a2` publicadas); L4, cuadernos de ejemplo con funciones del catálogo y guardados ejecutados, construido, en revisión |
| A | Agente: skill para la API Python (registro 025) | A | Completado (2026-11-27; A, A-fix y A-fix2 aprobados) |
| P | Promoción de la v0.1 por familia, con auditoría de procedencia | P1, P2, P3 | Completado (2026-11-27; P1, P2 y P3 aprobados por el responsable); siguen, según el orden, la iteración de renombres y la etiqueta 0.2.0 |
| H5 | Ampliación de equipos | 5a … 5f | Pendiente |
| H6 | Capa agéntica v1 → **release 1.0** | 6 | Pendiente |
| H7 | Simulación dinámica | 7+ | Pendiente |

H0: la CI de GitHub (3.10–3.13 y sin pandas) corre desde el 2026-11-27, en verde.

Hitos e iteraciones cerrados, en una entrada cada uno; el detalle está en el
[CHANGELOG](CHANGELOG.md) y en los registros de decisión:

- H1, completado el 2026-10-28: núcleo de corrientes, modelos con oráculo en N2; registros
  [007](docs/decisions/007-diseno-stream.md) a [011](docs/decisions/011-split-n2-en-h1.md).
- H2, completado el 2026-10-31: curvas de partición y ciclón de Plitt (el CIMM pasa a
  H2b); registros [012](docs/decisions/012-interfaz-equipos.md) a
  [014](docs/decisions/014-salida-h2-cimm.md).
- H4a-MVP, completado el 2026-11-17: balance de muestreos; registros
  [015](docs/decisions/015-balance-reconciliacion.md) a
  [017](docs/decisions/017-plantilla-excel.md).
- MCP-1, 2026-11-17: servidor MCP con tres herramientas de balance;
  [registro 018](docs/decisions/018-servidor-mcp.md).
- CAT-1 a CAT-3, 2026-11-18: catálogo, verificación y exactitud esperada, referencia de API
  generada; registros [019](docs/decisions/019-catalogo-de-modelos.md),
  [020](docs/decisions/020-verificacion-y-exactitud.md) y
  [021](docs/decisions/021-referencia-api-generada.md).
- MCP-2, completado el 2026-11-20: herramientas de catálogo y de ajuste, skill;
  [registro 022](docs/decisions/022-mcp2-catalogo-ajuste-skill.md).
- P1, completado el 2026-11-27 (familia aprobada por el responsable): P1a (2026-11-20),
  carga circulante de dos productos y primeras funciones v0.1 obsoletas
  ([registro 024](docs/decisions/024-carga-circulante-y-p1a.md)); P1b (2026-11-26, con
  P1b-fix y P1b-fix2), balance de N productos (`balance.n_product`), que deja obsoletas
  `balance_1/2/3_concentrate(s)`.
- P2, completado el 2026-11-27 (familia aprobada por el responsable), en el nuevo paquete
  `metalurgia.calc`: P2a, energía específica, potencia y Wi operativo de Bond
  (`comminution.bond`); P2b, Wi del ensayo de laboratorio de molino de bolas
  (`comminution.bond_test`; el de barras queda en la v0.1); P2c, velocidad crítica de un
  molino (`comminution.critical_speed`). Las funciones v0.1 que reemplazan quedan obsoletas.
- P3, completado el 2026-11-27 (familia aprobada por el responsable), en `metalurgia.calc`:
  P3a, cinética de flotación batch de primer orden y su ajuste (`flotation.first_order`);
  P3b, recuperación de un banco de celdas (`flotation.bank`) y su volumen
  (`flotation.cell_volume`); P3c, cinética de Klimpel y su ajuste (`flotation.klimpel`, en N0
  por decisión del responsable). El módulo v0.1 `flotation` queda obsoleto por completo.
- L, completado el 2026-11-27: alfa pública `0.2.0a1` (L1 y L2, con L2-fix y L2-fix2) y
  demostración del muestreo de un ciclón con la alfa `0.2.0a2` (L3, con L3-fix);
  [registro 025](docs/decisions/025-lanzamiento-alfa.md).
- A, completado el 2026-11-27: skill para que un agente use la API Python (A, con A-fix y
  A-fix2), [registro 025](docs/decisions/025-lanzamiento-alfa.md).

La alfa `0.2.0a3` (skill, P2 y P3) está preparada en `v2`, sin etiqueta todavía.

La promesa de la librería es ser **fiel a la fuente publicada y verificada** (N1, N2): no
hay modelos validados con datos de planta (ninguna declaración de exactitud de tipo
`plant`, registro 020).

Orden actualizado por el responsable el 2026-11-27
([registro 025](docs/decisions/025-lanzamiento-alfa.md)), que reemplaza el del 2026-11-20
([registro 023](docs/decisions/023-contrato-api-y-v01.md), cuyo paso P1 ya se cumplió):
L1 y L2 (alfa pública); publicación del repositorio y etiqueta `v0.2.0a1`; L3 (nueva
demostración y alfa `0.2.0a2`, que espera la campaña); A (skill para la API Python); P2 y
P3 (promoción de la v0.1, completadas el 2026-11-27 en paralelo con L3 y A); una iteración
de renombres que alinea la API pública con `GLOSSARY.md`; la etiqueta 0.2.0, que es la V0;
MCP-3; H3. El servidor MCP queda como en MCP-2 hasta MCP-3; la skill se reescribe en A.

**V0** (versión 0.2.0): un ingeniero resuelve con modelos del catálogo en N1 o más esta
lista cerrada de siete tareas:

1. propiedades de pulpa y P80;
2. balance de 2 a 4 productos;
3. reconciliación de un muestreo;
4. carga circulante;
5. curva de partición de un ciclón;
6. energía de Bond, potencia y Wi operativo;
7. cinética de flotación batch y de un banco de celdas.

---

## 1. Visión y alcance

El objetivo final es un **agente de IA para procesamiento de minerales** que trabaje sobre una
base de verdad. La librería es esa base: cálculos metalúrgicos reales, tal como se usan en
operación, cada uno con fuente publicada, rango de validez y nivel de validación conocido.

```
                    Interfaz de usuario            (fuera de la librería, al final)
                              │
                     Agente de IA metalúrgico
          ┌───────────────────┼───────────────────┐
     Skill / MCP          RAG de papers        Datos de planta
          │            (troubleshooting)        (Seeq / PI)
   ┌──────┴──────┐
   │ metalurgia  │  ← este repositorio
   └─────────────┘
```

**La librería es:** corrientes de proceso, modelos de equipos, solver de circuitos, balance de
masa, ajuste de parámetros y (más adelante) simulación dinámica, con una API pensada para
que la use tanto una persona como un agente.

**La librería no es:**
- Una herramienta de gráficos. No se incluyen gráficos ni dependencias de visualización; eso
  vive en la interfaz.
- Una interfaz de usuario ni un servidor web.
- Un RAG ni un agente. Esos se construyen encima.

---

## 2. Principios rectores

| # | Principio | Qué implica en la práctica |
|---|---|---|
| P1 | **Trazabilidad** | Toda ecuación tiene una fuente citada (sección 4). Sin fuente no se implementa. |
| P2 | **La corriente es la unidad de información** | Los equipos reciben y entregan `Stream`. Nada de pasar % sólidos o P80 sueltos entre equipos. |
| P3 | **Una sola verdad por corriente** | Se guardan solo las magnitudes primarias; todo lo demás (P80, % sólidos, densidad de pulpa) se calcula. Nunca pueden quedar inconsistentes. |
| P4 | **Rangos de validez explícitos** | Cada modelo declara su rango. Fuera de rango, el resultado lo informa de forma estructurada; nunca en silencio. |
| P5 | **Validación antes que funcionalidad** | Un modelo sin pruebas de referencia no se publica. Mejor pocos modelos confiables que muchos dudosos. |
| P6 | **API apta para agentes** | Argumentos por nombre, entradas y salidas serializables a JSON, errores con mensajes accionables, resultados deterministas. |
| P7 | **Implementar desde la literatura, validar con software** | JKSimMet, Moly-Cop Tools y ModSim se usan como referencia y oráculo numérico, nunca como código a copiar. |
| P8 | **Iteraciones pequeñas y revisadas** | Cada iteración cierra con pruebas verdes, documentación y revisión antes de seguir. |

---

## 3. Convenciones técnicas

### 3.1 Unidades

Una sola unidad por magnitud, indicada en el nombre del argumento o atributo.

| Magnitud | Unidad | Sufijo | Ejemplo |
|---|---|---|---|
| Flujo de sólidos secos | t/h | `_tph` | `solids_tph` |
| Flujo de agua | m³/h | `_m3h` | `water_m3h` |
| Tamaño de partícula | µm | `_um` | `p80_um`, `d50c_um` |
| Dimensiones de equipo | m | `_m` | `diameter_m`, `apex_m` |
| Densidad | t/m³ (= g/cm³) | `_tm3` | `solids_density_tm3` |
| Potencia | kW | `_kw` | `power_kw` |
| Energía específica | kWh/t | `_kwht` | `specific_energy_kwht` |
| Presión | kPa | `_kpa` | `pressure_kpa` |
| Tiempo | min | `_min` | `time_min`, `residence_time_min` |
| Constante cinética de primer orden | 1/min | `_per_min` | `rate_constant_per_min` |
| Volumen | m³ | `_m3` | `bank_volume_m3` |
| Fracciones | adimensional 0–1 | `_frac` | `charge_frac` |
| Porcentajes | 0–100 | `_pct` | `solids_pct` |

Las leyes se guardan con su unidad declarada por elemento (`%`, `g/t`, `ppm`); la librería no
convierte leyes implícitamente. Las conversiones de unidades de entrada (pulgadas, psi, mallas
Tyler) se ofrecen como funciones explícitas en `metalurgia.conversions`.

### 3.2 Serie de tamaños y corriente

- **`SizeSeries`**: tamaños de malla en µm, en orden descendente. La clase *i* es el material
  entre la malla *i−1* y la *i*; la última clase es el fino bajo la malla menor. Por defecto,
  serie √2. Todas las corrientes de un circuito comparten la misma serie.
- **`Stream`** guarda solo magnitudes primarias:
  - sólidos por clase de tamaño (t/h por clase);
  - agua (m³/h);
  - densidad de sólidos (t/m³);
  - leyes por clase de tamaño y por elemento (opcional).
- **Derivadas** (propiedades calculadas): sólidos totales, % sólidos, densidad de pulpa, caudal
  volumétrico de pulpa, granulometría acumulada, P80/D50/Pxx, leyes globales, finos metálicos.
- Operaciones básicas en el núcleo: mezclar corrientes, dividir por fracción, dividir por curva
  de partición por tamaño, agregar o quitar agua.
- Especies minerales con densidad propia (para flotación y concentración): ver decisión D3.

### 3.3 Interfaz de equipos

- Estacionario: `unit.run(feed: Stream | dict[str, Stream]) -> UnitResult`.
- `UnitResult` contiene las corrientes de producto por nombre (`overflow`, `underflow`,
  `product`…), magnitudes del equipo (potencia, presión, d50c…) y el **informe de validez**.
- Los parámetros del equipo son un objeto inmutable separado del equipo (`params`), para poder
  cambiar uno y volver a simular sin efectos secundarios.
- Cada modelo expone metadatos: `model_id`, fuente, nivel de verificación, exactitud esperada y rangos de validez.
- Dinámica (H7): `unit.derivatives(state, inputs)`; se agrega sin modificar `run`.

### 3.4 Errores y advertencias

| Situación | Comportamiento |
|---|---|
| Entrada físicamente imposible (flujo negativo, fracciones que no suman 1) | `ValueError` con mensaje que dice qué argumento y por qué |
| Entrada válida pero fuera del rango del modelo | El cálculo se hace, el resultado incluye `validity.issues` y se emite `ModelRangeWarning` |
| Solver que no converge | `ConvergenceError` con iteraciones, residuo y corriente de corte |

### 3.5 Serialización

`Stream`, parámetros y resultados tienen `to_dict()` y `from_dict()` que producen y aceptan
JSON puro. Es la base de la capa agéntica (H6) y de los datos de prueba.

### 3.6 Dependencias, versiones e idioma

- Núcleo: `numpy`, `scipy`. Opcionales según D1.
- Desarrollo: `pytest`, `hypothesis`, `ruff`, `mypy`, `openpyxl` (solo para herramientas de
  extracción de oráculos, nunca en el paquete).
- Python ≥ 3.10; CI en 3.10, 3.11, 3.12 y 3.13.
- Código, nombres y docstrings en inglés (como hoy). Comentarios de tests pueden ir en español.
  Idioma de fichas y guías: D2.
- Versionado: la v2 sale como `0.2.0`; cada hito sube la versión menor; `1.0.0` al cerrar H6.

---

## 4. Fuentes y trazabilidad

### 4.1 Jerarquía de fuentes

| Nivel | Tipo | Uso | Ejemplos |
|---|---|---|---|
| F1 | Publicación primaria del modelo | **Origen de la ecuación** | Nageswararao (1978), Plitt (1976), Whiten (1972), Austin et al. (1984), Herbst & Fuerstenau (1980) |
| F2 | Libros de referencia y manuales | Forma de uso industrial, parámetros típicos, rangos | Napier-Munn et al. (1996), King (2012), Wills & Finch (2016), manual de JKSimMet 6 |
| F3 | Software de referencia | **Solo oráculo numérico** para validar | JKSimMet 6.2, Moly-Cop Tools 3.0, ModSim 3.6 |
| F4 | Datos de planta | Calibración y validación en operación | Muestreos, historiador (Seeq / PI) |

### 4.2 Reglas

- Se implementa desde F1/F2 y se cita en el docstring (sección *References*) y en la ficha.
- No se copia al repositorio código, fórmulas de celdas ni texto de manuales de F3. Sí se
  guardan los números de entrada y salida de casos ejecutados (datos de oráculo).
- Cuando F3 implementa una variante no documentada en F1/F2, se documenta como diferencia en
  la ficha y se busca la fuente; si no aparece, se usa el comportamiento observado como caja
  negra y la ficha lo declara así.
- Identificador de fuente: clave corta en `docs/references.md` (ej. `NAG1978`, `PLITT1976`,
  `JKSM6`). Ecuaciones citadas con su número original (ej. `JKSM6 M200.4`).

### 4.3 Software de referencia

| Software | Versión | Qué aporta como oráculo |
|---|---|---|
| JKSimMet (JKTech) | 6.2 | Simulación de circuitos con los modelos JK. Su manual de ayuda documenta las ecuaciones numeradas por modelo, los símbolos, los rangos y el ajuste (clave `JKSM6`) |
| Moly-Cop Tools | 3.0 | Planillas Excel (77) sin protección, cuyos valores calculados quedan guardados en la planilla y se extraen como casos (`tools/oracle/extract_molycop.py`) |
| ModSim | 3.6 (edición estudiante) | Simulador de circuitos; su documentación es King (2012) |

Cada desarrollador usa su propia copia, con licencia u obtenida por los canales del
fabricante, y pasa su ubicación a las herramientas (ver `docs/dev/oraculos.md`). En el
repositorio no se guardan copias del software, de sus planillas ni de sus manuales, ni
rutas locales.

---

## 5. Verificación y exactitud esperada de un modelo

Cada modelo declara en la ficha y en sus metadatos dos cosas separadas
([registro 020](docs/decisions/020-verificacion-y-exactitud.md)): su **nivel de
verificación** (¿el código reproduce la fuente?) y su **exactitud esperada** (¿qué tan
lejos está de datos medidos, según las fuentes?). El agente usa ambas para decidir cuánto
confiar y qué advertir.

**Nivel de verificación** (campo `maturity`):

| Nivel | Nombre | Requisito |
|---|---|---|
| N0 | Implementado | Pruebas de invariantes y de validez en verde |
| N1 | Referencia | Reproduce al menos un ejemplo resuelto de una fuente F1/F2 |
| N2 | Oráculo | Coincide con al menos un software F3 en ≥ 3 casos, incluido uno cerca de los bordes del rango |

**Exactitud esperada** (campo `expected_accuracy`): lista de errores del modelo frente a
datos medidos, cada uno con métrica, valor, condiciones o conjunto de datos, y fuente con
página, tabla o figura. Tipo `literature`: un error publicado por una fuente registrada,
copiado tal cual. Tipo `plant`: un error medido contra un conjunto de datos de planta (lo
que antes era N3; ningún modelo lo tiene todavía). Si ninguna fuente informa un error, la
lista queda vacía: la librería no estima exactitudes.

Los niveles de verificación son acumulativos: un modelo está en N2 solo si también cumple N1 (y N0).
Para un modelo de definición (conversiones, series de mallas), reproducir una tabla
publicada verificada cuenta como el ejemplo resuelto de N1
([registro 009](docs/decisions/009-tablas-como-referencia.md)). También cuenta un ejemplo
resuelto publicado cuya tabla de datos y resultados liga los valores solo a través de la
ecuación del modelo (decisión del responsable 2026-11-27, ficha `comminution.critical_speed`).

Regla de publicación: un modelo entra a `main` con **N1 como mínimo**. Excepción:
`flotation.klimpel` entra en N0 (decisión del responsable 2026-11-27, ficha
`flotation.klimpel`): ecuación publicada sin ejemplo resuelto; fuera del conjunto por defecto
de la capa agéntica. La capa agéntica (H6) expone por defecto modelos N1+ e informa el nivel
en cada respuesta.

---

## 6. Estrategia de pruebas

### 6.1 Capas

| Capa | Marcador pytest | Qué verifica | Herramienta |
|---|---|---|---|
| Invariantes | `invariants` | Leyes físicas para entradas aleatorias: masa, agua y finos conservados; fracciones en [0, 1] que suman 1; nada negativo; monotonía donde corresponde | `hypothesis` |
| Referencia | `reference` | Ejemplos resueltos de fuentes F1/F2; el test cita fuente, página y número de ejemplo | `pytest` |
| Oráculo | `oracle` | Casos ejecutados en JKSimMet / Moly-Cop / ModSim, guardados como JSON | `pytest` + datos |
| Validez | `validity` | Fuera de rango se informa; entradas imposibles levantan `ValueError` con mensaje útil | `pytest` |
| Regresión | `regression` | Circuitos completos contra resultados aprobados previamente | `pytest` + datos |
| Documentación | `docs` | Los ejemplos de la documentación se ejecutan y dan lo que dicen | doctest / pytest |

### 6.2 Organización

Los tests replican la estructura del paquete. Dentro de cada archivo, una clase por capa:

```
tests/
  conftest.py                  # marcadores, carga de casos de oráculo, perfiles hypothesis
  core/test_stream.py
  units/classification/test_hydrocyclone_plitt.py
      class TestInvariants      @pytest.mark.invariants
      class TestReference       @pytest.mark.reference
      class TestOracle          @pytest.mark.oracle   (parametrizado con los JSON)
      class TestValidity        @pytest.mark.validity
  data/
    oracle/molycop/*.json
    oracle/jksimmet/*.json
    regression/*.json
tools/
  oracle/extract_molycop.py    # fuera del paquete; genera los JSON desde las planillas
```

Así se puede correr una capa en toda la librería (`pytest -m oracle`) o un modelo en todas sus
capas (`pytest tests/units/classification/test_hydrocyclone_plitt.py`).

Las estrategias de hypothesis se definen en el módulo de test que las usa; pasan a
`tests/strategies.py` cuando más de un módulo las necesita.

### 6.3 Formato de un caso de oráculo

```json
{
  "id": "MC3-CycloSim-001",
  "tool": "Moly-Cop Tools",
  "tool_version": "3.0",
  "source_file": "Hydrocyclones/CycloSim_Single.xlsx",
  "extracted_on": "2026-10-27",
  "extraction": "openpyxl data_only (valores cacheados de la planilla)",
  "model_id": "classification.hydrocyclone.plitt",
  "description": "Caso base de la planilla",
  "inputs": { "...": "..." },
  "expected": { "...": "..." },
  "tolerances": { "flows_rel": 1e-3, "psd_abs_pct": 0.1 },
  "notes": "",
  "source_cells": { "inputs": { "...": "Hoja!A1" }, "expected": { "...": "Hoja!B2" } }
}
```

- **Claves de tolerancia permitidas**: `rel` (casos con una sola tolerancia relativa para
  todas las salidas), `flows_rel`, `psd_abs_pct`, `p80_rel`, `power_rel`. Una clave nueva se
  agrega aquí antes de usarla, y en `TOLERANCE_KEYS` de `tools/oracle/extract_molycop.py`.
- **`source_cells`** (opcional): procedencia de cada valor. Moly-Cop: hoja!celda de cada
  valor.

- **Moly-Cop**: extracción automática con `tools/oracle/extract_molycop.py` (lee celdas de entrada
  y valores calculados). Para generar casos nuevos se modifican las entradas en Excel, se
  recalcula, se guarda y se vuelve a extraer.
- **JKSimMet**: procedimiento manual documentado en `docs/dev/oraculo-jksimmet.md` (se escribe
  en H2b, registro 013): armar el caso, simular, exportar tablas, transcribir al JSON y
  registrar el archivo de proyecto usado.

### 6.4 Tolerancias por defecto

Cada ficha puede ajustarlas con justificación escrita.

| Comparación | Tolerancia |
|---|---|
| Conservación (masa, agua, finos) | relativa 1e-9 |
| Ejemplo publicado | media unidad de la última cifra impresa en la fuente |
| Moly-Cop, mismo modelo y cálculo explícito | relativa 1e-6 |
| Moly-Cop, cálculo iterativo | relativa 1e-3 |
| JKSimMet: flujos | relativa 0,5 % |
| JKSimMet: % pasante por clase | absoluta 0,5 puntos porcentuales |
| JKSimMet: P80, potencia | relativa 1 % |

Relajar una tolerancia para que un test pase **no** es una corrección: se documenta la causa en
la ficha o se corrige el modelo.

### 6.5 Calidad mínima

- Cobertura ≥ 90 % de líneas en cada módulo nuevo.
- `ruff` y `mypy` sin errores en el paquete.
- CI completo en verde en todas las versiones de Python soportadas.

---

## 7. Cómo se desarrolla cada modelo

### 7.1 Pasos (en orden)

1. **Ficha en borrador** (`docs/models/<model_id>.md`, plantilla en el anexo A): fuente,
   ecuaciones, símbolos con unidades, parámetros, rango de validez. Se escribe *antes* del código.
2. **Tests de referencia**: transcribir los ejemplos publicados. Quedan en rojo.
3. **Casos de oráculo**: extraer o ejecutar los casos en el software de referencia y guardar
   los JSON. Tests en rojo.
4. **Implementación** siguiendo la ficha.
5. **Tests de invariantes y de validez.**
6. **Todo en verde.** Cualquier diferencia con el oráculo se explica en la ficha.
7. **Documentación**: ficha final con nivel de verificación y exactitud esperada, referencia de API, un ejemplo ejecutable.
8. **Revisión** y merge.

### 7.2 Definición de terminado — modelo

- [ ] Ficha completa con fuente, ecuaciones, unidades, rango, nivel de verificación y exactitud esperada
- [ ] Fuente registrada en `docs/references.md`
- [ ] Tests de invariantes, referencia y validez; oráculo si hay software disponible
- [ ] Nivel ≥ N1
- [ ] `to_dict` / `from_dict` cubiertos por test de ida y vuelta
- [ ] Docstrings con *References*, unidades y rango
- [ ] Ejemplo ejecutable en la documentación

### 7.3 Definición de terminado — iteración

- [ ] Todos los modelos de la iteración cumplen 7.2
- [ ] CI en verde (tests, `ruff`, `mypy`, cobertura)
- [ ] Entrada en `CHANGELOG.md`
- [ ] Tabla de estado de este documento actualizada
- [ ] Decisiones tomadas registradas (`docs/decisions/`)
- [ ] Revisión con el responsable del proyecto

---

## 8. Hitos y entregables

### H0 — Fundaciones (iteración 0)

**Objetivo:** dejar listo el terreno para que cada iteración siguiente solo agregue contenido.

| Entregables | Pruebas | Criterio de salida |
|---|---|---|
| Commit de pendientes; tag `v0.1.0`; rama `v2` | — | Historia preservada |
| Esqueleto de paquetes (`core`, `units`, `flowsheet`, `balance`, `fitting`, `calc`, `conversions`) | Un test de ejemplo por capa | CI verde |
| `pyproject.toml` v2 (scipy, hypothesis, extras), marcadores pytest, `conftest.py` | — | `pytest -m <capa>` funciona |
| CI: rama `v2`, Python 3.10–3.13, `mypy`, cobertura | — | — |
| Plantillas: ficha de modelo, caso de oráculo, registro de decisiones | — | — |
| `docs/references.md`, `docs/dev/conventions.md`, `CHANGELOG.md` | — | — |
| Esqueleto de `tools/oracle/extract_molycop.py` | Extrae un caso de prueba | — |
| Eliminación de `GranulometryPlot` y de matplotlib | — | Sin dependencias de gráficos |

### H1 — Núcleo de corrientes (iteración 1)

**Objetivo:** que exista la corriente completa y sus operaciones básicas.

| Entregables | Pruebas | Oráculos |
|---|---|---|
| `SizeSeries` (√2, Tyler, personalizada) | Invariantes: orden, cobertura | MC `Utilities_Std Sieve Series` |
| `Stream` con masas por clase, agua, densidad, leyes por clase | Invariantes: derivadas coherentes; ida y vuelta JSON | — |
| Mezcla, división por fracción, división por curva de partición, agua | Invariantes: conservación por clase y por elemento | MC `Utilities_Mixer`, `Utilities_Flow Splitter`, `Utilities_Diluter` |
| Propiedades de pulpa | Referencia: ejemplos de Wills & Finch; validez: rechazar densidad de pulpa fuera de [1, SG] (hoy xfail estricto en `test_conversions_slurry`) | MC `Utilities_Slurries` |
| Granulometría: interpolación Pxx, ajuste Rosin-Rammler y GGS (portados) | Referencia + invariantes | MC `Utilities_Size Distribution`, `_Fit`, `GGS-RR` |
| `metalurgia.conversions`: mallas, pulgadas, psi | Referencia | MC `Utilities_Conv. Factors` |
| Capa `docs` sobre las guías: ejecutar los ejemplos de `docs/en/*.md` y `docs/es/*.md` (`--doctest-glob` o equivalente) | Documentación: los ejemplos de las guías corren y dan lo que dicen | — |

**Salida:** núcleo en N2 donde hay oráculo.

### H2 — Clasificación (iteración 2)

**Objetivo:** primer equipo real sobre la interfaz común, y las curvas de partición que
permiten comparar un balance de muestreo con los modelos. Alcance reducido por el
[registro 013](docs/decisions/013-alcance-h2-h2b.md); lo diferido pasa a H2b.

| Entregables | Fuente | Oráculos |
|---|---|---|
| Interfaz `Unit`, `UnitResult`, informe de validez ([registro 012](docs/decisions/012-interfaz-equipos.md)) | — | — |
| Curva de eficiencia de Whiten (JK 210/211) | Napier-Munn et al. (1996); JKSM6 | JKSimMet (en H2b) |
| Curva de Plitt / Rosin-Rammler con bypass | Plitt (1976); Napier-Munn et al. (1996) | MC `CycloSim_Single` |
| Ajuste mínimo de las curvas de Whiten y de Plitt a una partición medida o reconciliada | Napier-Munn (2014), Ej. 6.9–6.11 y 6.14 | — |
| Hidrociclón Plitt | Plitt (1976); Napier-Munn et al. (1996); Zhao et al. (2023) | MC `CycloSim_Single` (solo la parte común con CIMM) |
| Revalidar `core.stream.split` junto con los modelos de curva de partición (registro 011) | Wills & Napier-Munn (2006), cap. 9, Tabla 9.1; King (2001), Ej. 4.5 | MC `CycloSim_Single` |

**Salida** (registro 014, aprobada por el responsable el 2026-10-30; reemplaza la del
registro 013): curva de Plitt en N2, curva de Whiten en N1 y ciclón de Plitt en N0,
declarado no validado y fuera del conjunto por defecto de la capa agéntica. El modelo
CIMM pasa a H2b.

### H2b — Ciclones de Nageswararao y CIMM, oráculo JKSimMet (iteración 2b)

**Objetivo:** modelos de ciclón validados y el procedimiento para validar contra
JKSimMet. Diferido desde H2 (registros 013 y 014): las corridas de JKSimMet las hace el
responsable y hoy no tiene tiempo para ellas, y el CIMM no tiene todavía una fuente
publicada con sus constantes.

| Entregables | Fuente | Oráculos |
|---|---|---|
| Hidrociclón Nageswararao (JK 200/201) | Nageswararao (1978); Napier-Munn et al. (1996), Ecs. 12.40–12.45 (pp. 316–317); JKSM6 M200.x; Zhao et al. (2023), Ecs. 5–8 (versión de Nageswararao et al. 2004; rangos de su base de datos en la Tabla 1) | JKSimMet |
| Procedimiento de oráculo JKSimMet (`docs/dev/oraculo-jksimmet.md`) y hojas de casos para el responsable | — | — |
| Casos JKSimMet de la curva de Whiten (JK 210/211) | JKSM6 | JKSimMet |
| Hidrociclón CIMM (`classification.hydrocyclone.cimm`), sin código hasta desbloquearlo. Hace falta, a decidir en H2b: el libro del CIMM, otra fuente F1 con forma y constantes, o una comprobación de caja negra contra entradas y salidas de `CycloSim_Single` (solo valores, nunca fórmulas de celda) | Sepúlveda y Gutiérrez (1986), no consultado; Garrido (2004), Ecs. 3.35–3.40, solo la forma | MC `CycloSim_Single` |

Camino a N1 ([registro 025](docs/decisions/025-lanzamiento-alfa.md)): el ciclón de
Nageswararao entra primero en N1 con los ejemplos resueltos de Napier-Munn et al. (1996), y
llega a N2 con los casos de JKSimMet después.

**Salida:** ciclón de Nageswararao y curva de Whiten en N2; CIMM en N2 si se desbloquea.

### CAT — Catálogo de modelos (iteraciones CAT-1 a CAT-3)

| Entregables | Pruebas |
|---|---|
| CAT-1: `metalurgia.catalog` (`models`, `get`, `to_dict`), un `ModelInfo` por modelo con `api` y `card`; listas `INFRASTRUCTURE` y `LEGACY_UNCATALOGUED` (registro 019) | Cobertura: cada función o clase pública en una sola entrada; ficha por entrada con la misma madurez; rutas listadas existentes |
| CAT-2: madurez separada en nivel de verificación y exactitud esperada (con fuente, o vacía; registro 020) | Concordancia de catálogo y fichas, fila por fila de la exactitud |
| CAT-3: referencia de API generada desde los docstrings (inglés), `docs/api-reference.md` con `tools/gen_api_reference.py`; guías bilingües (registro 021) | Referencia generada sin diferencias con el código (capa `docs`) |

**Salida:** un agente obtiene del catálogo, sin leer código, qué modelos hay, su nivel de verificación, su exactitud esperada y qué funciones cubren. Va antes de MCP-2 y H3.

### MCP-2 — Skill y herramientas de catálogo y de ajuste

| Entregables | Pruebas |
|---|---|
| `list_models`, `get_model` (catálogo) y `fit_cyclone_partition` (ajuste de Plitt o Whiten a un nodo reconciliado) en el servidor MCP; skill `skills/metalurgia/SKILL.md` (registro 022) | Herramientas en proceso y por stdio; la skill nombra todas las herramientas y las reglas (capa `docs`) |

### MCP-3 — Herramientas de comparación y de dos productos

Comparación de un equipo con un muestreo (`compare_unit`) y balance de dos productos como herramientas (registros 018 y 022, consecuencias).

### L — Lanzamiento alfa

Alfa pública `0.2.0a1` para que metalurgistas que no conocen el proyecto la prueben
([registro 025](docs/decisions/025-lanzamiento-alfa.md)). L1, documentación y limpieza: el
registro 025, la instalación desde la etiqueta, un aviso de alfa en los README (qué probar,
la cadena de modelos del camino Excel → partición con su eslabón más débil, cómo informar),
una plantilla de GitHub Issues, la eliminación de los subpaquetes vacíos y una advertencia
de NumPy en la curva de partición. L2: cuadernos de demostración del camino Excel →
partición que imprimen la cadena de modelos desde el catálogo, y la versión `0.2.0a1`.
Después, el responsable publica el repositorio y la etiqueta `v0.2.0a1`. L3: los cuadernos
de demostración pasan a responder «¿es confiable mi muestreo?» con un muestreo real
publicado (el ciclón de las tablas 5.4 a 5.6 de NAPIER1996), y la versión `0.2.0a2`, que
espera la campaña; la insignia de Colab y la instalación del cuaderno apuntan a `main`.
L4: los seis cuadernos de `examples/` usan solo funciones del catálogo (lo que no tiene
reemplazo en el catálogo sale del cuaderno), se guardan ejecutados en un entorno limpio y
corren todos en la CI.

### A — Agente

La skill se reescribe para la API Python: el agente descubre los modelos en
`metalurgia.catalog`, informa el nivel de verificación de cada resultado y no usa
funciones de `LEGACY_UNCATALOGUED` ni de `DEPRECATED` (registros 023 y 025). El servidor
MCP queda opcional y como en MCP-2. Después de A, la demostración del agente (video).

### P — Promoción de la v0.1 por familia

Una iteración por familia, cada una con ficha, fuentes verificadas (auditoría de procedencia, regla 4.2) y pruebas de referencia: P1 balances de 2 a 4 productos y carga circulante; P2 Bond y potencia; P3 cinética de flotación. Cada familia promovida sale de `LEGACY_UNCATALOGUED` (registro 019). P1 se divide en P1a (carga circulante y recuperación de dos productos sobre `balance.two_product`; registro 024) y P1b (balance de N productos que reemplaza a `balance_1/2/3_concentrate(s)`).

P2 porta a `calc.comminution` las funciones escalares de Bond de `comminution`: energía
específica, potencia requerida y Wi operativo (P2a, `comminution.bond`), Wi de laboratorio
de molino de bolas (P2b; el de barras queda en la v0.1, decisión del responsable
2026-11-27) y velocidad crítica (P2c), con oráculo MC `Bond_*` y `Ball Mills`. La potencia
de un molino desde su geometría (`ball_mill_power_per_tonne_balls`,
`rod_mill_power_per_tonne_rods`, `mill_charge_level`) no es parte de P2: queda en H3 3a.

### H3 — Molienda y circuitos (iteraciones 3a y 3b)

Antes de 3a: un núcleo de topología común (equipos, corrientes y conexiones) que usan el `Flowsheet` y el muestreo de H4a, y una enmienda del registro 012 para equipos que no conservan cada clase de tamaño (los molinos rompen partículas: se conserva la masa total, no la de cada clase).

**3a — Molinos y potencia**

| Entregables | Fuente | Oráculos |
|---|---|---|
| Molino de bolas, balance poblacional con energía específica (función de selección y de fractura) | Austin et al. (1984); Herbst & Fuerstenau (1980) | MC `BallSim_Open` |
| Molino de bolas de mezcla perfecta (JK 420) | Napier-Munn et al. (1996); JKSM6 | JKSimMet |
| Potencia: Hogg & Fuerstenau | Hogg & Fuerstenau (1972) | MC `Mill Power_Ball Mills` |
| Potencia por tonelada de medios de Rowland y nivel de carga (portados desde `comminution` y `conversions`) | Rowland y Kjos (1980) | — |

**3b — Circuitos**

| Entregables | Fuente | Oráculos |
|---|---|---|
| `Flowsheet`: equipos, corrientes, conexiones | King (2012) | — |
| Solver estacionario con recirculación (sustitución sucesiva + Wegstein), detección de cortes | King (2012) | — |
| Circuitos directo e inverso molino-ciclón | — | MC `BallSim_Direct`, `BallSim_Reverse`; JKSimMet |

**Salida:** circuito cerrado de molienda en N2. Primera demostración de "¿qué pasa si cambio
el ápex?".

### H4 — Balance y calibración (iteraciones 4a y 4b)

**4a-MVP — Balance de muestreos** ([registro 015](docs/decisions/015-balance-reconciliacion.md);
va antes que H3, con su propia topología mínima de muestreo)

| Entregables | Fuente | Oráculos |
|---|---|---|
| Paso previo P0: ajuste y resumen desde corrientes, `dilution_ratio`, `run(warn=)` ([registro 016](docs/decisions/016-ayudas-desde-corrientes.md)) | NAPIER1996; WILLS2006; WILLS2016 | — |
| Modelo de muestreo (JSON, CSV, plantilla Excel opcional) | — | — |
| Reconciliación por mínimos cuadrados ponderados (flujos, % sólidos, % retenido, leyes globales), observabilidad, redundancia, pruebas chi-cuadrado y por medición, covarianza | WILLS2016 §3.6; NAPIER2014 §3.7–3.9, §13.2; NARASIMHAN2000; CROWE1983; CROWE1986 | MC `CycloBal_Single`, `BallBal_Reverse` |
| Balance de dos productos con varianzas | WILLS2016; NAPIER2014 | MC `CycloBal_Single` |
| Comparación modelo–balance (partición, ajuste, `compare_unit`) | Registro 016 | — |

**4a — Reconciliación (resto)**

| Entregables | Fuente | Oráculos |
|---|---|---|
| Reconciliación por mínimos cuadrados ponderados con restricciones (flujos, tamaños, leyes; jerárquica) | Literatura de reconciliación; manual JKSM6 (JKMBal) | MC `BallBal_*`, `CycloBal_Single`, `CrushBal_Closed`; plantillas JKMBal |
| Balances de 2 y 3 productos, recuperación (portados sobre `Stream`) | Wills & Finch (2016) | — |
| Cálculo de desviaciones estándar | JKSM6 | JKSimMet |

**4b — Ajuste de parámetros**

| Entregables | Fuente | Oráculos |
|---|---|---|
| Ajuste genérico (`scipy.optimize.least_squares`) con intervalos de confianza | — | — |
| Ajuste de clasificadores y molino de bolas a partir de un muestreo | — | MC `BallParam_*`, `CycloBal_Single`; JKSimMet |

**Salida:** flujo completo muestreo → balance → ajuste → simulación.

### H5 — Ampliación de equipos (iteraciones 5a a 5f, una familia por iteración)

| Iteración | Familia | Fuentes | Oráculos |
|---|---|---|---|
| 5a | Chancadoras (Whiten, JK 400/405) | Whiten (1972); Napier-Munn et al. (1996) | MC `CrushSim_Open`, `CrushParam_*`; JKSimMet |
| 5b | Harneros (JK 230; Plitt) | Napier-Munn et al. (1996) | MC `ScreenSim_Single`; JKSimMet |
| 5c | Molino de barras (JK 410) | Napier-Munn et al. (1996) | MC `RodSim_Open`; JKSimMet |
| 5d | Molino SAG (JK 430/431) y circuitos SABC | Napier-Munn et al. (1996) | MC `SAGSim_*`, `Multistage Flowsheets_SABC-*`; JKSimMet |
| 5e | HPGR (JK 402) y VertiMill | Literatura JKMRC | MC `HPGRSim_Open`, `VertiMillSim_Reverse`; JKSimMet |
| 5f | Flotación (cinética portada sobre `Stream`, bancos de celdas) y desgaste de medios | García-Zúñiga; Klimpel; Moly-Cop | MC `Media Charge_*` |

Nota: la separación en medio denso y la concentración gravitacional reparten por
**clases de densidad**, no de tamaño. Puede hacer falta un concepto de corriente por
clases de densidad (relacionado con las especies minerales de D3). En H1 solo se
comprobó que `split_by_partition` reproduce WILLS2016, Tabla 11.5, con las fracciones
de densidad puestas en clases de tamaño de relleno.

**Salida:** catálogo de equipos suficiente para plantas de cobre típicas, todos en N1+.

### H6 — Capa agéntica v1 (iteración 6) → release 1.0

| Entregables | Pruebas |
|---|---|
| Registro de modelos consultable (id, fuente, nivel, rangos); base: el catálogo de CAT-1 | Contrato: cada modelo registrado tiene ficha y tests |
| Fichas legibles por máquina (metadatos YAML en cada ficha) | Validación de esquema |
| Esquema JSON de escenarios (circuito + parámetros + alimentación) | Ida y vuelta; escenarios inválidos rechazados con mensaje útil |
| API de alto nivel: `simulate`, `modify_unit`, `compare_scenarios`, `reconcile`, `fit` | Escenarios: "subir presión del ciclón → baja el d50c" |
| Skill para Claude Code y servidor MCP (ver D6) | Evaluaciones del agente con preguntas de respuesta conocida |

### H7 — Simulación dinámica (después de 1.0)

| Entregables | Fuentes | Pruebas |
|---|---|---|
| Equipos con estado: cajón/sump, bombas | Balances dinámicos estándar | Invariantes de acumulación |
| Molino de mezcla perfecta dinámico | Napier-Munn et al. (1996) | **Consistencia: el estado estacionario dinámico coincide con el solver de H3** |
| SAG dinámico | Valery & Morrell (1995); Salazar et al. (2009) | Respuestas a escalón publicadas |
| Circuito para control | Le Roux et al. (2013) | Reproducción de resultados del paper |
| Lazos PID, integrador (`solve_ivp`) | — | Datos de historiador (exactitud de tipo `plant`) |

### Fuera de la librería

RAG de papers para troubleshooting e interfaz de usuario. Se construyen sobre la API de H6.

---

## 9. Qué pasa con el código de v0.1

| Código actual | Destino en v2 | Hito |
|---|---|---|
| `conversions` | `core.pulp` (propiedades de pulpa) y `conversions` (unidades); `solids_to_density`, `density_to_solids` y `mill_charge_level` siguen como API v0.1 (registro 007) | H1 |
| `granulometry.curve`, `granulometry.models` | `core.psd` y `Stream` (granulometría); `GranulometricCurve` y los ajustes v0.1 siguen como envoltorios (registro 007) | H1 |
| `GranulometryPlot` | Se elimina | H0 |
| `hydrocyclone_balance`, `circulating_load` | `balance` sobre `Stream` | H4 |
| `comminution`: Bond (energía, potencia requerida, Wi operativo y de laboratorio), velocidad crítica | `calc.comminution` | P2 |
| `comminution`: potencia por tonelada de bolas o de barras | Modelos de potencia de molino | H3 |
| `concentration`, `recovery` | `balance` | H4 |
| `grinding` (balances directo, inverso, SAG) | Reemplazados por `Flowsheet` + reconciliación | H3/H4 |
| `flotation` | `units.flotation` | H5 |
| `_solver` | Reemplazado | H4 |

Los tests de v0.1 se revisan uno a uno: los que verifican física se portan; los que verifican
detalles de la API antigua se descartan.

---

## 10. Decisiones

| # | Decisión | Recomendación | Cuándo | Estado |
|---|---|---|---|---|
| D1 | `pandas`: obligatoria u opcional | Opcional (`metalurgia[pandas]`), solo para `to_dataframe()` | H0 | Aceptada — [001](docs/decisions/001-pandas-opcional.md) |
| D2 | Idioma de fichas y guías | Fichas en inglés (como el código y la literatura); guías de usuario en español e inglés | H0 | Aceptada — [002](docs/decisions/002-idioma-documentacion.md) |
| D3 | Especies minerales en `Stream` | Leyes por elemento desde H1; especies minerales con densidad propia en 5f | H1 | Aceptada — [003](docs/decisions/003-especies-minerales.md) |
| D4 | Datos de oráculo de software propietario en un repo público | Mantener en `tests/data`, excluir del paquete distribuido, revisar antes de publicar | H0 | Aceptada — [004](docs/decisions/004-datos-oraculo-propietarios.md) |
| D5 | Unidades base | µm para tamaño de partícula, m para equipos (tabla 3.1) | H0 | Aceptada — [005](docs/decisions/005-unidades-base.md) |
| D6 | Servidor MCP: paquete separado o extra | Subpaquete opcional `metalurgia.mcp` con el extra `metalurgia[mcp]` (SDK oficial `mcp`, stdio, script `metalurgia-mcp`); el núcleo nunca importa `mcp`; primera entrega MCP-1 con tres herramientas de balance | H6 | Aceptada (responsable) — [018](docs/decisions/018-servidor-mcp.md) |
| D7 | Diseño de `SizeSeries` y `Stream` (datos, inmutabilidad, operaciones, serialización, igualdad) | Ver registro | H1 | Aceptada — [007](docs/decisions/007-diseno-stream.md) |
| D8 | Método de ajuste de Rosin-Rammler y Gaudin-Schuhmann | Linealizado por defecto (Moly-Cop); no lineal opcional (NAPIER1996, Tabla A3.2) | H1 | Aceptada — [008](docs/decisions/008-metodo-ajuste-psd.md) |
| D9 | Tablas publicadas como referencia de modelos de definición | Cuentan para N1 (NIST SP 811, Napier-Munn Tabla A3.1) | H1 | Aceptada — [009](docs/decisions/009-tablas-como-referencia.md) |
| D10 | `core.stream.split` al cierre de H1 | Cierra en N0; se revalida en H2 | H1 | Reemplazada por D11 — [010](docs/decisions/010-split-n0-en-h1.md) |
| D11 | `core.stream.split` con ejemplo publicado | N2 dentro de H1 (WILLS2016, Tablas 11.1 y 11.5; Ej. 8.1 como comprobación); revalidación liviana en H2 | H1 | Aceptada — [011](docs/decisions/011-split-n2-en-h1.md) |
| D12 | Interfaz de equipos (`Unit`, parámetros, `run`, `UnitResult`, informe de validez, serialización, metadatos) | Clase base abstracta, parámetros inmutables aparte, partición por clase en el resultado, rangos como datos | H2 | Aceptada — [012](docs/decisions/012-interfaz-equipos.md) |
| D13 | Alcance de H2 | H2 reducido a curvas de partición, su ajuste y el ciclón de Plitt; Nageswararao y JKSimMet pasan a H2b | H2 | Aceptada (responsable) — [013](docs/decisions/013-alcance-h2-h2b.md) |
| D14 | Salida de H2 y modelo CIMM | Salida aprobada: curva de Plitt N2, Whiten N1, ciclón de Plitt N0 (no validado, fuera del conjunto por defecto del agente); el CIMM pasa a H2b y se desbloquea con el libro del CIMM, otra fuente F1 con constantes o una comprobación de caja negra contra `CycloSim_Single` (solo valores) | H2 | Aceptada (responsable) — [014](docs/decisions/014-salida-h2-cimm.md) |
| D15 | Balance de muestreos (H4a-MVP) | Mínimos cuadrados ponderados por linealización sucesiva y proyección; errores siempre explícitos; tipos de problema `inconsistent`, `gross_error`, `unobservable`, `model_mismatch` | H4a | Aceptada (responsable) — [015](docs/decisions/015-balance-reconciliacion.md) |
| D16 | Ayudas desde corrientes (paso previo de H4a) | `split_summary`, `fit_*_from_streams` y `to_params`; `dilution_ratio=` en los constructores de `Stream`; `Unit.run(feed, *, warn=True)`. Modifica 007 y 012 | H4a | Aceptada (responsable) — [016](docs/decisions/016-ayudas-desde-corrientes.md) |
| D17 | Plantilla de muestreo | CSV y JSON en el paquete base; lector `.xlsx` de solo lectura en el extra `metalurgia[excel]`; errores con hoja y celda (o archivo, fila y columna); ejemplo sintético en `examples/surveys/` | H4a | Aceptada (responsable) — [017](docs/decisions/017-plantilla-excel.md) |
| D18 | Catálogo de modelos | Un solo catálogo público `metalurgia.catalog` de `ModelInfo` (con `api` y `card`) alimentado por los registros existentes; cada función o clase pública v2 en una sola entrada; listas `INFRASTRUCTURE` y `LEGACY_UNCATALOGUED` (solo se achica) | CAT | Aceptada (responsable) — [019](docs/decisions/019-catalogo-de-modelos.md) |
| D19 | Verificación y exactitud esperada | Nivel de verificación N0 a N2 (campo `maturity`); `ModelInfo.expected_accuracy` con errores publicados por fuentes registradas (o vacía), y la validación con planta como tipo `plant` de esa lista | CAT | Aceptada (responsable) — [020](docs/decisions/020-verificacion-y-exactitud.md) |
| D20 | Referencia de API | Una sola página en inglés generada desde los docstrings y el catálogo (`tools/gen_api_reference.py`, biblioteca estándar), con prueba de que está al día; guías bilingües | CAT | Aceptada (responsable) — [021](docs/decisions/021-referencia-api-generada.md) |
| D21 | MCP-2 | Herramientas `list_models`, `get_model` y `fit_cyclone_partition` (salidas con `verification_level`); skill para Claude Code en `skills/metalurgia/`, fuera del paquete; comparación y dos productos en MCP-3 | MCP-2 | Aceptada (responsable) — [022](docs/decisions/022-mcp2-catalogo-ajuste-skill.md) |
| D22 | Contrato y v0.1 | La API Python y el catálogo son el contrato estable; el MCP y la skill, un adaptador delgado (MCP-3 después de P1 a P3); las funciones v0.1 siguen hasta su reemplazo, luego con `DeprecationWarning`, fuera de la skill y del MCP | P | Aceptada (responsable) — [023](docs/decisions/023-contrato-api-y-v01.md) |
| D23 | Carga circulante (P1a) | `two_product_circulating_load` (U/O, sobre `two_product_split`) en la `api` de `balance.two_product`, sin ficha nueva; `circulating_load` y `metal_recovery` de la v0.1 obsoletas, en `catalog.DEPRECATED` | P | Aceptada (responsable) — [024](docs/decisions/024-carga-circulante-y-p1a.md) |
| D24 | Lanzamiento de una alfa pública | `0.2.0a1` en GitHub, instalada desde la etiqueta (PyPI después); los casos de oráculo de Moly-Cop se publican tal cual (cierra la revisión de 004); `main` publicada y estable, avanza desde `v2`; el agente usa la API Python guiada por la skill (que deja de estar congelada; el MCP sigue como en MCP-2); comentarios en GitHub Issues; la demostración muestra la cadena de modelos y su eslabón más débil | L1 | Aceptada (responsable) — [025](docs/decisions/025-lanzamiento-alfa.md) |

Las decisiones tomadas se registran en `docs/decisions/NNN-titulo.md` (contexto, decisión,
consecuencias) y se marcan aquí.

---

## 11. Referencias principales

- Austin, L.G., Klimpel, R.R., Luckie, P.T. (1984). *Process Engineering of Size Reduction: Ball Milling*. SME.
- Herbst, J.A., Fuerstenau, D.W. (1980). Scale-up procedure for continuous grinding mill design using population balance models. *Int. J. Miner. Process.* 7.
- Hogg, R., Fuerstenau, D.W. (1972). Power relationships for tumbling mills. *Trans. SME-AIME* 252.
- King, R.P. (2012). *Modeling and Simulation of Mineral Processing Systems*, 2nd ed. SME.
- Le Roux, J.D., Craig, I.K., Hulbert, D.G., Hinde, A.L. (2013). Analysis and validation of a run-of-mine ore grinding mill circuit model for process control. *Minerals Engineering* 43–44.
- Nageswararao, K. (1978). *Further developments in the modelling and scale-up of industrial hydrocyclones*. PhD thesis, University of Queensland.
- Napier-Munn, T.J., Morrell, S., Morrison, R.D., Kojovic, T. (1996). *Mineral Comminution Circuits: Their Operation and Optimisation*. JKMRC Monograph 2.
- Plitt, L.R. (1976). A mathematical model of the hydrocyclone classifier. *CIM Bulletin* 69.
- Salazar, J.L., Magne, L., Acuña, G., Concha, F. (2009). Dynamic modelling and simulation of semi-autogenous mills. *Minerals Engineering* 22.
- Valery, W., Morrell, S. (1995). The development of a dynamic model for autogenous and semi-autogenous grinding. *Minerals Engineering* 8.
- Whiten, W.J. (1972). The simulation of crushing plants with models developed using multiple spline regression. *J. S. Afr. Inst. Min. Metall.* 72.
- Wills, B.A., Finch, J.A. (2016). *Wills' Mineral Processing Technology*, 8th ed. Butterworth-Heinemann.

Las referencias se verifican contra la publicación original al escribir cada ficha.

---

## Anexo A — Plantilla de ficha de modelo

```markdown
---
model_id: classification.hydrocyclone.plitt
name: Plitt hydrocyclone model
family: classification
maturity: N2
sources: [PLITT1976, KING2012]
oracles: [MC3-CycloSim]
---

# <Nombre del modelo>

## Purpose
Qué predice y para qué se usa en operación.

## Equations
Ecuaciones con su numeración original (fuente, página / número).

## Symbols and units
| Symbol | Argument | Unit | Description |

## Parameters
| Parameter | Typical range | How it is obtained (fitted / measured / default) |

## Validity range
| Variable | Min | Max | Source |
Comportamiento fuera de rango.

## Differences from reference software
Diferencias conocidas con JKSimMet / Moly-Cop / ModSim y su causa.

## Validation
| Layer | Cases | Tolerance | Status |

## References
```

## Anexo B — Registro de decisión

```markdown
# NNN — Título

- Estado: propuesta | aceptada | reemplazada por NNN
- Fecha:

## Contexto
## Decisión
## Consecuencias
```
