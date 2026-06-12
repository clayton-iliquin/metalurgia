# metalurgia

<!-- badges -->

Libreria de calculos para ingenieria metalurgica y procesamiento de minerales en Python.

## Descripcion

**metalurgia** es una libreria de Python que proporciona funciones para realizar calculos comunes en ingenieria metalurgica y procesamiento de minerales, incluyendo conversiones de pulpa, recuperacion metalurgica, balance de hidrociclones, balances de concentracion y circuitos de molienda.

Todos los resultados se devuelven como dataclasses tipadas que incluyen un metodo `.to_dataframe()` para generar DataFrames de pandas.

## Instalacion

```bash
pip install metalurgia
```

Para desarrollo local:

```bash
git clone <repo-url>
cd metalurgia
pip install -e .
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

## Modulos disponibles

| Modulo | Descripcion | Funciones principales |
|---|---|---|
| `conversions` | Conversiones de pulpa y carga de molino | `solids_to_density`, `density_to_solids`, `mill_charge_level` |
| `recovery` | Recuperacion metalurgica | `metal_recovery` |
| `hydrocyclone` | Carga circulante y balance de hidrociclones | `circulating_load`, `hydrocyclone_balance` |
| `concentration` | Balances de concentracion | `balance_1_concentrate`, `balance_2_concentrates`, `balance_3_concentrates` |
| `grinding` | Circuitos de molienda | `direct_circuit_balance`, `reverse_circuit_balance`, `sag_circuit_balance` |

### Tipos de resultado

Los resultados se devuelven como dataclasses que incluyen el metodo `.to_dataframe()`:

- `StreamBalance` - Balance de flujos de pulpa
- `HydrocycloneResult` - Resultado de balance de hidrociclones
- `ConcentrateResult` - Resultado de balance de concentracion
- `ConcentrateStream` - Flujo individual de concentrado
- `GrindingCircuitResult` - Resultado de circuito de molienda

## Documentacion

La documentacion detallada se encuentra en [`docs/es/`](docs/es/).

## Contribuciones

Las contribuciones son bienvenidas. Por favor, abre un issue para reportar errores o sugerir mejoras, y envia un pull request con tus cambios.

## Licencia

MIT

---

[English documentation](README.md)
