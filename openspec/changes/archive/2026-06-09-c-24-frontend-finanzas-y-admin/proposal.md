# Proposal — c-24-frontend-finanzas-y-admin

## What

Dos módulos SPA para los roles FINANZAS y ADMIN:

**Módulo FINANZAS** (`/liquidaciones*`):
- `LiquidacionesPage` — tabla de docentes del período con segmentación general/NEXO/facturantes, KPIs de cabecera, botón calcular y cerrar
- `GrillaSalarialPage` — ABM de SalarioBase y SalarioPlus (pestañas base/plus)
- `FacturasPage` — gestión de comprobantes de docentes facturantes (pendiente → abonada)

**Módulo ADMIN** (`/admin*`):
- `CarrerasPage` — ABM de carreras del tenant
- `CohortesPage` — ABM de cohortes (vinculadas a carrera)
- `MateriasPage` — ABM de materias del catálogo
- `UsuariosPage` — lista de usuarios del tenant con cambio de estado activo/inactivo
- `AuditoriaPage` — log de auditoría con filtros (fecha, usuario, acción)

## Why

C-18 expuso los endpoints de liquidaciones y facturas (`/api/v1/liquidaciones/*`, `/api/v1/facturas/*`). C-19 expuso el log de auditoría. C-21 estableció la SPA shell. FINANZAS y ADMIN necesitan sus paneles funcionales para cerrar el ciclo económico y la gestión operativa del tenant.

## Impact

- 2 features nuevas en `frontend/src/features/` (finanzas, admin)
- 8 páginas nuevas + tests
- Routers y menú ya tienen las entradas `/liquidaciones` y `/admin` definidas en `menuConfig.ts`
- Sin cambios al backend
