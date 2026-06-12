# Tasks: C-25 — mejoras-admin-f4

## Backend

- [x] 1.1 Agregar `require_any_permission` helper en `permissions.py`
- [x] 1.2 Aplicar `require_any_permission` en `GET /api/v1/admin/usuarios/`
- [x] 1.3 Aplicar `require_any_permission` en endpoints de cohortes
- [x] 1.4 Eliminar `session.refresh()` sobre objetos Pydantic en router de liquidaciones
- [x] 1.5 Eliminar `session.refresh()` sobre objetos Pydantic en router de facturas

## Frontend — servicios y hooks

- [x] 2.1 Agregar `postUsuario` en `usuarioAdminService.ts`
- [x] 2.2 Agregar `getUsuarioById` en `usuarioAdminService.ts`
- [x] 2.3 Agregar `patchUsuario` en `usuarioAdminService.ts`
- [x] 2.4 Agregar `patchUsuarioFacturador` en `usuarioAdminService.ts`
- [x] 2.5 Agregar hooks `useCreateUsuario`, `useUsuarioAdminById`, `useUpdateUsuario`, `useUpdateUsuarioFacturador` en `useAdmin.ts`

## Frontend — UsuariosPage

- [x] 3.1 Formulario "Nuevo usuario" con email, password, nombre, apellidos, regional, legajo, facturador
- [x] 3.2 Formulario "Editar usuario" pre-llenado con todos los campos via GET por ID
- [x] 3.3 Toggle "Activar factura / Quitar factura" por fila

## Frontend — Finanzas UX

- [x] 4.1 Botón "← Volver a Liquidaciones" en GrillaSalarialPage
- [x] 4.2 Botón "← Volver a Liquidaciones" en HistorialPage
- [x] 4.3 Botón "← Volver a Liquidaciones" en FacturasPage
- [x] 4.4 Dropdown de docentes en FacturasPage filtrado a `facturador=true`
- [x] 4.5 Feedback de error visible en calcular período (LiquidacionesPage)
- [x] 4.6 Feedback de error visible en cerrar período (LiquidacionesPage)
