## ADDED Requirements

### Requirement: Ver perfil propio
Cualquier usuario autenticado SHALL poder obtener su propio perfil mediante `GET /api/perfil`. La respuesta incluye todos los campos de identidad (nombre, apellidos, banco, CBU, alias_cbu, regional, facturador) más los campos de solo lectura (cuil hasheado). La identidad del usuario se resuelve exclusivamente desde el JWT.

#### Scenario: Obtener perfil exitosamente
- **WHEN** un usuario autenticado hace `GET /api/perfil`
- **THEN** el sistema responde 200 con los datos del usuario correspondiente al `user_id` del JWT, incluyendo campos de solo lectura

#### Scenario: Acceso sin autenticación rechazado
- **WHEN** se hace `GET /api/perfil` sin JWT válido
- **THEN** el sistema responde 401

### Requirement: Editar campos editables del perfil
Cualquier usuario autenticado SHALL poder actualizar sus datos editables mediante `PATCH /api/perfil`. Los campos editables son: `nombre`, `apellidos`, `banco`, `cbu`, `alias_cbu`, `regional`, `facturador`. Los campos `cuil`, `dni` y `email` son de solo lectura y su inclusión en el body MUST ser rechazada con 422.

#### Scenario: Actualización parcial exitosa
- **WHEN** un usuario autenticado hace `PATCH /api/perfil` con un subset de campos editables válidos
- **THEN** el sistema actualiza solo los campos enviados y responde 200 con el perfil actualizado

#### Scenario: Intento de modificar CUIL rechazado
- **WHEN** un usuario autenticado incluye `cuil` en el body del `PATCH /api/perfil`
- **THEN** el sistema responde 422 (campo no permitido, `extra='forbid'`)

#### Scenario: Intento de modificar DNI rechazado
- **WHEN** un usuario autenticado incluye `dni` en el body del `PATCH /api/perfil`
- **THEN** el sistema responde 422 (campo no permitido)

#### Scenario: Intento de modificar email rechazado
- **WHEN** un usuario autenticado incluye `email` en el body del `PATCH /api/perfil`
- **THEN** el sistema responde 422 (campo no permitido)

#### Scenario: Editar perfil sin autenticación rechazado
- **WHEN** se hace `PATCH /api/perfil` sin JWT válido
- **THEN** el sistema responde 401

### Requirement: Aislamiento de tenant en perfil
El endpoint de perfil MUST operar únicamente sobre el usuario del tenant del JWT. Nunca expone ni modifica datos de usuarios de otros tenants.

#### Scenario: Perfil acotado al tenant del JWT
- **WHEN** un usuario autenticado hace `GET /api/perfil`
- **THEN** el sistema retorna únicamente el registro del usuario cuyo `tenant_id` coincide con el del JWT, sin posibilidad de acceder a registros de otros tenants
