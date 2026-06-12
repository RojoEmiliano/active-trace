# Design: C-26 — gestion-asignaciones-ui

## Decisiones técnicas

### Backend — abrir endpoint de roles
`GET /api/v1/rbac/roles` requería `rbac:admin`. ADMIN y COORDINADOR no tienen ese permiso pero sí tienen `equipos:asignar`. Cambio mínimo: `require_any_permission("rbac:admin", "equipos:asignar")`.

### Frontend — arquitectura del formulario
El formulario vive en `EquiposPage` (inline, no modal ni página separada) por simplicidad. Tres queries en paralelo al abrir: usuarios activos, roles del tenant, cohortes. Materia también se carga de `useMaterias()` (ya existía en `useAdmin`).

El payload para `POST /api/v1/asignaciones/` omite los campos opcionales vacíos (`materia_id`, `cohorte_id`, `carrera_id`, `hasta`) usando spread condicional.

### Múltiples asignaciones por usuario
El modelo lo soporta: no hay constraint de unicidad en `(usuario_id, materia_id)`. Un PROFESOR puede tener dos asignaciones vigentes para dos materias distintas. RN-33 asume esto explícitamente para el cálculo de plus.

### Flujo de acceso post-asignación
Sin asignación → usuario sin permisos → menú vacío al login. Con asignación vigente → `_get_permisos_efectivos` resuelve `Asignacion → Rol → RolPermiso → Permiso` → menú poblado.

## Archivos modificados

| Archivo | Cambio |
|---------|--------|
| `backend/app/api/v1/routers/rbac.py` | `require_any_permission` en `GET /roles` |
| `frontend/.../equiposService.ts` | `getRoles`, `postAsignacion`, tipos `RolItem`, `AsignacionCreatePayload` |
| `frontend/.../useEquipos.ts` | `useRoles`, `useCrearAsignacion` |
| `frontend/.../EquiposPage.tsx` | Formulario nueva asignación con docente, rol, materia, cohorte, vigencia |
