## ADDED Requirements

### Requirement: Login con email y password

El sistema SHALL exponer `POST /api/auth/login` que recibe email y password, valida las credenciales contra la tabla `usuarios` (verificación Argon2id) y, si el usuario NO tiene 2FA activo, emite un par access + refresh token. El endpoint SHALL ser accesible sin sesión (operación anónima permitida).

#### Scenario: Login exitoso sin 2FA

- **WHEN** un usuario sin 2FA envía email y password correctos
- **THEN** el sistema responde 200 con un access token y un refresh token, y crea la familia de refresh persistida

#### Scenario: Credenciales inválidas

- **WHEN** se envía un email inexistente o un password incorrecto
- **THEN** el sistema responde 401 con un mensaje genérico que no revela si el email existe

#### Scenario: Login con 2FA activo no emite sesión

- **WHEN** un usuario con 2FA activo envía credenciales correctas
- **THEN** el sistema responde con `mfa_required=true` y un `mfa_token`, SIN emitir access ni refresh

#### Scenario: Identidad y tenant desde la sesión emitida

- **WHEN** el login emite un access token
- **THEN** el `tenant_id` del token proviene del registro del usuario verificado, nunca de un campo arbitrario de la petición

### Requirement: Logout revoca la sesión

El sistema SHALL exponer `POST /api/auth/logout` que revoca el refresh token de la sesión actual seteando su `revoked_at`. Tras el logout, ese refresh ya no SHALL poder rotarse.

#### Scenario: Logout revoca el refresh

- **WHEN** un usuario autenticado hace logout con su refresh activo
- **THEN** el `revoked_at` de ese refresh se setea y un posterior intento de refresh con él falla
