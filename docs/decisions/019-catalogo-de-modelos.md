# 019 — Catálogo único de modelos y regla de cobertura

- Estado: aceptada (plan aprobado por el responsable, 2026-11-18)
- Fecha: 2026-11-18
- Hito: CAT-1 (primera iteración del hito de catálogo, antes de MCP-2 y H3)

## Contexto

Los metadatos de los modelos estaban en tres lugares: el registro de equipos
(`ModelInfo` de cada `Unit`), el diccionario `balance.MODELS` y las fichas de
`docs/models/` del núcleo, que no tenían un `ModelInfo` en el código. Las funciones de la
v0.1 no tienen metadatos. Un agente (MCP-2, `list_models`) necesita una sola lista de
modelos con su madurez, sus fuentes y las funciones que cubre; y nada impedía que una
función pública nueva quedara fuera de toda ficha.

## Decisión

1. **Un solo tipo.** Cada entrada del catálogo es un `ModelInfo` (registro 012, sección
   7), que suma dos datos: `api`, las rutas públicas de importación de las funciones y
   clases que cubre (por ejemplo `metalurgia.balance.reconcile`; un método se nombra como
   `metalurgia.core.Stream.add_water`), y `card`, la ruta de la ficha, derivada del
   identificador (`docs/models/<model_id>.md`). `ModelInfo.to_dict` y `from_dict` los
   incluyen; un JSON anterior sin ellos se sigue leyendo.
2. **Una sola fuente.** El catálogo público `metalurgia.catalog` no copia metadatos: los
   reúne de donde se definen los modelos. Los equipos aportan su `info` (solo los de la
   librería, no los que defina un usuario); el balance, `balance.MODELS`; el núcleo y las
   conversiones, `catalog.CORE_MODELS` (el núcleo no puede importar `ModelInfo`, que se
   apoya en él). API: `models(family=None)`, `get(model_id)` y `to_dict()` (JSON con
   `schema_version` 1, las entradas y la lista de pendientes de la v0.1).
3. **Regla de cobertura.** Toda función o clase pública (en `__all__`) de los módulos v2
   (`core`, `units`, `balance`, `conversions`) y del paquete raíz pertenece a
   exactamente una entrada del catálogo, o a una de dos listas con nombre:
   - `INFRASTRUCTURE`: lo que no es un modelo: el contenedor `Stream` y `Assay`, la
     interfaz de equipos (`Unit`, `UnitParams`, `UnitResult`), `ModelInfo`, las clases de
     validez y los errores.
   - `LEGACY_UNCATALOGUED`: las funciones de la v0.1 todavía no promovidas (balances de
     concentración, hidrociclón y circuitos de molienda, Bond y potencia, cinética de
     flotación, granulometría v0.1, pulpa y nivel de carga).
   Una función compartida por dos modelos va en la entrada más madura que la usa (por
   ejemplo, `actual_partition` en `classification.partition.plitt`, N2); las otras
   fichas pueden nombrarla.
4. **Fichas.** Cada entrada tiene su ficha en `docs/models/`, con el mismo identificador,
   familia, madurez y fuentes; y cada ficha tiene su entrada.
5. **La lista de la v0.1 solo se achica.** Una familia sale de `LEGACY_UNCATALOGUED`
   cuando se promueve con su ficha y la auditoría de procedencia (regla 4.2), en una
   iteración por familia. Nada nuevo entra en ella.
6. El servidor MCP es una interfaz sobre modelos catalogados y no entra en la cobertura.

## Consecuencias

- `tests/test_catalog.py` falla si una función pública no tiene dueño o tiene dos, si una
  ruta listada (en el catálogo o en las dos listas) ya no existe, si una entrada no tiene
  ficha o no coincide con ella, o si una ficha no está en el catálogo. La prueba de
  contrato de equipos con sus fichas pasa a esta prueba.
- `ReconciliationResult.to_dict()` incluye en `method` las claves `api` y `card`.
- Tamaño en CAT-1: 16 entradas que cubren 98 funciones y clases públicas (más 8 métodos
  de `Stream`), 14 nombres de infraestructura y 28 funciones de la v0.1 pendientes.
- Quedan para CAT-2 la división de la madurez en nivel de verificación y exactitud
  esperada, y para CAT-3 la referencia de API generada desde los docstrings.
