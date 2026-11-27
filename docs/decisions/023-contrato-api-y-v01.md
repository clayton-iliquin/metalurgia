# 023 — La API Python es el contrato; política de las funciones v0.1

- Estado: aceptada (responsable, 2026-11-20)
- Nota: el [registro 025](025-lanzamiento-alfa.md) cambia el punto 1 para la skill, que
  deja de estar congelada; el servidor MCP sigue como en MCP-2.
- Fecha: 2026-11-20
- Modifica el orden de los registros 018 y 022 (MCP-3 pasa después de la promoción P1 a P3)

## Contexto

La librería quiere ser la fuente de verdad de cálculos metalúrgicos: un ingeniero, o un
agente que trabaja para él, debe poder confiar en cada número. Las interfaces de
usuario y la capa agéntica (una plataforma web) se construirán después, fuera de este
repositorio. Mientras tanto el servidor MCP (registros 018 y 022) crecía al ritmo de la
librería, y las funciones v0.1, sin ficha ni nivel de verificación, siguen exportadas en
`import metalurgia`.

## Decisión

1. **El contrato estable es la API Python** (funciones, clases y JSON de `to_dict` /
   `from_dict`), con el catálogo `metalurgia.catalog` como lista de lo que es fuente de
   verdad. El servidor MCP y la skill son un adaptador delgado para probar el
   comportamiento con un agente: quedan como en MCP-2 hasta completar la promoción de la
   v0.1 (P1 a P3); MCP-3 va después.
2. **Funciones v0.1**: se mantienen en `import metalurgia` hasta tener reemplazo en el
   catálogo; no entran a la skill ni al servidor MCP. Al promoverse una familia, las
   funciones v0.1 que reemplaza emiten `DeprecationWarning` con el nombre del reemplazo.
   Cuándo se eliminan se decide más adelante.

## Consecuencias

- Una herramienta MCP nueva necesita un modelo del catálogo detrás; no se exponen
  funciones de `LEGACY_UNCATALOGUED`.
- La plataforma futura puede usar la librería directamente sin depender del MCP.
- Los notebooks y programas que usan la v0.1 siguen funcionando, con advertencia.
