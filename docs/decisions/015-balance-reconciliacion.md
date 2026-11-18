# 015 — Balance de masa: muestreo, reconciliación y comparación con modelos (H4a-MVP)

- Estado: aceptada (decisiones del responsable, 2026-10-31); H4a-MVP completado el
  2026-11-17
- Fecha: 2026-10-31
- Decisión de ROADMAP: D15 (nueva, H4a); amplía el registro
  [012](012-interfaz-equipos.md) (sección 5, tipos de problema de validez)

## Contexto

El responsable quiere balancear sus muestreos de planta y comparar el balance con los
modelos de H2 antes de tener el diagrama de flujo de H3b. ROADMAP 8 (H4a) pide
reconciliación por mínimos cuadrados ponderados con restricciones (flujos, tamaños y
leyes), los balances de dos productos y el cálculo de desviaciones estándar. Este
registro fija el producto mínimo (H4a-MVP); lo demás de H4a queda en una fila aparte
de la hoja de ruta.

Decisiones del responsable del 2026-10-31:

1. Se construye ya. Las fuentes generales de reconciliación se registran como
   pendientes de verificación; no se citan números de ecuación de memoria. Después el
   responsable obtuvo NARASIMHAN2000, CROWE1983 y CROWE1986, que quedaron verificadas
   (2026-11-04) con sus números de ecuación y ejemplos. Lo de un
   nodo y la propagación de errores sale de libros verificados (WILLS2016, NAPIER2014,
   NAPIER1996). Lo de varios nodos se valida con invariantes, con un segundo método de
   solución independiente y con los oráculos Moly-Cop.
2. Los errores de medición son siempre explícitos (sección 4).
3. Plantilla Excel (extra opcional), CSV y JSON (registro [017](017-plantilla-excel.md)).
4. Oráculos Moly-Cop `CycloBal_Single` (tres casos) y `BallBal_Reverse`, con
   tolerancia 1e-3 documentada donde Moly-Cop ajusta `1/%sólidos` y la librería ajusta
   `%sólidos`.
5. H4a-MVP va antes que H3, con su propia topología mínima de muestreo.

## Decisión

### 1. Modelo de muestreo (`metalurgia.balance.survey`)

- `Survey` (una campaña), `SurveyStream`, `SurveyNode`, `Measurement`, `ErrorModel` y
  `Conservation`, todas inmutables con `to_dict`/`from_dict` y JSON con
  `schema_version` 1. Las claves desconocidas se rechazan; cada error es `ValueError`
  que empieza con la ruta del campo (`streams[2].retained_pct[5].sd ...`).
- Mediciones por corriente: sólidos (t/h), agua (m³/h), % sólidos, % retenido por clase
  (o % pasante como entrada, convertido) y leyes globales por elemento, en la unidad
  declarada una vez para todo el muestreo. Una medición es `valor + sd`, `valor +
  rel_sd`, `valor fijo` (exacto) o ausente.
- Un nodo declara entradas, salidas y qué conserva (sólidos, agua, tamaños, elementos).
  Un molino no conserva tamaños. Una corriente es salida de a lo sumo un nodo y entrada
  de a lo sumo un nodo. Las corrientes de agua (`kind: "water"`) no llevan sólidos.
- Sin un flujo de sólidos medido hace falta una `basis` (corriente y t/h); los
  resultados se escalan con ella.
- Claves estables de medición para agentes: `"<id>.solids_tph"`, `"<id>.water_m3h"`,
  `"<id>.solids_pct"`, `"<id>.retained_pct[k]"`, `"<id>.assays.<el>"`.

### 2. Método de reconciliación (`metalurgia.balance.reconcile`)

- Mínimos cuadrados ponderados con restricciones: minimizar `Σ ((x − y)/σ)²` sujeto a
  los balances de cada nodo (sólidos, agua, sólidos por clase, finos por elemento), el
  cierre `Σ r = 100` de cada granulometría y `P (S + W) = 100 S` de cada % de sólidos
  medido. Las restricciones son bilineales (flujo × composición).
