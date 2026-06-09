## Context

C-02 entregó el cimiento de datos: raíz `Tenant` (tabla `tenants`), mixins de dominio (`UUIDPrimaryKeyMixin`, `TenantMixin`, `TimestampMixin`, `SoftDeleteMixin`), `BaseRepository[T]` tenant-scoped por defecto y la utilidad de cifrado AES-256 GCM con el `EncryptedString` TypeDecorator. Los slots `get_current_user` (`core/dependencies.py`) y JWT/Argon2id (`core/security.py`) quedaron **reservados y vacíos**, explícitamente marcados para C-03.

Decisión de cimiento ya cerrada (ADR-001, `docs/ARQUITECTURA.md §10`): **auth propio** — email + password + 2FA TOTP, JWT access 15 min + refresh con rotación. Moodle SSO para alumnos es Fase 2, fuera de este change. La regla de oro del sistema (KB 03 §1, KB 07 FL-01, ARQUITECTURA §5.3) es no negociable: **la identidad, los roles y el tenant se derivan exclusivamente del JWT verificado server-side; ningún dato de la petición puede alterarlos.**

Stack relevante: Python 3.13, FastAPI async, SQLAlchemy 2.0 async, Pydantic v2 (`extra='forbid'`), Alembic, PostgreSQL. Clean Architecture estricta: Routers → Services → Repositories → Models. `SECRET_KEY` (≥32 chars, firma JWT) y `ENCRYPTION_KEY` (32 chars, AES-256) ya validados en `core/config.py`.

Las 4 decisiones de diseño (D-REFRESH, D-2FA, D-RATE-LIMIT, D-USUARIO) provienen de una sesión de explore previa y están **pre-aprobadas**: se incorporan tal cual, no se reabren.

## Goals / Non-Goals

**Goals:**
- Login email + password con Argon2id, emitiendo JWT access (15 min) + refresh con rotación.
- Rotación de refresh segura con detección de replay y family invalidation.
- 2FA TOTP opcional por usuario con gate stateless entre validación de credenciales y emisión de sesión.
- Recuperación de contraseña con token de un solo uso, hasheado y de expiración corta, sin enumeración de usuarios.
- Rate limiting de fuerza bruta en login (5 fallidos / 60s por IP+email).
- `get_current_user` que resuelve identidad+tenant exclusivamente del token verificado.
- Migración 002 con `usuarios` (mínimo auth), `refresh_tokens`, `password_reset_tokens`.

**Non-Goals:**
- RBAC / `require_permission` y resolución de permisos efectivos → C-04 (este change emite `roles` en el claim pero no los enforce por endpoint).
- Identidad completa del usuario (legajo, nombre, DNI, CUIL, CBU) → C-07 expande `usuarios`.
- Audit log de los eventos de auth → C-05 (los endpoints dejarán los puntos de enganche, no el registro).
- Impersonación (`impersonacion:usar`) → feature posterior (ADR-004 pendiente).
- Moodle SSO de alumnos → Fase 2.
- Envío real del email de recuperación (worker/SMTP) → se genera y persiste el token; el transporte se integra con el módulo de comunicaciones.
- CSRF / cookies: la sesión se transporta como Bearer token; el manejo de cookies/refresh transparente del frontend es del change de frontend-shell (C-21).

## Decisions

### D-REFRESH — JWT con `jti` + tabla `refresh_tokens` (rotación + family invalidation)

El access token es stateless (15 min). El refresh token lleva un `jti` (UUID) y se respalda en la tabla `refresh_tokens` para poder revocarlo y rotarlo.

Tabla `refresh_tokens` (hereda mixins de dominio; lleva `tenant_id` — regla dura):
- `jti` (PK, UUID) — identificador único del refresh
- `user_id` (FK → `usuarios.id`)
- `tenant_id` (FK → `tenants.id`, NOT NULL, indexado)
- `parent_jti` (nullable, UUID) — el refresh del que se rotó (cadena de rotación)
- `family_root_jti` (UUID, indexado) — raíz de la familia (todos los descendientes de un login comparten esta raíz)
- `expires_at` (TIMESTAMPTZ)
- `revoked_at` (TIMESTAMPTZ nullable; **null = activo**)
- `created_at` (del mixin)

