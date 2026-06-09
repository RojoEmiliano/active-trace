## ADDED Requirements

### Requirement: Emisión de access token

El sistema SHALL emitir un access token JWT firmado con `SECRET_KEY`, con vida de 15 minutos y claims mínimos: `sub` (user_id), `tenant_id`, `roles` y `exp`. Los permisos NUNCA SHALL incluirse en el token (se resuelven server-side).

#### Scenario: Access token con claims mínimos

- **WHEN** se emite un access token para un usuario
- **THEN** el token decodificado contiene `sub`, `tenant_id`, `roles` y `exp`, y NO contiene permisos ni datos PII

#### Scenario: Expiración de 15 minutos

- **WHEN** se emite un access token
- **THEN** su `exp` está a 15 minutos del momento de emisión

### Requirement: Emisión de refresh token

El sistema SHALL emitir un refresh token JWT firmado que incluye un `jti` (UUID), el `family_root_jti` y una expiración larga (configurable). El refresh SHALL ser distinguible del access (claim de tipo).

#### Scenario: Refresh token con jti

- **WHEN** se emite un refresh token
- **THEN** el token decodificado contiene un `jti`, su `family_root_jti` y un claim que lo identifica como refresh

### Requirement: Emisión de token temporal de MFA

El sistema SHALL emitir un token temporal de MFA JWT firmado con vida de 5 minutos y el claim `mfa_pending=true`, distinguible de access y refresh. Este token NO SHALL otorgar acceso a recursos protegidos.

#### Scenario: MFA token de vida corta

- **WHEN** se emite un token de MFA
- **THEN** su `exp` está a 5 minutos y lleva el claim `mfa_pending=true`

#### Scenario: MFA token rechazado como access

- **WHEN** se presenta un token de MFA donde se espera un access token
- **THEN** el sistema lo rechaza con 401

### Requirement: Verificación de tokens

El sistema SHALL verificar firma y expiración mediante `decode_token(token) -> claims`. Un token con firma inválida, expirado o malformado SHALL rechazarse. La identidad SHALL derivarse SIEMPRE de los claims del token verificado, nunca de datos de la petición.

#### Scenario: Token con firma inválida

- **WHEN** se decodifica un token firmado con una clave distinta a `SECRET_KEY`
- **THEN** la verificación falla y se rechaza

#### Scenario: Token expirado

- **WHEN** se decodifica un token cuyo `exp` ya pasó
- **THEN** la verificación falla y se rechaza

#### Scenario: Token válido devuelve claims

- **WHEN** se decodifica un token firmado y vigente
- **THEN** se devuelven sus claims (`sub`, `tenant_id`, etc.) intactos
