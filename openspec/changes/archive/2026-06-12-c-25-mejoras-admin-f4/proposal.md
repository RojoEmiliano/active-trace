# Proposal: C-25 — mejoras-admin-f4

## Qué

Completar la funcionalidad F4.1 del panel de administración: alta, edición completa y gestión del flag `facturador` para usuarios docentes. Además corregir bugs de permisos descubiertos durante el testing del módulo Finanzas.

## Por qué

El panel admin solo mostraba la lista de usuarios con toggles básicos. No había forma de crear usuarios ni editar sus datos (banco, CBU, CUIL, DNI, legajo, etc.) desde la UI. El profesor/coordinador creaba usuarios manualmente en la DB. Además, el rol FINANZAS recibía 403 al acceder a endpoints de usuarios necesarios para los dropdowns de facturas.

## Alcance

**Backend:**
- `require_any_permission` en `GET /api/v1/admin/usuarios/` y endpoints de cohortes para acceso multi-rol (FINANZAS, COORDINADOR)
- Fix `session.refresh()` sobre objetos Pydantic en routers de liquidaciones y facturas (causaba `UnmappedInstanceError`)

**Frontend:**
- Formulario "Nuevo usuario": email, password, nombre, apellidos, regional, legajo, facturador
- Formulario "Editar usuario": todos los campos editables (banco, CBU, alias CBU, CUIL, DNI, legajo profesional, facturador) pre-llenados con datos actuales via GET por ID
- Toggle "Activar factura / Quitar factura" por fila en la tabla
- Botones "← Volver a Liquidaciones" en páginas GrillaSalarial, Historial y Facturas
- Feedback de error visible en calcular/cerrar período (LiquidacionesPage)
- Dropdown de docentes en FacturasPage filtrado a `facturador=true`

## Fuera de alcance

- Cambio de email/password desde el panel (requiere flujo de verificación separado)
- Gestión de roles directamente desde el perfil (se hace via asignaciones)
