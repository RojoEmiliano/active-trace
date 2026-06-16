# Tasks: frontend-coloquios-alumno

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~220 frontend (TS + TSX) |
| Suggested split | Single PR (5 commits atómicos) |

---

## Phase 1: Pre-lectura obligatoria (no omitir)

- [ ] 1.1 Leer `backend/app/schemas/coloquio.py` para confirmar la estructura de `ReservaCreate` (especialmente si `fecha_hora` es obligatorio y el formato esperado) y `ReservaOut` (los campos del response)
- [ ] 1.2 Leer `backend/app/api/v1/routers/coloquios/reservas.py` para confirmar los paths exactos y el permiso requerido (`coloquios:reservar`)
- [ ] 1.3 Leer `frontend/src/features/coordinacion/coloquios/services/coloquiosService.ts` para entender el patrón del módulo de coordinación y verificar que el nuevo módulo es independiente
- [ ] 1.4 Leer `frontend/src/features/guardias/` (como referencia de un módulo simple de rol específico) para copiar el patrón estructural

## Phase 2: Tipos TypeScript

- [ ] 2.1 Crear `frontend/src/features/coloquios/types/index.ts` con la interfaz `ReservaAlumno` (ajustar campos según lo leído en la tarea 1.1 — especialmente `estado` y `fecha_hora`)
- [ ] 2.2 Verificar `npx tsc --noEmit` sin errores

## Phase 3: Service

- [ ] 3.1 Crear `frontend/src/features/coloquios/services/coloquioAlumnoService.ts` con las tres funciones: `getMisReservas()`, `reservarTurno(evaluacionId, fechaHora)`, `cancelarReserva(reservaId)`
- [ ] 3.2 Verificar que el body del POST a `/convocatorias/{id}/reservas` NO incluye `alumno_id` — solo `fecha_hora` (la identidad viene del JWT)
- [ ] 3.3 Verificar que el DELETE a `/reservas/{id}` no tiene body
- [ ] 3.4 `npx tsc --noEmit` sin errores

## Phase 4: Hooks TanStack Query

- [ ] 4.1 Crear `frontend/src/features/coloquios/hooks/useColoquiosAlumno.ts` con:
  - `useMisReservas()` — `useQuery` con `queryKey: ["mis-reservas-coloquio"]`
  - `useReservarTurno()` — `useMutation` que invalida `["mis-reservas-coloquio"]` en `onSuccess`
  - `useCancelarReserva()` — `useMutation` que invalida `["mis-reservas-coloquio"]` en `onSuccess`
- [ ] 4.2 `npx tsc --noEmit` sin errores

## Phase 5: Página ColoquiosAlumnoPage

- [ ] 5.1 Crear `frontend/src/features/coloquios/pages/ColoquiosAlumnoPage.tsx`:
  - Consumir `useMisReservas()` para obtener las reservas del alumno
  - Mostrar estado de carga (spinner) mientras `isLoading`
  - Mostrar mensaje de error si `isError`
  - Si hay reserva activa: mostrar card con datos de la reserva + botón "Cancelar Reserva" que llama `useCancelarReserva()`
  - Si no hay reserva activa: mostrar formulario con dos campos (`evaluacion_id` como input UUID, `fecha_hora` como `<input type="datetime-local">`) + botón "Reservar" que llama `useReservarTurno()`
  - Si `useCancelarReserva` o `useReservarTurno` devuelven error 409: mostrar mensaje "Ya tenés una reserva activa"
  - Sin `any`, sin class components, <200 LOC

## Phase 6: Ruta y menú

- [ ] 6.1 Leer `frontend/src/app/router.tsx` para entender la estructura de rutas y ubicar dónde agregar la nueva ruta
- [ ] 6.2 Agregar ruta `/mis-coloquios` en `router.tsx` apuntando a `ColoquiosAlumnoPage`
- [ ] 6.3 Leer `frontend/src/app/menuConfig.ts` (ya leído anteriormente)
- [ ] 6.4 Agregar entrada `{ label: "Mis Coloquios", icon: "📝", path: "/mis-coloquios", requiredPermission: "coloquios:reservar" }` en `MENU_ITEMS`

## Verification

- [ ] V1 `cd frontend && npx tsc --noEmit` sin errores de tipo en archivos nuevos
- [ ] V2 Con usuario ALUMNO (con permiso `coloquios:reservar`): menú muestra "Mis Coloquios"
- [ ] V3 Con usuario ALUMNO: navegar a `/mis-coloquios` — página carga sin errores de JS
- [ ] V4 Con usuario COORDINADOR (sin `coloquios:reservar`): entrada "Mis Coloquios" no visible en menú
- [ ] V5 Inspeccionar Network tab al hacer "Reservar": el request POST NO incluye `alumno_id` en el body
- [ ] V6 Al cancelar una reserva activa: la card desaparece y aparece el formulario de reserva (invalidación de cache correcta)
