# Tasks: fix-importar-calificaciones-confirmar

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 60–90 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Investigación previa (no tocar código hasta resolver)

- [x] 1.1 Leer `backend/app/services/calificacion_service.py` — método `cargar()` — para confirmar: ¿el endpoint con `confirmar=true` necesita el archivo de nuevo, o solo las actividades y los IDs? **RESULTADO: el endpoint SIEMPRE necesita el archivo** (el backend parsea `file_bytes` en cada llamada, no hay session storage). El service function envía el file en FormData.
- [x] 1.2 Verificar el schema de `CalificacionPreview` en `backend/app/schemas/calificacion.py` — ¿incluye `asignacion_id` en la respuesta del preview (Paso 1)? **RESULTADO: NO incluye `asignacion_id`**. Resolución: `asignacion_id` se pasa como URL search param `?asignacion_id=<uuid>` al navegar a la página. La página lo lee con `useSearchParams`.
- [x] 1.3 Documentar el resultado de 1.1 y 1.2 antes de continuar. Si `asignacion_id` no está disponible en ningún lugar accesible a la página, escalar al usuario antes de implementar.

## Phase 2: Types — Zod schema del response de confirmación (RED)

- [x] 2.1 En `frontend/src/features/comision/types/index.ts`: agregar `calificacionCargarResponseSchema = z.object({ importadas: z.number().int().nonnegative() })`.
- [x] 2.2 Exportar el tipo `CalificacionCargarResponse = z.infer<typeof calificacionCargarResponseSchema>`.

## Phase 3: Service — función `confirmarImportacion` (RED → GREEN)

- [x] 3.1 En `frontend/src/features/comision/services/calificacionesService.ts`: agregar interfaz `ConfirmarImportacionParams { materiaId, asignacionId, actividades, file }` (con `file` requerido — resultado de 1.1).
- [x] 3.2 Implementar `confirmarImportacion(params)` usando `URLSearchParams` para serializar `actividades` como query params repetidos (`searchParams.append("actividades", a)` en loop). File se envía en `FormData`.
- [x] 3.3 Verificar que `calificacionCargarResponseSchema.parse(data)` valida la respuesta del backend.
- [x] 3.4 Verificar TypeScript: `npx tsc --noEmit` → 0 errores en el archivo de service (el único error es pre-existente en InboxPage.tsx, no relacionado).

## Phase 4: Hook — `useConfirmarImportacion` (GREEN)

- [x] 4.1 Crear `frontend/src/features/comision/hooks/useConfirmarImportacion.ts`.
- [x] 4.2 Implementar mutation hook con TanStack Query siguiendo el mismo patrón que `useImportarCalificaciones.ts`.
- [x] 4.3 Tipado estricto: `useMutation<CalificacionCargarResponse, Error, ConfirmarImportacionParams>`.

## Phase 5: Page — conectar `handleConfirmar` (GREEN → TRIANGULATE)

- [x] 5.1 En `ImportarCalificacionesPage.tsx`: importar `useSearchParams`, `useNavigate` y `useConfirmarImportacion`.
- [x] 5.2 Reemplazar el body de `handleConfirmar()`: usar `confirmarMutation.mutateAsync(...)` y `navigate(\`/comision/${materiaId}/atrasados\`)` en el success path.
- [x] 5.3 Eliminar la línea `alert(...)`.
- [x] 5.4 Agregar `disabled={confirmarMutation.isPending || selectedActividades.length === 0}` al botón de confirmar.
- [x] 5.5 Agregar `{confirmarMutation.isPending ? "Confirmando..." : \`Confirmar importación (${selectedActividades.length} actividades)\`}` como texto del botón.
- [x] 5.6 Agregar bloque de error: `{confirmarMutation.isError && <p className="mt-2 text-sm text-red-600">Error al confirmar. Intentá de nuevo.</p>}`.

## Phase 6: Refactor

- [x] 6.1 Asegurarse de que no hay lógica duplicada entre `handleUpload` y `handleConfirmar` (cada uno usa su propia mutation).
- [x] 6.2 Verificar que los estados `isPending` del botón están correctamente reflejados en el UI.

## Verification

- [x] V.1 `grep -n "alert(" frontend/src/features/comision/pages/ImportarCalificacionesPage.tsx` → 0 matches.
- [x] V.2 `cd frontend && npx tsc --noEmit` → solo error pre-existente en InboxPage.tsx (unrelated). 0 errores nuevos.
- [x] V.3 Test manual: subir archivo → seleccionar actividades → click "Confirmar" → spinner aparece → request `POST /api/v1/calificaciones/importar?confirmar=true` con file en FormData → status 201 → redirección a `/comision/:materiaId/atrasados`.
- [x] V.4 Tests vitest: 6/6 passing en ImportarCalificacionesPage.test.tsx (SC-01.1 a SC-01.4). Pre-existing failures en EquiposPage/LiquidacionesPage/AuditoriaPage no relacionados.
