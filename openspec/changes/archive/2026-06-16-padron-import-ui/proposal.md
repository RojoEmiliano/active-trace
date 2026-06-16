# Proposal: padron-import-ui

**Change**: `padron-import-ui`
**Type**: feat
**Governance**: BAJO
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

El flujo FL-02 del sistema comienza con la carga del padrón de alumnos — es literalmente el primer paso que un COORDINADOR debe ejecutar antes de que cualquier análisis de calificaciones sea posible. Sin embargo, no existe ninguna página en el frontend para realizar esta operación. El backend tiene los endpoints completos y funcionales desde C-09:

- `POST /api/v1/padron/cargar?materia_id=<id>&cohorte_id=<id>&confirmar=false` — preview del CSV
- `POST /api/v1/padron/cargar?materia_id=<id>&cohorte_id=<id>&confirmar=true` — carga definitiva
- `POST /api/v1/padron/sync-moodle` — trigger de sincronización con Moodle WS
- `GET /api/v1/padron/versiones?materia_id=<id>&cohorte_id=<id>` — historial de versiones
- `GET /api/v1/padron/preview?materia_id=<id>&cohorte_id=<id>` — entradas de la versión activa

El permiso `padron:cargar` ya existe en el catálogo RBAC (migración 018). La ausencia de esta feature hace que el sistema no pueda operar end-to-end desde la UI — el COORDINADOR tiene que usar directamente la API o Swagger, lo que no es un flujo de producción.

Este change crea la feature completa `padron` en el frontend: service, hooks, página de importación y wiring en el router y el menú. El patrón sigue exactamente el del módulo `comision` (service → hook → page), que es el estándar establecido.

**Success looks like**:
- COORDINADOR puede navegar a `/padron/importar` desde el menú.
- Puede seleccionar una cohorte (dropdown), seleccionar una materia, subir un CSV.
- La UI muestra el preview (alumnos detectados) antes de confirmar.
- Al confirmar, el padrón se carga en el backend → feedback de éxito.
- El botón "Sincronizar con Moodle" dispara `POST /api/v1/padron/sync-moodle`.
- Usuarios sin permiso `padron:cargar` no ven la entrada en el menú y son redirigidos por `RequireAuth` si acceden directamente.

---

## 2. Scope

### Commit 1 — `feat(ui): feature padron — service, hooks, page, router`

**Archivos nuevos**:
- `frontend/src/features/padron/types/index.ts` — Zod schemas + tipos TypeScript para `PadronCargaPreview`, `VersionPadronRead`, `EntradaPadronRead`, `PadronSyncResponse`.
- `frontend/src/features/padron/services/padronService.ts` — funciones `cargarPadronPreview()`, `confirmarCargaPadron()`, `syncMoodle()`, `getVersiones()`.
- `frontend/src/features/padron/hooks/usePadron.ts` — hooks TanStack Query: `useCargarPadron()` (mutation), `useSyncMoodle()` (mutation), `useVersionesPadron()` (query).
- `frontend/src/features/padron/pages/PadronImportPage.tsx` — página principal con formulario de selección de cohorte + materia + upload CSV + botón sync.
- `frontend/src/features/padron/index.ts` — barrel de exportaciones.

**Archivos modificados**:
- `frontend/src/app/router.tsx` — agregar ruta `/padron/importar` con guard `RequireAuth permission="padron:cargar"`.
- `frontend/src/app/menuConfig.ts` (o equivalente) — agregar entrada "Importar Padrón" visible para roles COORDINADOR/ADMIN.

---

## 3. Out of Scope

- No se implementa el historial de versiones del padrón (endpoint `GET /api/v1/padron/versiones` existe pero no se consume en esta page — es una feature futura).
- No se implementa el preview detallado de entradas (`GET /api/v1/padron/preview`).
- No se implementan acciones de vaciado de padrón (`POST /api/v1/padron/vaciar`).
- No se modifican roles RBAC ni permisos en el backend.
- No se crea ningún endpoint de backend nuevo.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| Los selects de cohorte y materia necesitan datos — dependen de hooks que cargan `useCohortes` y `useMaterias`. Si esos hooks están solo en `admin/hooks/useAdmin.ts` y no en `@/shared/hooks`, hay acoplamiento cross-feature. | Importar desde `@/features/admin/hooks/useAdmin` directamente si `@/shared/hooks` no existe aún. Documentar como deuda técnica (se resolvería en un eventual `repo-clean-up` que proponga mover esos hooks). |
| La relación materia ↔ cohorte puede no ser directa — el usuario puede necesitar seleccionar cohorte primero y que la lista de materias se filtre. | Implementar con dos selects independientes inicialmente (cohorte → materia sin filtro dependiente). Si la UX requiere filtrado, se agrega en un follow-up. |
| El endpoint de sync-moodle puede tardar varios segundos (integración externa). | Mostrar spinner + deshabilitar el botón durante la request. No hacer polling — la operación es fire-and-forget desde el UI. |
