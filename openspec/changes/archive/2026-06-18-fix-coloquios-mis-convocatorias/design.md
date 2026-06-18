# Design — fix-coloquios-mis-convocatorias

## Decisiones de diseño

### D1 — Nuevo endpoint, no modificar el existente
`GET /convocatorias` queda restringido a `coloquios:gestionar` (coordinadores). Se agrega `GET /convocatorias/mis-convocatorias` con `coloquios:reservar`. Separación de concerns limpia — cada permiso ve su propio conjunto.

### D2 — Ruta literal antes del path param
`/convocatorias/mis-convocatorias` se declara antes de `/convocatorias/{evaluacion_id}` en el router de FastAPI para que no sea capturada como UUID.

### D3 — Filtrado en servicio con set lookup O(1)
`list_evaluacion_ids_por_alumno()` retorna un `set[uuid.UUID]`. Luego `listar_mis_convocatorias()` filtra la lista completa con `ev.id in ids_habilitadas`. Simple, sin JOIN extra en SQL.

### D4 — `fecha_hora` fijada por `fecha_inicio` de la convocatoria
El alumno no elige cuándo hacer el coloquio — la fecha la fija el coordinador al crear la convocatoria. El form muestra la fecha como texto read-only y el `onSubmit` usa `conv.fecha_inicio` directamente.

### D5 — `ambosListos` guard para el select
El dropdown solo se renderiza cuando AMBAS queries (`useMisReservas` + `useConvocatoriasAlumno`) finalizaron. Evita el flash donde `reservadasIds` está vacío y aparecen convocatorias ya reservadas.

### D6 — Múltiples reservas activas
Un alumno puede estar habilitado en N convocatorias de distintas materias. Se reemplazó `find()` (una sola) por `filter()` (todas), y se renderizan N cards.

## Archivos creados/modificados
- `backend/app/repositories/evaluacion_alumno_repo.py` — `list_evaluacion_ids_por_alumno()`
- `backend/app/services/coloquio_service.py` — `listar_mis_convocatorias()`
- `backend/app/api/v1/routers/coloquios/convocatorias.py` — nuevo endpoint + restricción GET
- `frontend/src/features/coloquios/services/coloquioAlumnoService.ts` — `getMisConvocatorias()`
- `frontend/src/features/coloquios/hooks/useColoquiosAlumno.ts` — usa nuevo endpoint
- `frontend/src/features/coloquios/pages/ColoquiosAlumnoPage.tsx` — reescritura completa
