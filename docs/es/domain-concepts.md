# Conceptos de dominio para no metalurgistas

Esta página explica los conceptos metalúrgicos usados en la librería. No necesitas ser metalurgista para contribuir código, pero entender estos términos te ayudará a razonar sobre qué calculan las fórmulas y por qué los resultados tienen sentido.

---

## Mineral y pulpa

**Mineral (ore)** es la roca que contiene minerales valiosos (ej. cobre, oro, zinc). Se extrae de la mina, se tritura y se muele en partículas finas.

**Pulpa (slurry)** es la mezcla de mineral molido con agua. Casi todas las operaciones en procesamiento de minerales trabajan con pulpa, no con mineral seco. Una pulpa se describe por:

- **Porcentaje de sólidos (w/w):** la fracción en peso del mineral seco en la pulpa. Una pulpa con 65% de sólidos significa 65 kg de mineral por cada 100 kg de pulpa.
- **Densidad (ton/m³):** masa por unidad de volumen de la pulpa. Agua pura = 1.0; pulpas típicas van de 1.2 a 2.0.
- **Gravedad específica (SG):** densidad del mineral seco relativa al agua. Por ejemplo, SG = 2.7 significa que el mineral pesa 2.7 ton/m³ cuando está perfectamente seco y compacto.

Estas tres propiedades están matemáticamente vinculadas (ver `metalurgia.core.pulp`), así que
conociendo dos se puede calcular la tercera. Una pulpa nunca es más liviana que el agua ni más
pesada que los sólidos secos, así que una densidad de pulpa medida fuera de [1, SG] se rechaza
por imposible.

---

## Corrientes de proceso

En la librería una **corriente** (`metalurgia.core.Stream`) es todo lo que fluye por una tubería o canaleta: sólidos secos repartidos en **clases de tamaño** (t/h por clase), agua (m3/h), la densidad de los sólidos (t/m3) y, opcionalmente, **leyes** por clase de tamaño y por elemento (`%`, `g/t` o `ppm`). Solo se guardan estas magnitudes primarias; el % de sólidos, la densidad de pulpa, el P80 y las leyes globales se calculan a partir de ellas, así que nunca pueden contradecirse.

Las clases de tamaño vienen de una **serie de mallas** (`SizeSeries`): `n` mallas, de mayor a menor, dan `n + 1` clases. La clase 0 es lo que queda sobre la malla mayor, la clase `i` pasa la malla `i − 1` y queda sobre la `i`, y la última clase es el **fino** bajo la malla menor. Las series estándar son geométricas: raíz de 2 entre mallas, o la serie Tyler anclada en la malla 200 = 74 um.

---

## Balance de masa

El principio fundamental: **masa que entra = masa que sale** para cualquier proceso en estado estacionario. Si 100 tph de mineral seco entran a un molino, 100 tph deben salir. Esto aplica a la masa total, al agua y a cada elemento individual.

Cada función en esta librería cumple con conservación de masa. Si los resultados no cuadran, algo está mal con los datos de entrada.

---

## Molienda (Grinding)

**Molienda** es el proceso de reducir el tamaño de las partículas de mineral usando molinos cilíndricos rotativos llenos de bolas de acero o del mismo mineral.

### Tipos de molino

- **Molino de bolas (ball mill):** usa bolas de acero como medio de molienda. Recibe alimentación relativamente fina.
- **Molino SAG (Semi-Autogenous Grinding):** usa una combinación de bolas de acero y rocas grandes del mismo mineral. Recibe alimentación gruesa directamente del chancador.

### Circuitos

Un **circuito** de molienda es el lazo cerrado de molino + clasificador. El clasificador separa partículas finas (producto) de partículas gruesas (que vuelven al molino para más molienda).

| Circuito | Flujo | Uso |
|----------|-------|-----|
| **Directo** | Alimentación fresca → Molino → Ciclón | Circuitos simples |
| **Inverso** | Alimentación fresca → Ciclón → Molino (solo underflow) | Cuando la alimentación tiene suficientes finos |
| **D-SAG** | Alimentación → SAG → Trommel → Molino de bolas (inverso) → Ciclón | Operaciones a gran escala |

### Carga circulante

La **carga circulante (CC)** es la razón entre el material recirculado y el producto final.
Una CC de 2.5 significa que 2.5 toneladas recirculan por cada 1 tonelada de producto. Valores
típicos van de 1.5 a 4.0.

