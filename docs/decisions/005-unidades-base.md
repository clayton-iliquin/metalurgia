# 005 — Unidades base

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D5

## Contexto

Los programas de referencia y la literatura mezclan unidades: tamaños en µm o mm,
dimensiones de equipo en m, cm o pulgadas, presiones en kPa o psi. Si las unidades fueran
implícitas, un error de factor 1000 podría pasar inadvertido, sobre todo cuando quien
llama es un agente.

## Decisión

Una sola unidad por magnitud, declarada en el sufijo del nombre (tabla de ROADMAP 3.1):

- Tamaño de partícula en **µm** (`_um`): `p80_um`, `d50c_um`, mallas de `SizeSeries`.
- Dimensiones de equipo en **m** (`_m`): `diameter_m`, `apex_m`, `vortex_m`.
- El resto, según la tabla 3.1: t/h (`_tph`), m³/h (`_m3h`), t/m³ (`_tm3`), kW (`_kw`),
  kWh/t (`_kwht`), kPa (`_kpa`), fracciones 0–1 (`_frac`) y porcentajes 0–100 (`_pct`).
- Las conversiones desde otras unidades (pulgadas, psi, mallas Tyler) son funciones
  explícitas en `metalurgia.conversions`. La librería nunca convierte unidades de forma
  implícita, tampoco las leyes.

## Consecuencias

- Todo argumento o atributo nuevo con dimensión lleva su sufijo de unidad.
- Los nombres de v0.1 sin sufijo (`specific_gravity`, `percent_solids`, `diameter`…) se
  mantienen hasta su portado. Al portarlos se renombran según esta convención.
- Los casos de oráculo nombran sus entradas y salidas con los mismos sufijos.
