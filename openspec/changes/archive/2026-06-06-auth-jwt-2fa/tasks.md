# Tasks — auth-jwt-2fa (C-03)

> Governance **CRÍTICO**: este change toca auth, identidad y multi-tenancy. NO escribir
> código sin aprobación humana del diseño (las 4 decisiones D-REFRESH, D-2FA, D-RATE-LIMIT,
> D-USUARIO ya están pre-aprobadas). Strict TDD: RED → GREEN → TRIANGULATE → REFACTOR.
> Tests sin mocks de DB: usar `DATABASE_URL_TEST` (Postgres real / contenedor efímero).
> Una sola migración Alembic en este change (002: `usuarios` + `refresh_tokens` + `password_reset_tokens`).
> Pydantic schemas con `extra='forbid'`. ≤500 LOC por archivo. Cobertura ≥80% líneas / ≥90% reglas de negocio.
> Resolver OQ-AUTH-1 (email lookup) antes de implementar el lookup de login.

## 1. Setup y dependencias

- [x] 1.1 Agregar a `backend/pyproject.toml`: `argon2-cffi` (hashing), librería JWT (`python-jose[cryptography]` o `pyjwt`) y `pyotp` (TOTP); sincronizar entorno
- [x] 1.2 Confirmar que `Settings.secret_key` (≥32) y `Settings.encryption_key` (32) ya existen en `core/config.py`; agregar (con default) la expiración de refresh y de tokens mfa/reset si se parametriza
- [x] 1.3 Confirmar fixture de DB de test en `tests/conftest.py` y que `alembic/env.py` descubre `Base.metadata`
- [x] 1.4 Decidir OQ-AUTH-1: mecanismo de lookup por email (recomendado `email_lookup_hash` HMAC-SHA256 determinista, único global); documentar la decisión y surfacearla para aprobación (CRÍTICO)

## 2. Hashing de passwords Argon2id (RED → GREEN → TRIANGULATE) — `password-hashing`

- [x] 2.1 RED: `tests/test_password_hashing.py` — `verify_password(p, hash_password(p))` es True (falla: helpers no existen)
- [x] 2.2 GREEN: implementar `hash_password`/`verify_password` con Argon2id (`argon2-cffi`) en `core/security.py` (sin tocar el cifrado PII de C-02)
- [x] 2.3 TRIANGULATE: password incorrecta → False; dos hashes del mismo password difieren (salt) y ambos verifican; el hash tiene formato `$argon2id$` y no contiene el password en claro
- [x] 2.4 Verificar que ni el password ni el hash se loggean

## 3. JWT access / refresh / mfa (RED → GREEN → TRIANGULATE) — `jwt-tokens`

- [x] 3.1 RED: `tests/test_jwt_tokens.py` — `decode_token(create_access_token(...))` devuelve los claims (falla: helpers no existen)
- [x] 3.2 GREEN: implementar `create_access_token` (15 min, claims `sub`/`tenant_id`/`roles`/`exp`), `create_refresh_token` (con `jti`/`family_root_jti`/tipo refresh, exp largo), `create_mfa_token` (5 min, `mfa_pending=true`) y `decode_token` (verifica firma+exp) en `core/security.py`, firmando con `SECRET_KEY`
- [x] 3.3 TRIANGULATE: access lleva claims mínimos y NO permisos ni PII; refresh lleva `jti` y `family_root_jti`; mfa lleva `mfa_pending=true` y exp 5 min
- [x] 3.4 TRIANGULATE: firma inválida (otra clave) → rechazo; token expirado → rechazo; token de tipo incorrecto (mfa donde se espera access) → rechazo

## 4. Modelos + Migración 002 (RED → GREEN → TRIANGULATE) — `auth-user-model`

