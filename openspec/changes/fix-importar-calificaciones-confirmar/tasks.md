# Tasks: fix-importar-calificaciones-confirmar

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 60–90 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Investigación previa (no tocar código hasta resolver)

- [ ] 1.1 Leer `backend/app/services/calificacion_service.py` — método `cargar()` — para confirmar: ¿el endpoint con `confirmar=true` necesita el archivo de nuevo, o solo las actividades y los IDs? Si necesita el archivo, `handleConfirmar()` debe reenviarlo.
- [ ] 1.2 Verificar el schema de `CalificacionPreview` en `backend/app/schemas/calificacion.py` — ¿incluye `asignacion_id` en la respuesta del preview (Paso 1)? Si sí, guardarlo en estado al hacer el upload. Si no, determinar de dónde viene `asignacion_id` en el contexto de la página.
- [ ] 1.3 Documentar el resultado de 1.1 y 1.2 antes de continuar. Si `asignacion_id` no está disponible en ningún lugar accesible a la página, escalar al usuario antes de implementar.

## Phase 2: Types — Zod schema del response de confirmación (RED)

- [ ] 2.1 En `frontend/src/features/comision/types/index.ts`: agregar `calificacionCargarResponseSchema = z.object({ importadas: z.number().int().nonnegative() })`.
- [ ] 2.2 Exportar el tipo `CalificacionCargarResponse = z.infer<typeof calificacionCargarResponseSchema>`.

## Phase 3: Service — función `confirmarImportacion` (RED → GREEN)

- [ ] 3.1 En `frontend/src/features/comision/services/calificacionesService.ts`: agregar interfaz `ConfirmarImportacionParams { materiaId, asignacionId, actividades, file? }` (con `file` solo si el resultado de 1.1 lo requiere).
- [ ] 3.2 Implementar `confirmarImportacion(params)` usando `URLSearchParams` para serializar `actividades` como query params repetidos (`searchParams.append("actividades", a)` en loop).
- [ ] 3.3 Verificar que `calificacionCargarResponseSchema.parse(data)` valida la respuesta del backend.
- [ ] 3.4 Verificar TypeScript: `npx tsc --noEmit` → 0 errores en el archivo de service.

## Phase 4: Hook — `useConfirmarImportacion` (GREEN)

- [ ] 4.1 Crear `frontend/src/features/comision/hooks/useConfirmarImportacion.ts`.
- [ ] 4.2 Implementar mutation hook con TanStack Query siguiendo el mismo patrón que `useImportarCalificaciones.ts`.
- [ ] 4.3 Tipado estricto: `useMutation<CalificacionCargarResponse, Error, ConfirmarVariables>`.

## Phase 5: Page — conectar `handleConfirmar` (GREEN → TRIANGULATE)

- [ ] 5.1 En `ImportarCalificacionesPage.tsx`: importar `useNavigate` y `useConfirmarImportacion`.
- [ ] 5.2 Reemplazar el body de `handleConfirmar()` (línea 40–45): usar `confirmarMutation.mutateAsync(...)` y `navigate(\`/comision/${materiaId}/atrasados\`)` en el success path.
- [ ] 5.3 Eliminar la línea `alert(...)` (línea 44).
- [ ] 5.4 Agregar `disabled={confirmarMutation.isPending || selectedActividades.length === 0}` al botón de confirmar.
- [ ] 5.5 Agregar `{confirmarMutation.isPending ? "Confirmando..." : \`Confirmar importación (${selectedActividades.length} actividades)\`}` como texto del botón.
- [ ] 5.6 Agregar bloque de error: `{confirmarMutation.isError && <p className="mt-2 text-sm text-red-600">Error al confirmar. Intentá de nuevo.</p>}`.

## Phase 6: Refactor

- [ ] 6.1 Asegurarse de que no hay lógica duplicada entre `handleUpload` y `handleConfirmar` (por ejemplo: ambas no deben gestionar el mismo estado de loading).
- [ ] 6.2 Verificar que los estados `isConfirming` / `isPending` del botón están correctamente reflejados en el UI.

## Verification

- [ ] V.1 `grep -n "alert(" frontend/src/features/comision/pages/ImportarCalificacionesPage.tsx` → 0 matches.
- [ ] V.2 `cd frontend && npx tsc --noEmit` → exit 0.
- [ ] V.3 Test manual: subir archivo → seleccionar actividades → click "Confirmar" → spinner aparece → request `POST /api/v1/calificaciones/importar?confirmar=true` aparece en Network tab → status 201 → redirección a `/comision/:materiaId/atrasados`.
- [ ] V.4 Test de error: forzar error del backend (desconectar backend o usar ID inválido) → mensaje de error aparece en la página, botón vuelve a habilitarse.
