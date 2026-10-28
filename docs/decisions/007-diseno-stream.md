# 007 — Diseño de `SizeSeries` y `Stream`

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D7 (nueva, H1)

## Contexto

`Stream` es la unidad de información de la librería (ROADMAP P2): todo equipo de H2 en
adelante recibe y entrega corrientes, y la capa agéntica (H6) las serializa a JSON. Un
error de diseño aquí se propaga a todos los hitos. ROADMAP 3.2 fija lo esencial (solo
magnitudes primarias, serie de tamaños común, operaciones básicas); este registro fija el
resto: modelo de datos, inmutabilidad, operaciones, serialización, cálculo de las
derivadas, leyes y semántica de igualdad. La composición (leyes por elemento, una sola
densidad) está en el registro [003](003-especies-minerales.md).

## Decisión

### 1. `SizeSeries`

- Dataclass inmutable (`frozen=True`) con un solo campo, `sizes_um`: tupla de floats,
  aberturas de malla en µm, **estrictamente descendentes**, finitas y positivas, al menos
  una.
- Con *n* mallas hay **n + 1 clases**. La clase 0 es lo retenido sobre la malla mayor
  (`+s₀`); la clase *i* (1 ≤ i ≤ n−1) es lo que pasa la malla *i−1* y queda sobre la *i*;
  la clase *n* es el fino bajo la malla menor (`−sₙ₋₁`). Es la convención de ROADMAP 3.2
  con `s₋₁ = ∞`. En la práctica la malla mayor se elige de modo que la clase 0 quede vacía.
- Constructores: `SizeSeries(sizes_um=...)` (personalizada), `SizeSeries.geometric(top_um=,
  ratio=, n_sieves=)`, `SizeSeries.sqrt2(top_um=, n_sieves=)` (serie por defecto de ROADMAP
  3.2) y `SizeSeries.tyler(coarsest_mesh=, finest_mesh=, intermediate=False)`.
- La serie Tyler se calcula con su definición: 200 mallas = 0,0029 pulgadas (73,66 µm) y
  razón √2 entre mallas de la serie básica, o ⁴√2 si se incluyen las intermedias. Las
  aberturas reales de los tamices tejidos difieren de la serie geométrica hasta ~1 %
  (las tablas comerciales redondean); la librería usa la serie geométrica, igual que
  Moly-Cop Tools.
- Igualdad exacta (tuplas); es *hashable*.

### 2. Modelo de datos de `Stream`

Solo magnitudes primarias (ROADMAP P3):

| Campo | Tipo | Unidad |
|---|---|---|
| `size_series` | `SizeSeries` | — |
| `solids_tph` | arreglo de n + 1 floats ≥ 0, uno por clase | t/h |
| `water_m3h` | float ≥ 0 | m³/h |
| `solids_density_tm3` | float > 0 | t/m³ |
| `assays` | `Mapping[str, Assay]`, opcional (vacío por defecto) | según el elemento |

`Assay` es una dataclass inmutable con `unit` (`"%"`, `"g/t"` o `"ppm"`) y `values`
(arreglo de n + 1 leyes, una por clase). Agrupar unidad y valores en un mismo objeto evita
dos diccionarios paralelos que pueden desincronizarse. Una ley es ≥ 0 y, como fracción
másica, ≤ 1 (≤ 100 % o ≤ 10⁶ g/t). La densidad del agua es 1 t/m³
(`WATER_DENSITY_TM3`), así que `water_m3h` es también la masa de agua en t/h.

Constructores de conveniencia (todos solo por nombre): `Stream.from_passing` (pasante
acumulado por malla y sólidos totales), `Stream.from_retained` (masa o porcentaje retenido
por clase, en cualquier unidad, y sólidos totales). Ambos aceptan **o** `water_m3h` **o**
`solids_pct`, nunca los dos.

### 3. Inmutabilidad

- `Stream` es una dataclass `frozen=True`. Los arreglos se copian al construir y se marcan
  de solo lectura (`writeable=False`); el diccionario de leyes se guarda como
  `MappingProxyType`. Nada de lo que reciba el constructor puede modificar la corriente
  después, ni al revés.
- Toda operación devuelve corrientes nuevas.

### 4. Derivadas

Son propiedades o métodos que se calculan cada vez desde las primarias (son baratas; no se
guardan en caché, así no hay estado que invalidar):

