# 022 — MCP-2: herramientas de catálogo y de ajuste, y skill para Claude Code

- Estado: aceptada (plan aprobado por el responsable, 2026-11-18); MCP-2 completado el
  2026-11-20
- Fecha: 2026-11-20
- Hito: MCP-2 (adelanto de H6); amplía el registro 018

## Contexto

El servidor MCP (registro 018) solo balanceaba muestreos. Con el catálogo de modelos
(registros 019 y 020) un agente ya puede saber qué modelo usa, su nivel de verificación y
su exactitud esperada, pero no por MCP. El ajuste de curvas de partición a un nodo
balanceado (`balance.fit_node_partition`) tampoco estaba expuesto. Faltaba además una
guía para el agente: cuándo usar las herramientas y qué no debe hacer.

## Decisión

1. Tres herramientas nuevas en `metalurgia.mcp.tools` (funciones simples, sin el SDK),
   registradas en `metalurgia.mcp.server` como de solo lectura, idempotentes y de mundo
   cerrado, igual que las de MCP-1:
   - `list_models(family=None)`: las entradas del catálogo con `model_id`, nombre,
     familia, nivel de verificación, número de declaraciones de exactitud, fuentes y
     ficha.
   - `get_model(model_id)`: la entrada completa (rangos de validez, exactitud esperada,
     fuentes, `api`, ficha). Un id desconocido es un error que lista los válidos.
   - `fit_cyclone_partition(survey | path, node, product, model="plitt", bypass_frac=None)`:
     reconcilia el muestreo con los valores por defecto de `reconcile` y ajusta la curva
     con `fit_node_partition` (no lineal; `beta` 0 en Whiten). Devuelve el ajuste (con
     sus desviaciones y `at_bound`), los parámetros de `to_params()` (o `null` con una
     nota si la alimentación no lleva agua), el `SplitSummary` del nodo, las entradas
     del catálogo usadas (la curva, `balance.compare` y `balance.reconcile.wls`, porque
     la herramienta reconcilia antes de ajustar), la prueba global, las claves no
     observables y la validez de la reconciliación, y `warnings`: un aviso breve cuando
     `product` parece la salida fina (la partición media de la mitad gruesa de las clases
     queda bajo la de la mitad fina) y una nota cuando d50c queda bajo los tamaños
     medidos, porque entonces es extrapolado.
2. En las salidas MCP el campo `maturity` se llama `verification_level`, el nombre que
   ven los usuarios (registro 020); en la librería y en el JSON del catálogo no cambia.
3. Las descripciones dicen cuándo usar cada herramienta y cómo leer el nivel de
   verificación frente a la exactitud esperada: una lista vacía significa que ninguna
   fuente informa un error, no que el error sea cero, y ningún modelo está validado con
   datos de planta. Los valores no finitos salen como `null`.
4. Errores como en MCP-1: el `ValueError` de la librería (nodo desconocido, producto que
   no es salida del nodo, corrientes sin granulometría, modelo o bypass inválidos) es un
   error de herramienta con su mensaje.
5. La skill para Claude Code está en `skills/metalurgia/SKILL.md` (en inglés, con
   vocabulario de activación en español). Fija reglas para el agente: calcular solo con
   las herramientas, citar `model_id`, nivel de verificación y exactitud esperada, pedir
   la desviación estándar en vez de inventarla, pasar rutas absolutas, explicar los
   problemas de validez y no afirmar validación en planta. No entra al paquete: el
   usuario la copia a su carpeta de skills. Una prueba de la capa `docs` comprueba que
   nombra todas las herramientas y las reglas.

## Consecuencias

- El servidor tiene seis herramientas. Se registra en el ámbito de usuario
  (`claude mcp add --scope user`), como la skill, que cubre todos los proyectos; uno ya
  registrado (con una versión anterior o en el ámbito local) se quita y se agrega de
  nuevo. Las skills se recargan en vivo (o con `/reload-skills`); solo el servidor MCP
  necesita una sesión nueva.
- Pasan a MCP-3: la comparación de un equipo con el muestreo (`compare_unit`) y las
  herramientas de balance de dos productos.
- Si cambia el catálogo (entradas, niveles o exactitud), las herramientas lo reflejan
  sin cambios de código.
