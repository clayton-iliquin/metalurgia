# Casos de oráculo

Un caso de oráculo guarda las entradas y salidas numéricas de un cálculo ejecutado en
software de referencia (F3: JKSimMet, Moly-Cop Tools, ModSim). Se usa solo para validar,
nunca como fuente de ecuaciones (ROADMAP P7, 4.2). Formato en ROADMAP 6.3, plantilla en
[`tests/data/oracle/_template.json`](../../tests/data/oracle/_template.json). Los datos no
se distribuyen con el paquete ([decisión 004](../decisions/004-datos-oraculo-propietarios.md)).

## Moly-Cop Tools 3.0

Las planillas no tienen protección y conservan el último valor calculado de cada celda. La
herramienta [`tools/oracle/extract_molycop.py`](../../tools/oracle/extract_molycop.py) lee
esos valores cacheados con `openpyxl` (`data_only=True`) y escribe un JSON por caso.

**Qué copia y qué no.** Solo copia los números de las celdas que indica el spec. Nunca
copia fórmulas, rótulos ni texto. Si una celda del spec está vacía, contiene texto, un
booleano o un error de Excel (`#DIV/0!`), o no tiene valor cacheado, la extracción se
detiene con un error. Las planillas no se copian al repositorio: su ruta se pasa como
argumento.

### 1. Escribir el spec

Un spec (`tools/oracle/specs/<planilla>_<caso>.json`) asigna un nombre a cada celda de
entrada y de resultado:

```json
{
  "id": "MC3-Slurries-Intensive-001",
  "source_file": "Utilities/Utilities_Slurries.xlsx",
  "model_id": "core.pulp",
  "description": "…",
  "inputs":   {"solids_density_tm3": {"sheet": "Intensive Properties", "cell": "K6"}},
  "expected": {"solids_pct_given_pulp_density": {"sheet": "Intensive Properties", "cell": "E14"}},
  "tolerances": {"rel": 1e-6},
  "notes": ""
}
```

- Cada entrada nombra una celda (`{"sheet": ..., "cell": "K6"}`, se extrae un número) o un
  rango de una sola fila o columna (`{"sheet": ..., "range": "G26:G50"}`, se extrae una
  lista de números en el orden de la hoja). Las granulometrías se extraen como rangos.
- Los nombres siguen las convenciones de unidades (`_tm3`, `_pct`, `_um`…).
- `source_file` es la ruta relativa a la carpeta raíz de tu copia de Moly-Cop Tools
  (`<MOLYCOP_DIR>`). La herramienta verifica que el nombre del archivo coincida.
- Tolerancias por defecto (ROADMAP 6.4): relativa 1e-6 si es un cálculo explícito, 1e-3 si
  es iterativo.
- Claves de tolerancia permitidas (ROADMAP 6.3): `rel` (una sola tolerancia relativa
  para todas las salidas), `flows_rel`, `psd_abs_pct`, `p80_rel` y `power_rel`. Una clave
  distinta hace fallar la extracción y la carga del caso en los tests.
- Para identificar las celdas, se abre la planilla en Excel o se recorren sus celdas con
  openpyxl, fuera del repositorio. Las celdas de entrada suelen ser constantes y las de
  resultado, fórmulas.

### 2. Extraer

Cada desarrollador usa su propia copia de Moly-Cop Tools 3.0, fuera del repositorio.
En los ejemplos, `METALURGIA_MOLYCOP_DIR` es una variable de entorno del shell que
apunta a su carpeta raíz (`<MOLYCOP_DIR>`). La herramienta no la lee: solo recibe la
ruta de la planilla.

```bash
export METALURGIA_MOLYCOP_DIR="/ruta/a/Moly-Cop Tools"   # PowerShell: $env:METALURGIA_MOLYCOP_DIR = "..."
python tools/oracle/extract_molycop.py \
  "$METALURGIA_MOLYCOP_DIR/Utilities/Utilities_Slurries.xlsx" \
  tools/oracle/specs/utilities_slurries_intensive.json
```

