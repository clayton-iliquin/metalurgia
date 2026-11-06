# 012 — Interfaz de equipos: `Unit`, `UnitResult` e informe de validez

- Estado: aceptada (con la revisión de H2, 2026-10-31)
- Fecha: 2026-10-30
- Decisión de ROADMAP: D12 (nueva, H2)

## Contexto

ROADMAP 3.3 fija lo esencial de la interfaz de equipos: `unit.run(feed) -> UnitResult`,
productos por nombre, magnitudes del equipo, informe de validez, parámetros inmutables
separados del equipo y metadatos por modelo. H2 trae los primeros equipos (curvas de
partición e hidrociclones). Lo que se decida aquí lo heredan los molinos (H3a), el
solver de circuitos (H3b), el ajuste (H4b) y la capa agéntica (H6), así que conviene
fijarlo antes de escribir el primer modelo. Este registro fija el resto: la clase base,
los parámetros, la firma, el resultado, el informe de validez, la partición por clase,
la serialización y los metadatos.

## Decisión

### 1. Clase base `Unit`

- `metalurgia.units.Unit` es una **clase base abstracta** (no un `Protocol`): la lógica
  común (validar la alimentación, emitir la advertencia, serializar, registrar el
  modelo) se escribe una sola vez y cada equipo solo implementa el cálculo.
- Cada subclase declara dos atributos de clase:
  - `info: ModelInfo`, los metadatos del modelo (sección 7);
  - `params_type`, la clase de sus parámetros (sección 2).
- Cada subclase implementa `_simulate(feed) -> UnitResult`. El método público `run` lo
  llama y agrega lo común (sección 3).
- Una subclase con `info` se registra por su `model_id` al definirse
  (`__init_subclass__`); `unit_from_dict` usa ese registro. Dos clases con el mismo
  `model_id` son un error de programación (`ValueError` al importar).
- El equipo es inmutable: `unit.params` es de solo lectura y
  `unit.with_params(**cambios)` devuelve **otro** equipo con los parámetros cambiados.
  Simular, cambiar un parámetro y volver a simular no tiene efectos secundarios
  (ROADMAP 3.3).

### 2. Parámetros

- Cada equipo tiene su clase de parámetros: una dataclass `frozen=True, kw_only=True`
  que hereda de `UnitParams`. Los campos llevan el sufijo de unidad de ROADMAP 3.1
  (`d50c_um`, `diameter_m`, `bypass_frac`…) y solo admiten tipos JSON: `float`, `int`,
  `bool`, `str`, `None` o tuplas de números.
- La validación física va en `__post_init__` y levanta `ValueError` con el nombre del
  campo al principio del mensaje (convenciones, sección 4). Un valor válido pero fuera
  del rango del modelo **no** es un error de parámetros: se informa en la validez del
  resultado (sección 5).
- `UnitParams.to_dict()` / `from_dict()` son genéricos (recorren los campos de la
  dataclass). `from_dict` exige los campos sin valor por defecto, acepta los opcionales,
  rechaza claves desconocidas nombrándolas y vuelve a validar con el constructor.

### 3. Firma de `run`

- `run(feed: Stream) -> UnitResult`. `feed` es el único argumento posicional (es la
  forma de ROADMAP 3.3, `unit.run(feed)`; también se acepta `run(feed=...)`); cualquier
  opción futura de `run` será solo por nombre. El constructor es solo por nombre:
  `Hydrocyclone(params=...)`.
- `run` comprueba que `feed` sea un `Stream` (si no, `ValueError` que nombra `feed`),
  llama a `_simulate`, y si el informe de validez tiene problemas emite **una**
  `ModelRangeWarning` con `stacklevel=2` (apunta a quien llamó a `run`). El cálculo se
  hace igual (ROADMAP 3.4).
