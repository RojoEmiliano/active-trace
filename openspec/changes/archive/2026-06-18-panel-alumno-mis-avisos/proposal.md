# Proposal — panel-alumno-mis-avisos

## Qué
Agregar al panel del alumno una página "Mis Avisos" que muestre el feed de avisos institucionales vigentes, con soporte para confirmar lectura (`requiere_ack=True`).

## Por qué
El backend de avisos (C-15) ya existía y exponía `GET /api/v1/avisos/` sin permiso adicional (solo auth). El alumno no tenía forma de ver esos avisos desde la UI.

## Scope
- Backend: migration seed 026 — inserta un aviso global de bienvenida (`alcance=Global`, `requiere_ack=True`) para testing
- Frontend: `MisAvisosPage.tsx` con cards de severidad y botón "Confirmar lectura" (idempotente)
- Frontend: `useMisAvisos()` en `useAlumno.ts` (reutiliza `getAvisos()` del servicio de coordinación)
- Frontend: ruta `/mis-avisos` gateada con `coloquios:reservar`, ítem 🔔 en sección "Docencia"

## Fuera de scope
- Creación de avisos desde el panel alumno
- Filtrado por materia o cohorte para el alumno (en MVP usa solo alcance Global)