Opciones: `-o RUTA` (por defecto `tests/data/oracle/molycop/<id>.json`), `--id`,
`--description`, `--extracted-on AAAA-MM-DD`, `--edited-copy` y `--note` (ver sección 3). El JSON resultante agrega el campo
opcional `source_cells` (ROADMAP 6.3). En Moly-Cop registra la hoja!celda de cada valor.

### 3. Casos nuevos

Para generar otro caso con la misma planilla:

1. Copiar la planilla **fuera del repositorio** y cambiar las entradas en Excel. Conviene
   incluir al menos un caso cerca de los bordes del rango del modelo (requisito de N2).
2. Recalcular y guardar en Excel. openpyxl no recalcula: sin este paso, los valores
   cacheados serían los anteriores o estarían vacíos.
3. Extraer con el mismo spec y un id nuevo, marcando la copia editada y anotando las
   celdas cambiadas:
   `--id MC3-Slurries-Intensive-002 --description "…" --edited-copy --note "Edited cells: Intensive Properties!K6=4.6, E12=1.02."`.
   `--edited-copy` deja en `extraction` que el caso viene de un recálculo en Excel de una
   copia editada; `--note` agrega el texto a las notas del spec.
4. Revisar el JSON (entradas coherentes con lo que se cambió) y versionarlo junto con el
   test que lo usa.

Los pasos 1 y 2 pueden automatizarse con Excel por COM (Windows), siempre sobre una copia
fuera del repositorio: abrir la copia, escribir las entradas, `CalculateFull()`, guardar y
cerrar. Excel no abre archivos cuya ruta completa supera unos 218 caracteres (falla con
"Unable to get the Open property"): conviene una carpeta de trabajo de ruta corta. En H1
así se generaron los casos `-002` y `-003` de la tabla siguiente.

### 4. Usar el caso en un test

```python
@pytest.mark.oracle(tool="molycop", model_id="core.pulp")
class TestOracle:
    def test_solids(self, oracle_case):
        ...
```

`tests/conftest.py` parametriza `oracle_case` con todos los JSON de
`tests/data/oracle/molycop/` cuyo `model_id` coincide y verifica que tengan las claves de
ROADMAP 6.3. Si la selección no encuentra ningún caso, la recolección falla.

### Casos extraídos

Specs en `tools/oracle/specs/`. Los casos `-001` son el caso base de la planilla; los
demás se generaron cambiando entradas en una copia (la descripción del caso dice cuáles).
Los casos `MC3-CycloSim-Bypass-*` vienen todos de copias editadas (bypass de finos igual
al de agua y sin bypass de gruesos). En `CycloBal_Single` las entradas son los % pasantes
(columnas I, L y O), los % de sólidos y los pesos de `Control_Panel`; `-002` y `-003`
vienen de copias editadas (las celdas cambiadas están en las notas de cada caso).

