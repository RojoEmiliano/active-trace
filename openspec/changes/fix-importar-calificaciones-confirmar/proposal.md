# Proposal: fix-importar-calificaciones-confirmar

**Change**: `fix-importar-calificaciones-confirmar`
**Type**: bugfix
**Governance**: BAJO (frontend-only, sin cambios en backend ni schema)
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

El flujo FL-02 de importación de calificaciones tiene dos pasos en el frontend: (1) subir el archivo y ver las actividades detectadas, (2) seleccionar actividades y confirmar la importación. El Paso 2 está roto: `handleConfirmar()` en `frontend/src/features/comision/pages/ImportarCalificacionesPage.tsx` es un stub que solo llama a `alert("Importación confirmada...")` y no envía nada al backend.

El endpoint backend que procesa la confirmación ya existe y está operativo: `POST /api/v1/calificaciones/importar?confirmar=true&materia_id=<id>&asignacion_id=<id>&actividades[]=<nombre>...`. El endpoint acepta las actividades seleccionadas como query params repetidos y retorna `CalificacionCargarResponse { importadas: number }` con status 201.

El impacto es que ningún PROFESOR puede completar el flujo principal del sistema desde la UI. La UI muestra las actividades correctamente pero confirmar no hace nada — los datos nunca llegan al backend, el análisis de atrasados nunca se alimenta.

**Success looks like**:
- Al hacer click en "Confirmar importación", el frontend llama a `POST /api/v1/calificaciones/importar?confirmar=true` con las actividades seleccionadas y los IDs correctos.
- El usuario ve feedback de éxito (cuántas calificaciones se importaron) o error.
- Tras el éxito, el usuario es redirigido a `/comision/:materiaId/atrasados`.
- `useConfirmarImportacion` es un mutation hook reutilizable que puede ser testeado en aislamiento.

---

## 2. Scope

### Commit 1 — `fix(ui): confirmar importación de calificaciones — conectar al backend`

**`frontend/src/features/comision/services/calificacionesService.ts`**:
- Agregar función `confirmarImportacion(params: ConfirmarImportacionParams): Promise<CalificacionCargarResponse>` que llame a `POST /api/v1/calificaciones/importar` con `confirmar=true`, `materia_id`, `asignacion_id`, y los `actividades[]` como query params repetidos usando `URLSearchParams`.
- La función usa el `apiClient` existente (`@/shared/services/api`).

**`frontend/src/features/comision/types/index.ts`**:
- Agregar `calificacionCargarResponseSchema` (Zod): `z.object({ importadas: z.number().int() })`.
- Exportar `CalificacionCargarResponse` como tipo inferido.

**`frontend/src/features/comision/hooks/useImportarCalificaciones.ts`** (o nuevo archivo `useConfirmarImportacion.ts`):
- Agregar (o crear) `useConfirmarImportacion()` mutation hook con TanStack Query que llame a `confirmarImportacion`.

**`frontend/src/features/comision/pages/ImportarCalificacionesPage.tsx`** (líneas 40–45):
- Reemplazar el body de `handleConfirmar()` para que: (1) use `useConfirmarImportacion().mutateAsync(...)`, (2) muestre feedback de éxito con el número de calificaciones importadas, (3) redirija a `/comision/${materiaId}/atrasados` con `useNavigate()`.
- Agregar estado `isConfirming` para deshabilitar el botón mientras se envía.
- Agregar feedback de error si la mutation falla.

---

## 3. Out of Scope

- No se modifica el backend (`calificaciones.py` router ya es correcto).
- No se cambia el Paso 1 (upload del archivo) que ya funciona.
- No se agrega paginación ni filtros al listado de atrasados.
- No se modifica la lógica de selección de actividades (`ActividadSelector` funciona bien).

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| El endpoint real acepta `actividades` como query params repetidos (`?actividades=act1&actividades=act2`), no como JSON body. Axios no serializa listas como params repetidos por defecto. | Usar `URLSearchParams` manual o pasar `paramsSerializer` a axios para serializar arrays como query params repetidos. |
| El `asignacion_id` no está disponible en la página actual — `ImportarCalificacionesPage` solo tiene `materiaId` del route param. | Verificar si el preview response del Paso 1 incluye `asignacion_id`. Si no, investigar de dónde viene (puede venir del contexto de la comisión o necesitar un route param adicional). Este es el riesgo más crítico del change — si `asignacion_id` no está disponible, la página necesita más contexto. |
| La redirección post-confirm puede fallar si `materiaId` está vacío (el default es `""`). | El guard `if (!materiaId) return` antes de la redirección. La ruta `/comision/:materiaId/importar` ya requiere el param. |
