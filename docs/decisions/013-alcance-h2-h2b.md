# 013 — Alcance de H2 y nuevo hito H2b

- Estado: aceptada (decisión del responsable, 2026-10-30); su salida de H2 la
  reemplaza el registro [014](014-salida-h2-cimm.md)
- Fecha: 2026-10-30
- Decisión de ROADMAP: D13 (nueva, H2)

## Contexto

El responsable cambió las prioridades durante H2: quiere pronto un producto mínimo para
balancear sus muestreos de planta y comparar el balance con los modelos. Para eso hacen
falta la interfaz de equipos, las curvas de partición, su ajuste a una partición medida
o reconciliada y un modelo de ciclón. No hace falta todavía el segundo modelo de ciclón
ni el oráculo de JKSimMet, cuyas corridas hace el responsable (el programa necesita su
llave de licencia) y para las que hoy no tiene tiempo.

## Decisión

- **H2** queda con: el arreglo de `conftest` para la capa `docs`, la interfaz `Unit`
  (registro 012), la curva de Whiten (JK 210/211), la curva de Plitt / Rosin-Rammler con
  *bypass*, un **ajuste mínimo** de los parámetros de ambas curvas a una partición medida
  o reconciliada (alimentación, descarga y rebose por clase de tamaño), el hidrociclón de
  Plitt con el oráculo Moly-Cop `CycloSim_Single`, la revalidación de
  `core.stream.split` y las referencias de libros.
- El ajuste es mínimo y vive en el módulo de las curvas: mínimos cuadrados sobre la
  partición, con los resultados publicados de Napier-Munn (2014, Ej. 6.9–6.11 y 6.14)
  como referencia. La infraestructura general de ajuste (intervalos de confianza,
  ponderación, varios modelos) sigue en H4b.
- **H2b** (nuevo hito) recibe el hidrociclón de Nageswararao (JK 200/201), el
  procedimiento de oráculo de JKSimMet (`docs/dev/oraculo-jksimmet.md`), las hojas de
  casos para el responsable y los casos JKSimMet de la curva de Whiten.
- Nueva salida de H2: **ciclón de Plitt en N2**, y las curvas de Whiten y de Plitt en el
  nivel que permitan sus fuentes y oráculos, declarado con honestidad en cada ficha. La
  salida de H2b es: ciclón de Nageswararao y curva de Whiten en N2.

## Consecuencias

- ROADMAP 8 separa H2 y H2b y la tabla de estado tiene una fila para H2b.
- La curva de Whiten no puede pasar de N1 en H2: su oráculo es JKSimMet.
- Si el ciclón de Plitt no alcanza N2 con las fuentes y el oráculo disponibles, su ficha
  lo dice y el informe de cierre de H2 lo señala al responsable; no se relaja el
  requisito de N2 para cumplir la salida.