- Antes de devolver el resultado, `run` comprueba la conservación (relativa 1e-9,
  ROADMAP 6.4): los productos tienen la serie de tamaños de la alimentación y suman la
  alimentación clase por clase y en agua, y las particiones suman 1 en cada clase (una
  por producto). Si no, levanta `RuntimeError` ("internal error in <model_id>"): es un
  error del modelo, no del usuario, y no debe llegar al solver de circuitos, al balance
  ni a la capa agéntica. Se usa la excepción estándar, sin crear una clase nueva
  (convenciones, sección 4). La comprobación cuesta unas pocas sumas por clase.
- El resultado es determinista: mismos parámetros y misma alimentación dan el mismo
  resultado, sin estado oculto ni números aleatorios.
- **Equipos con varias entradas.** ROADMAP 3.3 admite `dict[str, Stream]`. Ningún
  equipo de H2 tiene más de una entrada, así que la firma se amplía cuando aparezca el
  primero (cajón o mezclador de H3b), con un registro que lo diga. Los clasificadores
  reciben una sola corriente; mezclar alimentaciones es `core.mix`.
- **Unidades en paralelo.** Un equipo que representa un grupo de unidades iguales
  (batería de ciclones) lo declara en sus parámetros (`n_cyclones`); la alimentación y
  los productos son los totales del grupo y el modelo reparte el caudal internamente.

### 4. `UnitResult`

Dataclass inmutable con estos campos:

| Campo | Tipo | Contenido |
|---|---|---|
| `model_id` | `str` | Modelo que produjo el resultado |
| `params` | `Mapping[str, Any]` | Parámetros usados, como `params.to_dict()` |
| `products` | `Mapping[str, Stream]` | Corrientes de producto por nombre (`overflow`, `underflow`…) |
| `quantities` | `Mapping[str, float]` | Magnitudes escalares del equipo, con sufijo de unidad (`d50c_um`, `pressure_kpa`, `water_to_underflow_frac`…) |
| `partition` | `Mapping[str, ndarray]` | Partición real por clase: para cada producto, la fracción de cada clase de tamaño de la alimentación que va a él (incluye el *bypass*) |
| `curves` | `Mapping[str, ndarray]` | Otras magnitudes por clase de tamaño propias del modelo: curva corregida, tamaño representativo de cada clase… |
| `validity` | `ValidityReport` | Informe de validez (sección 5) |

- Los nombres de los productos los fija cada modelo y los declara en `ModelInfo.products`.
  Los clasificadores usan `overflow` (fino) y `underflow` (grueso).
- `result.product(nombre)` devuelve la corriente o levanta `ValueError` con la lista de
  nombres válidos (útil para un agente).
- Conservación: la suma de los productos es la alimentación, clase por clase, en sólidos
  y en agua (a 1e-9 relativo, ROADMAP 6.4); para cada clase las particiones de todos los
  productos suman 1. `run` lo comprueba en cada llamada (sección 3) y las pruebas de
  invariantes de cada modelo, con entradas aleatorias.
- **Partición expuesta.** La partición real se calcula una vez y se aplica con
  `Stream.split_by_partition`; el resultado la expone para que se pueda graficar,
  comparar con datos o reutilizar en un balance (H4). Las curvas corregidas, que no
  suman 1 entre productos, van en `curves`, nunca en `partition`.
- Las matrices de `partition` y `curves` son de solo lectura, igual que en `Stream`.
- Igualdad exacta (`==`), como `Stream`: necesaria para la prueba de ida y vuelta JSON.

### 5. Informe de validez

- `ValidityReport(issues=...)` con una tupla de `ValidityIssue` y la propiedad
  `ok` (`True` si no hay problemas).
- `ValidityIssue` tiene `kind`, `variable` (nombre con sufijo de unidad, el mismo que
  en `quantities` o en los parámetros), `value`, `low` y `high` (límites del rango; `None`
  si un lado no tiene límite o el problema no es un rango), `source` (clave de
  `docs/references.md` de donde sale el rango) y `message` (texto en inglés que dice qué
  pasó y qué implica).
