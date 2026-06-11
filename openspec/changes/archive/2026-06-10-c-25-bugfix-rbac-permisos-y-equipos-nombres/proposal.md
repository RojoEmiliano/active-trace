## Why

Al explorar la app por primera vez con datos de prueba se detectaron tres bugs de implementación en los changes C-23 (frontend-coordinacion), C-21 (frontend-shell-y-auth) y C-08 (equipos-docentes):

1. **Menú lateral vacío**: `menuConfig.ts` y `Router.tsx` usaban nombres de permisos inventados (`analisis:ver`, `usuarios:ver`, `liquidaciones:ver`, `comunicaciones:enviar`, etc.) que no existen en el catálogo RBAC sembrado por C-04. El sidebar solo mostraba "Coordinación" porque `equipos:asignar` era el único permiso real referenciado.

2. **UUIDs crudos en tabla de Equipos Docentes**: `EquiposPage.tsx` renderizaba `a.usuario_id`, `a.rol_id` y `a.materia_id` directamente. El endpoint `GET /api/v1/equipos/` devolvía solo UUIDs sin nombres resueltos.

3. **Sesión perdida en cada F5**: Los tokens JWT se almacenaban solo en variables de módulo (RAM). Cualquier recarga de página destruía la sesión, haciendo inusable el flujo de prueba/desarrollo.

## What Changes

- **`frontend/src/app/menuConfig.ts`**: reemplazados todos los permisos falsos por los nombres reales del catálogo RBAC. Eliminados ítems que apuntaban a rutas inexistentes. Agregado ítem "Auditoría".
- **`frontend/src/app/Router.tsx`**: corregidos todos los permisos falsos en los guards `<RequireAuth permission="...">` de las rutas de liquidaciones, admin, comisión y coordinación.
- **`frontend/src/shared/services/api.ts`**: migrado storage de tokens de variables de módulo a `sessionStorage` (persiste en F5, se limpia al cerrar la pestaña).
- **`frontend/src/features/auth/components/SessionProvider.tsx`**: agregado `useEffect` de rehidratación que recupera el perfil del usuario al montar si hay token en `sessionStorage`.
- **`backend/app/schemas/asignacion.py`**: agregado schema `AsignacionConNombres` con campos `usuario_nombre`, `usuario_apellidos`, `rol_nombre`, `materia_nombre`.
- **`backend/app/repositories/asignacion_repo.py`**: agregado método `list_con_nombres()` con JOIN a `usuarios`, `roles` y `materia`, usando labels explícitos para evitar deduplicación de columnas homónimas por SQLAlchemy 2.0.
- **`backend/app/api/v1/routers/equipos.py`**: endpoint `GET /api/v1/equipos/` actualizado para devolver `list[AsignacionConNombres]`.
- **`frontend/src/features/coordinacion/equipos/types/index.ts`**: schema Zod actualizado con los campos de nombres.
- **`frontend/src/features/coordinacion/equipos/pages/EquiposPage.tsx`**: columnas Docente/Rol/Materia actualizadas para usar los campos de nombres.

## Capabilities

### New Capabilities
- `equipos-con-nombres`: El endpoint de listado de equipos resuelve y devuelve nombres de docente, rol y materia en lugar de UUIDs.

### Modified Capabilities
- `frontend-auth-session`: Tokens persistidos en `sessionStorage` con rehidratación automática en recarga.
- `frontend-rbac-menu`: Menú y guards de rutas alineados con el catálogo real de permisos RBAC.

## Impact

- Frontend: `menuConfig.ts`, `Router.tsx`, `api.ts`, `SessionProvider.tsx`, `EquiposPage.tsx`, `types/index.ts`
- Backend: `schemas/asignacion.py`, `repositories/asignacion_repo.py`, `api/v1/routers/equipos.py`
- Sin cambios de schema de DB ni migraciones nuevas.
- Sin impacto en otros endpoints — `AsignacionRead` original sigue disponible.
