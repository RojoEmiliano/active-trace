# Tasks: c-25-bugfix-rbac-permisos-y-equipos-nombres

## Bug 1 — Permisos RBAC falsos en frontend

- [x] Reemplazar permisos falsos en `frontend/src/app/menuConfig.ts` con nombres reales del catálogo RBAC. Eliminar ítems sin ruta real. Agregar ítem "Auditoría".
- [x] Corregir permisos falsos en `frontend/src/app/Router.tsx`: `analisis:ver` → `atrasados:ver`, `usuarios:ver` → `usuarios:gestionar`, `liquidaciones:ver` → `liquidaciones:operar`, `comunicaciones:enviar` → `comunicacion:enviar`, `liquidaciones:configurar-salarios` → `liquidaciones:operar`.

## Bug 2 — UUIDs crudos en tabla de Equipos Docentes

- [x] Agregar schema `AsignacionConNombres` en `backend/app/schemas/asignacion.py`.
- [x] Agregar método `list_con_nombres()` con JOIN en `backend/app/repositories/asignacion_repo.py`. Usar labels explícitos para evitar deduplicación SQLAlchemy 2.0.
- [x] Actualizar `GET /api/v1/equipos/` en `backend/app/api/v1/routers/equipos.py` para devolver `list[AsignacionConNombres]`.
- [x] Actualizar schema Zod en `frontend/src/features/coordinacion/equipos/types/index.ts` con campos de nombres.
- [x] Actualizar `frontend/src/features/coordinacion/equipos/pages/EquiposPage.tsx` para renderizar nombres en lugar de UUIDs.

## Bug 3 — Sesión volátil en F5

- [x] Migrar storage de tokens a `sessionStorage` en `frontend/src/shared/services/api.ts`.
- [x] Agregar `useEffect` de rehidratación en `frontend/src/features/auth/components/SessionProvider.tsx`. `isLoading` arranca en `true` para bloquear redirect prematuro en `RequireAuth`.

## Verificación

- [x] Rebuild de imagen Docker con `docker compose build --no-cache api && docker compose up -d api`.
- [x] Tabla Equipos Docentes muestra "García, Roberto — PROFESOR — Análisis y Diseño de Sistemas".
- [x] Menú lateral muestra Coordinación, Liquidaciones, Administración, Auditoría para ADMIN.
- [x] F5 mantiene la sesión activa.
