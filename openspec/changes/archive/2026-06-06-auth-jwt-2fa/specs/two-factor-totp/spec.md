## ADDED Requirements

### Requirement: Enroll de 2FA TOTP

El sistema SHALL exponer `POST /api/auth/2fa/enroll` para un usuario autenticado, que genera un `totp_secret` y devuelve el provisioning URI (para QR). El secreto SHALL persistirse cifrado en reposo (`EncryptedString`). El 2FA es opcional por usuario.

#### Scenario: Enroll genera secreto y URI

- **WHEN** un usuario autenticado solicita enroll de 2FA
- **THEN** el sistema genera un `totp_secret`, devuelve el provisioning URI y persiste el secreto cifrado

#### Scenario: Secreto TOTP cifrado en reposo

- **WHEN** se inspecciona la columna `totp_secret` en la base de datos
- **THEN** el valor almacenado es ciphertext, nunca el secreto en texto plano

### Requirement: Gate de 2FA entre credenciales y emisión de sesión

El sistema SHALL ubicar el segundo factor entre la validación de credenciales y la emisión de la sesión. Cuando un usuario con 2FA activo loguea correctamente, el sistema SHALL responder con un `mfa_token` temporal y NO SHALL emitir access ni refresh hasta verificar el código TOTP.

#### Scenario: Login con 2FA devuelve mfa_token

- **WHEN** un usuario con 2FA activo envía credenciales válidas
- **THEN** el sistema responde con `mfa_required=true` y un `mfa_token`, sin emitir access ni refresh

### Requirement: Verificación de 2FA TOTP

El sistema SHALL exponer `POST /api/auth/2fa/verify` que recibe `mfa_token` + `totp_code`, verifica el JWT temporal (firma, expiración, claim `mfa_pending`), valida el código TOTP contra el `totp_secret` del usuario (ventana de tolerancia ±1 step) y, si todo es correcto, emite el par access + refresh real.

#### Scenario: Verificación 2FA exitosa

- **WHEN** se envía un `mfa_token` válido y el `totp_code` correcto
- **THEN** el sistema emite un access + refresh real y responde 200

#### Scenario: Código TOTP incorrecto

- **WHEN** se envía un `mfa_token` válido pero un `totp_code` incorrecto
- **THEN** el sistema responde 401 y no emite sesión

#### Scenario: mfa_token expirado

- **WHEN** se envía un `mfa_token` cuyo `exp` ya pasó
- **THEN** el sistema responde 401 y no emite sesión
