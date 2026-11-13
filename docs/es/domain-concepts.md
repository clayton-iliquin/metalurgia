# Conceptos de Dominio para No-Metalurgistas

Esta pagina explica los conceptos metalurgicos usados en la libreria. No necesitas ser metalurgista para contribuir codigo, pero entender estos terminos te ayudara a razonar sobre que calculan las formulas y por que los resultados tienen sentido.

---

## Mineral y Pulpa

**Mineral (ore)** es la roca que contiene minerales valiosos (ej. cobre, oro, zinc). Se extrae de la mina, se tritura y se muele en particulas finas.

**Pulpa (slurry)** es la mezcla de mineral molido con agua. Casi todas las operaciones en procesamiento de minerales trabajan con pulpa, no con mineral seco. Una pulpa se describe por:

- **Porcentaje de solidos (w/w):** la fraccion en peso del mineral seco en la pulpa. Una pulpa con 65% de solidos significa 65 kg de mineral por cada 100 kg de pulpa.
- **Densidad (ton/m³):** masa por unidad de volumen de la pulpa. Agua pura = 1.0; pulpas tipicas van de 1.2 a 2.0.
- **Gravedad especifica (SG):** densidad del mineral seco relativa al agua. Por ejemplo, SG = 2.7 significa que el mineral pesa 2.7 ton/m³ cuando esta perfectamente seco y compacto.

Estas tres propiedades estan matematicamente vinculadas (ver `metalurgia.core.pulp`), asi que conociendo dos se puede calcular la tercera. Una pulpa nunca es mas liviana que el agua ni mas pesada que los solidos secos, asi que una densidad de pulpa medida fuera de [1, GE] se rechaza por imposible.

---

## Corrientes de proceso

En la libreria una **corriente** (`metalurgia.core.Stream`) es todo lo que fluye por una tuberia o canaleta: solidos secos repartidos en **clases de tamano** (t/h por clase), agua (m3/h), la densidad de los solidos (t/m3) y, opcionalmente, **leyes** por clase de tamano y por elemento (`%`, `g/t` o `ppm`). Solo se guardan estas magnitudes primarias; el % de solidos, la densidad de pulpa, el P80 y las leyes globales se calculan a partir de ellas, asi que nunca pueden contradecirse.

Las clases de tamano vienen de una **serie de mallas** (`SizeSeries`): `n` mallas, de mayor a menor, dan `n + 1` clases. La clase 0 es lo que queda sobre la malla mayor, la clase `i` pasa la malla `i − 1` y queda sobre la `i`, y la ultima clase es el **fino** bajo la malla menor. Las series estandar son geometricas: raiz de 2 entre mallas, o la serie Tyler anclada en la malla 200 = 74 um.

---

## Balance de Masa

El principio fundamental: **masa que entra = masa que sale** para cualquier proceso en estado estacionario. Si 100 tph de mineral seco entran a un molino, 100 tph deben salir. Esto aplica a la masa total, al agua y a cada elemento individual.

Cada funcion en esta libreria cumple con conservacion de masa. Si los resultados no cuadran, algo esta mal con los datos de entrada.

---

## Molienda (Grinding)

**Molienda** es el proceso de reducir el tamano de las particulas de mineral usando molinos cilindricos rotativos llenos de bolas de acero o del mismo mineral.

### Tipos de molino

- **Molino de bolas (ball mill):** usa bolas de acero como medio de molienda. Recibe alimentacion relativamente fina.
- **Molino SAG (Semi-Autogenous Grinding):** usa una combinacion de bolas de acero y rocas grandes del mismo mineral. Recibe alimentacion gruesa directamente del chancador.

### Circuitos

Un **circuito** de molienda es el lazo cerrado de molino + clasificador. El clasificador separa particulas finas (producto) de particulas gruesas (que vuelven al molino para mas molienda).

| Circuito | Flujo | Uso |
|----------|-------|-----|
| **Directo** | Alimentacion fresca → Molino → Ciclon | Circuitos simples |
| **Inverso** | Alimentacion fresca → Ciclon → Molino (solo underflow) | Cuando la alimentacion tiene suficientes finos |
| **D-SAG** | Alimentacion → SAG → Trommel → Molino de bolas (inverso) → Ciclon | Operaciones a gran escala |

### Carga circulante

