# 008 — Método de ajuste de Rosin-Rammler y Gaudin-Schuhmann

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D8 (nueva, H1)

## Contexto

Los ajustes de H1 (`fit_rosin_rammler`, `fit_gaudin_schuhmann`) usan mínimos cuadrados
ordinarios sobre la forma linealizada de cada modelo. Es lo que hace Moly-Cop Tools 3.0
(`Utilities_Size Distribution GGS-RR.xlsx`) y lo que confirman sus casos de oráculo.

La fuente publicada verificada, NAPIER1996, Tabla A3.2 (pp. 384–386), imprime parámetros
que **no** salen del ajuste linealizado. Se reproducen, a la precisión impresa, con
mínimos cuadrados no lineales sin ponderar sobre el % pasante acumulado, usando todos los
puntos. El texto del libro dice que los parámetros pueden obtenerse gráficamente o por
regresión lineal, pero los números impresos corresponden al ajuste no lineal. Los dos
criterios definen "mejor ajuste" de forma distinta y dan parámetros distintos sobre los
mismos datos (p. ej. producto de chancado: `a` = 9,06 mm linealizado contra 10,4 mm no
lineal).

## Decisión

- Los ajustes aceptan `method="linearized"` (por defecto) o `method="nonlinear"`, también
  en `Stream.fit_rosin_rammler()` y `Stream.fit_gaudin_schuhmann()`.
- `"linearized"` no cambia: los casos de oráculo y los resultados de la API v0.1 quedan
  iguales.
- `"nonlinear"` minimiza la suma de cuadrados de los residuos en % pasante, sin ponderar,
  con `scipy.optimize.least_squares` (Levenberg-Marquardt) partiendo del ajuste
  linealizado y con los parámetros en escala logarítmica para que sigan positivos. Para
  Gaudin-Schuhmann se ajusta la ley de potencia sin tope en 100 %, como en el libro. Si
  el optimizador no converge se levanta `ConvergenceError`.
- El resultado (`RosinRammlerFit`, `GaudinSchuhmannFit`) guarda el método en el campo
  `method`, y su `r_squared` se calcula en el espacio donde se ajustó. En JSON, el campo
  `method` es opcional al leer (por defecto `"linearized"`).
- Los puntos usados no cambian con el método: la función de bajo nivel usa los que
  recibe, y `Stream.fit_*` usa las mallas con 0 < % pasante < 100.

## Consecuencias

- Cada ficha (`core.psd.rosin_rammler`, `core.psd.gaudin_schuhmann`) indica qué método
  reproduce qué fuente: el linealizado a Moly-Cop, el no lineal a NAPIER1996.
- Quien compare con un software o un informe debe elegir el método que ese software usa;
  el agente (H6) debe informar el método junto con los parámetros.
- El ajuste no lineal depende de `scipy`, que ya es dependencia del núcleo.
