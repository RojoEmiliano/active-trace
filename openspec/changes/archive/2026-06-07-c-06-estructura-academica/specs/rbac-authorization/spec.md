## ADDED Requirements

### Requirement: Catálogo de permisos — adición de estructura:gestionar
El catálogo global de permisos SHALL incluir el permiso `estructura:gestionar` como entry del sistema. Este permiso controla el acceso a todos los endpoints de ABM de estructura académica (`/api/v1/admin/carreras`, `/api/v1/admin/cohortes`, `/api/v1/admin/materias`). Solo el rol ADMIN SHALL tener este permiso asignado en el seed de la migración `005_estructura_academica.py`.

#### Scenario: ADMIN posee permiso estructura:gestionar por defecto
- **WHEN** la migración 005 es aplicada
- **THEN** el permiso `estructura:gestionar` existe en la tabla `permisos` y está asignado al rol ADMIN de todos los tenants existentes

#### Scenario: Rol sin permiso no puede acceder al ABM de estructura
- **WHEN** un usuario con rol COORDINADOR (sin `estructura:gestionar`) intenta `GET /api/v1/admin/carreras`
- **THEN** el guard `require_permission("estructura:gestionar")` retorna HTTP 403
