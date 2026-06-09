## Why

C-02 dejó el cimiento de datos (raíz `Tenant`, mixins de dominio, repository tenant-scoped, cifrado AES-256 PII) pero el sistema aún **no tiene autenticación**: no hay forma de iniciar sesión, no existe identidad verificada y los slots `get_current_user` (en `core/dependencies.py`) y JWT/Argon2id (en `core/security.py`) siguen reservados y vacíos. Sin auth, ningún módulo posterior (RBAC C-04, audit C-05, estructura académica C-06 y todo el camino crítico) puede saber **quién** opera ni en **qué tenant**. Este change construye la puerta de entrada: login con email + password, sesión JWT con rotación de refresh, 2FA TOTP opcional, recuperación de contraseña y la dependency que resuelve identidad+tenant exclusivamente desde el token verificado.

Es un dominio **CRÍTICO**: una falla en la verificación del JWT, en la rotación del refresh, en el gate de 2FA o en la regla de identidad-desde-la-sesión es una escalada de privilegios o una toma de cuenta, no un bug cosmético. Requiere aprobación humana explícita del diseño antes de escribir código (Strict TDD).

## What Changes

- **Hashing de passwords (Argon2id)** en `core/security.py`: `hash_password` / `verify_password` vía `argon2-cffi`. Nunca texto plano, nunca SHA simple.
- **JWT firmado** en `core/security.py`: `create_access_token` (access de 15 min, claims `sub`=user_id, `tenant_id`, `roles`, `exp`), `create_refresh_token` (con `jti`, `family_root_jti`, `exp` largo), `create_mfa_token` (temporal, 5 min, `mfa_pending=true`) y `decode_token` (verifica firma + expiración; identidad SIEMPRE del token verificado).
- **`POST /api/auth/login`** — valida email + password (Argon2id). Si el usuario tiene 2FA activo → responde `{mfa_required: true, mfa_token}` SIN emitir sesión. Si no → emite par access+refresh. Aplica rate limiting por (IP, email).
- **`POST /api/auth/2fa/enroll`** — genera y devuelve `totp_secret` (provisioning URI / QR) para el usuario autenticado; el secreto se persiste cifrado (`EncryptedString`) tras la verificación.
- **`POST /api/auth/2fa/verify`** — recibe `mfa_token` + `totp_code`; valida el JWT temporal + el código TOTP; emite el par access+refresh real. Gate entre validación de credenciales y emisión de sesión.
- **`POST /api/auth/refresh`** — rota el refresh: valida el `jti` activo, lo revoca, emite un par nuevo de la misma familia. **Reuso de un `jti` ya rotado → family invalidation** (revoca toda la familia: señal de robo de token).
- **`POST /api/auth/logout`** — revoca el refresh de la sesión actual (`revoked_at`).
- **`POST /api/auth/forgot`** — genera un token de recuperación de un solo uso (hash SHA-256 persistido, expiración corta); no revela si el email existe.
- **`POST /api/auth/reset`** — valida el token (no usado, no vencido), setea el nuevo password (Argon2id), marca el token como usado.
- **Rate limiting de login**: máximo 5 intentos fallidos (401) por (IP, email) en ventana de 60s, en `core/rate_limit.py` (dict en memoria, reseteable entre tests). Logins exitosos no cuentan.
- **`get_current_user`** en `core/dependencies.py`: lee el `Authorization: Bearer`, verifica el JWT, resuelve la identidad y el `tenant_id` **exclusivamente del token verificado** — jamás de query/body/header de negocio. Fail-closed: token ausente o inválido → 401.
- **Tabla `usuarios` mínima de auth** + **`refresh_tokens`** + **`password_reset_tokens`**, materializadas en la **migración 002**. (C-07 expandirá `usuarios` con identidad completa: legajo, nombre, DNI, etc.)

## Capabilities

