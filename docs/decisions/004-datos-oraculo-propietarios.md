# 004 — Datos de oráculo de software propietario

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D4

## Contexto

Los tests de oráculo (ROADMAP 6.1, 6.3) comparan la librería con casos ejecutados en
software comercial: JKSimMet 6.2, Moly-Cop Tools 3.0 y ModSim 3.6. Los casos guardan solo
números de entrada y de salida. Nunca guardan código, fórmulas de celdas ni texto de
manuales (ROADMAP 4.2). El repositorio podría hacerse público más adelante.

## Decisión

- Los casos de oráculo viven en `tests/data/oracle/<herramienta>/*.json`, dentro del
  repositorio.
- No se distribuyen: el wheel solo incluye el paquete `metalurgia`
  (`[tool.setuptools.packages.find]`) y el sdist excluye `tests/`, `tools/`, `docs/` y
  `examples/` (`MANIFEST.in`). Se verifica construyendo los dos artefactos y listando su
  contenido.
- Las planillas y los archivos de proyecto de origen nunca se copian al repositorio. La
  herramienta de extracción recibe su ruta como argumento.
- Antes de hacer público el repositorio, se revisan los datos de oráculo (licencias de cada
  herramienta, si los números pueden publicarse) y se decide si se mantienen, se mueven a
  un repositorio privado o se reemplazan.

## Consecuencias

- Los tests de oráculo solo corren desde el repositorio, no desde el paquete instalado.
- La herramienta de extracción (`tools/oracle/extract_molycop.py`) lee solo valores
  numéricos de las celdas indicadas en el spec. Una celda con texto o sin valor cacheado
  detiene la extracción.
- La revisión previa a la publicación del repositorio está en el
  [registro 025](025-lanzamiento-alfa.md): los casos de Moly-Cop se publican tal cual.