Flujo de rotación (`POST /api/auth/refresh`):
1. Decodificar y verificar firma + expiración del refresh JWT → obtener `jti`.
2. Buscar el `jti` en la tabla.
3. **Si el `jti` no existe o está revocado (`revoked_at` no nulo) → replay detectado**: revocar TODA la familia (`UPDATE refresh_tokens SET revoked_at = now() WHERE family_root_jti = ? AND revoked_at IS NULL`) y responder 401. Es la señal de robo de token: alguien usó un refresh que ya había sido rotado.
4. Si el `jti` está activo y vigente: revocarlo (`revoked_at = now()`), crear un nuevo `jti` con `parent_jti` = el anterior y `family_root_jti` = el mismo de la familia, emitir nuevo par access+refresh.

`logout` revoca el refresh actual (`revoked_at = now()`) — la familia queda muerta cuando su último hijo activo se revoca.

**Identidad siempre del JWT verificado**, nunca del cuerpo del request: `user_id` y `tenant_id` salen del refresh decodificado, no de campos enviados por el cliente.

*Alternativas descartadas:* refresh opaco en DB (sin JWT) — pierde la verificación de firma stateless y obliga a un round-trip de DB para validar; refresh stateless puro sin tabla — imposible revocar o detectar replay, inaceptable para governance CRÍTICO.

### D-2FA — Token JWT temporal stateless para el gate de MFA

El 2FA TOTP es opcional por usuario (`usuarios.totp_secret` nullable). El gate se ubica entre la validación de credenciales y la emisión de la sesión real, usando un JWT temporal — **sin tabla adicional para el challenge**.

- `POST /api/auth/login` con password válido y 2FA activo → responde `{"mfa_required": true, "mfa_token": jwt(mfa_pending=true, sub=user_id, tenant_id, exp=5min)}`. **NO emite access+refresh todavía.**
- `POST /api/auth/2fa/verify` recibe `mfa_token` + `totp_code`:
  1. Decodifica/verifica el `mfa_token` (firma + exp + claim `mfa_pending=true`).
  2. Recupera el `totp_secret` del usuario (descifrado vía `EncryptedString`).
  3. Verifica el código TOTP con `pyotp` (ventana de tolerancia estándar ±1 step).
  4. Si OK → emite el par access+refresh real (crea la familia de refresh).
- `POST /api/auth/2fa/enroll` (usuario ya autenticado vía `get_current_user`): genera un `totp_secret`, devuelve el provisioning URI (para QR); el secreto se persiste cifrado solo tras una verificación de confirmación (el enroll devuelve el secreto + URI; la activación efectiva del flag 2FA ocurre al verificar el primer código). El secreto se guarda con `EncryptedString`.

Stateless por diseño: el `mfa_token` lleva la prueba de "password ya validado" firmada por el servidor; no requiere persistir el challenge. La expiración corta (5 min) acota la ventana.

*Alternativas descartadas:* challenge persistido en tabla `mfa_challenges` — agrega estado y limpieza innecesarios; el JWT temporal firmado cubre el caso con menos superficie. Emitir access+refresh y "degradarlos" hasta verificar 2FA — viola el gate: el token ya sería usable.

### D-RATE-LIMIT — Dict en memoria, solo cuenta 401

Rate limiter custom en `core/rate_limit.py`, sin dependencia externa:
- Estructura: `dict[(ip, email) -> list[timestamp]]`.
- En cada intento de login fallido (401), se agrega el timestamp; se limpian las entradas con antigüedad > 60s.
- **Solo se registran intentos fallidos**: un login exitoso no cuenta y no consume cuota.
- Si `(ip, email)` acumula ≥ 5 fallidos dentro de la ventana de 60s → 429 (Too Many Requests) antes de validar credenciales.
- Reseteable entre tests (función `reset()` / instancia inyectable) — **no** SlowAPI con MemoryStorage persistente, para que los tests sean deterministas y aislados.

La IP se obtiene del request (con cuidado de `X-Forwarded-For` detrás de proxy, configurable); el email del body de login. Esto **no** contradice la regla de identidad: el email aquí es un dato de entrada para el rate limit de fuerza bruta, no la identidad de una sesión (que solo existe tras login exitoso).

