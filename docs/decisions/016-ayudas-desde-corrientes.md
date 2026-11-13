# 016 — Ajuste y resumen desde corrientes, `dilution_ratio` y `run(warn=)`

- Estado: aceptada (decisión del responsable, 2026-10-31: abre H4a sin reabrir H2)
- Fecha: 2026-10-31
- Decisión de ROADMAP: D16 (nueva, H4a); modifica los registros
  [007](007-diseno-stream.md) (sección 2) y [012](012-interfaz-equipos.md) (sección 3)

## Contexto

Al usar la API de H2 con un muestreo real de un ciclón (notebook de ejemplo) aparecieron
cuatro roces que el balance de H4a vuelve a encontrar en cada nodo clasificador:

1. Ajustar una curva a partir de corrientes pide tres llamadas
   (`class_sizes_um`, `partition_from_streams`, `fit_*`), y la recuperación de agua al
   *underflow* y el reparto de sólidos se calculan aparte.
2. El resultado de un ajuste (`PartitionFit`) no se convierte en parámetros de equipo:
   hay que copiar `d50c_um`, la nitidez y el *bypass* a mano, y es fácil olvidar que el
   *bypass* ajustado no tiene por qué ser la recuperación de agua.
3. `Stream.from_retained` y `from_passing` aceptan agua o % de sólidos, pero no la razón
   de dilución (masa de agua por masa de sólidos), que es como se reporta a menudo.
4. `Unit.run` siempre emite `ModelRangeWarning` cuando hay problemas de validez. Un flujo
   que compara muchos nodos, y que ya lee `result.validity`, tiene que envolver cada
   llamada en `warnings.catch_warnings()`.

El diseño de H4a (paso previo P0) los resuelve antes del código del balance, para que
la comparación entre balance y modelo use estas mismas funciones en vez de tener las
suyas.

## Decisión

### 1. Resumen y ajuste desde corrientes (`metalurgia.units.classification`)

- `split_summary(*, feed, underflow, overflow=None) -> SplitSummary`, una dataclass
  inmutable con `to_dict`/`from_dict`: `size_um` (`class_sizes_um`), `partition_frac`
  (`partition_from_streams`, `nan` y JSON `null` en clases sin alimentación),
  `solids_to_underflow_frac`, `water_to_underflow_frac` (`Rf = W_u / W_f`, `nan` si la
  alimentación no trae agua), `n_empty_classes`, `closure_rel` (si se da el *overflow*:
  el peor cierre relativo por clase y en agua; por encima de 1e-6 es `ValueError`) y
  `partition_sd` (solo en el camino del balance, H4a). Fuentes: las de
  `partition_from_streams` (NAPIER1996 Ec. 12.1) y la definición de la recuperación de
  agua (WILLS2016 Ej. 3.17–3.18).
- `fit_plitt_from_streams(*, feed, underflow, bypass_frac=None, method="nonlinear")` y
  `fit_whiten_from_streams(*, feed, underflow, bypass_frac=None, beta=0.0)` devuelven
  `StreamPartitionFit(fit, summary)`. Son envoltorios delgados: `split_summary` y luego
  `fit_*`; no hay una segunda implementación del ajuste.

### 2. Del ajuste a los parámetros

- `PartitionFit.to_params(*, water_to_underflow_frac)` devuelve `PlittCurveParams` o
  `WhitenParams` con un mapeo explícito:
  - Plitt: `d50c_um`, `m = sharpness`, `fines_bypass_frac = bypass_frac` (siempre
    explícito, nunca `None`, porque el *bypass* ajustado no es necesariamente `Rf`) y
    `coarse_bypass_frac = 0` (no se ajusta *bypass* de gruesos);
  - Whiten: `alpha = sharpness`, `beta = beta`, `fines_bypass_frac = bypass_frac`
    (forma JK 211).
  `water_to_underflow_frac` fuera de [0, 1] es `ValueError`.
- `StreamPartitionFit.to_params(*, water_to_underflow_frac=None)` toma `Rf` del
  resumen de las corrientes, con reemplazo explícito; si la alimentación no trae agua y
  no se da el valor, `ValueError` que nombra `water_to_underflow_frac`.
- `PartitionFit.from_dict` completa la ida y vuelta JSON de los ajustes.

### 3. `dilution_ratio=` en los constructores de `Stream` (modifica 007, sección 2)

`Stream.from_retained` y `Stream.from_passing` aceptan **exactamente uno** de
`water_m3h`, `solids_pct` o `dilution_ratio` (≥ 0; `W = D * S` con agua a 1 t/m³,
WILLS2006 Ecs. 3.6–3.11, la misma fuente que `core.pulp.dilution_ratio`). El mensaje
de error nombra las tres opciones. La razón de dilución como medición del balance queda
para H4b.

### 4. `Unit.run(feed, *, warn=True)` (añadido a 012, sección 3)

Opción solo por nombre, como permite el registro 012. Con `warn=False` no se emite
`ModelRangeWarning`; el resultado, su informe de validez y la comprobación de
conservación son los mismos. `warn` que no sea booleano es `ValueError`. La comparación
del balance con un modelo (H4a) llama siempre `run(..., warn=False)` y devuelve el
informe del equipo.

### 5. Lo que no entra

Valores por defecto de geometría "típica" para el ciclón de Plitt: hace falta una fuente
F1/F2 con esas proporciones, que hoy no está registrada. Queda en el pendiente de H2b.

## Consecuencias

- Las funciones nuevas viven en las fichas `classification.partition.plitt` y
  `classification.partition.whiten` (sección "Stream-level helpers"); no cambian su
  nivel de madurez: son definiciones y envoltorios sobre código en N1/N2.
- El balance de H4a (`node_partition`, `fit_node_partition`, `compare_unit`) usa estas
  funciones, de modo que el camino simulado y el reconciliado comparten tipos y nombres.
- Los registros 007 y 012 siguen vigentes; este registro solo amplía las dos secciones
  citadas.