- Solución por linealización sucesiva con proyección: en cada iteración las variables
  no medidas se eliminan proyectando sobre el espacio nulo izquierdo de su jacobiano,
  el problema reducido en las medidas se resuelve en forma cerrada y las no medidas se
  recuperan de la parte observable. En el caso lineal converge en un paso. Fuentes:
  NARASIMHAN2000 Ecs. 3-4 y 3-8 (forma cerrada), 3-11 a 3-29 (proyección y estimación
  de las no medidas), 3-30 y 3-31 (observabilidad y redundancia), 5-16 y 5-32
  (linealización sucesiva); CROWE1983 Ecs. 7–22; CROWE1986 Ecs. 8–32. La forma de un
  nodo con multiplicadores de Lagrange está en WILLS2016 §3.6.4 y NAPIER2014 §13.2.3.
  La forma cerrada lineal es la de Kuehn y Davidson (1961), citada a través de
  NARASIMHAN2000.
- **Desviación del diseño**: las decisiones de rango (eliminación de no medidas,
  observabilidad, grados de libertad) usan la descomposición en valores singulares en
  lugar de QR con pivoteo. Da la misma proyección, decide el rango con un solo umbral
  relativo (`rank_tolerance = 1e-10`, que el resultado informa) y entrega directamente
  la base del espacio nulo. Las matrices son pequeñas (cientos de variables), así que el
  costo no importa.
- Inicialización determinista: medidas en su valor; flujos no medidos por mínimos
  cuadrados no negativos con las composiciones fijas; composiciones no medidas por
  mínimos cuadrados con los flujos fijos; dos pasadas.
- Cotas: después de converger, si una variable queda fuera de su dominio (`S, W ≥ 0`,
  `0 ≤ P, r ≤ 100`, `0 ≤ ley ≤ máximo de la unidad`) se fija la peor en su cota, se
  vuelve a resolver y se informa como problema `"clipped"` (misma política que el
  registro 012). La proyección no puede imponer cotas a las no medidas
  (NARASIMHAN2000 p. 132). `reconcile(..., bounds=False)` devuelve el óptimo sin cotas,
  como lo imprimen los ejemplos publicados (decisión del responsable: el circuito de
  Smith e Ichiyen de NARASIMHAN2000 Tabla 4-7 tiene una ley no medida de −13,77 %).
- Sin convergencia en `max_iterations` (100) iteraciones: `ConvergenceError` con
  iteraciones y residuo.
- No se emite ninguna advertencia: todo queda en `result.validity` (la convención une
  `ModelRangeWarning` al rango de un modelo, que no es lo mismo que datos
  inconsistentes).
- `scipy.optimize.minimize(method="SLSQP")` se usa solo en las pruebas, como segundo
  método independiente sobre el mismo objetivo.

### 3. Diagnóstico y estadística

- Observabilidad de cada no medida, redundancia de cada medida y grados de libertad
  `ν = rango` de las restricciones reducidas, en la última linealización (en el caso
  bilineal son propiedades locales). Una no medida inobservable sale con valor y sd
  `null`. `analyze_survey(survey)` hace este análisis sin reconciliar (diseño de un
  muestreo).
- Prueba global chi-cuadrado (`α = 0.05` por defecto; NARASIMHAN2000 Ecs. 7-2 a 7-4),
  linealizada en la solución, y prueba por medición (Ecs. 7-11 a 7-14) con corrección de
  Šidák (Ec. 7-7) sobre `m_r`, el número de pruebas por medición (p. 184). CROWE1986
  Ec. 55 propone `s = ν`, menos conservador; queda documentado en la ficha. Una medición
  marcada es "sospechosa" (el error puede repartirse a sus vecinas). Sin eliminación en
  serie en el MVP.
- Covarianza de todas las estimaciones por propagación lineal en la solución; las
  magnitudes derivadas (repartos, recuperaciones, particiones por clase, carga
  circulante) reciben su sd por el método delta. Con `ν = 0` es exactamente la
  propagación de los libros (NAPIER2014 Ecs. 3.34–3.36, 3.42, 3.43; WILLS2016 Ec. 3.33).