*Alternativas descartadas:* SlowAPI / Redis — sobre-ingeniería para el MVP single-instance y complica el aislamiento de tests; el dict en memoria es suficiente y reseteable. (Nota de escala en Riesgos.)

### D-USUARIO — Tabla `usuarios` mínima de auth (C-07 la expande)

C-03 crea `usuarios` con **solo** los campos de autenticación; la identidad completa es C-07.

Tabla `usuarios` (hereda `UUIDPrimaryKeyMixin + TenantMixin + TimestampMixin + SoftDeleteMixin`):
- `id` (UUID, PK — del mixin)
- `tenant_id` (FK → `tenants.id`, NOT NULL, indexado — del mixin)
- `email` (`EncryptedString`, NOT NULL) — PII cifrada en reposo (C-02). Ver nota de unicidad en Riesgos.
- `password_hash` (String, NOT NULL) — Argon2id (el hash ya es opaco; no se cifra adicionalmente)
- `totp_secret` (`EncryptedString`, nullable) — secreto TOTP cifrado; null = 2FA no activo
- `created_at`, `updated_at`, `deleted_at` (de los mixins)

SIN campos de identidad completa (legajo, nombre, DNI, CUIL, CBU) — esos son C-07.

Tabla `password_reset_tokens` (hereda mixins; lleva `tenant_id`):
- `id` (UUID, PK)
- `user_id` (FK → `usuarios.id`)
- `tenant_id` (FK → `tenants.id`, NOT NULL, indexado)
- `token_hash` (String, NOT NULL) — **SHA-256** del token de un solo uso (nunca se guarda el token en claro)
- `expires_at` (TIMESTAMPTZ)
- `used_at` (TIMESTAMPTZ nullable; null = no usado)
- `created_at` (del mixin)

