## 1. Backend — schemas

- [x] 1.1 Crear `backend/app/schemas/alumno.py` con `CalificacionAlumnoItem`, `MateriaAlumnoItem`, `SituacionAlumnoSchema` (todos con `extra='forbid'`)

## 2. Backend — repository

- [x] 2.1 Agregar `list_all_by_hash_with_version(email_hash)` en `EntradaPadronRepository` — JOIN con `VersionPadron`, filtra por `tenant_id` y `email_lookup_hash`, excluye soft-deleted

## 3. Backend — servicio

- [x] 3.1 Crear `backend/app/services/alumno_service.py` con `AlumnoService.get_situacion(email_hash, nombre, apellidos)`
- [x] 3.2 Agregar lógica de agregación: por cada `(EntradaPadron, VersionPadron)` cargar `Materia`, `Cohorte` y `Calificacion[]`, construir `MateriaAlumnoItem`

## 4. Backend — router

- [x] 4.1 Crear `backend/app/api/v1/routers/alumnos.py` con `GET /api/v1/alumnos/me/situacion`
- [x] 4.2 Registrar router en `backend/app/main.py`

## 5. Backend — tests

- [x] 5.1 Crear `backend/tests/test_alumnos_router.py` con 3 casos: sin padrón (200, materias=[]), con calificaciones (200, datos), sin auth (401)

## 6. Frontend — servicio y hook

- [x] 6.1 Crear `frontend/src/features/alumno/services/alumnoService.ts` con `getMiSituacion()`
- [x] 6.2 Crear `frontend/src/features/alumno/hooks/useAlumno.ts` con `useMiSituacion()`

## 7. Frontend — página y navegación

- [x] 7.1 Crear `frontend/src/features/alumno/pages/MiSituacionPage.tsx` con cards por materia, tabla de calificaciones, badge de porcentaje y empty state
- [x] 7.2 Agregar lazy import + ruta `/mis-notas` (gate: `coloquios:reservar`) en `router.tsx`
- [x] 7.3 Agregar ítem "Mis Notas" 🎯 en grupo "Docencia" de `menuConfig.ts`
