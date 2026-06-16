## Context

El sistema de autenticación de activia-trace fue completado por C-41 (jwt-storage-y-csrf), que migró tokens a HttpOnly cookies para browser clients. Una revisión post-C-41 identificó cuatro defectos de seguridad en el código existente:

1. **`rate_limit.py:99-102`** — `get_client_ip` confía incondicionalmente en el header `X-Forwarded-For` enviado por el cliente. En producción, Nginx actúa como reverse proxy y siempre agrega la IP real del cliente al header. Sin embargo, un cliente directo (o un attacker que bypasee Nginx) puede enviar `X-Forwarded-For: 1.2.3.4` y el rate limiter usará esa IP falsa como clave de throttling, anulando la protección.

2. **`auth_service.py:88-103` y `dependencies.py:85-88`** — Login y `get_current_user` no validan `usuario.estado`. Un usuario con `estado=inactivo` (soft-deleted o deshabilitado administrativamente) puede iniciar sesión y operar en la API con normalidad.

3. **`impersonation.py:87-124`** — `get_impersonation_context` instancia su propio `HTTPBearer` (`_bearer_scheme`) para leer el token. Si el cliente usa HttpOnly cookies (post-C-41), `credentials` es `None` y el bloque de extracción de `impersonated_id` se salta completamente, devolviendo siempre `ImpersonationContext(actor=user, impersonated=None)` — la impersonación nunca funciona para browser clients.

4. **`auth_service.py:232`** — `enroll_2fa` llama `totp_provisioning_uri(secret=secret, email="user", ...)`. El string literal `"user"` hace que todos los códigos QR muestren la cuenta como `activia-trace:user`, imposibilitando distinguir entre múltiples cuentas en el mismo autenticador.

## Goals / Non-Goals

**Goals:**
- Hacer que el rate limiter solo confíe en `X-Forwarded-For` cuando la request proviene de una IP de proxy explícitamente configurada
- Rechazar con 401 a usuarios con `estado != activo` en login y en `get_current_user`
- Hacer que `get_impersonation_context` funcione tanto para Bearer header como para HttpOnly cookie
- Usar el email real del usuario (desencriptado) al generar la URI TOTP

**Non-Goals:**
- Cambiar el mecanismo de rate limiting (algoritmo, storage, límites)
- Modificar el flujo de login completo ni los claims del JWT
- Implementar IP allowlisting a nivel de infraestructura (Nginx/firewall)
- Rotación de tokens de 2FA existentes (el fix es prospectivo)

## Decisions

### D-01: TRUSTED_PROXY_IPS en Settings — lista configurable vs. variable de entorno

**Decisión:** Agregar `trusted_proxy_ips: list[str]` en `config.py:Settings` con default `["127.0.0.1"]` (loopback — Nginx en mismo host). En producción se configura con la IP real del proxy vía env var `TRUSTED_PROXY_IPS`.

**Lógica en `get_client_ip`:**
```python
def get_client_ip(request: Request, settings: Settings) -> str:
    direct_ip = request.client.host if request.client else "unknown"
    if direct_ip in settings.trusted_proxy_ips:
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    return direct_ip
```

**Alternativa descartada:** Usar `ProxyHeadersMiddleware` de uvicorn. Este middleware muta `request.client.host` globalmente, lo cual es correcto para algunos casos pero crea acoplamiento implícito: cualquier código que lea `request.client.host` pasará a ver la IP del cliente (no del proxy) sin saberlo. La solución explícita en `get_client_ip` es más legible y testeable.

**Alternativa descartada:** Confiar en uvicorn `--proxy-headers` flag (solo configurable en CLI, no en código; dificulta testing).

### D-02: Validación de estado — dónde y qué mensaje

**Decisión:** Validar `usuario.estado` en **dos lugares**:

- **Login** (`auth_service.py`, después de `verify_password`): `raise HTTPException(401, "Invalid credentials")`. El mismo mensaje genérico que credenciales incorrectas — no revela si el usuario existe pero está inactivo.
- **`get_current_user`** (`dependencies.py`, después de cargar el usuario): `raise HTTPException(401, "Token invalid or expired")`. El mismo mensaje que token inválido — no revela que el usuario fue desactivado mid-session.

