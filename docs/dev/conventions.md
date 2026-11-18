# Convenciones de desarrollo

Guía práctica para trabajar en la librería. La fuente de verdad es [`ROADMAP.md`](../../ROADMAP.md):
aquí solo se resume lo que se aplica a diario y se indica dónde está el detalle. Si algo de
este documento contradice la hoja de ruta, manda la hoja de ruta y se corrige este archivo.

## 1. Entorno de desarrollo

Se trabaja en un entorno virtual con Python ≥ 3.10. Puede estar en cualquier ubicación;
si tu carpeta se sincroniza con un servicio en la nube, crea el entorno fuera de ella.

```bash
python -m venv .venv                 # o la ruta que prefieras
source .venv/bin/activate            # Linux / macOS
.venv\Scripts\activate               # Windows (PowerShell o cmd)
pip install -e ".[dev,pandas]"       # desde la raíz del repositorio
```

- `dev` trae pytest, pytest-cov, hypothesis, ruff, mypy y openpyxl (este último solo para
  `tools/oracle`). `pandas` es opcional ([decisión 001](../decisions/001-pandas-opcional.md)),
  pero los tests legacy de `to_dataframe()` lo necesitan.

## 2. Nombres y unidades

- Una unidad por magnitud, declarada en el sufijo: `_tph`, `_m3h`, `_um`, `_m`, `_tm3`,
  `_kw`, `_kwht`, `_kpa`, `_frac` (0–1), `_pct` (0–100). Tabla completa en ROADMAP 3.1;
  decisión en [005](../decisions/005-unidades-base.md).
- µm para tamaño de partícula, m para dimensiones de equipo. Las conversiones de otras
  unidades se hacen con funciones explícitas de `metalurgia.conversions`, nunca de forma
  implícita.
- Las leyes llevan su unidad declarada por elemento (`%`, `g/t`, `ppm`) y no se convierten.
- Código, identificadores, docstrings y mensajes de error en inglés. Los comentarios de
  tests pueden ir en español ([decisión 002](../decisions/002-idioma-documentacion.md)).

## 3. Estilo de código

- Python ≥ 3.10, `from __future__ import annotations`, tipos en todas las firmas públicas.
- Argumentos solo por nombre (`*`) en toda función o clase pública nueva (ROADMAP P6).
- Resultados como dataclasses tipadas, nunca tuplas ni diccionarios sueltos. Parámetros
  de equipos inmutables (`frozen=True`) y separados del equipo (ROADMAP 3.3).
- Docstrings estilo Google: `Args`, `Returns`, `Raises`, `Examples` y, en todo modelo,
  `References` con las claves de [`docs/references.md`](../references.md), las unidades y
  el rango de validez.
- `ruff` con línea de 100 caracteres: `ruff check metalurgia tests tools conftest.py` sin errores
  y código formateado con `ruff format metalurgia tests tools conftest.py` (CI corre
  `ruff format --check`). `mypy metalurgia` sin errores.
- La librería no grafica ni depende de librerías gráficas (ROADMAP 1). Los ejemplos sí
  pueden usar matplotlib.

## 4. Errores y advertencias (ROADMAP 3.4)

| Situación | Qué hacer |
|---|---|
| Entrada físicamente imposible | `raise ValueError("<argumento> must be ..., got ...")`. El mensaje empieza con el nombre exacto del argumento; los tests lo verifican con `match="<argumento>"`. |
| Entrada válida fuera del rango del modelo | Calcular igual, agregar la causa a `validity.issues` y emitir `warnings.warn(..., ModelRangeWarning, stacklevel=2)`. |
| Solver que no converge | `raise ConvergenceError(iterations=..., residual=..., tear_streams=[...])`. |

`ModelRangeWarning` y `ConvergenceError` están en `metalurgia.errors` y se exportan desde
`metalurgia`. No se crean más clases de excepción sin un registro de decisión.

## 5. Serialización (ROADMAP 3.5)

`Stream`, parámetros y resultados implementan `to_dict()` / `from_dict()` con JSON puro:
solo `dict`, `list`, `str`, `float`, `int`, `bool` y `None`, sin arrays de numpy ni
objetos. Cada clase serializable tiene un test de ida y vuelta (`from_dict(x.to_dict()) == x`).
`Stream` compara con `==` exacto y ofrece `isclose()` para comparar con tolerancia
(registro [007](../decisions/007-diseno-stream.md)); las pruebas de invariantes usan
`isclose()`.
La exportación a pandas, si existe, importa pandas con `metalurgia._optional.import_pandas()`.

## 6. Tests

### 6.1 Organización

Los tests replican la estructura del paquete (ROADMAP 6.2). Dentro de cada archivo va una
clase por capa, con su marcador:

```python
@pytest.mark.invariants
class TestInvariants: ...      # hypothesis

@pytest.mark.reference
class TestReference: ...       # cita fuente, página y número de ejemplo

@pytest.mark.oracle(tool="molycop", model_id="core.pulp")
class TestOracle:              # parametrizado con los JSON del modelo
    def test_x(self, oracle_case): ...

@pytest.mark.validity
class TestValidity: ...

@pytest.mark.regression
class TestRegression: ...      # usa el fixture regression_snapshot
```