### 4. Errores siempre explícitos

- No hay sd por defecto para flujos, % sólidos ni leyes: cada medición trae su sd o el
  usuario escribe una entrada del modelo de error (`sd = min(cap, abs + rel*|x|)`,
  evaluado en el valor medido). Una medición sin sd y sin entrada es `ValueError` que
  dice qué clave del modelo de error la resolvería.
- Único preajuste: `{"preset": "napier1996_sizing"}` para el % retenido (NAPIER1996
  Tabla 5.6, p. 127: sd absoluta 1 % sobre 9 % retenido en una fracción √2, si no
  `0.1 + x/10`), y solo cuando se nombra. Es una tabla de definición: cuenta para N1
  según el registro 009 (`balance.error_model.napier1996_sizing`).
- El resultado repite el muestreo completo con el modelo de error usado y la sd de cada
  medición. `to_dict()` deja fuera la matriz de covarianza (crece con el cuadrado del
  número de variables); `to_dict(covariance=True)` la agrega.

### 5. Tipos de problema de validez (amplía 012, sección 5)

`ISSUE_KINDS` pasa a ser `("range", "clipped", "inconsistent", "gross_error",
"unobservable", "model_mismatch", "poorly_determined")` (el último se agregó en la
revisión de H4a):

| Tipo | Cuándo | `variable` / `value` / `high` |
|---|---|---|
| `"inconsistent"` | La prueba global chi-cuadrado falla: los datos no cierran el balance dentro de sus errores | `"chi2"` / estadístico / valor crítico |
| `"gross_error"` | Una medición falla la prueba por medición (sospechosa) | clave de la medición / estadístico / valor crítico |
| `"unobservable"` | Hay variables no medidas que los datos no determinan | `"unobservable_count"` / cantidad / — |
| `"model_mismatch"` | Una clase de tamaño de un producto del modelo se aleja del balance más que el valor crítico (`compare_unit`) | clave del producto y clase / estadístico / valor crítico |
| `"poorly_determined"` | Una estimación (flujo, % sólidos o ley no medidos) o un reparto o recuperación derivados tiene una desviación estándar mayor que su valor (`sd/|valor| > 1`) o no finita: los datos casi no la fijan (p. ej. corrientes de composición casi igual) | clave de la magnitud / `sd/|valor|` / 1 |
| `"clipped"` (existente) | Una estimación salió de su dominio y se fijó en la cota | clave de la variable / valor sin cota / cota |

No se agrega severidad: el cálculo siempre termina y lo imposible levanta excepción.

### 6. Resultados y comparación

- `ReconciliationResult` (inmutable, JSON exacto): método y madurez, el muestreo
  usado, convergencia, objetivo, `ν`, prueba global, una fila por medición (medido,
  sd, reconciliado, sd reconciliada, ajuste, ajuste normalizado, % de ajuste,
  estadístico, redundancia, marca, parte del objetivo), estimaciones no medidas,
  corrientes reconciliadas, nodos (repartos, recuperaciones y partición por clase con
  sd), inobservables, información del solver y validez.
- `result.balanced_stream(id)` devuelve un `Stream` (leyes globales repartidas iguales
  por clase en el MVP, informado como `assays_by_size: false`).
- `circulating_load(result, recycle=, product=)` reemplaza los cálculos v0.1 cuando se
  porten.
- `two_product_split` y `two_product_recovery` con sus varianzas (WILLS2016 Ej. 3.8,
  3.9, 3.19; NAPIER2014 Ej. 3.10, 3.13).
- `node_partition`, `fit_node_partition` y `compare_unit` usan las funciones del
  registro 016 sobre las corrientes balanceadas; `compare_unit` llama
  `run(..., warn=False)` y devuelve el informe del equipo.
- La reconciliación no es un `Unit` (no tiene alimentación ni productos): sigue el
  precedente de `core.*`, ficha y funciones. Sus metadatos son un `ModelInfo` con
  `family="balance"` y la prueba de contrato también exige su ficha.

### 7. Madurez buscada

