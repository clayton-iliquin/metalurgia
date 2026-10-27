# Guia de Inicio - metalurgia

Bienvenido a **metalurgia**, una biblioteca de Python para calculos de ingenieria metalurgica y procesamiento de minerales.

## Instalacion

### Desde PyPI

```bash
pip install metalurgia
```

La exportacion a pandas (`to_dataframe()`, `to_series()`) requiere pandas, que es una dependencia opcional:

```bash
pip install "metalurgia[pandas]"
```

### Instalacion en modo desarrollo

Si desea contribuir o modificar el codigo fuente, clone el repositorio e instale en modo editable con las dependencias de desarrollo:

```bash
git clone https://github.com/tu-usuario/metalurgia.git
cd metalurgia
pip install -e .[dev]
```

---

## Ejemplos por modulo

### Conversiones

El modulo `conversions` proporciona funciones para convertir entre distintas representaciones de pulpa y calcular el nivel de carga de un molino.

```python
from metalurgia.conversions import solids_to_density, density_to_solids, mill_charge_level

# Calcular la densidad de una pulpa con 65% de solidos y gravedad especifica 2.7
densidad = solids_to_density(2.7, 65)
print(f"Densidad de la pulpa: {densidad:.3f} t/m3")

# Calcular el porcentaje de solidos a partir de la densidad de pulpa
porcentaje = density_to_solids(2.7, 1.8)
print(f"Porcentaje de solidos: {porcentaje:.1f}%")

# Calcular el nivel de carga del molino
# Altura libre: 1.2 m, Diametro del molino: 3.6 m
nivel = mill_charge_level(1.2, 3.6)
print(f"Nivel de carga del molino: {nivel:.1f}%")
```

---

### Recuperacion metalica

El modulo `recovery` permite calcular la recuperacion metalica a partir de las leyes de alimentacion, cola y concentrado.

```python
from metalurgia.recovery import metal_recovery

# Ley de alimentacion: 1.5% Cu
# Ley de cola: 0.1% Cu
# Ley de concentrado: 25.0% Cu
recuperacion = metal_recovery(1.5, 0.1, 25.0)
print(f"Recuperacion metalica: {recuperacion:.2f}%")
```

---

### Hidrociclon

El modulo `hydrocyclone` permite calcular la carga circulante y realizar el balance completo de un hidrociclon.

```python
from metalurgia.hydrocyclone import circulating_load, hydrocyclone_balance

# Balance completo del hidrociclon
# Alimentacion: 100 tph, Gravedad especifica: 2.7
# Solidos alimentacion: 45%, Solidos underflow: 70%, Solidos overflow: 30%
resultado = hydrocyclone_balance(
    100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
)

# Acceder a la carga circulante
# La carga circulante es una razon adimensional (p. ej. 2.5 significa que
# recirculan 2.5 toneladas por cada tonelada de producto), no un porcentaje.
print(f"Carga circulante: {resultado.circulating_load:.2f}")

# Acceder a los flujos individuales
print(f"Alimentacion - Mineral seco: {resultado.feed.ore_tph:.1f} tph")
print(f"Overflow - Mineral seco: {resultado.overflow.ore_tph:.1f} tph")
print(f"Underflow - Mineral seco: {resultado.underflow.ore_tph:.1f} tph")

# Ver el balance completo como DataFrame
df = resultado.to_dataframe()
print(df)
```

---

### Concentracion

El modulo `concentration` permite realizar balances metalurgicos para plantas de concentracion con uno, dos o tres concentrados.

```python
from metalurgia.concentration import balance_1_concentrate

# Balance con un concentrado
# Alimentacion: 1000 toneladas, Humedad: 8%
# Elemento: Cu, Ley alimentacion: 1.5%, Ley concentrado: 25.0%, Ley cola: 0.1%
resultado = balance_1_concentrate(
    1000, feed_humidity=8, element="Cu",
    feed_assay=1.5, concentrate_assay=25.0, tail_assay=0.1,
)

# Acceder a los flujos del balance
for stream in resultado.streams:
    print(f"{stream.name}: {stream.mass_tons:.1f} toneladas")

# Tonelaje seco de alimentacion
print(f"Alimentacion seca: {resultado.feed_tons_dry:.1f} toneladas")

# Ver el balance como DataFrame
df = resultado.to_dataframe()
print(df)
```

---

### Molienda

El modulo de molienda ofrece balances para circuitos directos, inversos y SAG. Cada funcion retorna un objeto `GrindingCircuitResult` con los flujos del circuito y la carga circulante.

```python
from metalurgia.grinding.direct import direct_circuit_balance

# Balance de circuito directo de molienda
# Alimentacion fresca: 200 tph, Humedad: 5%, Gravedad especifica: 2.7
# Solidos overflow: 30%, Solidos underflow: 70%
# Solidos alimentacion ciclon: 45%, Solidos descarga molino: 75%
resultado = direct_circuit_balance(
    200, moisture=5, specific_gravity=2.7,
    sol_overflow=30, sol_underflow=70, sol_feed=45, sol_discharge=75,
)

# Carga circulante del circuito
# La carga circulante es una razon adimensional (p. ej. 2.5 significa que
# recirculan 2.5 toneladas por cada tonelada de producto), no un porcentaje.
print(f"Carga circulante: {resultado.circulating_load:.2f}")

# Acceder a flujos individuales
for nombre, flujo in resultado.streams.items():
    print(f"{nombre}: {flujo.ore_tph:.1f} tph mineral, {flujo.water_m3h:.1f} m3/h agua")

# Ver el balance completo como DataFrame
df = resultado.to_dataframe()
print(df)
```

---

## Trabajando con resultados

Todas las funciones de balance retornan objetos con estructura consistente que facilitan el analisis posterior.

### Convertir a DataFrame

Todos los objetos de resultado incluyen el metodo `.to_dataframe()` que retorna un `pandas.DataFrame` listo para analisis o exportacion (requiere el extra `pandas`):

```python
resultado = hydrocyclone_balance(
    100, specific_gravity=2.7, sol_feed=45, sol_underflow=70, sol_overflow=30
)
df = resultado.to_dataframe()

# Exportar a Excel
df.to_excel("balance_hidrociclon.xlsx")

# Exportar a CSV
df.to_csv("balance_hidrociclon.csv")
```

### Acceder a atributos individuales

Cada flujo del balance (`StreamBalance`) contiene los siguientes atributos:

```python
flujo = resultado.feed

print(f"Mineral seco: {flujo.ore_tph} tph")
print(f"Agua: {flujo.water_m3h} m3/h")
print(f"Pulpa: {flujo.slurry_tph} tph")
print(f"Volumen de pulpa: {flujo.slurry_m3h} m3/h")
print(f"Densidad: {flujo.density} t/m3")
print(f"Solidos v/v: {flujo.solids_vv}%")
print(f"Solidos w/w: {flujo.solids_ww}%")
```

### Convertir un flujo a pandas Series

Cada `StreamBalance` puede convertirse en una `pandas.Series` con el metodo `.to_series()`:

```python
serie = resultado.feed.to_series("Alimentacion")
print(serie)
```

---

## Siguiente paso

Para conocer todos los parametros y opciones disponibles, consulte la [Referencia de API](api-reference.md).
