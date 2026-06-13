# Tasks: C-27 — Mis Equipos (vista docente)

## Backend

- [x] T1: Crear migración 016 — agrega permiso `equipos:ver-propios` y lo asigna a TUTOR, PROFESOR, NEXO, COORDINADOR, ADMIN

## Frontend

- [x] T2: Crear `MisEquiposPage.tsx` en `features/coordinacion/equipos/pages/`
- [x] T3: Agregar ruta `/mis-equipos` en `router.tsx` con guard `equipos:ver-propios`
- [x] T4: Agregar entrada "Mis Equipos" en `menuConfig.ts`