- [x] 4.1 RED: `tests/test_usuario_model.py` — crear `Usuario` con `email`+`password_hash`+`tenant_id` persiste con UUID v4, `totp_secret` null, `deleted_at` null, timestamps (falla: modelo no existe)
- [x] 4.2 GREEN: implementar `Usuario` en `models/usuario.py` heredando `UUIDPrimaryKeyMixin + TenantMixin + TimestampMixin + SoftDeleteMixin`; `email` (`EncryptedString`, not null), `password_hash` (String, not null), `totp_secret` (`EncryptedString`, nullable); SIN campos de identidad completa (C-07); incluir `email_lookup_hash` único por la decisión de 1.4
- [x] 4.3 GREEN: implementar `RefreshToken` (PK `jti` UUID, `user_id` FK, `tenant_id`, `parent_jti` nullable, `family_root_jti` indexado, `expires_at`, `revoked_at` nullable, `created_at`) y `PasswordResetToken` (`id`, `user_id` FK, `tenant_id`, `token_hash` SHA-256, `expires_at`, `used_at` nullable, `created_at`) en `models/`
- [x] 4.4 GREEN: registrar los 3 modelos en `models/__init__.py` para que Alembic los descubra
- [x] 4.5 GREEN: generar y editar `alembic/versions/002_*.py` (`down_revision` = `a76a23442025`) creando las 3 tablas con FKs, índices (`tenant_id`, `family_root_jti`, `email_lookup_hash` único) y constraints
- [x] 4.6 TRIANGULATE: `email` y `totp_secret` se persisten cifrados (ciphertext en DB); insertar sin `tenant_id` → NOT NULL violation; aislamiento tenant A/B en `usuarios`
- [x] 4.7 TRIANGULATE: `password_reset_tokens` guarda solo el SHA-256 del token, nunca el token en claro; `refresh_tokens` nuevo tiene `revoked_at` null y `family_root_jti` = su `jti`
- [x] 4.8 Verificar migración: `alembic upgrade head` crea las 3 tablas; `alembic downgrade -1` las elimina limpio dejando `tenants` intacta

## 5. Repositories y schemas (RED → GREEN)

- [x] 5.1 RED→GREEN: `usuario_repo` (lookup por `email_lookup_hash`, tenant-scoped en el resto), `refresh_token_repo` (crear, buscar por `jti`, revocar, revocar familia por `family_root_jti`), `password_reset_repo` (crear, buscar por `token_hash`, marcar usado) con sus tests
- [x] 5.2 GREEN: schemas Pydantic en `schemas/auth.py` con `extra='forbid'`: `LoginRequest`, `TokenPair`, `MfaChallengeResponse`, `RefreshRequest`, `LogoutRequest`, `Enroll2FAResponse`, `Verify2FARequest`, `ForgotRequest`, `ResetRequest`

## 6. AuthService — login + logout (RED → GREEN → TRIANGULATE) — `auth-login-session`

- [x] 6.1 RED: `tests/test_auth_login.py` — login con credenciales válidas (sin 2FA) emite access+refresh y persiste la familia (falla: service no existe)
- [x] 6.2 GREEN: implementar `auth_service.login` (verifica Argon2id, bifurca por 2FA, emite par y crea familia de refresh) sin tocar DB directo (vía repos)
- [x] 6.3 GREEN: implementar `auth_service.logout` (revoca el refresh actual)
- [x] 6.4 TRIANGULATE login KO: email inexistente y password incorrecto → 401 genérico sin enumerar; tiempo de respuesta uniforme (verificar hash dummy si no existe el usuario)
- [x] 6.5 TRIANGULATE: el `tenant_id` del access emitido proviene del usuario verificado, no de un campo de la petición
- [x] 6.6 TRIANGULATE logout: tras logout, el refresh revocado ya no rota

## 7. Refresh rotation + family invalidation (RED → GREEN → TRIANGULATE) — `token-refresh-rotation`

- [x] 7.1 RED: `tests/test_refresh_rotation.py` — refresh activo rota: revoca el `jti`, emite nuevo par con `parent_jti` y mismo `family_root_jti` (falla)
- [x] 7.2 GREEN: implementar `auth_service.refresh` (verifica firma+exp, valida `jti` activo, revoca, emite par nuevo de la misma familia); identidad del token verificado
- [x] 7.3 TRIANGULATE reuso: presentar un `jti` ya revocado dispara family invalidation (revoca toda la familia por `family_root_jti`) y responde 401
- [x] 7.4 TRIANGULATE: tras family invalidation ningún refresh de esa familia rota; refresh expirado → 401

## 8. 2FA TOTP enroll + gate + verify (RED → GREEN → TRIANGULATE) — `two-factor-totp`

- [x] 8.1 RED: `tests/test_2fa.py` — enroll de usuario autenticado genera secreto + provisioning URI y persiste el secreto cifrado (falla)
- [x] 8.2 GREEN: implementar `auth_service.enroll_2fa` (`generate_totp_secret`, `totp_provisioning_uri` con `pyotp`; persistir `totp_secret` cifrado)
- [x] 8.3 RED→GREEN: login con 2FA activo devuelve `mfa_required=true` + `mfa_token`, sin emitir access+refresh
- [x] 8.4 RED→GREEN: implementar `auth_service.verify_2fa` (verifica `mfa_token`: firma+exp+`mfa_pending`; valida `totp_code` con `valid_window=1`; emite par real)
- [x] 8.5 TRIANGULATE: `totp_code` incorrecto → 401 sin sesión; `mfa_token` expirado → 401; flujo completo login→verify emite sesión válida
- [x] 8.6 TRIANGULATE: el `totp_secret` se persiste cifrado (ciphertext en DB)

