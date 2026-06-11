# Design — c-24-frontend-finanzas-y-admin

## Context

La SPA shell (C-21) ya tiene `RequireAuth`, `AppShell`, `menuConfig.ts` y `router.tsx`. Los módulos de C-22 (comisión/docente) y C-23 (coordinación) establecen el patrón `features/{name}/{pages,hooks,services,types}`. C-24 sigue el mismo patrón.

## Decisions

**D-01 — Estructura feature-based**
Dos features independientes: `features/finanzas/` y `features/admin/`. Cada una con `pages/`, `hooks/`, `services/`, `types/`. Mismo patrón que C-22 y C-23.

**D-02 — Filtros de período como query params controlados**
`LiquidacionesPage` usa selects controlados para `cohorte_id` + `periodo` (AAAA-MM). Los queries solo se disparan cuando ambos están seleccionados (`enabled: !!cohorte_id && !!periodo`).

**D-03 — GrillaSalarial con tabs base/plus**
Una sola página con dos tabs (`SalarioBase` | `SalarioPlus`). Cada tab tiene tabla + formulario de creación inline al pie. La edición abre un modal o inline.

**D-04 — LiquidacionesPage con tres segmentos visuales**
La tabla muestra todos los docentes. Badge de color distingue: general (azul), nexo (amarillo), facturante (gris-exluido). KPIs arriba: total_general, total_nexo, total_facturantes, docentes_liquidados, docentes_facturantes.

**D-05 — FacturasPage con acción de estado one-way**
Tabla con badge de estado (pendiente=naranja, abonada=verde). Botón "Marcar abonada" visible solo cuando estado=pendiente. Soft delete solo si pendiente.

**D-06 — AuditoriaPage con filtros lazy**
Tabla de audit_log con filtros fecha_desde/fecha_hasta/accion. La query se activa siempre (sin `enabled`) mostrando los 50 registros más recientes. Agregar filtros refina.

**D-07 — ABMs de Admin (Carreras/Cohortes/Materias/Usuarios) con modo create/edit**
Mismo patrón de C-23 AvisosPage: `mode: "list" | "form"`. Create/edit en el mismo componente.

## Non-Goals

- No implementar paginación server-side (listas son pequeñas en el contexto universitario)
- No implementar exportación CSV/Excel
- No implementar carga de archivos PDF para facturas (sólo metadatos de referencia)
