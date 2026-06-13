# Design: C-30 — Guardias

## Migración 017
- Revision: `b2c3d4e5f6a7`, down_revision: `7a8b9c0d1e2f`
- Agrega `guardias:ver` al catálogo de permisos
- Asigna `guardias:ver` → COORDINADOR, ADMIN
- Asigna `guardias:registrar` → COORDINADOR, ADMIN (visibilidad en menú + registro)

## GuardiasPage (doble vista)
Usa `useSession().permissions` para bifurcar la UI:
- `permissions.includes("guardias:registrar")` → muestra formulario de registro
- `permissions.includes("guardias:ver")` → muestra filtros de materia/cohorte

La misma llamada al backend (`GET /api/v1/guardias`) devuelve lo correcto según el rol:
- TUTOR/PROFESOR sin `guardias:ver` → solo sus propias guardias
- COORDINADOR/ADMIN con `guardias:ver` → todas las guardias del tenant

Campos del formulario: materia (select), fecha y hora (datetime-local), duración en minutos, notas.
Tabla: materia (nombre buscado de la lista), fecha/hora, duración, notas.

## Servicio
`features/guardias/services/guardiasService.ts` — GET + POST `/api/v1/guardias`

## Hooks
`features/guardias/hooks/useGuardias.ts` — `useGuardiasQuery` + `useCreateGuardia`