- `kind` dice, sin leer el mensaje, qué clase de problema es (`ISSUE_KINDS`):
  - `"range"`: una entrada o una magnitud calculada está fuera del rango en que se
    estableció el modelo. El resultado es una extrapolación y la librería no lo
    modifica. `low` y `high` son los límites del rango declarado.
  - `"clipped"`: una salida del modelo salió de su dominio físico y la librería la
    recortó (p. ej. la recuperación de agua de Plitt fuera de [0, 1] o el anzuelo de
    Whiten con eficiencia mayor que 1). El resultado **fue cambiado** para seguir
    siendo físico; `value` es el valor antes del recorte y `low`/`high`, el dominio.
  - Los tipos nuevos (p. ej. datos que no cierran un balance o un modelo que no
    reproduce un muestreo, H4) se agregan a `ISSUE_KINDS` y a este registro. El
    registro [015](015-balance-reconciliacion.md) (sección 5) agregó en H4a
    `"inconsistent"`, `"gross_error"`, `"unobservable"`, `"model_mismatch"` y
    `"poorly_determined"`. No se
    agrega una severidad: hoy todo problema es una advertencia (el cálculo sigue) y lo
    que no puede calcularse levanta una excepción; si H4 necesita graduar, se decide
    allí.
- Los rangos de cada modelo se declaran como datos en `ModelInfo.ranges`
  (`ValidityRange(variable, low, high, unit, source)`); la función común
  `check_ranges` produce los problemas (de tipo `"range"`), así la ficha, los
  metadatos y el código no se desincronizan. Un modelo agrega con el mismo tipo los
  problemas que no son rangos (de tipo `"clipped"`).
- Se emite una sola `ModelRangeWarning` por llamada a `run`, con todos los problemas en
  el mensaje. El detalle estructurado queda siempre en `result.validity`.

### 6. Serialización

- `UnitResult.to_dict()` devuelve JSON puro:
  `{"model_id", "params", "products": {nombre: stream.to_dict()}, "quantities",
  "partition": {nombre: [..]}, "curves": {nombre: [..]}, "validity": {"ok", "issues"}}`.
  `from_dict` lo acepta, verifica las claves y que `ok` coincida con los problemas.
- `Unit.to_dict()` es `{"model_id", "params"}`; `unit_from_dict(data)` reconstruye el
  equipo con el registro de la sección 1. Es lo que necesita un diagrama de flujo (H3b)
  y un escenario de la capa agéntica (H6).
- `ModelInfo.to_dict()` da los metadatos en JSON (base del registro consultable de H6).
- Cada clase serializable tiene su prueba de ida y vuelta (convenciones, sección 5).

### 7. Metadatos del modelo

`ModelInfo(model_id, name, family, maturity, sources, products, ranges)`:
`maturity` es `"N0"` a `"N3"` (ROADMAP 5) y `sources` las claves de
`docs/references.md`. Una prueba de contrato comprueba que cada equipo registrado tiene
su ficha en `docs/models/<model_id>.md` y que el nivel de la ficha coincide con
`info.maturity`.

### 8. Funciones y equipos

Los modelos de curva de partición existen también como funciones vectoriales con
argumentos por nombre (`whiten_efficiency(...)`, `rosin_rammler_efficiency(...)`), para
quien solo quiere evaluar o ajustar una curva. Los equipos las usan; no hay dos
implementaciones.

## Consecuencias

- Todo equipo nuevo hereda de `Unit`, declara `ModelInfo` y su clase de parámetros, y
  devuelve `UnitResult`. Las pruebas de invariantes comprueban la conservación y las de
  ida y vuelta, la serialización.
- El solver de H3b puede tratar cualquier equipo igual: `run`, `products`, `to_dict`.
- La capa agéntica (H6) obtiene de `ModelInfo` el nivel, las fuentes y los rangos, y de
  `UnitResult.validity` qué quedó fuera de rango, sin interpretar texto.
- Ampliar `run` a varias entradas o a dinámica (H7, `derivatives`) se hace sin cambiar
  esta firma.
