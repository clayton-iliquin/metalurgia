# 024 — P1a: carga circulante sobre el balance de dos productos y primeras deprecaciones

- Estado: aceptada (plan P1a aprobado por el responsable, 2026-11-20)
- Fecha: 2026-11-20
- Hito: P (promoción de la v0.1), iteración P1a; aplica el registro
  [023](023-contrato-api-y-v01.md)

## Contexto

El registro 023 fija que una función v0.1 emite `DeprecationWarning` cuando un modelo del
catálogo la reemplaza. La familia P1 (balances de 2 a 4 productos y carga circulante) se
divide en dos cortes: P1a, la carga circulante y la recuperación de dos productos, que ya
tienen un modelo detrás (`balance.two_product`, N2); y P1b, el balance de N productos que
reemplazará a `balance_1/2/3_concentrate(s)`.

La v0.1 tenía `metalurgia.circulating_load` (módulo `hydrocyclone`) y
`metalurgia.metal_recovery`. Ambas llegaron en el primer commit de la versión 0.1, sin
fuente citada; la regla 4.2 es posterior.

## Decisión

1. **Una función, no un modelo nuevo.** `two_product_circulating_load` entra en la `api`
   de `balance.two_product`, sin ficha propia: es `s / (1 − s)` con `s` el reparto al
   underflow de `two_product_split`. El nombre sigue a `two_product_split` y
   `two_product_recovery`; `circulating_load` ya es la función de
   `balance.reconcile.wls` sobre un muestreo reconciliado.
2. **Convención U/O.** La carga circulante es el flujo de sólidos del underflow (que
   vuelve al molino) dividido por el del overflow (el producto del circuito, igual a la
   alimentación nueva en estado estacionario), como razón: la misma convención de
   `balance.circulating_load`. Fuente: WILLS2016 Ej. 3.15 (pp. 84–85, `CL = U/O`, 1.60)
   y cap. 7 (p. 170, razón o porcentaje de la alimentación nueva).
3. **Entradas.** Un componente medido en las tres corrientes (fracción de tamaño, % pasante
   acumulado o razón de dilución), o el porcentaje de sólidos con
   `quantity="percent_solids"`, que se convierte a razón de dilución `(100 − x)/x`
   (WILLS2016 Ec. 3.17, p. 60). Devuelve un `TwoProductEstimate` con la desviación
   estándar de primer orden respecto de las entradas tal como se dieron. Nombres del
   glosario: `feed`, `underflow`, `overflow`, percent solids.
4. **Deprecaciones.** `metalurgia.circulating_load` apunta a
   `two_product_circulating_load(..., quantity="percent_solids")` y
   `metalurgia.metal_recovery` a `two_product_recovery` (devuelve fracción, no %). Salen
   de `LEGACY_UNCATALOGUED` y pasan a `catalog.DEPRECATED` (función v0.1 → reemplazo),
   que la prueba de cobertura cuenta como dueño y que `catalog.to_dict()` publica bajo
   `"deprecated"` (clave nueva; `schema_version` sigue en 2). La fecha de retiro no se
   decide.
5. **Los balances de circuito no se deprecan.** `hydrocyclone_balance` y los balances de
   molienda directa, inversa y SAG siguen en `LEGACY_UNCATALOGUED`: no tienen un reemplazo
   único. Usan una copia privada de la carga circulante v0.1 y no emiten la advertencia.

## Auditoría de procedencia (regla 4.2)

- `metal_recovery`: es la recuperación de dos productos en porcentaje,
  `100 c (f − t) / (f (c − t))` (WILLS2016 Ej. 3.8–3.9, Ec. 3.33; NAPIER2014
  Ecs. 3.34–3.36), con validaciones más estrictas (`c > t`, `f > t`). Una prueba con
  hypothesis verifica que da 100 × `two_product_recovery`.
- `circulating_load` (v0.1): `(1/o − 1/f) / (1/f − 1/u)` sobre los porcentajes de sólidos.
  Como `D = 100/x − 1` y el reparto no cambia al trasladar o escalar el componente, es la
  ecuación de dos productos sobre razones de dilución, con la convención U/O. Una prueba
  con hypothesis verifica que coincide con la función nueva.
- Ejemplos publicados usados como pruebas de referencia: WILLS2016 Ej. 3.15 (reparto U/F
  de diez clases de tamaño; regresión 0.616 y CL 1.60), Ej. 3.18 (reparto 0.614 desde 55,
  41 y 70 % de sólidos); WILLS2006 Ej. 3.10 y 3.11 (p. 70: CL 2.44 y 1.56 desde el % de
  sólidos de las corrientes del ciclón). NAPIER2014 cap. 3 no trae un ejemplo de carga
  circulante (su Ej. 3.13, ya usado, calcula un reparto desde razones agua-sólido).
- Oráculo: los tres casos Moly-Cop `CycloBal_Single` dan las mismas cargas por clase y
  desde el % de sólidos con la función nueva.

## Consecuencias

- `balance.two_product` agrega WILLS2006 a sus fuentes y una sección de auditoría de las
  funciones v0.1 en su ficha; sigue en N2.
- Las pruebas, guías y README que usaban las funciones v0.1 pasan a las nuevas; las
  pruebas v0.1 que siguen cubriéndolas filtran la advertencia.
- El servidor MCP y la skill no cambian (registro 023).
