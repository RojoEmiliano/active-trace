# Proposal — fix-coloquios-mis-convocatorias

## Qué
Corregir `ColoquiosAlumnoPage` para que el alumno solo vea las convocatorias para las que está habilitado, y mejorar el UX del formulario de reserva.

## Por qué
`GET /api/v1/coloquios/convocatorias` devolvía TODAS las convocatorias del tenant. Al intentar reservar una en la que no estaba importado, el backend rechazaba con 403. El alumno veía todas pero solo podía reservar algunas — confuso e incorrecto.

Problemas adicionales de UX:
- El formulario tenía un `datetime-local` editable que no tiene sentido (la fecha está fijada por el coordinador)
- Con una reserva activa se ocultaba todo el formulario, bloqueando reservas para otras materias
- En las cards se mostraba el UUID de la convocatoria en vez del nombre

## Scope
- Backend: `EvaluacionAlumnoRepository.list_evaluacion_ids_por_alumno()`
- Backend: `ColoquioService.listar_mis_convocatorias(alumno_id)`
- Backend: `GET /api/v1/coloquios/convocatorias/mis-convocatorias` (requiere `coloquios:reservar`)
- Backend: `GET /api/v1/coloquios/convocatorias` restringido a `coloquios:gestionar`
- Frontend: `getMisConvocatorias()` en `coloquioAlumnoService.ts`
- Frontend: `useConvocatoriasAlumno` actualizado al nuevo endpoint
- Frontend: `ColoquiosAlumnoPage` refactorizado — múltiples reservas, filtro, fecha fija, nombres en cards

## Fuera de scope
- Selección de horario dentro de la ventana de días disponibles
