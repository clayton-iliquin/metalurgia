# 020 — Verificación y exactitud esperada, dos ejes separados

- Estado: aceptada (aprobada por el responsable, 2026-11-18)
- Fecha: 2026-11-18
- Hito: CAT-2 (segunda iteración del hito de catálogo)

## Contexto

Los niveles N0 a N3 (ROADMAP 5) mezclaban dos preguntas distintas:

- **Verificación**: ¿el código reproduce la ecuación publicada, sus ejemplos resueltos
  o un oráculo numérico? Es lo que miden N0, N1 y N2.
- **Exactitud**: ¿qué tan lejos está el modelo del comportamiento real de una planta o de
  un ensayo? Es lo que pretendía N3 ("validado con datos de planta").

Un modelo puede estar perfectamente verificado (N2) y, aun así, predecir con errores
grandes fuera de las condiciones en que se ajustó; y un modelo N0 puede tener errores
publicados frente a datos medidos. Un solo número no puede decir ambas cosas, y un
agente que lee el catálogo necesita las dos por separado.

## Decisión

1. **Eje de verificación.** Se conservan N0, N1 y N2 con el mismo significado que
   antes; la documentación los llama "nivel de verificación". N3 sale de este eje. El
   campo de `ModelInfo` y de las fichas se sigue llamando `maturity` por compatibilidad
   (su significado no cambia); `MATURITY_LEVELS` queda en `("N0", "N1", "N2")`.
2. **Eje de exactitud.** `ModelInfo` gana `expected_accuracy`: una lista de
   `AccuracyStatement`, cada una con `kind`, `metric` (qué se comparó y cómo), `value`
   (el valor tal como lo informa la fuente, por ejemplo "under 15 %"), `conditions`
   (datos, equipo, alimentación y calibración), `source` (clave de
   `docs/references.md`) y `locator` (página, tabla o figura).
3. **Solo errores publicados, nunca estimados.** Una declaración `literature` copia un
   error informado por una fuente ya registrada y verificada, con su página. Si ninguna
   fuente informa un error, la lista queda vacía; la librería no estima ni inventa
   exactitudes. La fuente de una declaración `literature` debe estar en `sources`.
4. **La validación con planta es otra declaración.** La antigua idea de N3 pasa a ser el
   tipo `plant` de la misma lista (fuente: el conjunto de datos de planta). Ningún
   modelo la tiene todavía.
5. **Dónde se expone.** En el JSON del catálogo (`catalog.to_dict()`,
   `schema_version` 2), en las fichas (clave `expected_accuracy` del encabezado, con las
   claves de las fuentes, y una sección "Expected accuracy" con una tabla de las
   declaraciones o "None reported") y en la prueba de concordancia entre catálogo y
   fichas, que compara fila por fila. La sección "Validation" de las fichas pasa a
   llamarse "Verification". Las herramientas MCP no cambian ahora; MCP-2 leerá el
   catálogo.

## Consecuencias

- Única entrada con exactitud en CAT-2: `classification.hydrocyclone.plitt`, con dos
  declaraciones de ZHAO2023 (p. 8, sección 4 y Fig. 7): errores relativos menores de
  15 % para la caída de presión, el `d50c` y la nitidez `m`, y principalmente dentro de
  ±30 % para el reparto de flujo `S`, en sus ensayos de laboratorio con la muestra F1 y
  los factores de calibración de Flintoff ajustados con una corrida base. Las demás 15
  entradas quedan vacías: ninguna fuente registrada informa su error frente a datos
  medidos.
- El nivel de verificación del ciclón de Plitt sigue en N0: tener errores publicados no
  sube la verificación, y verificar no dice nada de la exactitud.
- La promesa de la librería no cambia: fiel a la fuente publicada y verificada; ningún
  modelo tiene validación con planta.
- Un JSON del catálogo o de `ModelInfo` sin `expected_accuracy` se sigue leyendo (lista
  vacía); uno con `maturity` "N3" ya no se acepta.
