## ADDED Requirements

### Requirement: Tabla `usuarios` mínima de auth

El sistema SHALL persistir los usuarios en una tabla `usuarios` que contiene ÚNICAMENTE los campos necesarios para autenticación: `id` (UUID PK), `tenant_id` (FK → `tenants.id`, NOT NULL, indexado), `email` (PII cifrada en reposo), `password_hash` (Argon2id), `totp_secret` (cifrado, nullable), `created_at`, `updated_at` y `deleted_at`. La tabla SHALL heredar los mixins de dominio de C-02 (`UUIDPrimaryKeyMixin`, `TenantMixin`, `TimestampMixin`, `SoftDeleteMixin`). La tabla NO SHALL contener campos de identidad completa (legajo, nombre, DNI, CUIL, CBU); esos pertenecen a C-07.

#### Scenario: Crear usuario con campos mínimos de auth

- **WHEN** se persiste un usuario con `email`, `password_hash` y `tenant_id`
- **THEN** se almacena con un UUID v4 como `id`, `totp_secret` en null, `deleted_at` en null y timestamps poblados

#### Scenario: Email cifrado en reposo

- **WHEN** se inspecciona la columna `email` directamente en la base de datos
- **THEN** el valor almacenado es ciphertext, nunca el email en texto plano

#### Scenario: Aislamiento por tenant

- **WHEN** existen usuarios en el tenant A y en el tenant B
- **THEN** una consulta scoped al tenant A nunca devuelve usuarios del tenant B

#### Scenario: Soft delete del usuario

- **WHEN** se elimina un usuario
- **THEN** se setea `deleted_at` y la fila se conserva (sin DELETE físico)

### Requirement: Tabla `refresh_tokens`

El sistema SHALL persistir los refresh tokens en una tabla `refresh_tokens` con: `jti` (PK, UUID), `user_id` (FK → `usuarios.id`), `tenant_id` (FK → `tenants.id`, NOT NULL, indexado), `parent_jti` (nullable), `family_root_jti` (indexado), `expires_at`, `revoked_at` (nullable; null = activo) y `created_at`.

#### Scenario: Persistir un refresh activo

- **WHEN** se emite un refresh token tras un login exitoso
- **THEN** se crea una fila con `revoked_at` en null, `family_root_jti` igual a su propio `jti` y `parent_jti` en null

#### Scenario: tenant_id obligatorio

- **WHEN** se intenta insertar un refresh token sin `tenant_id`
- **THEN** la base de datos rechaza la operación por violación NOT NULL

### Requirement: Tabla `password_reset_tokens`

El sistema SHALL persistir los tokens de recuperación en una tabla `password_reset_tokens` con: `id` (UUID PK), `user_id` (FK → `usuarios.id`), `tenant_id` (FK → `tenants.id`, NOT NULL, indexado), `token_hash` (SHA-256, NOT NULL), `expires_at`, `used_at` (nullable; null = no usado) y `created_at`. El token en claro NUNCA SHALL almacenarse.

#### Scenario: Persistir solo el hash del token

- **WHEN** se genera un token de recuperación
- **THEN** la columna `token_hash` contiene el SHA-256 del token, nunca el token en claro, con `used_at` en null

### Requirement: Migración 002

El sistema SHALL materializar `usuarios`, `refresh_tokens` y `password_reset_tokens` en una única migración Alembic 002, con `down_revision` apuntando a la migración 001 (`tenants`). La migración SHALL ser reversible.

#### Scenario: Aplicar y revertir la migración 002

- **WHEN** se ejecuta `alembic upgrade head`
- **THEN** existen las tablas `usuarios`, `refresh_tokens` y `password_reset_tokens` con sus FKs, índices y constraints
- **WHEN** se ejecuta `alembic downgrade -1`
- **THEN** las tres tablas se eliminan limpiamente y la tabla `tenants` permanece intacta
