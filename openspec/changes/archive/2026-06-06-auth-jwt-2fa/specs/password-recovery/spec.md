## ADDED Requirements

### Requirement: Solicitud de recuperación de contraseña

El sistema SHALL exponer `POST /api/auth/forgot` que recibe un email, y si corresponde a un usuario existente, genera un token de un solo uso, persiste su hash SHA-256 con una expiración corta y queda disponible para envío. El endpoint NUNCA SHALL revelar si el email existe (sin enumeración de usuarios). Es una operación anónima permitida.

#### Scenario: Forgot para email existente

- **WHEN** se solicita recuperación para un email registrado
- **THEN** el sistema genera un token de un solo uso, persiste su SHA-256 con expiración corta y `used_at` en null, y responde 200

#### Scenario: Forgot no enumera usuarios

- **WHEN** se solicita recuperación para un email inexistente
- **THEN** el sistema responde 200 igual que para un email existente, sin revelar la diferencia

### Requirement: Reset de contraseña

El sistema SHALL exponer `POST /api/auth/reset` que recibe el token de recuperación y la nueva contraseña, valida que el token exista, no esté usado y no esté vencido, setea el nuevo `password_hash` (Argon2id) y marca el token como usado (`used_at`). Un token usado o vencido NO SHALL aceptarse.

#### Scenario: Reset exitoso

- **WHEN** se envía un token válido (no usado, no vencido) y una nueva contraseña
- **THEN** el sistema actualiza el `password_hash` del usuario, marca el token con `used_at` y responde 200

#### Scenario: Token de un solo uso

- **WHEN** se intenta usar un token de reset que ya fue usado
- **THEN** el sistema responde con error y no cambia la contraseña

#### Scenario: Token vencido

- **WHEN** se intenta usar un token de reset cuya expiración ya pasó
- **THEN** el sistema responde con error y no cambia la contraseña
