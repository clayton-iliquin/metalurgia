# 018 — Servidor MCP: subpaquete opcional `metalurgia.mcp`

- Estado: aceptada (decisión del responsable, 2026-11-17)
- Fecha: 2026-11-17
- Decisión de ROADMAP: D6 (cierra la decisión abierta; la propuesta era un paquete
  separado `metalurgia-mcp`)

## Contexto

La capa agéntica (H6) necesita que un agente de IA llame a la librería sin escribir
Python. El protocolo MCP (Model Context Protocol) lo permite con herramientas que reciben
y devuelven JSON. ROADMAP dejaba abierta la decisión D6: un paquete separado
(`metalurgia-mcp`) para no cargar dependencias en la librería, o un extra.

Con H4a-MVP completado, el balance de muestreos ya tiene entrada y salida JSON
(`Survey.from_dict`, `ReconciliationResult.to_dict`) y plantilla Excel/CSV con errores que
nombran la hoja y la celda: es el primer caso útil para un agente. Un paquete separado
obliga a versionar dos distribuciones que cambian juntas; el costo de dependencias se
evita igual con un extra.

## Decisión

1. El servidor vive en este repositorio como subpaquete opcional `metalurgia.mcp`, con el
   extra `metalurgia[mcp]`: el SDK oficial `mcp` de Python (versión 2.x, `>=2.3,<3`) y
   openpyxl, para leer la plantilla `.xlsx`.
2. Transporte stdio con `MCPServer` del SDK (en la versión 2.x, `FastMCP` pasó a llamarse
   `MCPServer`). Script de consola `metalurgia-mcp`; también `python -m metalurgia.mcp`.
3. El núcleo de la librería nunca importa `mcp`. Las funciones de las herramientas están
   en `metalurgia.mcp.tools` y no usan el SDK; `metalurgia.mcp.server` lo importa solo al
   construir el servidor. Una prueba lo verifica en un intérprete nuevo.
4. Primera entrega (MCP-1), exactamente tres herramientas, JSON de entrada y de salida:
   - `reconcile_survey(survey | path, alpha=0.05, bounds=True, include_covariance=False)`:
     devuelve `ReconciliationResult.to_dict(...)`, sin covarianza por defecto (crece con
     el cuadrado del número de variables).
   - `analyze_survey(survey | path)`: grados de libertad, observabilidad y redundancia,
     para revisar un plan de muestreo antes de muestrear.
   - `survey_format()`: resumen del esquema JSON y de la plantilla, para que el agente
     arme un muestreo.
   `survey` es el JSON del muestreo; `path`, un libro `.xlsx`, un directorio de CSV o un
   archivo `.json`. Se da uno de los dos, nunca ambos.
5. Las descripciones de las herramientas dicen las unidades, que toda medición necesita
   su desviación estándar, y qué significan `validity.ok = false` (hay problemas que leer,
   no un fallo de la llamada) y `poorly_determined`.
6. Un `ValueError` de la librería (y un `ConvergenceError` del solver) se devuelve como
   error de herramienta con el mensaje de la librería: la ruta del campo, o el archivo,
   fila y columna, o la hoja y celda.

## Consecuencias

- `pip install "metalurgia[mcp]"` instala el servidor; sin el extra, la librería no cambia
  y `build_server()` falla con un mensaje que nombra el extra.
- La primera tarea de CI instala el extra y corre la prueba de ida y vuelta por stdio con
  el cliente del SDK; la tarea mínima la omite.
- Quedan para MCP-2: la skill para Claude Code, las herramientas de comparación con
  modelos y de ajuste, y el balance de dos productos. MCP-2 entregó la skill, el
  catálogo y el ajuste (registro 022); la comparación y los dos productos pasan a MCP-3.
- Un cambio de versión mayor del SDK se revisa contra su código instalado antes de
  subir el límite `<3`.