- `total_solids_tph`, `pulp_tph`, `solids_pct`, `solids_m3h`, `pulp_m3h`,
  `pulp_density_tm3`, `solids_vol_pct`, `solids_concentration_gpl`, `dilution_ratio`
  (masa de agua por masa de sólidos; añadida en H1 para los ejemplos de WILLS2006).
- `retained_frac` (n + 1 fracciones que suman 1), `passing_pct` (pasante acumulado en
  cada una de las n mallas).
- `passing_size_um(percent_passing=, method="loglog")`, `p80_um`, `p50_um`: interpolación
  entre las dos mallas que encierran el valor; el método y su justificación están en la
  ficha [`core.psd.interpolation`](../models/core.psd.interpolation.md). Fuera del rango
  medido no se extrapola: se levanta `ValueError` que dice qué pasa por la malla mayor o
  menor y que hay que ampliar la serie.
- `assay(element)`: ley global ponderada por masa de sólidos; `metal_tph(element)` y
  `metal_tph_by_class(element)`: finos metálicos en t/h (factor de la unidad declarada:
  `%` → 10⁻², `g/t` y `ppm` → 10⁻⁶). Es una conversión explícita de una magnitud derivada
  cuyo nombre lleva la unidad; las leyes guardadas no se convierten.
- `fit_rosin_rammler(method=)`, `fit_gaudin_schuhmann(method=)`: ajustes sobre los puntos
  con 0 < pasante < 100 (ver fichas; método de ajuste en el registro
  [008](008-metodo-ajuste-psd.md)).
- Si la corriente no tiene sólidos, las derivadas granulométricas y las leyes globales no
  están definidas y levantan `ValueError` con ese motivo; `solids_pct` vale 0.

### 5. Operaciones

| Operación | API | Regla |
|---|---|---|
| Mezcla | `mix(streams=[...])` | Misma `SizeSeries` (si no, `ValueError`). Sólidos y agua se suman por clase. Ley por clase ponderada por la masa de la clase. Densidad según el registro 003. |
| División por fracción | `stream.split_by_fraction(fraction=)` | `first` recibe `fraction` de los sólidos de cada clase y del agua; `second`, el resto. Leyes por clase iguales en ambos productos. |
| División por curva de partición | `stream.split_by_partition(partition_frac=, water_frac=)` | `partition_frac[i]` es la fracción de la clase *i* que va a `first`; `water_frac`, la del agua. Leyes por clase sin cambio. |
| Agua | `stream.add_water(water_m3h=)` (negativo para quitar), `stream.with_water(water_m3h=)`, `stream.with_solids_pct(solids_pct=)` | Los sólidos no cambian. Quitar más agua de la que hay es `ValueError`. |
| Escala | `stream.scaled(factor=)` | Sólidos y agua por el mismo factor ≥ 0. |

- Las divisiones devuelven `StreamSplit(first=, second=)`, una dataclass, no una tupla
  (convenciones, sección 3).
- **Leyes en la mezcla.** Todas las corrientes con sólidos deben declarar los mismos
  elementos con las mismas unidades; si no, `ValueError` (no se inventan leyes ni se
  convierten unidades). Una corriente sin sólidos (agua) no aporta masa con ley: sus
  leyes se usan solo si coinciden con esa declaración y, si no, se ignoran, sea cual sea
  el orden de las corrientes. Si ninguna corriente tiene sólidos, la primera que declara
  leyes fija los elementos. En una clase donde la masa total es cero la ley no tiene
  significado físico; por convención se toma el promedio simple de las leyes de las
  corrientes que coinciden con la declaración, de modo que dividir y volver a mezclar
  devuelve las mismas leyes.

### 6. Serialización

`to_dict()` devuelve JSON puro y `from_dict()` lo acepta:

```json
{
  "size_series": {"sizes_um": [1000.0, 500.0]},
  "solids_tph": [0.0, 60.0, 40.0],
  "water_m3h": 50.0,
  "solids_density_tm3": 2.7,
  "assays": {"Cu": {"unit": "%", "values": [0.0, 0.9, 1.1]}}
}
```

- `from_dict` exige exactamente esas claves (`assays` puede faltar o estar vacío) y levanta
  `ValueError` que nombra la clave que falta o sobra; después aplica la misma validación
  física que el constructor.
- Los floats se escriben con `float()` de Python, así que el viaje de ida y vuelta por
  `json.dumps` / `json.loads` es exacto: `Stream.from_dict(s.to_dict()) == s`.
