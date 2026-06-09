## ADDED Requirements

### Requirement: Catálogo de permisos — adición de usuarios:gestionar
El catálogo global de permisos SHALL incluir el permiso `usuarios:gestionar` como entry del sistema. Este permiso controla el acceso a todos los endpoints de ABM de usuarios (`/api/v1/admin/usuarios`). Solo el rol ADMIN SHALL tener este permiso asignado en el seed de la migración `006_usuarios_y_asignaciones.py`.

#### Scenario: ADMIN posee permiso usuarios:gestionar por defecto
- **WHEN** la migración 006 es aplicada
- **THEN** el permiso `usuarios:gestionar` existe en la tabla `permisos` y está asignado al rol ADMIN de todos los tenants existentes

#### Scenario: Rol sin permiso no puede acceder al ABM de usuarios
- **WHEN** un usuario con rol COORDINADOR (sin `usuarios:gestionar`) intenta `GET /api/v1/admin/usuarios`
- **THEN** el guard `require_permission("usuarios:gestionar")` retorna HTTP 403

---

### Requirement: Catálogo de permisos — adición de equipos:asignar
El catálogo global de permisos SHALL incluir el permiso `equipos:asignar` como entry del sistema. Este permiso controla el acceso a todos los endpoints de CRUD de asignaciones (`/api/v1/asignaciones`). Los roles ADMIN y COORDINADOR SHALL tener este permiso asignado en el seed de la migración `006_usuarios_y_asignaciones.py`.

#### Scenario: ADMIN y COORDINADOR poseen permiso equipos:asignar por defecto
- **WHEN** la migración 006 es aplicada
- **THEN** el permiso `equipos:asignar` existe en la tabla `permisos` y está asignado a los roles ADMIN y COORDINADOR de todos los tenants existentes

#### Scenario: Rol sin permiso no puede gestionar asignaciones
- **WHEN** un usuario con rol PROFESOR (sin `equipos:asignar`) intenta `POST /api/v1/asignaciones`
- **THEN** el guard `require_permission("equipos:asignar")` retorna HTTP 403

---

### Requirement: RBAC resuelve permisos desde Asignacion con vigencia temporal
El sistema SHALL resolver los permisos efectivos de un usuario usando la tabla `asignaciones` como fuente, filtrando por `desde <= now() AND (hasta IS NULL OR hasta >= now())`. Una asignación vencida (`hasta < now()`) SHALL ser excluida del cómputo de permisos efectivos aunque permanezca en el histórico.

#### Scenario: Permisos resueltos desde Asignacion vigente
- **WHEN** un usuario tiene una `Asignacion` vigente (`desde <= hoy <= hasta`) con `rol_id` que tiene permisos asociados
- **THEN** esos permisos son incluidos en los permisos efectivos del usuario para el request

#### Scenario: Asignacion vencida excluida del cómputo
- **WHEN** un usuario tiene solo `Asignacion` con `hasta < hoy` para un rol dado
- **THEN** los permisos de ese rol no son computados como efectivos; si es el único rol, retorna HTTP 403