## 9. Password recovery (RED → GREEN → TRIANGULATE) — `password-recovery`

- [x] 9.1 RED: `tests/test_password_recovery.py` — forgot para email existente genera token, persiste SHA-256 con exp corta y `used_at` null (falla)
- [x] 9.2 GREEN: implementar `auth_service.forgot` (genera token de un solo uso, persiste el hash SHA-256, exp corta) y `auth_service.reset` (valida token no usado/no vencido, setea nuevo `password_hash` Argon2id, marca `used_at`)
- [x] 9.3 TRIANGULATE no-enumeración: forgot para email inexistente responde igual que para uno existente (200) sin revelar diferencia
- [x] 9.4 TRIANGULATE token único: reset con token ya usado falla; reset con token vencido falla; reset válido cambia la contraseña y marca `used_at`

## 10. Rate limiting de login (RED → GREEN → TRIANGULATE) — `login-rate-limit`

- [x] 10.1 RED: `tests/test_rate_limit.py` — 5 fallidos para un (IP, email) en 60s bloquean el 6º con 429 (falla: limiter no existe)
- [x] 10.2 GREEN: implementar `core/rate_limit.py` (dict `{(ip, email): [timestamps]}`, limpieza > 60s, umbral 5, función `reset()`); solo cuenta 401; integrarlo en el router de login antes de validar credenciales
- [x] 10.3 TRIANGULATE: logins exitosos no consumen cuota; pasados 60s la ventana expira y se vuelve a poder intentar; `reset()` pone el conteo en cero

## 11. get_current_user (RED → GREEN → TRIANGULATE) — `current-user-dependency`

- [x] 11.1 RED: `tests/test_get_current_user.py` — petición con access token válido resuelve el usuario por `sub` scoped a su `tenant_id` del token (falla: dependency no existe)
- [x] 11.2 GREEN: implementar `get_current_user` en `core/dependencies.py` (extrae Bearer, `decode_token`, valida tipo access, carga usuario por `sub` en su `tenant_id`); fail-closed 401
- [x] 11.3 TRIANGULATE: sin header → 401; token con firma inválida/expirado → 401; tipo incorrecto (mfa/refresh) → 401; usuario inexistente/soft-deleted → 401
- [x] 11.4 TRIANGULATE identidad inmutable: con token válido del usuario A pero `user_id`/`tenant_id` distinto en query/body/header, la identidad y el tenant resueltos son los del token (parámetros ignorados)

## 12. Router de auth (RED → GREEN)

- [x] 12.1 RED→GREEN: implementar `api/v1/routers/auth.py` con los 7 endpoints (`/login`, `/refresh`, `/logout`, `/2fa/enroll`, `/2fa/verify`, `/forgot`, `/reset`) — solo validación Pydantic + delegación al service, sin lógica de negocio; mapeo de errores estándar (400/401/429)
- [x] 12.2 GREEN: registrar el router en la app (`main.py` / `api/v1`); `/login`, `/forgot`, `/reset`, `/refresh`, `/2fa/verify` anónimos; `/2fa/enroll` y `/logout` exigen `get_current_user`
- [x] 12.3 Tests de integración E2E por endpoint contra los specs (login OK/KO, refresh rotation + family invalidation, flujo 2FA completo, recovery token único, rate limit, identidad inmutable)

## 13. Cierre y revisión de seguridad

- [x] 13.1 Confirmar que `core/security.py` conserva intacto el cifrado PII de C-02 y solo agregó Argon2id + JWT + TOTP
- [x] 13.2 Correr la suite completa con DB real; verificar cobertura ≥80% líneas y ≥90% en reglas de negocio (rotación, family invalidation, gate 2FA, token único, identidad inmutable)
- [x] 13.3 Verificar ≤500 LOC por archivo backend nuevo/modificado
- [x] 13.4 Revisión de seguridad (governance CRÍTICO): identidad SIEMPRE del token verificado, rotación + family invalidation correctas, gate 2FA antes de emitir sesión, tokens de reset hasheados y de un solo uso, secretos/PII cifrados, sin enumeración de usuarios, sin secretos en logs; surfacear para aprobación humana antes de archive
