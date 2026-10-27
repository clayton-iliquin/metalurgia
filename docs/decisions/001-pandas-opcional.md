# 001 — pandas como dependencia opcional

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D1

## Contexto

En v0.1 `pandas` era una dependencia obligatoria: `metalurgia/_types.py` y
`metalurgia/granulometry/curve.py` lo importaban al cargar el paquete. Sin embargo, ningún
cálculo lo usa. Solo lo usan los métodos de exportación `to_dataframe()` (siete clases de
resultado y `GranulometricCurve`) y `StreamBalance.to_series()`.

La v2 apunta a ser la capa de cálculo de un agente: las entradas y salidas son JSON
(ROADMAP 3.5) y conviene que la instalación base sea liviana (`numpy`, `scipy`).

## Decisión

- `pandas` pasa al extra `metalurgia[pandas]` y sirve solo para exportar a DataFrame.
- Se importa de forma diferida con `metalurgia._optional.import_pandas()`, en la primera
  llamada a `to_dataframe()` o `to_series()`. Si no está instalado, se levanta `ImportError`
  con un mensaje que indica `pip install "metalurgia[pandas]"`.
- Las anotaciones de tipo (`-> pd.DataFrame`) se mantienen; `pandas` se importa allí solo
  bajo `TYPE_CHECKING`.
- La API v0.1 no cambia: con pandas instalado, los métodos devuelven lo mismo que antes.

## Consecuencias

- `import metalurgia` ya no carga pandas (hay un test que lo verifica en un proceso nuevo).
- Quien use `to_dataframe()` debe instalar el extra. Es un cambio de instalación, no de
  API, y queda en `CHANGELOG.md`.
- CI instala `.[dev,pandas]` en la matriz principal (los tests legacy de `to_dataframe` lo
  necesitan). Un job aparte instala solo `.[dev]` y corre `pytest -m "not legacy"` para
  garantizar que la librería funciona sin pandas.
- Los nuevos objetos v2 (`Stream`, resultados) exportan a JSON con `to_dict()`. Si ofrecen
  `to_dataframe()`, siguen este mismo patrón.