Se calcula a partir del porcentaje de sólidos en las tres corrientes del ciclón (overflow, underflow, alimentación) usando la fórmula de dilución de sólidos.

---

## Hidrociclón

Un **hidrociclón** es un dispositivo cónico que usa fuerza centrífuga para clasificar partículas por tamaño:

- **Alimentación (feed):** pulpa bombeada tangencialmente.
- **Overflow:** partículas finas y la mayoría del agua (el producto en circuitos de molienda).
- **Underflow:** partículas gruesas con menos agua (retornadas al molino).

El hidrociclón no tiene partes móviles — la separación ocurre puramente por el vórtice del fluido.

---

## Concentración

**Concentración** es el proceso de separar los minerales valiosos de la roca de desperdicio (**ganga**). La entrada es el mineral molido; las salidas son:

- **Concentrado:** corriente enriquecida con alto contenido metálico. Se envía a una fundición o refinería.
- **Cola (tailings):** corriente de desperdicio empobrecida. Se envía a un tranque de relaves.

### Términos clave

- **Ley (assay):** la concentración de un metal en una corriente, expresada como % (ej. 1.5% Cu en la alimentación).
- **Distribución:** qué fracción (%) del metal total reporta a cada corriente de salida. Si el 95% del cobre va al concentrado, la distribución al concentrado es 95%.
- **Razón de concentración:** cuántas toneladas de alimentación se necesitan para producir una tonelada de concentrado. Una razón de 20:1 significa que 20 toneladas de mineral producen 1 tonelada de concentrado.
- **Recuperación:** el porcentaje del metal valioso capturado en el concentrado (ver `recovery.py`).

### Balances multi-producto

Cuando el mineral contiene múltiples metales valiosos (ej. cobre, plomo, zinc), la planta puede producir múltiples concentrados — uno por cada metal. El balance se convierte en un sistema de ecuaciones lineales resuelto con álgebra lineal (ver `concentration.py`).

---

## Distribución de tamaño de partícula (granulometría)

Después de la molienda, los tamaños de partícula no son uniformes — siguen una distribución. Se mide por **análisis granulométrico**: pasar la muestra por una pila de tamices con mallas de tamaño decreciente y pesar lo retenido en cada uno.

El resultado es una **curva granulométrica**: % pasante acumulado vs. tamaño de partícula (en micrones).

### Modelos

Dos modelos empíricos se usan comúnmente para ajustar datos granulométricos:

- **Rosin-Rammler:** F(x) = 100 × (1 - exp(-(x/k)^n)). Los parámetros k (tamaño característico) y n (índice de uniformidad) describen la forma de la distribución.
- **Gaudin-Schumann:** F(x) = 100 × (x/k)^m. Modelo de ley de potencia más simple. Funciona bien para rangos de tamaño más estrechos.

Ambos se ajustan linealizando la ecuación y aplicando regresión por mínimos cuadrados (ver `metalurgia.core.psd` y las fichas de modelo en `docs/models/`).

### Tamaños característicos (D80, P80, F80, D50)

Un solo número se usa frecuentemente para resumir toda la distribución: el **tamaño al 80% pasante** es la abertura de malla por la que pasaría el 80% de la masa. Se llama **F80** cuando describe la alimentación, **P80** para el producto, y **D80** de forma genérica. El **D50** (tamaño mediano) divide la masa en dos mitades.

El P80 es el descriptor de tamaño estándar en conminución: las ecuaciones de energía de Bond y la mayoría de los métodos de eficiencia de circuito usan F80 y P80 como entradas. En la práctica se obtiene interpolando entre los dos tamices que encierran el 80% pasante. La librería hace explícita la interpolación: log-log por defecto (exacta para una distribución Gaudin-Schuhmann, y el método que usa Moly-Cop Tools), con semi-log y lineal como opciones. Nunca extrapola fuera de la serie de mallas. Ver `Stream.passing_size_um()` y la ficha `docs/models/core.psd.interpolation.md`.

---

## Cinética de flotación

La **flotación por espumas** es el principal proceso de concentración para minerales sulfurados: se dispersan burbujas de aire en la pulpa y las partículas valiosas, acondicionadas químicamente, se adhieren a ellas y flotan a la superficie como espuma, que se retira como concentrado.

