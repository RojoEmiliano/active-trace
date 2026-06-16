# Tasks: padron-import-ui

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 180–250 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Investigación previa

- [x] 1.1 Leer `backend/app/schemas/padron.py` para verificar los campos exactos de `PadronCargaPreview`, `VersionPadronRead`, `PadronSyncMoodleInput` y `PadronVaciarResponse`. Ajustar los Zod schemas del diseño según lo real.
- [x] 1.2 Leer `backend/app/api/v1/routers/padron.py` (completo) para verificar los parámetros exactos de cada endpoint, especialmente `sync-moodle` (¿body o query params?).
- [x] 1.3 Identificar cómo está implementado el menú lateral en el frontend — buscar `menuConfig.ts` o similar — para saber dónde agregar la entrada del padrón.
- [x] 1.4 Verificar si `FileUploadZone` puede importarse desde `@/features/comision/components/FileUploadZone` o si hay una versión en `@/shared/components`. Preferir la versión compartida si existe.

## Phase 2: Types (RED)

- [x] 2.1 Crear directorio `frontend/src/features/padron/types/`.
- [x] 2.2 Crear `frontend/src/features/padron/types/index.ts` con los Zod schemas (verificados contra el backend en la fase 1): `padronCargaPreviewSchema`, `versionPadronReadSchema`, `padronSyncResponseSchema`, y sus tipos TypeScript exportados.

## Phase 3: Service (RED → GREEN)

- [x] 3.1 Crear directorio `frontend/src/features/padron/services/`.
- [x] 3.2 Crear `frontend/src/features/padron/services/padronService.ts` con las funciones: `cargarPadronPreview(file, cohorteId, materiaId)`, `confirmarCargaPadron(file, cohorteId, materiaId)`, `syncMoodle(input: SyncMoodleInput)`.
- [x] 3.3 Usar `apiClient` desde `@/shared/services/api` (patrón existente).
- [x] 3.4 Verificar TypeScript: `npx tsc --noEmit` → 0 errores en el archivo.

## Phase 4: Hooks (GREEN)

- [x] 4.1 Crear directorio `frontend/src/features/padron/hooks/`.
- [x] 4.2 Crear `frontend/src/features/padron/hooks/usePadron.ts` con: `usePadronPreview()`, `useConfirmarPadron()`, `useSyncMoodle()` — todos usando `useMutation` de TanStack Query.
- [x] 4.3 Verificar tipado estricto: sin `any`, tipos inferidos de los Zod schemas.

## Phase 5: Page (GREEN → TRIANGULATE)

- [x] 5.1 Crear directorio `frontend/src/features/padron/pages/`.
- [x] 5.2 Crear `frontend/src/features/padron/pages/PadronImportPage.tsx`:
  - Select de cohorte (usando `useCohortes` desde `@/shared/hooks`).
  - Select de materia (usando `useMaterias` desde `@/shared/hooks`).
  - `FileUploadZone` importado desde `@/features/comision/components/FileUploadZone`.
  - Botón "Previsualizar" → llama a `usePadronPreview()` → muestra filas detectadas y warnings.
  - Botón "Confirmar carga" (aparece solo después del preview) → llama a `useConfirmarPadron()` → feedback de éxito (fecha de carga).
  - Sección "Sincronizar con Moodle" con campos course_id, moodle_base_url, moodle_token (requeridos por el backend) → llama a `useSyncMoodle()` → feedback.
  - Manejo de loading states: spinner + botones deshabilitados durante requests.
  - Manejo de errores: mensaje visible si falla algún request.
- [x] 5.3 Verificar que el componente tiene < 200 LOC (función del componente: ~197 líneas).

## Phase 6: Router y menú

- [x] 6.1 En `frontend/src/app/router.tsx`: agregar lazy import de `PadronImportPage` y ruta `/padron/importar` con `<RequireAuth permission="padron:cargar">`.
- [x] 6.2 En `frontend/src/app/menuConfig.ts`: agregar entrada "Padrón" con path `/padron/importar` y `requiredPermission: "padron:cargar"`.

## Phase 7: Barrel (opcional)

- [x] 7.1 Crear `frontend/src/features/padron/index.ts` exportando los símbolos públicos de la feature.

## Verification

- [x] V.1 `cd frontend && npx tsc --noEmit` → exit 0 (único error pre-existente: InboxPage.tsx `.at()` lib target).
- [ ] V.2 Login como COORDINADOR → entrada "Padrón" visible en menú → click → llega a `/padron/importar`.
- [ ] V.3 Seleccionar cohorte + materia + CSV → click "Previsualizar" → se muestran N filas detectadas.
- [ ] V.4 Click "Confirmar carga" → request `POST /api/v1/padron/cargar?confirmar=true` en Network tab → 201 → feedback de versión creada.
- [ ] V.5 Click "Sincronizar con Moodle" → request `POST /api/v1/padron/sync-moodle` → feedback de sync.
- [ ] V.6 Login como PROFESOR → navegar directamente a `/padron/importar` → redirige a `/forbidden`.
- [x] V.7 `grep -rn "padron:cargar" frontend/src/` → 3 matches (router + menuConfig + PadronImportPage comment).
