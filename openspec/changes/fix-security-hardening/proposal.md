## Why

Cuatro vulnerabilidades de seguridad detectadas en la revisión post-C-41 afectan la integridad del sistema de autenticación y control de acceso: el rate limiter es bypasseable por IP spoofing, usuarios inactivos pueden autenticarse, la impersonación está rota para clientes con HttpOnly cookies, y el enrolamiento TOTP genera URIs con un email literal en lugar del email real del usuario. Se resuelven ahora porque C-41 (jwt-storage-y-csrf) completó el sistema de autenticación y estos defectos quedan expuestos en producción.

## What Changes

- **Rate limiter reforzado**: se deja de confiar en `X-Forwarded-For` del cliente; solo se acepta cuando la petición proviene de una IP de proxy conocida (configurable en `Settings`). Se registra `ProxyHeadersMiddleware` de uvicorn en `main.py`.
- **Validación de estado de usuario**: login y `get_current_user` rechazan usuarios con `estado != activo` con HTTP 401, antes de emitir o aceptar tokens.
- **Impersonación compatible con HttpOnly cookies**: `get_impersonation_context` deja de instanciar su propio `_bearer_scheme`; lee `impersonated_id` del claim del token ya decodificado por `get_current_user`.
- **URI TOTP con email real**: `enroll_2fa` desencripta el email del usuario antes de generar la URI de provisioning, para que los autenticadores muestren la cuenta correcta.

## Capabilities

### New Capabilities

- `security-hardening`: Conjunto de hardening de seguridad sobre el stack de autenticación: rate limiting basado en IP de proxy confiable, validación de estado de usuario en login y en cada request, corrección de impersonación para clientes cookie, y URI TOTP con identidad real.

### Modified Capabilities

- `auth`: El flujo de login y la dependencia `get_current_user` añaden validación de `estado=activo`. La impersonación cambia su mecanismo de extracción del token (Bearer → claim JWT). El enrolamiento 2FA corrige el campo `email` en la URI TOTP.

## Impact

- **`backend/app/core/rate_limit.py`** — lógica de extracción de IP cliente
- **`backend/app/main.py`** — registro de `ProxyHeadersMiddleware` y configuración de `trusted_hosts`
- **`backend/app/core/settings.py`** — nueva setting `TRUSTED_PROXY_IPS` (lista configurable)
- **`backend/app/services/auth_service.py`** — validación de `estado` post-verificación de password y corrección de `email` en URI TOTP
- **`backend/app/core/dependencies.py`** — validación de `estado` en `get_current_user`
- **`backend/app/core/impersonation.py`** — lectura de `impersonated_id` desde claims JWT en lugar de Bearer header propio
- **Tests**: nuevos tests unitarios e integration para los cuatro fixes