- No se agrega todavía un campo de versión de esquema. Si en 5f se agrega el bloque de
  especies (registro 003), el formato sigue siendo compatible porque el bloque será
  opcional; el versionado del esquema se decide en H6 junto con el esquema de escenarios.

### 7. Igualdad y tolerancia

- `==` es **igualdad exacta** de todos los campos primarios (arreglos comparados con
  `numpy.array_equal`, leyes incluidas). Es la semántica que necesita la prueba de ida y
  vuelta JSON. `Stream` no es *hashable* (contiene arreglos).
- `stream.isclose(other, rel_tol=1e-9, abs_tol=1e-12)` compara con tolerancia (la de
  conservación de ROADMAP 6.4 por defecto). Ignora las leyes de las clases donde ambas
  corrientes tienen masa cero, porque allí no tienen significado físico. Es la comparación
  que usan las pruebas de invariantes (mezcla conmutativa y asociativa, dividir y mezclar
  devuelve el original), donde el orden de las sumas en coma flotante cambia el último
  dígito.

### 8. Propiedades de pulpa como funciones

Las relaciones de pulpa (densidad de pulpa ↔ % sólidos en peso ↔ % sólidos en volumen ↔
concentración en g/L) viven en `metalurgia.core.pulp` como funciones escalares con
argumentos por nombre. `Stream` las usa para sus derivadas y quedan disponibles para quien
tiene solo una medición puntual (una balanza Marcy). `solids_pct_from_pulp_density`
rechaza una densidad de pulpa fuera de [1, densidad de sólidos], que corresponde a un
porcentaje de sólidos fuera de [0, 100] (corrige el error conocido de v0.1).

### 9. Compatibilidad con v0.1

- `solids_to_density`, `density_to_solids` y `mill_charge_level` siguen en
  `metalurgia.conversions` y exportados desde `metalurgia`, con la misma firma posicional.
  Las dos primeras son envoltorios delgados sobre `core.pulp`. `mill_charge_level` no
  cambia (es geometría de molino y se porta a `calc.comminution` en H3).
- `GranulometricCurve`, `fit_rosin_rammler(curve)` y `fit_gaudin_schumann(curve)` siguen en
  `metalurgia.granulometry` y exportados desde `metalurgia`, con los mismos tipos de
  resultado v0.1 (`RosinRammlerResult`, `GaudinSchumannResult`). Delegan la interpolación
  y los ajustes en `core.psd`.
- Se conservan las firmas y los resultados en los casos válidos, pero **no** todo el
  comportamiento de v0.1. Cambia, y queda en `CHANGELOG.md`:
  - `density_to_solids` rechaza una densidad de pulpa fuera de [1, gravedad específica]
    (antes devolvía un % de sólidos fuera de [0, 100]);
  - en una meseta de la curva (varias mallas con el mismo % pasante) `d_size` devuelve
    la malla menor que alcanza el valor; v0.1 devolvía la mayor (p. ej. pasante
    [20, 20, 90] en [277, 521, 1000] µm: D20 era 521 y ahora es 277);
  - un ajuste degenerado (todos los puntos con el mismo % pasante, o una curva tan
    plana que el módulo de tamaño no es finito) levanta `ValueError`; v0.1 devolvía
    `k = inf` o valores sin sentido;
  - los booleanos ya no se aceptan como números (`solids_to_density(True, 50)` levanta
    `ValueError`).
- `metalurgia.conversions` pasa a ser el módulo de conversiones explícitas de unidades
  (ROADMAP 3.1); los envoltorios de pulpa conviven allí hasta que se retire la API v0.1.
- No se emite `DeprecationWarning` todavía: los módulos v0.1 sin portar (hidrociclón,
  molienda, concentración…) y sus tests siguen usando esta API. El retiro se decide al
  portar el último de ellos (H4) y, a más tardar, antes de 1.0.

## Consecuencias

- Los equipos de H2 en adelante reciben y devuelven `Stream`; las curvas de partición de
  H2 se aplican con `split_by_partition`.
- Cualquier campo primario nuevo (especies en 5f) requiere actualizar este registro, el
  formato de `to_dict` y la prueba de ida y vuelta.
- Las pruebas de invariantes comparan corrientes con `isclose`, nunca con `==`.
- La validación física ocurre una sola vez, en el constructor: toda corriente que existe es
  físicamente posible.