La **carga circulante (CC)** es la razon entre el material recirculado y el producto final. Un CC de 2.5 significa que 2.5 toneladas recirculan por cada 1 tonelada de producto. Valores tipicos van de 1.5 a 4.0.

Se calcula a partir del porcentaje de solidos en las tres corrientes del ciclon (overflow, underflow, alimentacion) usando la formula de dilucion de solidos.

---

## Hidrociclon

Un **hidrociclon** es un dispositivo conico que usa fuerza centrifuga para clasificar particulas por tamano:

- **Alimentacion (feed):** pulpa bombeada tangencialmente.
- **Overflow:** particulas finas y la mayoria del agua (el producto en circuitos de molienda).
- **Underflow:** particulas gruesas con menos agua (retornadas al molino).

El hidrociclon no tiene partes moviles — la separacion ocurre puramente por el vortice del fluido.

---

## Concentracion

**Concentracion** es el proceso de separar los minerales valiosos de la roca de desperdicio (**ganga**). La entrada es el mineral molido; las salidas son:

- **Concentrado:** corriente enriquecida con alto contenido metalico. Se envia a una fundicion o refineria.
- **Cola (tailings):** corriente de desperdicio empobrecida. Se envia a un tranque de relaves.

### Terminos clave

- **Ley (assay):** la concentracion de un metal en una corriente, expresada como % (ej. 1.5% Cu en la alimentacion).
- **Distribucion:** que fraccion (%) del metal total reporta a cada corriente de salida. Si el 95% del cobre va al concentrado, la distribucion al concentrado es 95%.
- **Razon de concentracion:** cuantas toneladas de alimentacion se necesitan para producir una tonelada de concentrado. Una razon de 20:1 significa que 20 toneladas de mineral producen 1 tonelada de concentrado.
- **Recuperacion:** el porcentaje del metal valioso capturado en el concentrado (ver `recovery.py`).

### Balances multi-producto

Cuando el mineral contiene multiples metales valiosos (ej. cobre, plomo, zinc), la planta puede producir multiples concentrados — uno por cada metal. El balance se convierte en un sistema de ecuaciones lineales resuelto con algebra lineal (ver `concentration.py`).

---

## Distribucion de Tamano de Particula (Granulometria)

Despues de la molienda, los tamanos de particula no son uniformes — siguen una distribucion. Se mide por **analisis granulometrico**: pasar la muestra por una pila de tamices con mallas de tamano decreciente y pesar lo retenido en cada uno.

El resultado es una **curva granulometrica**: % pasante acumulado vs. tamano de particula (en micrones).

### Modelos

Dos modelos empiricos se usan comunmente para ajustar datos granulometricos:

- **Rosin-Rammler:** F(x) = 100 × (1 - exp(-(x/k)^n)). Los parametros k (tamano caracteristico) y n (indice de uniformidad) describen la forma de la distribucion.
- **Gaudin-Schumann:** F(x) = 100 × (x/k)^m. Modelo de ley de potencia mas simple. Funciona bien para rangos de tamano mas estrechos.

Ambos se ajustan linealizando la ecuacion y aplicando regresion por minimos cuadrados (ver `metalurgia.core.psd` y las fichas de modelo en `docs/models/`).

### Tamanos caracteristicos (D80, P80, F80, D50)

Un solo numero se usa frecuentemente para resumir toda la distribucion: el **tamano al 80% pasante** es la abertura de malla por la que pasaria el 80% de la masa. Se llama **F80** cuando describe la alimentacion, **P80** para el producto, y **D80** de forma generica. El **D50** (tamano mediano) divide la masa en dos mitades.

El P80 es el descriptor de tamano estandar en conminucion: las ecuaciones de energia de Bond y la mayoria de los metodos de eficiencia de circuito usan F80 y P80 como entradas. En la practica se obtiene interpolando entre los dos tamices que encierran el 80% pasante. La libreria hace explicita la interpolacion: log-log por defecto (exacta para una distribucion Gaudin-Schuhmann, y el metodo que usa Moly-Cop Tools), con semi-log y lineal como opciones. Nunca extrapola fuera de la serie de mallas. Ver `Stream.passing_size_um()` y la ficha `docs/models/core.psd.interpolation.md`.

---

## Cinetica de Flotacion

