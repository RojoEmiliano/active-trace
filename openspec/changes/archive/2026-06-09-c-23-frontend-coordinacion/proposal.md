## Why

Con C-22 el rol PROFESOR tiene su flujo completo en el frontend. El siguiente actor de mayor impacto es el COORDINADOR/ADMIN: sin sus paneles de gestión (equipos docentes, avisos, tareas, encuentros, coloquios, monitores transversales) la plataforma no puede operar un cuatrimestre real. Todos los backends necesarios (C-08, C-13, C-14, C-15, C-16, C-17) ya están completos.

## What Changes

- **Feature `coordinacion/equipos`** — gestión de asignaciones docentes: mis-equipos, asignación individual y masiva, clonado de período, modificación de vigencia global, exportación del equipo. Consume `/api/equipos/*`.
- **Feature `coordinacion/avisos`** — ABM de avisos del sistema con scope configurable (global/materia/cohorte), severidad, ventana de visibilidad, requerimiento de acknowledgment. Consume `/api/avisos/*`.
- **Feature `coordinacion/tareas`** — workflow de tareas internas: vista global con filtros, cambio de estado, comentarios. Consume `/api/tareas/*`.
- **Feature `coordinacion/monitor`** — monitor general (F2.7) y monitor de seguimiento extendido (F2.9) con filtros por materia, regional, comisión, cohorte, rango de fechas. Consume los mismos endpoints que el monitor docente de C-22 pero con filtros ampliados.
- **Feature `coordinacion/encuentros`** — vista transversal de todos los encuentros del tenant (F6.5). Consume `/api/encuentros/*`.
- **Feature `coordinacion/coloquios`** — panel de métricas (F7.1), importar alumnos (F7.2), crear convocatoria (F7.3), listado de convocatorias (F7.4). Consume `/api/coloquios/*`.
- **Rutas lazy** bajo `/coordinacion/` en `router.tsx`, cada una envuelta en `<RequireAuth permission="...">`.
- **Entrada de menú** "Coordinación" en `menuConfig.ts` con `requiredPermission: "equipos:ver"`.

## Capabilities

### New Capabilities
- `equipos-docentes`: gestión completa del equipo docente desde el frontend (F4.2–F4.7, FL-03 pasos 2–4)
- `avisos`: ABM de avisos del sistema con alcance configurable y acknowledgment (F3.5, FL-09)
- `tareas-internas-coordinacion`: vista global de tareas con workflow de coordinación (F8.3, FL-05)
- `monitor-coordinacion`: monitores transversales con filtros ampliados para COORDINADOR/ADMIN (F2.7, F2.9)
- `encuentros-coordinacion`: vista de administración transversal de encuentros (F6.5)
- `coloquios-frontend`: panel de coloquios con métricas, convocatorias e importación (F7.1–F7.4)

### Modified Capabilities
(ninguna — las capabilities existentes no cambian sus contratos)

## Impact

- **Frontend**: nueva feature-folder `features/coordinacion/` con ~6 sub-features, 6+ páginas, hooks TanStack Query, componentes reutilizables (FiltroPanel, TablaConAcciones, EstadoWorkflow).
- **Rutas**: `router.tsx` suma ~10 rutas lazy bajo `/coordinacion/`.
- **Menú**: `menuConfig.ts` agrega entrada "Coordinación".
- **Sin cambios en backend**: todos los endpoints ya existen (C-08, C-13, C-14, C-15, C-16, C-17).
- **Dependencia de C-21**: reutiliza `RequireAuth`, `SessionContext`, cliente Axios y hooks de auth.
- **Dependencia parcial de C-22**: reutiliza `EstadoBadge`, `AlumnoTable` y `renderComisionPage` helper para tests.
