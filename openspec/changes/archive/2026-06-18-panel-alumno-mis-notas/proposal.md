# Proposal — panel-alumno-mis-notas

## Qué
Agregar al panel del alumno una página "Mis Notas" que consolide su situación académica: por cada materia en la que está inscripto (vía padrón importado), muestra sus calificaciones agrupadas con porcentaje de aprobación.

## Por qué
El alumno no tenía visibilidad de su propio rendimiento desde el sistema. Toda la información existía en `EntradaPadron` y `Calificacion`, pero no había endpoint ni vista para el alumno.

## Scope
- Backend: nuevo endpoint `GET /api/v1/alumnos/me/situacion` (sin permiso extra, solo auth)
- Backend: `AlumnoService.get_situacion()`, `EntradaPadronRepository.list_all_by_hash_with_version()`
- Backend: schemas `SituacionAlumnoSchema`, `MateriaAlumnoItem`, `CalificacionAlumnoItem`
- Frontend: `MiSituacionPage.tsx`, `alumnoService.ts`, `useAlumno.ts`
- Frontend: ruta `/mis-notas` gateada con `coloquios:reservar`, ítem de menú en "Docencia"

## Fuera de scope
- Modificación de calificaciones por parte del alumno
- Notificaciones al actualizar calificaciones
