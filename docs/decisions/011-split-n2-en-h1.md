# 011 — `core.stream.split` llega a N2 dentro de H1

- Estado: aceptada
- Fecha: 2026-10-28
- Decisión de ROADMAP: D11 (reemplaza a D10)

## Contexto

El registro [010](010-split-n0-en-h1.md) dejó constancia de que el responsable aceptó
cerrar H1 con `core.stream.split` en N0, porque no se había encontrado un ejemplo
publicado que no fuera circular. Después se verificó Wills & Finch (2016, 8.ª ed.):

- Tabla 11.5 (p. 262): una curva de partición publicada (Ep 0,07, densidad de corte 2,75)
  aplicada clase por clase a una alimentación de estaño con leyes de Sn. Los productos
  son una predicción a partir de la curva, no un cálculo hacia atrás desde productos
  medidos.
- Tabla 11.1 (pp. 254–255): corte ideal en 2,75 sobre la misma alimentación.
- Ejemplo 8.1 (p. 182): harnero con eficiencia dada. Es solo una comprobación de
  consistencia: la partición (0,70) sale de los mismos datos que la respuesta impresa.

`split_by_partition` reproduce los tres (`tests/core/test_stream.py`); la referencia
independiente es la Tabla 11.5. Con los tres casos de oráculo `MC3-Splitter-*` (uno en
el borde), el modelo cumple N1 y N2.

## Decisión

- `core.stream.split` pasa a **N2** dentro de H1. La excepción del registro 010 ya no
  hace falta y la salida de H1 vuelve a ser "núcleo en N2 donde hay oráculo".
- Se mantiene una tarea liviana en H2: revalidar `split_by_partition` junto con los
  modelos de curva de partición de hidrociclones. Se elimina el criterio de entrada de
  H2, porque ya se cumple.
- Las clases de los ejemplos de Wills (Tablas 11.1 y 11.5) son fracciones de densidad;
  la prueba las asigna a clases de tamaño de relleno, porque la aritmética por clase no
  depende del significado de las clases. Un concepto de corriente por clases de densidad
  queda anotado para H5 (medio denso), sin construirse ahora.

## Consecuencias

- El registro 010 queda reemplazado por este.
- Todos los modelos de H1 con oráculo están en N2.
