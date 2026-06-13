# Proposal: C-30 — Guardias

## Qué
Página **Guardias** que permite a TUTOR/PROFESOR registrar sus propias guardias de atención y a COORDINADOR/ADMIN ver todas las guardias del tenant.

## Por qué
`guardias:ver` no está en el catálogo RBAC ni asignado a ningún rol. Sin esta migración el endpoint `/api/v1/guardias/export` devuelve 403 para todos. Además, COORDINADOR y ADMIN necesitan visibilidad de las guardias para supervisión.

## Qué incluye
1. **Migración 017**: agrega `guardias:ver` al catálogo y lo asigna a COORDINADOR + ADMIN. También asigna `guardias:registrar` a COORDINADOR + ADMIN.
2. **GuardiasPage.tsx**: doble vista — register + ver propias (si tiene `guardias:registrar`) y ver todas con filtros (si tiene `guardias:ver`).
3. **Ruta `/guardias`** con guard `guardias:registrar`.
4. **Menú "Guardias"** con `guardias:registrar`.
