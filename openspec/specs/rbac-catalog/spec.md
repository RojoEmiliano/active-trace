# Spec: rbac-catalog

Introduced by change `rbac-permisos-finos` (C-04).

## Requirements

### Requirement: Catálogo de permisos del sistema
El sistema SHALL mantener un catálogo global de permisos atómicos expresados como strings `modulo:accion` (e.g., `calificaciones:importar`, `liquidaciones:cerrar`). Este catálogo es definido por el producto y no es editable por los tenants. El seed inicial SHALL incluir todos los permisos de la matriz base de `03_actores_y_roles.md §3.3`.

#### Scenario: El catálogo de permisos es accesible
- **WHEN** un usuario ADMIN solicita `GET /api/v1/rbac/permisos`
- **THEN** el sistema retorna la lista completa de strings de permiso con HTTP 200

#### Scenario: Un no-ADMIN no puede listar permisos del sistema
- **WHEN** un usuario sin permiso `rbac:admin` solicita `GET /api/v1/rbac/permisos`
- **THEN** el sistema retorna HTTP 403

### Requirement: Catálogo de roles administrable por tenant
El sistema SHALL mantener un catálogo de roles por tenant. Cada rol tiene un nombre único dentro del tenant, una descripción opcional y una lista de permisos asignados. Los 7 roles del dominio (ALUMNO, TUTOR, PROFESOR, COORDINADOR, NEXO, ADMIN, FINANZAS) SHALL estar presentes como seed en cada tenant.

#### Scenario: ADMIN crea un rol personalizado
- **WHEN** un usuario con permiso `rbac:admin` envía `POST /api/v1/rbac/roles` con nombre y descripción válidos
- **THEN** el sistema crea el rol en el tenant del usuario autenticado y retorna HTTP 201 con el rol creado

#### Scenario: No se pueden crear roles en otro tenant
- **WHEN** un usuario ADMIN de tenant A intenta crear un rol
- **THEN** el rol se crea únicamente en el tenant A, derivado del JWT — nunca en otro tenant

#### Scenario: Nombre de rol duplicado en el mismo tenant es rechazado
- **WHEN** un usuario ADMIN envía `POST /api/v1/rbac/roles` con un nombre ya existente en su tenant
- **THEN** el sistema retorna HTTP 409

#### Scenario: Usuario sin permiso no puede gestionar roles
- **WHEN** un usuario sin permiso `rbac:admin` intenta crear, editar o eliminar un rol
- **THEN** el sistema retorna HTTP 403

### Requirement: Asignación de permisos a roles (RolPermiso)
Un usuario con permiso `rbac:admin` SHALL poder asignar y desasignar permisos del catálogo a los roles de su tenant. La asignación es m:n (un rol puede tener múltiples permisos; un permiso puede asignarse a múltiples roles).

#### Scenario: ADMIN asigna un permiso a un rol
- **WHEN** un usuario con `rbac:admin` envía `POST /api/v1/rbac/roles/{rol_id}/permisos` con un permiso válido
- **THEN** el sistema crea la asociación RolPermiso y retorna HTTP 201

#### Scenario: Asignar un permiso inexistente es rechazado
- **WHEN** un usuario ADMIN intenta asignar un string de permiso que no existe en el catálogo global
- **THEN** el sistema retorna HTTP 422

#### Scenario: ADMIN desasigna un permiso de un rol
- **WHEN** un usuario con `rbac:admin` envía `DELETE /api/v1/rbac/roles/{rol_id}/permisos/{permiso_id}`
- **THEN** el sistema elimina la asociación y retorna HTTP 204

### Requirement: Seed idempotente en migración
La migración `003_rbac.py` SHALL insertar el catálogo base de permisos y los 7 roles con su matriz de permisos para cada tenant existente usando `INSERT ... ON CONFLICT DO NOTHING`. Re-ejecutar la migración no SHALL producir errores ni datos duplicados.

#### Scenario: Migración es re-ejecutable
- **WHEN** la migración `003_rbac.py` se aplica en un entorno que ya tiene los datos del seed
- **THEN** la operación completa sin errores y sin duplicar registros

#### Scenario: Tenant nuevo hereda la matriz base
- **WHEN** se crea un nuevo tenant (C-02 provisioning)
- **THEN** el tenant tiene los 7 roles del dominio con sus permisos base disponibles