La recuperación no es instantánea — crece con el tiempo, rápido al inicio y luego se estabiliza. Los ensayos batch de laboratorio miden la recuperación acumulada a tiempos crecientes de flotación, y a esos datos se ajustan **modelos cinéticos**:

- **García-Zúñiga (1935), primer orden clásico:** R(t) = Rmax×(1 − e^(−kt)). El modelo más antiguo y simple, propuesto en Chile.
- **Klimpel (1980), distribución rectangular:** R(t) = Rmax×[1 − (1 − e^(−Kt))/(Kt)]. Asume que las partículas tienen un rango de flotabilidades en lugar de una sola constante: constantes cinéticas repartidas por igual entre 0 y un máximo K (WILLS2016 Ec. 12.53, p. 323) — ver `metalurgia.calc.fit_klimpel()`.

Los dos parámetros ajustados son los que el metalurgista compara entre esquemas de reactivos, granulometrías y tipos de mineral: **Rmax** (recuperación máxima, %) dice *cuánto* se puede recuperar, y **k** (constante de velocidad, 1/min) dice *qué tan rápido*.

### Del laboratorio a la planta

La flotación industrial ocurre en un **banco**: una fila de celdas conectadas en serie, donde los relaves de una celda alimentan a la siguiente. Cada celda se comporta aproximadamente como un reactor perfectamente mezclado, así que para el mismo tiempo de residencia total, más celdas en serie recuperan más (modelo tanks-in-series, que se aproxima al flujo pistón cuando N crece). Por eso las plantas usan muchas celdas pequeñas en lugar de una sola grande — ver `metalurgia.calc.bank_recovery_pct()`.

---

## Energía de conminución (ley de Bond)

**Conminución** es el nombre colectivo del chancado y la molienda — romper la roca en partículas más pequeñas. Es el mayor consumidor de energía de una planta concentradora, y por eso predecir su demanda energética es tan importante.

La **tercera teoría de Bond** (Fred Bond, 1952/1961) establece que la energía necesaria para moler una tonelada de mineral es proporcional a la diferencia de los inversos de las raíces cuadradas de los tamaños de producto y alimentación:

> W = Wi × (10/√P80 − 10/√F80)

donde W es la energía específica (kWh/t), y F80/P80 son los tamaños al 80% pasante de la alimentación y el producto en micrones.

### Índice de trabajo (Wi)

El **índice de trabajo de Bond** es la resistencia del mineral a la molienda, expresada en kWh/t. Conceptualmente es la energía para reducir el mineral desde tamaño infinito hasta P80 = 100 µm. Se mide con ensayos de laboratorio estandarizados (molino de bolas de Bond, molino de barras y ensayo de impacto), cada uno válido en un rango de tamaño distinto.

- **Índice de trabajo de ensayo (WiBM, WiRM):** medido en laboratorio con un ensayo de moliendabilidad.
- **Índice de trabajo operativo (Wio):** retro-calculado a partir de la potencia real de planta, el tonelaje, F80 y P80.
- **Razón de eficiencia Wi (WiSTD/Wio):** comparar ambos indica qué tan eficientemente un circuito usa la energía frente al circuito estándar de Bond (guía GMG, 2021).

### Potencia de molino

La potencia que consume un molino rotatorio depende de su diámetro, del volumen ocupado por la carga moledora y de qué tan rápido gira respecto a la **velocidad crítica** — la velocidad a la que la fuerza centrífuga pega los medios de molienda contra el casco (Nc = 42.3/√D rpm, D en metros) y la molienda se detiene. Los molinos operan al 65–80% de la crítica. Las ecuaciones de Bond / Rowland-Kjos en `comminution.py` estiman la potencia por tonelada de medios de molienda.

---

## Convención de unidades

| Cantidad | Unidad | Notas |
|----------|--------|-------|
| Flujo másico | ton/hr (tph) | Mineral seco a menos que se indique lo contrario |
| Flujo volumétrico | m³/hr | |
| Densidad | ton/m³ | Densidad de la pulpa |
| Porcentaje de sólidos | % (w/w) | Peso de sólidos / peso de pulpa × 100 |
| Ley | misma que la entrada | La librería no convierte unidades (%, g/t, ppm) |
| Tamaño de partícula | micrones (µm) | 1 µm = 0.001 mm |
