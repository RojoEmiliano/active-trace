## 1. Backend — repository

- [x] 1.1 Agregar `list_evaluacion_ids_por_alumno(alumno_id) -> set[uuid.UUID]` en `EvaluacionAlumnoRepository`

## 2. Backend — servicio

- [x] 2.1 Agregar `listar_mis_convocatorias(alumno_id)` en `ColoquioService` — filtra por `ids_habilitadas`, reutiliza `_build_convocatoria_out`

## 3. Backend — router

- [x] 3.1 Agregar `GET /convocatorias/mis-convocatorias` (requiere `coloquios:reservar`) ANTES del path param `{evaluacion_id}`
- [x] 3.2 Cambiar `GET /convocatorias` de `require_any_permission` a solo `require_permission("coloquios:gestionar")`

## 4. Frontend — servicio y hook

- [x] 4.1 Agregar `getMisConvocatorias()` en `coloquioAlumnoService.ts` apuntando a `/convocatorias/mis-convocatorias`
- [x] 4.2 Actualizar `useConvocatoriasAlumno` para llamar `getMisConvocatorias` (eliminar import de `coloquiosService`)

## 5. Frontend — página refactorizada

- [x] 5.1 Reemplazar `reservaActiva` (find) por `reservasActivas` (filter) — soportar múltiples reservas activas
- [x] 5.2 Agregar `ambosListos = !isLoading && !loadingConvocatorias` — no renderizar select hasta que ambas queries terminen
- [x] 5.3 `convocatoriasDisponibles` excluye convocatorias con reserva activa (`reservadasIds` set)
- [x] 5.4 Eliminar `datetime-local` — mostrar `fecha_inicio` como texto read-only, enviarlo en `onSubmit` vía `conv.fecha_inicio`
- [x] 5.5 `ReservaCard` muestra nombre de instancia (de `convLookup`) en vez de UUID
- [x] 5.6 Mensaje correcto cuando no quedan convocatorias disponibles: distingue "no hay convocatorias" de "ya reservaste todas"