### New Capabilities
- `auth-user-model`: la tabla `usuarios` mínima de auth (id UUID, tenant_id, email cifrado, password_hash Argon2id, totp_secret cifrado nullable, timestamps, soft delete) + las tablas `refresh_tokens` y `password_reset_tokens`, materializadas en la migración 002. Es el modelo de persistencia sobre el que opera todo el flujo de sesión.
- `password-hashing`: hashing y verificación de passwords con Argon2id (`hash_password`/`verify_password`) en `core/security.py`; nunca texto plano ni hashing débil.
- `jwt-tokens`: emisión y verificación de JWT firmados — access (15 min, claims mínimos), refresh (con `jti`/`family_root_jti`) y token temporal de MFA (5 min); `decode_token` que verifica firma+expiración. La identidad sale SIEMPRE del token verificado.
- `auth-login-session`: el endpoint `POST /api/auth/login` que valida credenciales, bifurca por 2FA y emite sesión, más `POST /api/auth/logout` que revoca la sesión.
- `token-refresh-rotation`: `POST /api/auth/refresh` con rotación de refresh (un refresh usado se invalida) y family invalidation ante replay de un `jti` ya rotado.
- `two-factor-totp`: 2FA TOTP opcional por usuario — enroll (`POST /api/auth/2fa/enroll`), verify (`POST /api/auth/2fa/verify`) con gate entre validación de credenciales y emisión de sesión vía `mfa_token` stateless.
- `password-recovery`: recuperación de contraseña con `POST /api/auth/forgot` + `POST /api/auth/reset`, token de un solo uso (hash SHA-256), expiración corta, no enumera usuarios.
- `login-rate-limit`: rate limiting de 5 intentos fallidos / 60s por (IP, email) en login, en `core/rate_limit.py`.
- `current-user-dependency`: la dependency `get_current_user` en `core/dependencies.py` que resuelve identidad + tenant exclusivamente desde el JWT verificado; fail-closed (401 sin token válido).

### Modified Capabilities
<!-- Ninguna. Las capacidades de C-02 (pii-encryption, tenant-scoped-repository, domain-base-mixin, tenant-model) se consumen pero no cambian sus requisitos. -->

## Impact

- **Código backend nuevo/llenado**:
  - `backend/app/core/security.py`: agrega Argon2id (`hash_password`/`verify_password`) + JWT (`create_access_token`/`create_refresh_token`/`create_mfa_token`/`decode_token`) + TOTP helpers. Conserva intacto el cifrado PII de C-02.
  - `backend/app/core/dependencies.py`: implementa `get_current_user` (slot reservado en C-01/C-02).
  - `backend/app/core/rate_limit.py` (nuevo): rate limiter en memoria por (IP, email).
  - `backend/app/models/usuario.py` (nuevo): `Usuario` (auth-mínimo), `RefreshToken`, `PasswordResetToken`.
  - `backend/app/schemas/auth.py` (nuevo): DTOs Pydantic (`extra='forbid'`) de login, refresh, 2FA, forgot/reset.
  - `backend/app/repositories/`: repos para usuarios, refresh_tokens y reset_tokens (tenant-scoped, salvo los lookups de login que resuelven tenant del email).
  - `backend/app/services/auth_service.py` (nuevo): lógica de login, rotación, 2FA gate, recovery.
  - `backend/app/api/v1/routers/auth.py` (nuevo): los 7 endpoints `/api/auth/*`.
  - `backend/alembic/versions/002_*.py`: migración con `usuarios` + `refresh_tokens` + `password_reset_tokens`.
- **Dependencias nuevas** en `pyproject.toml`: `argon2-cffi` (hashing), `python-jose[cryptography]` o `pyjwt` (JWT), `pyotp` (TOTP).
- **Configuración**: usa `SECRET_KEY` (firma JWT) y `ENCRYPTION_KEY` (cifrado del `totp_secret`/`email`) ya existentes; agrega defaults opcionales para expiración de refresh y de tokens de MFA/reset.
- **Tests** (DB real, sin mocks): login OK/KO, refresh rotation (reuso invalida + family invalidation), flujo 2FA completo, recovery token único, rate limit, identidad inmutable por parámetro.
- **Habilita** C-04 (RBAC: `require_permission` consume `get_current_user`), C-05 (audit: actor desde la sesión) y todo el camino crítico que exige sesión autenticada.
- **Governance CRÍTICO**: verificación JWT, rotación de refresh, gate 2FA e identidad-desde-la-sesión requieren aprobación humana explícita del diseño antes de apply.
