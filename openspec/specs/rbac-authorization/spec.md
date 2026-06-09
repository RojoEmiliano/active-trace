# Spec: rbac-authorization

Introduced by change `rbac-permisos-finos` (C-04). Modified by changes `audit-log` (C-05), `usuarios-y-asignaciones` (C-07).

## Requirements

### Requirement: Resolución de permisos efectivos server-side
El sistema SHALL resolver los permisos efectivos de un usuario autenticado en cada request, como la unión de los permisos de todos sus roles vigentes, acotada por el `tenant_id` del JWT. La resolución SHALL consultar la base de datos; los permisos no SHALL almacenarse en el JWT.

#### Scenario: Permisos son la unión de todos los roles del usuario
- **WHEN** un usuario tiene rol PROFESOR (con permiso `calificaciones:importar`) y rol COORDINADOR (con permiso `equipos:asignar`)
- **THEN** el usuario posee ambos permisos efectivos y puede acceder a endpoints que los requieren

#### Scenario: Permisos están acotados al tenant del usuario
- **WHEN** un usuario de tenant A tiene permiso `calificaciones:importar` en tenant A
- **THEN** ese permiso no le otorga acceso a endpoints de tenant B

#### Scenario: Cambio de rol se refleja en el siguiente request
- **WHEN** un ADMIN revoca un rol de un usuario y el usuario realiza un nuevo request (con el mismo access token válido)
- **THEN** el usuario ya no posee los permisos del rol revocado en ese request

### Requirement: Guard `require_permission` fail-closed
El sistema SHALL proveer una FastAPI Dependency `require_permission("modulo:accion")` que proteja endpoints individuales. Si el usuario autenticado no posee el permiso requerido, el guard SHALL retornar HTTP 403. El guard nunca SHALL retornar HTTP 401 por falta de permiso (401 es exclusivo de autenticación fallida). Sin declaración explícita de `require_permission` en un endpoint → el endpoint NO está protegido por RBAC (el desarrollador es responsable de agregar el guard).

#### Scenario: Usuario con permiso accede al endpoint
- **WHEN** un usuario con permiso `calificaciones:importar` realiza un request a un endpoint protegido con `require_permission("calificaciones:importar")`
- **THEN** el sistema procesa el request normalmente

#### Scenario: Usuario sin permiso recibe 403
- **WHEN** un usuario sin permiso `calificaciones:importar` realiza un request a un endpoint protegido con `require_permission("calificaciones:importar")`
- **THEN** el sistema retorna HTTP 403 con mensaje de error descriptivo

#### Scenario: Token inválido retorna 401, no 403
- **WHEN** un request llega con un JWT inválido o expirado a un endpoint con `require_permission`
- **THEN** el sistema retorna HTTP 401 (error de autenticación, elevado por `get_current_user` antes de que `require_permission` evalúe)

#### Scenario: Endpoint sin `require_permission` es accesible a cualquier usuario autenticado
- **WHEN** un endpoint no declara `require_permission` pero sí declara `get_current_user`
- **THEN** cualquier usuario autenticado puede acceder independientemente de sus roles

### Requirement: Vigencia de asignaciones condiciona permisos
El sistema SHALL respetar la vigencia temporal de las asignaciones de roles (fecha `desde` y `hasta`). Un usuario SHALL ejercer los permisos de un rol solo mientras su asignación esté vigente (`desde <= fecha_actual <= hasta`, donde `hasta = NULL` significa abierta). Una asignación vencida no otorga permisos pero se conserva en el histórico.

#### Scenario: Asignación vigente otorga permisos
- **WHEN** un usuario tiene una asignación de rol con `desde <= hoy <= hasta`
- **THEN** el guard `require_permission` reconoce los permisos de ese rol como efectivos

#### Scenario: Asignación vencida no otorga permisos
- **WHEN** un usuario tiene una asignación con `hasta < hoy`
- **THEN** el guard `require_permission` no reconoce esa asignación; si es la única fuente del permiso, retorna HTTP 403

#### Scenario: Asignación futura no otorga permisos todavía
- **WHEN** un usuario tiene una asignación con `desde > hoy`
- **THEN** el guard `require_permission` no reconoce esa asignación como vigente

### Requirement: Semántica `(propio)` resuelta en Service layer
Los permisos marcados como `(propio)` en la matriz de roles (e.g., `calificaciones:importar (propio)`) SHALL ser tratados por el guard como el permiso base sin el sufijo (e.g., `calificaciones:importar`). La restricción de "solo sus propios datos" SHALL ser responsabilidad de la capa Service, que filtra los recursos por asignación del usuario autenticado. El guard no SHALL implementar lógica de ownership.

#### Scenario: Guard pasa con permiso base; Service filtra por propiedad
- **WHEN** un PROFESOR (con `calificaciones:importar (propio)`) realiza una operación sobre su comisión
- **THEN** el guard `require_permission("calificaciones:importar")` pasa, y el Service valida que la comisión pertenece al PROFESOR antes de proceder

#### Scenario: COORDINADOR con permiso global accede a cualquier recurso
- **WHEN** un COORDINADOR (con `calificaciones:importar` global) realiza la misma operación
- **THEN** el guard pasa y el Service no restringe por ownership