| Id | Planilla (`Utilities/`, salvo que se indique) | Hoja | `model_id` | Usado en |
|---|---|---|---|---|
| `MC3-StdSieve-001` … `-003` | `Utilities_Std Sieve Series.xlsx` | Std Series | `core.size_series` | `tests/core/test_sizes.py` |
| `MC3-Mixer-001` … `-003` | `Utilities_Mixer.xlsx` | Data_File | `core.stream.mix` | `tests/core/test_stream.py` |
| `MC3-Splitter-001` … `-003` | `Utilities_Flow Splitter.xlsx` | Data_File | `core.stream.split` | `tests/core/test_stream.py` |
| `MC3-Diluter-001` … `-003` | `Utilities_Diluter.xlsx` | Data_File | `core.stream.water` | `tests/core/test_stream.py` |
| `MC3-Slurries-Intensive-001` … `-003` | `Utilities_Slurries.xlsx` | Intensive Properties | `core.pulp` | `tests/core/test_pulp.py` |
| `MC3-Slurries-Extensive-001` | `Utilities_Slurries.xlsx` | Extensive Properties | `core.pulp` | `tests/core/test_pulp.py` |
| `MC3-SizeDist-20-001`, `-002`, `MC3-SizeDist-25-001` | `Utilities_Size Distribution.xlsx` | Sieving Test_20/25 Screens | `core.psd.interpolation` | `tests/core/test_psd_interpolation.py` |
| `MC3-SizeFit-001` | `Utilities_Size Distribution_Fit.xlsx` | Test1 | `core.psd.interpolation` | `tests/core/test_psd_interpolation.py` |
| `MC3-GGSRR-20-GGS-001`, `MC3-GGSRR-25-GGS-001`, `-002` | `Utilities_Size Distribution GGS-RR.xlsx` | Sieving Test_20/25 Screens, Model GGS | `core.psd.gaudin_schuhmann` | `tests/core/test_psd_gaudin_schuhmann.py` |
| `MC3-GGSRR-20-RR-001`, `MC3-GGSRR-25-RR-001`, `-002` | `Utilities_Size Distribution GGS-RR.xlsx` | Sieving Test_20/25 Screens, Model RR | `core.psd.rosin_rammler` | `tests/core/test_psd_rosin_rammler.py` |
| `MC3-ConvFactors-Exact-001` … `-003`, `MC3-ConvFactors-Rounded-001` … `-003` | `Utilities_Conv. Factors.xlsx` | Conversion Factors | `conversions.units` | `tests/test_conversions.py` |
| `MC3-CycloSim-001` … `-003` | `Hydrocyclones/CycloSim_Single.xlsx` | Data_File, Cyclone_Model, Reports | `classification.partition.plitt` | `tests/units/classification/test_partition.py` |
| `MC3-CycloSim-Bypass-001` … `-003` | `Hydrocyclones/CycloSim_Single.xlsx` | Data_File, Cyclone_Model, Reports | `classification.hydrocyclone.plitt` | `tests/units/classification/test_hydrocyclone_plitt.py` |
| `MC3-CycloBal-001` … `-003` | `Hydrocyclones/CycloBal_Single.xlsx` | Data_File, Control_Panel | `balance.reconcile.wls` (también `balance.two_product`) | `tests/balance/test_oracle_molycop.py` |
| `MC3-BallBal-Reverse-001` | `Ball Mills/BallBal_Reverse.xlsx` | Data_File | `balance.reconcile.wls` | `tests/balance/test_oracle_molycop.py` |
| `MC3-Bond-OpWI-001` … `-003` | `Bond_s Law/Bond_Op. Work Index.xlsx` | Data_File | `comminution.bond` | `tests/calc/test_comminution.py` |
| `MC3-Bond-Sizing-001`, `-002` | `Bond_s Law/Bond_Mill Sizing.xlsx` | Data_File | `comminution.bond` | `tests/calc/test_comminution.py` |
| `MC3-Bond-Throughput-001` | `Bond_s Law/Bond_Mill Throughput.xlsx` | Data_File | `comminution.bond` | `tests/calc/test_comminution.py` |
| `MC3-CriticalSpeed-001`, `-002` | `Bond_s Law/Bond_Mill Sizing.xlsx`, `Bond_Op. Work Index.xlsx` | Data_File | `comminution.critical_speed` | `tests/calc/test_critical_speed.py` |
| `MC3-CriticalSpeed-003`, `-004` | `Ball Mills/Mill Power_Ball Mills.xlsx`, `BallParam_Batch.xlsx` | Data, Data_File | `comminution.critical_speed` | `tests/calc/test_critical_speed.py` |

## JKSimMet 6.2

*Pendiente (H2b, registro 013).* El procedimiento manual (armar el caso, simular,
exportar tablas, transcribir al JSON y registrar el archivo de proyecto usado) se escribe
en H2b en
`docs/dev/oraculo-jksimmet.md` (ROADMAP 6.3). Hasta entonces no hay casos de JKSimMet.

## ModSim 3.6

*Pendiente.* Sin procedimiento definido todavía.
