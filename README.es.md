# metalurgia

<!-- badges -->

Libreria de calculos para ingenieria metalurgica y procesamiento de minerales en Python.

## Descripcion

**metalurgia** es una libreria de Python que proporciona funciones para realizar calculos comunes en ingenieria metalurgica y procesamiento de minerales, incluyendo conversiones de pulpa, recuperacion metalurgica, balance de hidrociclones, balances de concentracion y circuitos de molienda.

Todos los resultados se devuelven como dataclasses tipadas que incluyen un metodo `.to_dataframe()` para generar DataFrames de pandas (requiere el extra `pandas`).

## Instalacion

```bash
pip install metalurgia
```

La exportacion a pandas (`to_dataframe()`, `to_series()`) requiere pandas, que es una dependencia opcional. Para incluirla:

```bash
pip install "metalurgia[pandas]"
```

Para desarrollo local:

```bash
git clone <repo-url>
cd metalurgia
pip install -e ".[dev]"
```

## Inicio rapido

### Conversion de porcentaje de solidos a densidad de pulpa

```python
from metalurgia.conversions import solids_to_density

densidad = solids_to_density(specific_gravity=2.7, percent_solids=45)
print(densidad)
```

### Recuperacion metalurgica

```python
from metalurgia.recovery import metal_recovery

rec = metal_recovery(feed_assay=1.5, tail_assay=0.15, concentrate_assay=30.0)
print(rec)
```

### Balance de hidrociclones

```python
from metalurgia.hydrocyclone import hydrocyclone_balance

resultado = hydrocyclone_balance(
    feed_tph=500,
    specific_gravity=2.7,
    sol_feed=65,
    sol_underflow=75,
    sol_overflow=35,
)
print(resultado)

# Exportar a DataFrame de pandas
df = resultado.to_dataframe()
print(df)
```

### P80 / D50 de una curva granulometrica

```python
from metalurgia import GranulometricCurve

curva = GranulometricCurve(
    sizes=[9500, 4750, 2000, 850, 425, 212, 106, 75, 53, 38],
    cum_passing=[99, 95, 78, 55, 38, 22, 12, 7.5, 4.5, 3],
)

print(f"P80 = {curva.d80():.0f} um")
print(f"D50 = {curva.d50():.0f} um")
```

### Energia Bond y potencia de molino

```python
from metalurgia import bond_specific_energy, bond_mill_power, mill_critical_speed

# Energia para moler de F80 = 2500 um a P80 = 212 um con Wi = 14.4 kWh/t
energia = bond_specific_energy(work_index=14.4, f80=2500, p80=212)   # kWh/t
potencia = bond_mill_power(14.4, 2500, 212, throughput_tph=450)      # kW

nc = mill_critical_speed(diameter=4.5)  # rpm
print(f"W = {energia:.1f} kWh/t, P = {potencia:.0f} kW, Nc = {nc:.1f} rpm")
```

### Cinetica de flotacion

```python
from metalurgia import fit_garcia_zuniga, bank_recovery

tiempos = [0.5, 1, 2, 4, 8, 12]              # min
recuperaciones = [28, 45, 65, 80, 86, 87.5]  # % acumulado

ajuste = fit_garcia_zuniga(tiempos, recuperaciones)
print(f"Rmax = {ajuste.r_max:.1f} %, k = {ajuste.k:.2f} 1/min, R2 = {ajuste.r_squared:.4f}")

# Recuperacion de un banco de 6 celdas en serie, 10 min de residencia total
planta = bank_recovery(ajuste.k, residence_time=10, n_cells=6)
print(f"Recuperacion del banco = {planta:.1f} %")
```

## Modulos disponibles

| Modulo | Descripcion | Funciones principales |
|---|---|---|
| `conversions` | Conversiones de pulpa y carga de molino | `solids_to_density`, `density_to_solids`, `mill_charge_level` |
| `recovery` | Recuperacion metalurgica | `metal_recovery` |
| `hydrocyclone` | Carga circulante y balance de hidrociclones | `circulating_load`, `hydrocyclone_balance` |
| `comminution` | Indice de trabajo de Bond, energia de molienda y potencia de molinos | `bond_specific_energy`, `bond_mill_power`, `operating_work_index`, `bond_ball_mill_work_index`, `mill_critical_speed` |
| `concentration` | Balances de concentracion | `balance_1_concentrate`, `balance_2_concentrates`, `balance_3_concentrates` |
| `grinding` | Circuitos de molienda | `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance` |
| `flotation` | Cinetica de flotacion batch y recuperacion de bancos | `fit_garcia_zuniga`, `fit_klimpel`, `bank_recovery` |

### Tipos de resultado

Los resultados se devuelven como dataclasses que incluyen el metodo `.to_dataframe()` (requiere el extra `pandas`):

- `HydrocycloneResult` - Resultado de balance de hidrociclones
- `ConcentrateResult` - Resultado de balance de concentracion
- `GrindingCircuitResult` - Resultado de circuito de molienda

`StreamBalance` (balance de un flujo de pulpa) se exporta con `.to_series()`.

## Documentacion

La documentacion detallada se encuentra en [`docs/es/`](docs/es/).

## Ejemplos

Dos notebooks de Jupyter en [`examples/`](examples/):

- [`comminution_workflow.ipynb`](examples/comminution_workflow.ipynb) — un flujo de trabajo completo: analisis granulometrico → F80/P80 → ajuste de modelos de distribucion → energia de Bond → potencia del molino y tonelaje → benchmark de eficiencia GMG.
- [`published_case_studies.ipynb`](examples/published_case_studies.ipynb) — reproduce los casos de estudio publicados contra los que se valido la libreria: los ejemplos resueltos y reportes de laboratorio de la guia GMG de eficiencia de Bond, el articulo de cinetica de flotacion de electrum (PPMP 57(6), 2021), la comparacion de bancos de celdas en serie, y el ejemplo clasico de P80 de Gaudin-Schuhmann.

## Contribuciones

Las contribuciones son bienvenidas. Por favor, abre un issue para reportar errores o sugerir mejoras, y envia un pull request con tus cambios.

## Licencia

MIT

---

[English documentation](README.md)