La **flotacion por espumas** es el principal proceso de concentracion para minerales sulfurados: se dispersan burbujas de aire en la pulpa y las particulas valiosas, acondicionadas quimicamente, se adhieren a ellas y flotan a la superficie como espuma, que se retira como concentrado.

La recuperacion no es instantanea — crece con el tiempo, rapido al inicio y luego se estabiliza. Los ensayos batch de laboratorio miden la recuperacion acumulada a tiempos crecientes de flotacion, y a esos datos se ajustan **modelos cineticos**:

- **Garcia-Zuniga (1935), primer orden clasico:** R(t) = Rmax×(1 − e^(−kt)). El modelo mas antiguo y simple, propuesto en Chile.
- **Klimpel (1984), distribucion rectangular:** R(t) = Rmax×[1 − (1 − e^(−kt))/(kt)]. Asume que las particulas tienen un rango de flotabilidades en lugar de una sola constante; suele ajustar mejor los datos reales.

Los dos parametros ajustados son los que el metalurgista compara entre esquemas de reactivos, granulometrias y tipos de mineral: **Rmax** (recuperacion maxima, %) dice *cuanto* se puede recuperar, y **k** (constante de velocidad, 1/min) dice *que tan rapido*.

### Del laboratorio a la planta

La flotacion industrial ocurre en un **banco**: una fila de celdas conectadas en serie, donde los relaves de una celda alimentan a la siguiente. Cada celda se comporta aproximadamente como un reactor perfectamente mezclado, asi que para el mismo tiempo de residencia total, mas celdas en serie recuperan mas (modelo tanks-in-series, que se aproxima al flujo piston cuando N crece). Por eso las plantas usan muchas celdas pequenas en lugar de una sola grande — ver `bank_recovery()`.

---

## Energia de Conminucion (Ley de Bond)

**Conminucion** es el nombre colectivo del chancado y la molienda — romper la roca en particulas mas pequenas. Es el mayor consumidor de energia de una planta concentradora, y por eso predecir su demanda energetica es tan importante.

La **tercera teoria de Bond** (Fred Bond, 1952/1961) establece que la energia necesaria para moler una tonelada de mineral es proporcional a la diferencia de los inversos de las raices cuadradas de los tamanos de producto y alimentacion:

> W = Wi × (10/√P80 − 10/√F80)

donde W es la energia especifica (kWh/t), y F80/P80 son los tamanos al 80% pasante de la alimentacion y el producto en micrones.

### Indice de trabajo (Wi)

El **indice de trabajo de Bond** es la resistencia del mineral a la molienda, expresada en kWh/t. Conceptualmente es la energia para reducir el mineral desde tamano infinito hasta P80 = 100 µm. Se mide con ensayos de laboratorio estandarizados (molino de bolas de Bond, molino de barras y ensayo de impacto), cada uno valido en un rango de tamano distinto.

- **Indice de trabajo de ensayo (WiBM, WiRM):** medido en laboratorio con un ensayo de moliendabilidad.
- **Indice de trabajo operativo (Wio):** retro-calculado a partir de la potencia real de planta, el tonelaje, F80 y P80.
- **Razon de eficiencia Wi (WiSTD/Wio):** comparar ambos indica que tan eficientemente un circuito usa la energia frente al circuito estandar de Bond (guia GMG, 2021).

### Potencia de molino

La potencia que consume un molino rotatorio depende de su diametro, del volumen ocupado por la carga moledora y de que tan rapido gira respecto a la **velocidad critica** — la velocidad a la que la fuerza centrifuga pega los medios de molienda contra el casco (Nc = 42.3/√D rpm, D en metros) y la molienda se detiene. Los molinos operan al 65–80% de la critica. Las ecuaciones de Bond / Rowland-Kjos en `comminution.py` estiman la potencia por tonelada de medios de molienda.

---

## Convencion de Unidades

| Cantidad | Unidad | Notas |
|----------|--------|-------|
| Flujo masico | ton/hr (tph) | Mineral seco a menos que se indique lo contrario |
| Flujo volumetrico | m³/hr | |
| Densidad | ton/m³ | Densidad de la pulpa |
| Porcentaje de solidos | % (w/w) | Peso de solidos / peso de pulpa × 100 |
| Ley | misma que la entrada | La libreria no convierte unidades (%, g/t, ppm) |
| Tamano de particula | micrones (µm) | 1 µm = 0.001 mm |
