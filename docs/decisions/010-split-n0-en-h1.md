# 010 — `core.stream.split` cierra H1 en N0

- Estado: reemplazada por [011](011-split-n2-en-h1.md) (fue aceptada por el responsable;
  después se encontró un ejemplo publicado y `core.stream.split` llegó a N2 en H1)
- Fecha: 2026-10-28
- Decisión de ROADMAP: D10 (nueva, H1)

## Contexto

La salida de H1 pide el núcleo en N2 donde hay oráculo. `core.stream.split` cumple el
requisito de oráculo de N2 (`MC3-Splitter-001` a `-003`, uno en el borde del rango),
pero ninguna fuente verificada tiene un ejemplo resuelto de división por fracción o por
curva de partición. La Tabla 5.5 de Napier-Munn et al. (1996) se evaluó y se descartó:
el rebose que predice la partición derivada de la alimentación y la descarga es
`(F fᵢ − U uᵢ)/O`, de modo que solo comprobaría que los datos balanceados del libro
cierran por clase (ficha `core.stream.split`).

## Decisión

- `core.stream.split` cierra H1 en **N0**. Es la única excepción aceptada a la salida
  de H1.
- Se revalida en H2 con ejemplos publicados de curvas de partición de hidrociclones:
  la construcción de la curva a partir de los productos de Wills & Napier-Munn (2006,
  cap. 9, Tabla 9.1, pp. 214–216) y el Ejemplo 4.5 de King (2001, curva corregida con
  cortocircuito). Las ecuaciones de eficiencia de Napier-Munn et al. (1996, cap. 12) no
  traen números resueltos y sirven solo como fuente de las curvas. Queda como tarea y
  criterio de entrada de H2 en ROADMAP 8.

## Consecuencias

- H1 puede cerrarse con `core.stream.split` en N0.
- H2 no da por validado el núcleo de clasificación hasta llevar `core.stream.split` a N1
  como mínimo.
