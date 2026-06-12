# Proposal: C-26 — gestion-asignaciones-ui

## Qué

Formulario de nueva asignación individual en la página Coordinación → Equipos, con selección de docente, rol, materia, cohorte y vigencia. Corrección del endpoint de roles para que sea accesible por usuarios con `equipos:asignar`.

## Por qué

La página de Equipos solo listaba asignaciones existentes. Para asignar un rol a un usuario nuevo (ej: profesorPablo) era necesario ir a la DB directamente. Sin asignación, un usuario creado por el admin no ve ningún menú al iniciar sesión, porque los permisos se resuelven exclusivamente via `Asignacion → Rol → RolPermiso → Permiso`.

## Alcance

**Backend:**
- `GET /api/v1/rbac/roles`: cambiado de `rbac:admin` a `require_any_permission("rbac:admin", "equipos:asignar")` para que ADMIN y COORDINADOR puedan listar roles disponibles

**Frontend:**
- Botón "Nueva asignación" en EquiposPage
- Formulario con dropdowns: Docente (usuarios activos), Rol (catálogo del tenant), Materia (opcional), Cohorte (opcional), Desde (fecha, default hoy), Hasta (fecha, opcional)
- `postAsignacion` service + `useCrearAsignacion` hook apuntando a `POST /api/v1/asignaciones/`
- `getRoles` service + `useRoles` hook apuntando a `GET /api/v1/rbac/roles`

## Comportamiento documentado

Según el modelo de datos (KB §04): `materia_id` es nullable — solo requerido para roles que trabajan en una materia específica (PROFESOR, TUTOR). Un docente puede tener múltiples asignaciones vigentes simultáneas (RN-33: acumulación de plus por N comisiones).
