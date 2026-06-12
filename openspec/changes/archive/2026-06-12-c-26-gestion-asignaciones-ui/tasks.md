# Tasks: C-26 — gestion-asignaciones-ui

## Backend

- [x] 1.1 Cambiar `GET /api/v1/rbac/roles` a `require_any_permission("rbac:admin", "equipos:asignar")`

## Frontend — servicios y hooks

- [x] 2.1 Agregar `getRoles()` service en `equiposService.ts`
- [x] 2.2 Agregar `postAsignacion()` service en `equiposService.ts`
- [x] 2.3 Agregar `useRoles()` hook en `useEquipos.ts`
- [x] 2.4 Agregar `useCrearAsignacion()` hook en `useEquipos.ts`

## Frontend — EquiposPage

- [x] 3.1 Botón "Nueva asignación" en header de EquiposPage
- [x] 3.2 Formulario inline con dropdown de Docente (usuarios activos del tenant)
- [x] 3.3 Dropdown de Rol (catálogo del tenant via `/api/v1/rbac/roles`)
- [x] 3.4 Dropdown de Materia (opcional, via `useMaterias`)
- [x] 3.5 Dropdown de Cohorte (opcional, via `useCohortes`)
- [x] 3.6 Campos Desde (date, default hoy) y Hasta (date, opcional)
- [x] 3.7 Validación: docente, rol y desde son obligatorios
- [x] 3.8 Feedback de error del backend en el formulario