| Pieza | Meta | Base |
|---|---|---|
| `balance.reconcile.wls` | N2 | Referencias de un nodo en WILLS2016 y NAPIER2014 y de varios nodos en NARASIMHAN2000 y CROWE1983; oráculos `CycloBal_Single` ×3 y `BallBal_Reverse` (alcance abajo) |
| `balance.two_product` | N2 | WILLS2016 Ej. 3.8, 3.9, 3.19, Tabla 3.2; NAPIER2014 Ej. 3.10, 3.13; CL por clase de `CycloBal_Single` |
| `balance.error_model.napier1996_sizing` | N1 | NAPIER1996 Tabla 5.6 (registro 009) |
| `balance.compare` | N0 | Invariantes; usa funciones de H2 en N1/N2 |

Alcance de los oráculos (revisión de H4a): `CycloBal_Single` valida el ajuste lineal con
el reparto de la planilla como entrada (no la estimación del reparto); `BallBal_Reverse`
valida que datos consistentes no se ajustan; la estimación bilineal de repartos y flujos
no medidos descansa en las fuentes F1/F2 (NARASIMHAN2000 Tabla 4-7, CROWE1983 Ej. 2) y en
las invariantes, sin comparación con software F3. Con esa base se mantiene N2.

### 7b. Datos que no se pueden balancear (revisión de H4a)

- Valores fijos (o la base) que contradicen un balance sin ninguna medición que ajustar
  levantan `ValueError` que nombra el balance y los valores fijos, en vez de un
  `ConvergenceError` tras agotar las iteraciones, cuando la contradicción es estructural: un
  balance con todas sus variables fijas, o una combinación de restricciones lineales
  (sólidos y agua sin tamaños, cierres) que no puede cerrar. Si la contradicción la crea
  una cota activa, el mensaje lo dice y sugiere `bounds=False`. Una contradicción a
  través de restricciones bilineales no se distingue de un punto de partida fuera de la
  superficie de restricciones (la segunda revisión encontró falsos positivos), así que
  solo se informa en el mensaje del `ConvergenceError` si el cálculo no converge.
- Las variables inobservables se mantienen en su valor durante las iteraciones y no
  cuentan en la prueba de convergencia (antes derivaban sin límite y el cálculo no
  convergía); los flujos de sólidos no medidos parten de al menos 1 % del mayor flujo.
- `validity.ok` sigue significando "sin problemas de ningún tipo" (registro 012):
  `"poorly_determined"` también aparece para magnitudes estadísticamente compatibles con
  cero, y entonces `ok = False` quiere decir "lea los problemas", no "la reconciliación
  falló".
- Un cociente (reparto, recuperación, partición por clase) cuyo denominador es menor que
  1e-9 de su escala (sólidos, finos o clase de la alimentación del nodo) no está definido
  y se informa como `null`.
- Las mediciones fijas aparecen solo en `measurements`; `estimates` tiene las no medidas
  y la base.

### 8. Límites conocidos del MVP (pasan a H4b)

- Nodo divisor (*splitter*, misma composición en todas las salidas; NARASIMHAN2000
  p. 91, CROWE1983 Ec. 42): no se puede declarar.
- Prueba nodal (de restricciones) y detección de fugas (NARASIMHAN2000 Ecs. 7-5 y 7-6;
  CROWE1983 Ec. 33), eliminación en serie de errores gruesos y prueba GLR.
- El ajuste cero de una medición no redundante vale para la covarianza diagonal que usa
  la librería (CROWE1983 p. 883).

## Consecuencias

- La fila H4a de la hoja de ruta se divide en "H4a-MVP" y "H4a (resto)": jerárquico
  (Hodouin y Everell, 1980), leyes por clase, densidad de pulpa y razón de dilución como
  mediciones, eliminación en serie de errores gruesos, sd desde réplicas y Monte Carlo
  pasan al resto o a H4b.
- Los módulos v0.1 `recovery`, `hydrocyclone`, `concentration` y `grinding` siguen
  hasta portarlos; el MVP solo agrega sus reemplazos.
- Un `Flowsheet → Survey` se escribe después de H3b.