Todas las tablas llevan `tenant_id` (regla dura #9). **Migración 002**: `usuarios` + `refresh_tokens` + `password_reset_tokens` en una sola migración (corresponde a un único cambio de schema cohesivo del módulo auth).

*Alternativas descartadas:* crear ya la `usuarios` completa de C-07 — adelanta decisiones de identidad (PA-01, formato de legajo) que no bloquean auth y agrandan la migración. Token de reset en claro en DB — fuga si se filtra la tabla; el hash SHA-256 es de un solo uso y de vida corta, no necesita el reverso.

### D-SECURITY-LAYER — Dónde vive cada pieza

- `core/security.py`: agrega `hash_password`/`verify_password` (Argon2id, `argon2-cffi`), `create_access_token`/`create_refresh_token`/`create_mfa_token`/`decode_token` (JWT firmado con `SECRET_KEY`), y helpers TOTP (`generate_totp_secret`, `verify_totp`, `totp_provisioning_uri` con `pyotp`). El cifrado PII de C-02 queda intacto.
- `core/dependencies.py`: `get_current_user` — extrae `Authorization: Bearer`, llama `decode_token`, valida que sea un access token (no refresh ni mfa), carga el `Usuario` por `sub` dentro de su `tenant_id` (del claim) vía repository, devuelve la identidad. 401 fail-closed ante token ausente/inválido/expirado o usuario inexistente/soft-deleted.
- `core/rate_limit.py`: el limiter de D-RATE-LIMIT.
- `services/auth_service.py`: orquesta login, rotación, gate 2FA y recovery. NO toca la DB directo — todo vía repositories.
- `repositories/`: `usuario_repo`, `refresh_token_repo`, `password_reset_repo`. Nota: el lookup de login por email cruza el dilema de "resolver tenant del email" — se documenta en Riesgos.
- `api/v1/routers/auth.py`: los 7 endpoints; solo validación Pydantic + delegación al service (sin lógica de negocio en el router).

Claims del access JWT (mínimos, ARQUITECTURA §5.1): `sub` (user_id), `tenant_id`, `roles`, `exp`. **Permisos nunca en el token** — se resuelven server-side (C-04). En C-03 `roles` puede ir vacío/placeholder hasta que C-04 modele la matriz; el claim queda reservado.

## Risks / Trade-offs

- **[Email cifrado vs. lookup por email en login]** → `email` es PII cifrada con `EncryptedString` (nonce aleatorio → no determinista), así que un `WHERE email = ?` directo no funciona. Mitigación: agregar una columna `email_lookup_hash` (HMAC-SHA256 del email normalizado con `SECRET_KEY`, determinista, indexada y única por tenant) para resolver el usuario en login/forgot sin desencriptar toda la tabla. Decisión a confirmar en apply; alternativa simple para MVP: índice único determinista. **Surfacear en code review (CRÍTICO).**

- **[Resolver tenant en login a partir del email]** → el cliente envía solo email+password; no hay sesión todavía para conocer el tenant. Mitigación: el `email_lookup_hash` debe ser único globalmente (un email = un usuario en un tenant) o el login recibe el `slug` del tenant (subdominio/campo). Para MVP single-tenant alcanza la unicidad global del lookup hash. Esto NO viola la regla de identidad: una vez emitido el JWT, el tenant sale del token verificado; el email del login es solo el selector inicial de credenciales.

- **[Rate limiter en memoria no escala horizontalmente]** → con múltiples instancias del API, el dict por proceso no comparte estado. Mitigación: aceptable para el MVP single-instance (Easypanel); migrar a Redis cuando haya >1 réplica. Documentado como deuda conocida.

- **[Family invalidation puede desloguear sesiones legítimas]** → si un cliente reusa un refresh por un bug (no por robo), se revoca toda la familia. Mitigación: es el trade-off correcto en seguridad (preferir falso positivo a token robado vivo); el usuario re-loguea. Logs claros del evento de replay para diagnóstico.

- **[TOTP clock skew]** → relojes desincronizados pueden rechazar códigos válidos. Mitigación: ventana de tolerancia ±1 step (30s) en `pyotp.verify(..., valid_window=1)`; no más, para no ampliar la ventana de ataque.

- **[Enumeración de usuarios en forgot/login]** → respuestas distintas revelan si un email existe. Mitigación: `forgot` responde 200 siempre (genere o no token); `login` responde 401 genérico sin distinguir "email no existe" de "password incorrecto". Tiempo de respuesta uniforme (verificar un hash dummy si el usuario no existe) para evitar timing oracle.

- **[Reuso del `mfa_token`]** → al ser stateless, un `mfa_token` capturado podría reusarse dentro de los 5 min. Mitigación: vida corta (5 min) + se entrega solo sobre TLS; aceptable para el MVP. Si se requiere de-un-solo-uso estricto, se persistiría un `jti` de mfa (no en MVP).

## Migration Plan

1. Agregar dependencias a `pyproject.toml`: `argon2-cffi`, JWT lib (`python-jose[cryptography]` o `pyjwt`), `pyotp`. Sincronizar entorno.
2. Implementar `core/security.py` (Argon2id + JWT + TOTP) con TDD antes de tocar modelos.
3. Crear modelos `Usuario`, `RefreshToken`, `PasswordResetToken` y registrarlos en `models/__init__.py` para que Alembic los descubra.
4. Generar y editar `alembic/versions/002_*.py` (`down_revision` = revisión 001 `a76a23442025`): crea las 3 tablas con sus FKs, índices (`tenant_id`, `family_root_jti`, `email_lookup_hash` único) y constraints.
5. Implementar repositories, service y router con TDD.
6. Implementar `get_current_user` y `rate_limit`.
7. `alembic upgrade head` aplica 002; `alembic downgrade -1` la revierte limpio (drop de las 3 tablas en orden de FK).
8. Rollback: la migración 002 es reversible y no toca datos de C-02; revertir = `downgrade -1`.

## Open Questions

- **OQ-AUTH-1**: ¿`email_lookup_hash` (HMAC determinista) vs. recibir `tenant slug` en login para resolver el usuario? Recomendación: lookup hash único global para MVP. **Decidir en apply (CRÍTICO).**
- **OQ-AUTH-2**: ¿El claim `roles` se completa en C-03 (placeholder vacío) o queda fuera hasta C-04? Recomendación: incluir el claim como `[]` para no romper el contrato del token cuando C-04 lo pueble.
- **OQ-AUTH-3**: ¿`forgot` integra ya el envío de email o solo genera/persiste el token? Recomendación: solo genera/persiste en C-03; el transporte se conecta con el módulo de comunicaciones más adelante.