- La capa `docs` está formada por los doctests de los docstrings (`--doctest-modules`) y
  por los ejemplos de las guías `docs/en|es/*.md` y de los README (`--doctest-glob=*.md`;
  `docs/` y los README están en `testpaths`). El `conftest.py` de la raíz les asigna el
  marcador `docs` (así también funciona `pytest -m docs docs/models`, que no carga
  `tests/conftest.py`) y, si pandas no está instalado, salta uno a uno los ejemplos que lo necesitan. En
  Markdown, un ejemplo se escribe como transcripción de consola (```` ```pycon ```` con
  `>>>` y la salida real) y el bloque termina con una línea en blanco antes del cierre
  ```` ``` ````, para que doctest no tome el cierre como salida esperada.
- Ejemplo completo de todas las capas: `tests/core/test_pulp.py`; de un modelo con
  oráculo de varias planillas, `tests/core/test_stream.py`; la regresión en
  `tests/grinding/test_direct.py`.
- Datos: `tests/data/oracle/<herramienta>/*.json` (formato de ROADMAP 6.3, plantilla en
  `tests/data/oracle/_template.json`) y `tests/data/regression/*.json`.
- `--strict-markers` está activo: un marcador mal escrito es un error. Los marcadores
  válidos son `invariants`, `reference`, `oracle`, `validity`, `regression`, `docs`, `slow`
  y `legacy`.

### 6.2 Tests legacy

Los módulos de tests de v0.1 (lista `LEGACY_TEST_MODULES` en `tests/conftest.py`) reciben
el marcador `legacy` automáticamente. Se mantienen en verde hasta portar el código que
cubren (ROADMAP 9). Entonces los que verifican física se migran a la nueva estructura, el
resto se descarta y el archivo sale de la lista. En esos archivos no se agregan tests
nuevos.

### 6.3 Cómo correr cada capa

```bash
pytest                                   # todo (incluye doctests)
pytest -m invariants                     # una capa en toda la librería
pytest -m "reference or oracle"
pytest -m "not legacy"                   # solo tests v2
pytest -m "not slow"
pytest tests/core/test_pulp.py           # un modelo en todas sus capas
HYPOTHESIS_PROFILE=ci pytest -m invariants   # perfil de CI (más ejemplos, sin deadline)
pytest --cov=metalurgia --cov-report=term-missing
```

En PowerShell, la variable se define con `$env:HYPOTHESIS_PROFILE = "ci"`.

### 6.4 Tolerancias

Se usan las de ROADMAP 6.4. Relajar una tolerancia para que un test pase no es una
corrección: la causa se documenta en la ficha o se corrige el modelo. Un caso de oráculo
declara sus tolerancias en el propio JSON.

### 6.5 Cobertura

- La regla que obliga es **≥ 90 % de líneas en cada módulo nuevo** (ROADMAP 6.5). CI
  todavía no puede verificarla módulo por módulo, así que se revisa en cada PR con
  `pytest --cov=metalurgia --cov-report=term-missing`. El piso global de CI
  (`--cov-fail-under`) es 90.

## 7. Cómo agregar un modelo

Se siguen en orden los pasos de ROADMAP 7.1. La definición de terminado está en 7.2.

1. **Ficha en borrador**: copiar [`docs/models/_template.md`](../models/_template.md) a
   `docs/models/<model_id>.md` y completar fuente, ecuaciones, símbolos con unidades,
   parámetros y rango. Registrar la fuente en [`docs/references.md`](../references.md).
2. **Tests de referencia** con los ejemplos publicados (quedan en rojo).
3. **Casos de oráculo**: extraerlos con [`docs/dev/oraculos.md`](oraculos.md) (quedan en rojo).
4. **Implementación** siguiendo la ficha.
5. **Tests de invariantes y de validez.**
6. **Todo en verde.** Cualquier diferencia con el oráculo se explica en la ficha.
7. **Documentación**: ficha final con nivel de verificación y exactitud esperada
   (ROADMAP 5), docstrings completos (la referencia de API `docs/api-reference.md` se
   genera desde ellos con `python tools/gen_api_reference.py`) y un ejemplo ejecutable
   (doctest).
8. **Revisión** y merge.

Una iteración está terminada (ROADMAP 7.3) cuando:

- todos los modelos de la iteración cumplen 7.2;
- CI está en verde (tests, `ruff check`, `ruff format --check`, `mypy`, cobertura);
- `CHANGELOG.md` tiene su entrada;
- la tabla de estado de ROADMAP está actualizada;
- las decisiones tomadas están registradas en `docs/decisions/` (plantilla
  `000-template.md`);
- hubo revisión con el responsable del proyecto.

## 8. Git

- El desarrollo de v2 va en la rama `v2`. `main` y el tag `v0.1.0` conservan la versión
  anterior y no se modifican.
- Commits pequeños y con un solo tema. Los datos de oráculo y las instantáneas de regresión
  se versionan junto al test que los usa.
