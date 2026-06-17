## 1. Settings — TRUSTED_PROXY_IPS

- [x] 1.1 Agregar `trusted_proxy_ips: list[str]` en `backend/app/core/config.py:Settings` con default `["127.0.0.1"]` y descripción de env var `TRUSTED_PROXY_IPS`
- [x] 1.2 Agregar `TRUSTED_PROXY_IPS=127.0.0.1` con comentario explicativo en `.env.example` (o equivalente de referencia del proyecto)

## 2. Fix: Rate limiter — IP spoofing (D-01)

- [x] 2.1 **RED**: escribir test en `backend/tests/core/test_rate_limit.py` — `get_client_ip` retorna `request.client.host` cuando la IP directa NO está en `trusted_proxy_ips`, ignorando `X-Forwarded-For`
- [x] 2.2 **RED**: escribir test — `get_client_ip` retorna el primer valor de `X-Forwarded-For` cuando la IP directa SÍ está en `trusted_proxy_ips`
- [x] 2.3 **GREEN**: refactorizar `get_client_ip` en `backend/app/core/rate_limit.py` para aceptar `settings: Settings` y aplicar la lógica de proxy confiable (D-01)
- [x] 2.4 Actualizar todos los callers de `get_client_ip` en el rate limiter para pasar `settings` (inyectado vía `Depends(get_settings)` si es dependencia FastAPI, o vía argumento directo si es helper)
- [x] 2.5 **TRIANGULATE**: agregar test con `X-Forwarded-For: 1.2.3.4, 10.0.0.1` (múltiples IPs en la cadena) — debe retornar solo `1.2.3.4` cuando el proxy es confiable
- [x] 2.6 **TRIANGULATE**: agregar test donde `request.client` es `None` — debe retornar `"unknown"` sin lanzar excepción

## 3. Fix: Validación de estado de usuario (D-02)

- [x] 3.1 **RED**: escribir test en `backend/tests/services/test_auth_service.py` — login con usuario `estado=inactivo` retorna 401 con mensaje genérico (sin leak de que el usuario está inactivo)
- [x] 3.2 **GREEN**: en `backend/app/services/auth_service.py`, después de `verify_password` exitoso, agregar validación `if user.estado != UsuarioEstado.activo: raise HTTPException(401, "Invalid credentials")`
- [x] 3.3 **RED**: escribir test en `backend/tests/core/test_dependencies.py` — `get_current_user` con token válido de usuario `estado=inactivo` retorna 401
- [x] 3.4 **GREEN**: en `backend/app/core/dependencies.py`, después de cargar el usuario, agregar validación `if user.estado != UsuarioEstado.activo: raise HTTPException(401, "Token invalid or expired")`
- [x] 3.5 **TRIANGULATE**: test en auth_service — login con usuario `estado=activo` sigue funcionando normalmente (no regresión)
- [x] 3.6 **TRIANGULATE**: test en dependencies — `get_current_user` con usuario `estado=activo` sigue retornando el usuario sin error

## 4. Fix: Impersonación compatible con HttpOnly cookie (D-03)

- [x] 4.1 **RED**: escribir integration test en `backend/tests/core/test_impersonation.py` — `get_impersonation_context` resuelve correctamente `impersonated_id` cuando el token llega via cookie (sin Authorization header)
- [x] 4.2 **GREEN**: en `backend/app/core/dependencies.py`, al final de `get_current_user`, guardar claims en `request.state.jwt_claims = claims`
- [x] 4.3 **GREEN**: en `backend/app/core/impersonation.py`, reemplazar la lectura desde `_bearer_scheme` por `claims = getattr(request.state, "jwt_claims", {})` y extraer `impersonated_id` desde ahí; eliminar la dependencia de `_bearer_scheme` y la llamada a `decode_token`
- [x] 4.4 Actualizar la firma de `get_impersonation_context` para aceptar `request: Request` en lugar de `credentials: HTTPAuthorizationCredentials | None`
- [x] 4.5 **TRIANGULATE**: test — `get_impersonation_context` también funciona cuando el token llega via Bearer header (compatibilidad backward)
- [x] 4.6 **TRIANGULATE**: test — cuando no hay `impersonated_id` en claims, retorna `ImpersonationContext(actor=user, impersonated=None)`
- [x] 4.7 Limpiar imports no usados en `impersonation.py` (`HTTPBearer`, `HTTPAuthorizationCredentials`, `decode_token` si ya no se usa)

## 5. Fix: URI TOTP con email real (D-04)

- [x] 5.1 **RED**: escribir test en `backend/tests/services/test_auth_service.py` — `enroll_2fa` genera una URI TOTP que contiene el email real del usuario (no el literal `"user"`)
- [x] 5.2 **GREEN**: en `backend/app/services/auth_service.py:enroll_2fa`, importar `decrypt_pii` y `get_settings`; desencriptar `user.email` antes de llamar `totp_provisioning_uri`; pasar `email=plaintext_email`
- [x] 5.3 **TRIANGULATE**: test — la URI generada tiene el formato correcto `otpauth://totp/activia-trace:<email>?secret=...&issuer=activia-trace`
- [x] 5.4 **TRIANGULATE**: test — el email desencriptado no se retorna en el response (solo `totp_secret` y `provisioning_uri` con el email embebido en la URI)

## 6. Verificación final

- [x] 6.1 Correr la suite completa de tests (`pytest backend/tests/`) — todos los tests deben pasar, cobertura ≥ 80% en archivos modificados
- [x] 6.2 Verificar que no hay imports muertos ni variables sin usar en los archivos editados (linting)
