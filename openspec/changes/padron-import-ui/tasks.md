# Tasks: padron-import-ui

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 180–250 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Investigación previa

- [ ] 1.1 Leer `backend/app/schemas/padron.py` para verificar los campos exactos de `PadronCargaPreview`, `VersionPadronRead`, `PadronSyncMoodleInput` y `PadronVaciarResponse`. Ajustar los Zod schemas del diseño según lo real.
- [ ] 1.2 Leer `backend/app/api/v1/routers/padron.py` (completo) para verificar los parámetros exactos de cada endpoint, especialmente `sync-moodle` (¿body o query params?).
- [ ] 1.3 Identificar cómo está implementado el menú lateral en el frontend — buscar `menuConfig.ts` o similar — para saber dónde agregar la entrada del padrón.
- [ ] 1.4 Verificar si `FileUploadZone` puede importarse desde `@/features/comision/components/FileUploadZone` o si hay una versión en `@/shared/components`. Preferir la versión compartida si existe.

## Phase 2: Types (RED)

- [ ] 2.1 Crear directorio `frontend/src/features/padron/types/`.
- [ ] 2.2 Crear `frontend/src/features/padron/types/index.ts` con los Zod schemas (verificados contra el backend en la fase 1): `padronCargaPreviewSchema`, `versionPadronReadSchema`, `padronSyncResponseSchema`, y sus tipos TypeScript exportados.

## Phase 3: Service (RED → GREEN)

- [ ] 3.1 Crear directorio `frontend/src/features/padron/services/`.
- [ ] 3.2 Crear `frontend/src/features/padron/services/padronService.ts` con las funciones: `cargarPadronPreview(file, cohorteId, materiaId)`, `confirmarCargaPadron(file, cohorteId, materiaId)`, `syncMoodle(cohorteId, materiaId)`.
- [ ] 3.3 Usar `apiClient` desde `@/shared/services/api` (patrón existente).
- [ ] 3.4 Verificar TypeScript: `npx tsc --noEmit` → 0 errores en el archivo.

## Phase 4: Hooks (GREEN)

- [ ] 4.1 Crear directorio `frontend/src/features/padron/hooks/`.
- [ ] 4.2 Crear `frontend/src/features/padron/hooks/usePadron.ts` con: `usePadronPreview()`, `useConfirmarPadron()`, `useSyncMoodle()` — todos usando `useMutation` de TanStack Query.
- [ ] 4.3 Verificar tipado estricto: sin `any`, tipos inferidos de los Zod schemas.

## Phase 5: Page (GREEN → TRIANGULATE)

- [ ] 5.1 Crear directorio `frontend/src/features/padron/pages/`.
- [ ] 5.2 Crear `frontend/src/features/padron/pages/PadronImportPage.tsx`:
  - Select de cohorte (usando `useCohortes` desde la fuente disponible).
  - Select de materia (usando `useMaterias`).
  - `FileUploadZone` para el CSV.
  - Botón "Previsualizar" → llama a `usePadronPreview()` → muestra N alumnos detectados.
  - Botón "Confirmar carga" (aparece solo después del preview) → llama a `useConfirmarPadron()` → feedback de éxito (versión creada, total entradas).
  - Botón "Sincronizar con Moodle" (independiente) → llama a `useSyncMoodle()` → feedback.
  - Manejo de loading states: spinner + botones deshabilitados durante requests.
  - Manejo de errores: mensaje visible si falla algún request.
- [ ] 5.3 Verificar que el componente tiene < 200 LOC (regla de proyecto). Si supera, extraer sub-componentes.

## Phase 6: Router y menú

- [ ] 6.1 En `frontend/src/app/router.tsx`: agregar lazy import de `PadronImportPage` y ruta `/padron/importar` con `<RequireAuth permission="padron:cargar">`.
- [ ] 6.2 En el archivo de configuración del menú (identificado en 1.3): agregar entrada "Padrón" o "Importar Padrón" con el path `/padron/importar` y el permiso requerido `padron:cargar`.

## Phase 7: Barrel (opcional)

- [ ] 7.1 Crear `frontend/src/features/padron/index.ts` exportando los símbolos públicos de la feature.

## Verification

- [ ] V.1 `cd frontend && npx tsc --noEmit` → exit 0.
- [ ] V.2 Login como COORDINADOR → entrada "Padrón" visible en menú → click → llega a `/padron/importar`.
- [ ] V.3 Seleccionar cohorte + materia + CSV → click "Previsualizar" → se muestran N alumnos detectados.
- [ ] V.4 Click "Confirmar carga" → request `POST /api/v1/padron/cargar?confirmar=true` en Network tab → 200/201 → feedback de versión creada.
- [ ] V.5 Click "Sincronizar con Moodle" → request `POST /api/v1/padron/sync-moodle` → feedback de sync.
- [ ] V.6 Login como PROFESOR → navegar directamente a `/padron/importar` → redirige a `/forbidden`.
- [ ] V.7 `grep -rn "padron:cargar" frontend/src/` → al menos 2 matches (router + algún guard de menú).
