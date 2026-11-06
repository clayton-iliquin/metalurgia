# 017 — Plantilla de muestreo: CSV, JSON y Excel opcional (`metalurgia[excel]`)

- Estado: aceptada (decisión del responsable, 2026-10-31)
- Fecha: 2026-11-05
- Decisión de ROADMAP: D17 (nueva, H4a)

## Contexto

El balance de H4a recibe un `Survey` en JSON (registro 015). El responsable llenará sus
muestreos de planta en una planilla, no escribiendo JSON. El CSV es portable, pero Excel
en configuración regional española exporta CSV con `;` entre columnas y coma decimal,
lo que confunde a un lector estricto. Leer `.xlsx` directamente evita el problema, pero
agrega una dependencia (`openpyxl`).

## Decisión

- Una sola plantilla con siete tablas (`survey`, `streams`, `nodes`, `elements`,
  `measured`, `sd`, `error_model`; las tres últimas opcionales salvo `measured`), en
  formato ancho como se imprimen los muestreos: una fila por magnitud (y por malla) y
  una columna por corriente. El formato está en el docstring de
  `metalurgia.balance.template` y en las guías.
- `read_survey_csv(directorio)`: una tabla por archivo `<tabla>.csv`, `,` entre
  columnas y `.` decimal; un archivo con `;` o un número con coma decimal se rechaza con
  un mensaje que lo dice. Solo biblioteca estándar.
- `read_survey_xlsx(ruta)`: una tabla por hoja, en el extra opcional
  `metalurgia[excel]` (`openpyxl`, importado de forma diferida como pandas en el
  registro 001). Sin el extra, `ImportError` que nombra `pip install
  "metalurgia[excel]"` y la alternativa CSV. Solo lectura: la librería no escribe
  planillas.
- Los dos lectores arman el mismo diccionario JSON y llaman a `Survey.from_dict`; un
  error de validación se reubica en la celda de origen: **archivo, fila y columna** en
  CSV, **hoja y celda** en Excel (por ejemplo
  `sheet 'measured', cell D3: streams[0].solids_pct must be in [0, 100], got 120`).
- Nada de lo que el usuario escribe cambia en silencio (revisión de H4a): toda celda de
  `sd` debe corresponder a una fila de `measured` (magnitud y tamaño) y a una medición no
  vacía; una celda de Excel con formato de porcentaje (62,1 % se guarda como 0,621) o una
  fórmula sin valor guardado se rechazan nombrando la celda; un CSV que no es UTF-8 se
  rechaza con la indicación "guardar como CSV UTF-8" (sin probar otra codificación).
  TRUE/FALSE también se aceptan como VERDADERO/FALSO (Excel en español).
- Se entrega un ejemplo lleno con números sintéticos en
  `examples/surveys/cyclone_survey/` (CSV), `examples/surveys/cyclone_survey.xlsx` y su
  gemelo `examples/surveys/cyclone_survey.json`. Una prueba verifica que los tres dan el
  mismo `Survey`.

## Consecuencias

- `openpyxl` sigue en el extra `dev` (herramientas de oráculo y pruebas de la
  plantilla) y ahora también en `metalurgia[excel]`; el paquete base no lo importa.
- Agregar una columna o una magnitud a la plantilla exige cambiar este registro, el
  lector y el ejemplo.
- Un escritor de plantillas (de `Survey` a `.xlsx`) queda fuera del MVP.
