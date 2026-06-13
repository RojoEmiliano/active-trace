# Design: C-27 — Mis Equipos (vista docente)

## Backend

### Permiso nuevo
`equipos:ver-propios` — permite ver las propias asignaciones. No protege el endpoint (que ya es solo-auth) sino que actúa como señal RBAC para el frontend.

### Migración 016
- Revision ID: `a1b2c3d4e5f6`
- Down revision: `f9a8b7c6d5e4` (015_coloquios_permisos)
- Inserta `equipos:ver-propios` en catálogo `permisos`
- Asigna a: TUTOR, PROFESOR, NEXO, COORDINADOR, ADMIN

### Endpoint existente (sin cambios)
`GET /api/v1/equipos/mis-asignaciones` — solo `get_current_user`, devuelve `list[AsignacionRead]`. Soporta filtros opcionales por querystring.

## Frontend

### Componente
`features/coordinacion/equipos/pages/MisEquiposPage.tsx`
- Hook: `useMisAsignaciones()` (ya existe en `useEquipos.ts`)
- Toggle "Solo vigentes" filtra client-side (`estado_vigencia === "vigente"`)
- Tabla: Materia, Cohorte, Rol, Desde, Hasta, Estado (badge)
- Estado vacío: "No tenés asignaciones activas."
- Read-only (sin botones de edición)

### Router
Ruta `/mis-equipos` con `<RequireAuth permission="equipos:ver-propios">`.

### Menu
Entrada "Mis Equipos" (icono 📋) con `requiredPermission: "equipos:ver-propios"`.
Aparece antes de "Coordinación" en el menú.
