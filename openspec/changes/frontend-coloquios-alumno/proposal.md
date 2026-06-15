# Proposal: frontend-coloquios-alumno

**Change**: `frontend-coloquios-alumno`
**Type**: feat
**Governance**: BAJO
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

El backend implementa el flujo completo de reservas de coloquio para el rol ALUMNO: `GET /api/v1/coloquios/mis-reservas` (ver reservas propias), `POST /api/v1/coloquios/convocatorias/{id}/reservas` (reservar turno) y `DELETE /api/v1/coloquios/reservas/{id}` (cancelar reserva). Todos estos endpoints requieren el permiso `coloquios:reservar`, asignado al rol ALUMNO según la migración `backend/alembic/versions/20260613_0001_015_coloquios_permisos.py`.

Sin embargo, la SPA solo tiene el módulo `features/coordinacion/coloquios/` que es exclusivo para COORDINADOR/ADMIN (requiere `coloquios:gestionar`). El ALUMNO no tiene ninguna pantalla para ver las convocatorias disponibles en su cohorte, reservar un turno ni ver/cancelar su reserva actual.

Este change crea un módulo nuevo `features/coloquios/` para el rol ALUMNO, independiente del módulo de coordinación existente. Incluye servicio, hook, página y ruta bajo `/mis-coloquios`. La página muestra convocatorias disponibles (obtenidas del endpoint de convocatorias, filtradas para el alumno) y la reserva actual del alumno con opción de cancelar.

**Success looks like**:
- Un usuario con rol ALUMNO ve la entrada "Mis Coloquios" en el menú.
- La página `/mis-coloquios` muestra las convocatorias disponibles y la reserva activa del alumno (si la tiene).
- El alumno puede reservar un turno en una convocatoria disponible (si no tiene reserva activa).
- El alumno puede cancelar su reserva activa.
- La identidad del alumno viene exclusivamente de la sesión JWT — no hay ningún campo de formulario para ingresar IDs.

---

## 2. Scope

### Commit 1: `feat(ui): tipos para coloquios del alumno`
- `frontend/src/features/coloquios/types/index.ts` — NUEVO archivo con interfaces:
  - `ConvocatoriaDisponible { id: string; materia_id: string; instancia: string; fecha_inicio: string; cupos_por_dia: number; dias_disponibles: number }`
  - `ReservaAlumno { id: string; evaluacion_id: string; fecha_hora: string; estado: "Activa" | "Cancelada" | "Confirmada" }`

### Commit 2: `feat(ui): coloquioAlumnoService`
- `frontend/src/features/coloquios/services/coloquioAlumnoService.ts` — NUEVO archivo:
  - `getMisReservas(): Promise<ReservaAlumno[]>` — GET `/api/v1/coloquios/mis-reservas`
  - `getConvocatoriasDisponibles(): Promise<ConvocatoriaDisponible[]>` — GET `/api/v1/coloquios/convocatorias` (el endpoint de coordinación devuelve convocatorias del tenant; el alumno verá las de su cohorte si el backend las filtra, o todas si no)
  - `reservarTurno(evaluacionId: string, fechaHora: string): Promise<ReservaAlumno>` — POST `/api/v1/coloquios/convocatorias/{evaluacionId}/reservas`
  - `cancelarReserva(reservaId: string): Promise<void>` — DELETE `/api/v1/coloquios/reservas/{reservaId}`

### Commit 3: `feat(ui): useColoquiosAlumno hook`
- `frontend/src/features/coloquios/hooks/useColoquiosAlumno.ts` — NUEVO archivo:
  - `useMisReservas()` — TanStack Query, `queryKey: ['mis-reservas-coloquio']`
  - `useConvocatoriasDisponibles()` — TanStack Query, `queryKey: ['convocatorias-disponibles']`
  - Mutations: `useReservarTurno()` y `useCancelarReserva()` — ambas invalidan `['mis-reservas-coloquio']` en `onSuccess`

### Commit 4: `feat(ui): ColoquiosAlumnoPage`
- `frontend/src/features/coloquios/pages/ColoquiosAlumnoPage.tsx` — NUEVO archivo:
  - Sección "Mi Reserva Activa": card con los datos de la reserva y botón "Cancelar Reserva" (si tiene reserva activa)
  - Sección "Turnos Disponibles": lista de convocatorias con botón "Reservar" por ítem (deshabilitado si ya tiene reserva activa)
  - Sin `any`, sin class components, <200 LOC

### Commit 5: `feat(ui): ruta y menú para coloquios del alumno`
- `frontend/src/app/router.tsx` — agregar ruta `/mis-coloquios` apuntando a `ColoquiosAlumnoPage`
- `frontend/src/app/menuConfig.ts` — agregar entrada `{ label: "Mis Coloquios", icon: "📝", path: "/mis-coloquios", requiredPermission: "coloquios:reservar" }`

---

## 3. Out of Scope

- No modificar el módulo `features/coordinacion/coloquios/` — el módulo del alumno es completamente independiente.
- No implementar selector de fecha/hora en el formulario de reserva en esta iteración — el MVP reserva un turno en la convocatoria y el backend asigna el próximo slot disponible con `body.fecha_hora` que puede ser null/undefined si el backend lo soporta. Verificar el schema `ReservaCreate` antes de implementar.
- Notificaciones push o tiempo real cuando cambia el estado de la reserva.
- Tests E2E de frontend.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| `GET /api/v1/coloquios/convocatorias` requiere `coloquios:gestionar`, no `coloquios:reservar` | Leer `backend/app/api/v1/routers/coloquios/convocatorias.py` — confirma que requiere `coloquios:gestionar`. Si el ALUMNO no puede listar convocatorias, hay que usar `mis-reservas` como fuente y derivar la info de convocatoria de ahí, o pedir al backend un endpoint público para el alumno |
| `ReservaCreate` requiere `fecha_hora` y el alumno debe elegir un horario específico | Leer `backend/app/schemas/coloquio.py` para confirmar si `fecha_hora` es obligatorio u opcional. Si es obligatorio, la página debe incluir un selector de fecha/hora |
| El ALUMNO intenta reservar cuando ya tiene reserva activa — el backend devuelve 409 | Deshabilitar el botón "Reservar" cuando `useMisReservas()` devuelve una reserva con `estado === "Activa"`; mostrar mensaje de error si igual llega un 409 |
