# 009 — Tablas publicadas como referencia de modelos de definición

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D9 (nueva, H1)

## Contexto

ROADMAP 5 exige para N1 reproducir "al menos un ejemplo resuelto de una fuente F1/F2".
Algunos modelos son definiciones sin cálculo intermedio: factores de conversión de
unidades (`conversions.units`) y series de mallas (`core.size_series`). Para ellos la
fuente publicada no trae ejemplos resueltos sino tablas: NIST SP 811 (apéndice B.8) da
los factores de conversión, y Napier-Munn et al. (1996, Tabla A3.1, p. 378) da las
equivalencias entre aberturas ISO/ASTM y mallas Tyler.

## Decisión

- Para un **modelo de definición**, reproducir una tabla publicada verificada (F1/F2), a
  la precisión impresa, cuenta como el ejemplo resuelto que exige N1.
- Se aplica a `conversions.units` (NIST811, apéndice B.8) y a `core.size_series`
  (NAPIER1996, Tabla A3.1, con la tolerancia que explica la ficha).
- No se aplica a modelos con cálculo propio (pulpa, interpolación, ajustes, operaciones
  de corriente): para ellos sigue haciendo falta un ejemplo resuelto.
- Los requisitos de N2 (oráculo) no cambian.

## Consecuencias

- `conversions.units` y `core.size_series` pasan a N1 con su tabla de referencia. Con
  los casos de oráculo agregados después (seis y tres, con casos en el borde del rango)
  llegan a N2.
- ROADMAP 5 remite a este registro.
