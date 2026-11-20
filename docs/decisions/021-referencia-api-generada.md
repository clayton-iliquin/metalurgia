# 021 — Referencia de API generada desde los docstrings

- Estado: aceptada (plan aprobado por el responsable, 2026-11-18)
- Fecha: 2026-11-18
- Hito: CAT-3 (tercera y última iteración del hito de catálogo)

## Contexto

La referencia de API estaba escrita a mano dos veces, en `docs/en/api-reference.md` y
`docs/es/api-reference.md` (más de 1100 líneas cada una). Repetía lo que ya dicen los
docstrings, las dos versiones se separaban con cada cambio y ninguna prueba detectaba que
una firma o un argumento hubiera cambiado. Tampoco mostraba el catálogo de modelos
(registros 019 y 020): qué modelo cubre cada función, su nivel de verificación y su
exactitud esperada.

## Decisión

1. **Una sola referencia, generada.** `tools/gen_api_reference.py` escribe
   `docs/api-reference.md` solo a partir del código, con la biblioteca estándar
   (`inspect`, `importlib`), sin un marco de documentación nuevo. Recorre el `__all__` de
   los módulos públicos (`core`, `units`, `units.classification`, `balance`,
   `conversions`, `catalog`, `errors`, `mcp.tools`) y, aparte, las funciones de la v0.1
   exportadas en `metalurgia` con sus tipos de resultado.
2. **Contenido de cada entrada.** Firma; resumen, argumentos, retorno, excepciones y
   referencias del docstring (estilo Google); propiedades y métodos de las clases; para
   las constantes, su valor y el comentario `#:` que las documenta. Si el nombre está en
   el catálogo: el `model_id` con enlace a la ficha, el nivel de verificación y el número
   de declaraciones de exactitud esperada; si no, si es infraestructura, contenedor de la
   corriente o v0.1 sin catalogar. Al inicio, una tabla con todas las entradas del
   catálogo. Las secciones `Examples:` de los docstrings no se copian: corren como
   doctests de los módulos.
3. **Solo en inglés.** La referencia sale de los docstrings, que están en inglés
   (registro 002). Las guías de usuario (`docs/en/`, `docs/es/`) siguen siendo
   bilingües y enlazan a la referencia.
4. **Determinista y probada.** La salida no depende de la máquina, de la versión de
   Python ni del orden de importación: las anotaciones se copian tal como están escritas
   (el generador falla ante una anotación que no sea texto o una clase simple) y los
   submódulos de la v0.1 se importan todos antes de recorrerlos. Una prueba de la capa
   `docs` falla si el archivo guardado difiere del generado y dice qué comando lo
   regenera (`python tools/gen_api_reference.py`; `--check` solo compara). El generador
   también falla si una sección `Args`, `Attributes` o `Raises` tiene una línea que no es
   un elemento `nombre: texto`, una línea con menos sangría que su primer elemento o
   ningún elemento (elementos escritos en la columna 0), o si un parámetro de la firma
   falta en la tabla `Args`;
   `a, b: texto` documenta varios nombres en una fila y el texto que sigue a una sección
   se muestra como párrafo aparte.
5. **Qué pasa con el contenido de las páginas escritas a mano.** Lo que solo estaba en
   ellas pasa a los docstrings (tipos de problema del balance, límite de 100 % de
   `Rmax`, orden de los puntos de `GranulometricCurve`) o a las dos guías (serie Tyler y
   ajustes de Rosin-Rammler, energía de Bond, cinética de flotación y curva
   granulométrica, como ejemplos que corren como doctests). La versión en español de la
   referencia no se conserva (punto 3), y la observación de que el modelo de Klimpel
   suele ajustar mejor los datos de laboratorio se elimina porque no tenía fuente.

## Consecuencias

- Se borran `docs/en/api-reference.md` y `docs/es/api-reference.md`; los enlaces del
  README, las guías, `CONTRIBUTING.md`, las convenciones y el notebook de la v0.1 apuntan
  a `docs/api-reference.md`.
- Cambiar una firma o un docstring público exige regenerar la referencia en el mismo
  cambio; la prueba lo recuerda. El paso 7 de cada iteración (ROADMAP 7) pide docstrings
  completos en lugar de una referencia escrita a mano.
- Un agente o una persona ven en un solo lugar la API y su relación con el catálogo; MCP-2
  leerá el catálogo directamente, no esta página.
- Con CAT-3 se cierra el hito de catálogo; sigue MCP-2.