### Requirement: Catálogo de permisos — adición de impersonacion:usar
El catálogo global de permisos SHALL incluir el permiso `impersonacion:usar` como entry del sistema. Este permiso controla el acceso al endpoint `POST /api/v1/auth/impersonar/{target_id}`. Solo los roles con este permiso asignado podrán iniciar sesiones de impersonación. El rol ADMIN SHALL tener este permiso asignado en el seed de la migración `004_audit_log.py`.

#### Scenario: ADMIN posee permiso impersonacion:usar por defecto
- **WHEN** la migración 004 es aplicada
- **THEN** el permiso `impersonacion:usar` existe en la tabla `permisos` y está asignado al rol ADMIN de todos los tenants existentes

#### Scenario: Rol sin permiso no puede impersonar
- **WHEN** un usuario con rol COORDINADOR (sin `impersonacion:usar`) intenta `POST /auth/impersonar/{target_id}`
- **THEN** el guard `require_permission("impersonacion:usar")` retorna HTTP 403

### Requirement: Catálogo de permisos — adición de estructura:gestionar
El catálogo global de permisos SHALL incluir el permiso `estructura:gestionar` como entry del sistema. Este permiso controla el acceso a todos los endpoints de ABM de estructura académica (`/api/v1/admin/carreras`, `/api/v1/admin/cohortes`, `/api/v1/admin/materias`). Solo el rol ADMIN SHALL tener este permiso asignado en el seed de la migración `005_estructura_academica.py`.

#### Scenario: ADMIN posee permiso estructura:gestionar por defecto
- **WHEN** la migración 005 es aplicada
- **THEN** el permiso `estructura:gestionar` existe en la tabla `permisos` y está asignado al rol ADMIN de todos los tenants existentes

#### Scenario: Rol sin permiso no puede acceder al ABM de estructura
- **WHEN** un usuario con rol COORDINADOR (sin `estructura:gestionar`) intenta `GET /api/v1/admin/carreras`
- **THEN** el guard `require_permission("estructura:gestionar")` retorna HTTP 403

### Requirement: Catálogo de permisos — adición de usuarios:gestionar
El catálogo global de permisos SHALL incluir el permiso `usuarios:gestionar` como entry del sistema. Este permiso controla el acceso a todos los endpoints de ABM de usuarios (`/api/v1/admin/usuarios`). Solo el rol ADMIN SHALL tener este permiso asignado en el seed de la migración `006_usuarios_y_asignaciones.py`.

#### Scenario: ADMIN posee permiso usuarios:gestionar por defecto
- **WHEN** la migración 006 es aplicada
- **THEN** el permiso `usuarios:gestionar` existe en la tabla `permisos` y está asignado al rol ADMIN de todos los tenants existentes

#### Scenario: Rol sin permiso no puede acceder al ABM de usuarios
- **WHEN** un usuario con rol COORDINADOR (sin `usuarios:gestionar`) intenta `GET /api/v1/admin/usuarios`
- **THEN** el guard `require_permission("usuarios:gestionar")` retorna HTTP 403

### Requirement: Catálogo de permisos — adición de equipos:asignar
El catálogo global de permisos SHALL incluir el permiso `equipos:asignar` como entry del sistema. Este permiso controla el acceso a todos los endpoints de CRUD de asignaciones (`/api/v1/asignaciones`). Los roles ADMIN y COORDINADOR SHALL tener este permiso asignado en el seed de la migración `006_usuarios_y_asignaciones.py`.

#### Scenario: ADMIN y COORDINADOR poseen permiso equipos:asignar por defecto
- **WHEN** la migración 006 es aplicada
- **THEN** el permiso `equipos:asignar` existe en la tabla `permisos` y está asignado a los roles ADMIN y COORDINADOR de todos los tenants existentes

#### Scenario: Rol sin permiso no puede gestionar asignaciones
- **WHEN** un usuario con rol PROFESOR (sin `equipos:asignar`) intenta `POST /api/v1/asignaciones`
- **THEN** el guard `require_permission("equipos:asignar")` retorna HTTP 403

### Requirement: RBAC resuelve permisos desde Asignacion con vigencia temporal
El sistema SHALL resolver los permisos efectivos de un usuario usando la tabla `asignaciones` como fuente, filtrando por `desde <= now() AND (hasta IS NULL OR hasta >= now())`. Una asignación vencida (`hasta < now()`) SHALL ser excluida del cómputo de permisos efectivos aunque permanezca en el histórico.

#### Scenario: Permisos resueltos desde Asignacion vigente
- **WHEN** un usuario tiene una `Asignacion` vigente (`desde <= hoy <= hasta`) con `rol_id` que tiene permisos asociados
- **THEN** esos permisos son incluidos en los permisos efectivos del usuario para el request

#### Scenario: Asignacion vencida excluida del cómputo
- **WHEN** un usuario tiene solo `Asignacion` con `hasta < hoy` para un rol dado
- **THEN** los permisos de ese rol no son computados como efectivos; si es el único rol, retorna HTTP 403
