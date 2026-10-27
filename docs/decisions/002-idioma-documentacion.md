# 002 — Idioma de fichas, guías y documentación interna

- Estado: aceptada
- Fecha: 2026-10-27
- Decisión de ROADMAP: D2

## Contexto

El código, los identificadores y los docstrings están en inglés desde v0.1. Las guías de
usuario existen en inglés (`docs/en/`) y en español (`docs/es/`). La hoja de ruta y la
documentación de desarrollo están en español, que es el idioma del equipo. Las fichas de
modelo (`docs/models/`) se escriben a partir de literatura en inglés y, desde H6, también
las leerán máquinas.

## Decisión

| Material | Idioma |
|---|---|
| Código, identificadores, docstrings, mensajes de error | Inglés |
| Fichas de modelo (`docs/models/`) | Inglés |
| Guías de usuario (`docs/en/`, `docs/es/`, README) | Inglés y español |
| Documentación interna de desarrollo (`docs/dev/`, `docs/decisions/`, `ROADMAP.md`) | Español |
| Comentarios en tests | Español o inglés |
| `CONTRIBUTING.md`, `CHANGELOG.md` | Inglés (público) |

## Consecuencias

- Las fichas usan los mismos términos que la literatura y que el código, sin traducir.
- Toda guía de usuario nueva o modificada se mantiene en ambos idiomas en el mismo cambio.
- Los mensajes de error, que también lee el agente, quedan en inglés.
