# Spec: rbac-authorization (delta)

Modified by change `audit-log` (C-05).
Base spec introduced by change `rbac-permisos-finos` (C-04) at `openspec/specs/rbac-authorization/spec.md`.

## MODIFIED Requirements

### Requirement: Catálogo de permisos — adición de impersonacion:usar

El catálogo global de permisos SHALL incluir el permiso `impersonacion:usar` como nuevo entry.

Este permiso controla el acceso al endpoint `POST /api/v1/auth/impersonar/{target_id}`. Solo los roles con este permiso asignado podrán iniciar sesiones de impersonación. El rol ADMIN SHALL tener este permiso asignado en el seed de la migración `004_audit_log.py`.

El resto de los requisitos de `rbac-authorization` (resolución de permisos, guard fail-closed, vigencia de asignaciones, semántica `(propio)`) continúan vigentes sin modificación.

#### Scenario: ADMIN tiene permiso impersonacion:usar
- **WHEN** un usuario con rol ADMIN solicita `GET /api/v1/rbac/permisos`
- **THEN** la lista incluye el string `impersonacion:usar`

#### Scenario: impersonacion:usar es parte del seed de migración 004
- **WHEN** `alembic upgrade head` aplica la migración `004_audit_log`
- **THEN** el permiso `impersonacion:usar` existe en la tabla `permisos` y está asignado al rol ADMIN de todos los tenants existentes

#### Scenario: Rol sin impersonacion:usar no puede impersonar
- **WHEN** un usuario con rol COORDINADOR (sin `impersonacion:usar`) intenta `POST /auth/impersonar/{target_id}`
- **THEN** el guard `require_permission("impersonacion:usar")` retorna HTTP 403