**El enum `UsuarioEstado`** ya existe en `app/models/usuario.py` — no requiere cambios.

**Alternativa descartada:** Retornar 403 "Account disabled" — más informativo para el usuario pero leak de información para un attacker.

### D-03: Impersonación — leer `impersonated_id` del request state

**Decisión:** Modificar `get_current_user` para guardar los claims decodificados en `request.state.jwt_claims`. `get_impersonation_context` lee `request.state.jwt_claims.get("impersonated_id")` en lugar de re-decodificar el token.

Esto elimina la dependencia de `_bearer_scheme` en `get_impersonation_context` y hace la extracción agnóstica de dónde viene el token (Bearer o cookie).

**Flujo resultante:**
```
get_current_user(request, cookie, bearer, session)
  → decode token (cookie preferred, Bearer fallback — ya implementado post-C-41)
  → request.state.jwt_claims = claims   ← NUEVO
  → return usuario

get_impersonation_context(request, current_user, session)
  → claims = request.state.jwt_claims   ← lee del state, no de Bearer
  → impersonated_id = claims.get("impersonated_id")
  → load impersonated user if present
```

**Alternativa descartada:** Retornar `(usuario, claims)` desde `get_current_user` — cambiaría la firma de una dependencia usada en muchos endpoints, requiriendo actualizar todos los callers.

**Alternativa descartada:** Pasar `claims` como parámetro adicional — FastAPI Depends no permite pasar valores entre dependencias fuera del grafo de inyección.

### D-04: Email en URI TOTP — decrypt en memoria

**Decisión:** En `enroll_2fa`, antes de llamar `totp_provisioning_uri`, desencriptar el email:

```python
encryption_key = settings.encryption_key
plaintext_email = decrypt_pii(user.email, encryption_key)
uri = totp_provisioning_uri(secret=secret, email=plaintext_email, issuer="activia-trace")
```

El email desencriptado existe solo en el stack frame de `enroll_2fa` — nunca se persiste ni se retorna al cliente.

`decrypt_pii` ya existe en `app/core/security.py`. `settings` se inyecta vía `Depends(get_settings)` (patrón ya usado en otros servicios).

## Risks / Trade-offs

- **[Riesgo D-01] Configuración incorrecta en deploy** — Si `TRUSTED_PROXY_IPS` no incluye la IP real del proxy en producción, `X-Forwarded-For` nunca se lee y el rate limiter usa la IP del proxy (todos los clientes comparten el mismo bucket). Mitigación: documentar en `.env.example`; el default `127.0.0.1` cubre el caso típico de Nginx en localhost.

- **[Riesgo D-01] Docker networking** — En docker-compose, Nginx y FastAPI están en la misma red virtual; la IP del proxy puede ser `172.x.x.x`, no `127.0.0.1`. Mitigación: configurar `TRUSTED_PROXY_IPS=172.18.0.1` (o el gateway de la red) en `docker-compose.yml`.

- **[Riesgo D-03] `request.state` no inicializado** — Si algún test llama a `get_current_user` sin `request.state`, puede fallar. Mitigación: `request.state` siempre existe en FastAPI `Request`; `getattr(request.state, "jwt_claims", {})` como fallback defensivo en `get_impersonation_context`.

- **[Trade-off D-02] Sesiones activas de usuarios desactivados** — Un usuario desactivado con un access token válido será rechazado en el siguiente request (token no revocado, pero validación de estado falla). La ventana de ~15 minutos hasta que expire el token es aceptable dado que el token ya es de vida corta.

## Migration Plan

1. Los cambios son backward-compatible — no alteran el schema de BD ni el contrato de la API pública.
2. Agregar `TRUSTED_PROXY_IPS` al `.env.example` con valor `127.0.0.1` y nota explicativa.
3. En deploy: actualizar el `.env` de producción con la IP real del proxy antes de reiniciar el servicio.
4. No se requiere migración Alembic.
5. Rollback: revertir los archivos modificados (sin impacto en BD).

## Open Questions

- **OQ-01**: ¿La IP del proxy en Easypanel/Docker es siempre `127.0.0.1` o varía según la red? → Verificar con `docker network inspect` en el entorno de producción antes del deploy.
