# 003 — Leyes por elemento en `Stream`; especies minerales en 5f

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D3

## Contexto

La `Stream` de H1 es la corriente que reciben y entregan todos los equipos posteriores
(clasificación en H2, molienda en H3, balances en H4). Hay que decidir cómo describe su
composición:

1. **Leyes por elemento**: para cada clase de tamaño, la concentración de cada elemento o
   especie analítica (`Cu`, `CuS`, `Au`…) en una unidad declarada (`%`, `g/t`, `ppm`). Es
   lo que entrega un laboratorio de análisis químico y lo que usan los balances
   metalúrgicos (ROADMAP 3.1, H4).
2. **Especies minerales**: la corriente se describe como una mezcla de minerales
   (calcopirita, pirita, ganga…), cada uno con su propia densidad y su distribución
   granulométrica. Es lo que necesitan la flotación por especie, la concentración
   gravitacional y, con más detalle, la liberación. Implica una densidad de sólidos por
   especie y por clase en lugar de una sola por corriente.

Los equipos de H2 a H5 (ciclones, molinos, chancadoras, harneros) trabajan con una sola
densidad de sólidos por corriente. Solo la flotación por especie y la concentración (5f)
necesitan especies.

## Decisión

- **Desde H1**, `Stream` guarda leyes por clase de tamaño y por elemento, opcionales, cada
  elemento con su unidad declarada (`%`, `g/t` o `ppm`). La librería no convierte leyes
  entre unidades.
- `Stream` tiene **una sola densidad de sólidos** (t/m³) para todas las clases. Las leyes no
  modifican la densidad.
- **Las especies minerales con densidad propia se difieren a 5f.** Cuando se agreguen, se
  hará como una extensión compatible de `Stream` (un nuevo bloque opcional en el modelo de
  datos y en `to_dict`), sin cambiar el significado de los campos de H1.
- **Mezcla de corrientes con distinta densidad de sólidos.** La corriente mezclada toma la
  densidad que conserva el volumen de sólidos:
  `ρ_mezcla = Σ mᵢ / Σ (mᵢ / ρᵢ)` (media armónica ponderada por la masa de sólidos). Así,
  la masa, el volumen de pulpa y la densidad de pulpa de la mezcla son exactos. No se
  levanta error: mezclar dos minerales distintos (p. ej. un mineral fresco y una carga
  recirculante de otro origen) es una operación legítima.
- La aproximación que sí se acepta es que, tras la mezcla, todas las clases de tamaño
  comparten esa densidad promedio. Si después la corriente se divide con una curva de
  partición por tamaño, cada producto hereda la densidad promedio, aunque en la realidad
  la proporción de cada mineral (y por lo tanto la densidad) varíe entre clases. Esta
  aproximación es la misma que hacen Moly-Cop Tools (una densidad de mineral por planilla) y
  los modelos de equipos de H2 a H5, y es la que se elimina en 5f con las especies.

## Consecuencias

- Los equipos de H2 a H5 consumen una sola densidad de sólidos por corriente.
- Los balances con leyes (H4) se construyen sobre las leyes por clase y por elemento.
- Una ley no se valida contra otras leyes de la misma clase (no se exige que la suma de
  todos los `%` sea ≤ 100): las claves pueden ser especies analíticas que se solapan, como
  cobre total (`CuT`) y cobre soluble (`CuS`).
- Si en 5f la flotación por especie lo requiere, se abre un registro de decisión nuevo que
  reemplace la parte de densidad única de este registro.
- El modelo de datos detallado de `Stream` está en el registro
  [007](007-diseno-stream.md).
