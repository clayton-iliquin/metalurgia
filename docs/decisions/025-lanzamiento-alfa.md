# 025 — Lanzamiento de una alfa pública (0.2.0a1)

- Estado: aceptada (responsable, 2026-11-27)
- Fecha: 2026-11-27
- Decisión de ROADMAP: D24
- Modifica el registro [023](023-contrato-api-y-v01.md) (punto 1, solo la parte de la
  skill) y cierra la revisión pendiente del registro [004](004-datos-oraculo-propietarios.md)

## Contexto

La V0 (versión 0.2.0) necesita todavía P2 (Bond y potencia), P3 (cinética de flotación) y
la iteración de renombres. Las tareas 1 a 5 de la V0 (propiedades de pulpa y P80, balance
de 2 a 4 productos, reconciliación de un muestreo, carga circulante y curva de partición
de un ciclón) ya se pueden resolver con modelos del catálogo. El responsable quiere que
metalurgistas que no conocen el proyecto la prueben ahora, con una campaña en español y en
inglés, y que sus comentarios guíen lo que sigue.

Publicar el repositorio exigía antes la revisión de los datos de oráculo que dejó pendiente
el registro 004. El registro 023 dejaba el servidor MCP y la skill como en MCP-2 hasta
completar P1 a P3; para la demostración con un agente hace falta una skill que use la API
Python actual.

## Decisión

1. **Alfa pública `0.2.0a1`.** El repositorio se publica en
   `github.com/clayton-iliquin/metalurgia` y la alfa se instala desde su etiqueta:
   `pip install "metalurgia @ git+https://github.com/clayton-iliquin/metalurgia@v0.2.0a1"`.
   PyPI queda para más adelante (no antes de 0.2.0; sin fecha decidida).
2. **Datos de oráculo** (cierra la revisión pendiente del registro 004): los casos de
   Moly-Cop en `tests/data/oracle/molycop/` se publican tal cual. Guardan solo números de
   entrada y de salida y los metadatos de herramienta, hoja y celda; no hay fórmulas de
   celda, planillas, texto de manuales ni código de ninguna herramienta. No hay datos de
   JKSimMet ni de ModSim.
3. **Ramas y etiquetas.** `main` es la rama publicada y estable; el trabajo sigue en `v2`,
   y `main` avanza (solo avance rápido desde `v2`) cuando una iteración cierra con la CI en
   verde. Las alfas se etiquetan `v0.2.0aN` en puntos de control; `v0.2.0` es la V0.
4. **Camino del agente.** El agente usa la API Python guiada por la skill y descubre los
   modelos en `metalurgia.catalog`. El servidor MCP queda opcional y congelado como en
   MCP-2. Esto cambia el punto 1 del registro 023 solo para la skill: deja de estar
   congelada y se reescribe para la API Python en la iteración A. Lo demás del registro
   023 sigue: las funciones v0.1 no entran a la skill ni al servidor MCP.
5. **Comentarios de los probadores** en GitHub Issues, con una plantilla que pide la
   versión y los ids de modelo usados. La demostración del agente (video) es una segunda
   publicación, después de A.
6. **Qué muestran la demostración y el aviso de alfa.** El camino Excel → partición se
   presenta como una cadena de modelos con el nivel de cada eslabón, tomado del catálogo:
   `balance.reconcile.wls` N2, `balance.compare` N0 (el eslabón más débil) y
   `classification.partition.plitt` N2 (o `classification.partition.whiten` N1). El
   resultado vale lo que su eslabón más débil. Se usa `classification.partition.plitt`, no
   `classification.hydrocyclone.plitt` (N0). Una exactitud esperada vacía se muestra como
   "none reported" (ninguna informada), nunca como error cero. `balance.n_product` se
   muestra como N1, sin advertencia adicional en el aviso; su ficha conserva el alcance de
   la verificación. Subir `balance.compare` a N1 es un candidato para después de la alfa.

   Nota (2026-11-27): desde L3 la demostración es el muestreo de ciclón de NAPIER1996
   (tablas 5.4 a 5.6), elegido por el responsable el 2026-11-27, y no el camino Excel →
   partición; imprime su propia cadena desde el catálogo: `balance.reconcile.wls` N2 y
   `balance.error_model.napier1996_sizing` N1, el eslabón más débil. La cadena de arriba
   sigue en el aviso de alfa de los README.
7. **Orden de trabajo:** L1 (documentación y limpieza), L2 (cuadernos de demostración y
   versión `0.2.0a1`), publicación del repositorio y etiqueta `v0.2.0a1`, A (skill para la
   API Python), P2, P3, renombres, 0.2.0, MCP-3, H3.
8. **H2b**, cuando se retome: el ciclón de Nageswararao en N1 con los ejemplos resueltos de
   Napier-Munn et al. (1996); N2 con JKSimMet después. Pedir datos de planta a los
   probadores es una idea para más adelante, sin compromiso.

## Consecuencias

- Los README y las guías de inicio instalan desde la etiqueta y explican que PyPI viene
  después. Los README abren con un aviso de alfa: qué se puede probar, qué viene, la
  cadena de modelos y cómo informar.
- Una alfa puede cambiar la API antes de 0.2.0 (la iteración de renombres): quien prueba
  instala una etiqueta fija y la nombra al informar.
- Los datos de oráculo de Moly-Cop siguen fuera del wheel y del sdist (registro 004).
- La skill puede cambiar antes de P2 a P3; el servidor MCP no. MCP-3 va después de la
  etiqueta 0.2.0.
