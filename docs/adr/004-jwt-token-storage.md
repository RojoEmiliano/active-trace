# ADR-004: JWT Token Storage y protección CSRF

**Status**: Accepted
**Date**: 2026-06-16
**Deciders**: equipo activia-trace
**Change**: `jwt-storage-y-csrf`

---

## Contexto

Dos problemas de seguridad acoplados impulsaron esta decisión:

**P7 — Token storage inseguro**: `frontend/src/shared/services/api.ts` almacenaba los tokens JWT en `sessionStorage`. El comentario del archivo reconocía que era un "upgrade from pure in-memory (D-01) for development convenience" y que la decisión "nunca se formalizó". En producción, `sessionStorage` es accesible desde JavaScript; cualquier script XSS inyectado en la SPA puede leer los tokens y usarlos para llamadas autenticadas. Este es el vector de ataque más común en SPAs con JWT en storage.

**P8 — CSRF**: La regla de negocio RN-28 especifica protección contra CSRF. La implementación con Bearer token en el header `Authorization` mitiga CSRF de forma natural (los navegadores no envían headers custom automáticamente en requests cross-site). Sin embargo, si el storage migra a cookies, el CSRF se vuelve relevante y debe mitigarse explícitamente.

Los dos problemas están acoplados: la solución a P7 determina si P8 requiere acción adicional.

---

## Opciones consideradas

### Opción A — Mantener `sessionStorage` + documentar como ADR

**Qué hace**: Formalizar la decisión actual como una decisión consciente. Sin cambios de código.

**Ventajas**:
- Cero cambios de código — riesgo de regresión mínimo.
- `sessionStorage` sobrevive a recarga de página dentro del mismo tab (buena UX).
- La aplicación ya funciona con este storage.

**Desventajas**:
- Los tokens siguen siendo vulnerables a XSS. Cualquier script inyectado puede leer `sessionStorage.getItem("at")` y exfiltrar tokens.
- RN-28 (protección CSRF) queda parcialmente cubierta: los Bearer tokens mitigan CSRF pero no XSS.
- Requiere controles XSS estrictos en el entorno (CSP muy restrictivo) para ser aceptable.

**Cuándo elegirla**: Aplicaciones con controles XSS estrictos (CSP muy restrictivo, dominio controlado, sin contenido de usuarios) y costo de migración mayor al riesgo residual aceptado conscientemente.

---

### Opción B — Migrar a in-memory (module variables, sin persistencia)

**Qué hace**: Revertir al diseño original D-01. Los tokens viven en variables de módulo en `api.ts`. Se pierden al recargar la página.

**Ventajas**:
- Máxima protección contra XSS: los tokens no son accesibles desde otro tab ni después de F5.
- Sin cambios en el backend.

**Desventajas**:
- Muy mala UX: cualquier recarga (F5, navegación directa a una URL) cierra la sesión.
- Incompatible con SSO o cualquier redirección que haga perder el estado JS.
- No apta para una SPA de uso frecuente como activia-trace.

**Cuándo elegirla**: Aplicaciones de alta seguridad donde la UX degradada es aceptable (ej: paneles de operaciones críticas con sesiones cortas).

---

### Opción C — HttpOnly cookies + SameSite=Strict (ELEGIDA)

**Qué hace**: El backend devuelve los tokens en cookies `HttpOnly; SameSite=Strict`. El browser las envía automáticamente con cada request. La SPA usa `withCredentials: true` en Axios. No hay tokens accesibles desde JavaScript.

**Ventajas**:
- Tokens inaccesibles desde JS: `document.cookie` no expone las cookies HttpOnly. XSS no puede leer ni exfiltrar los tokens.
- Las cookies sobreviven a recarga de página: misma UX que `sessionStorage` pero con protección XSS real.
- CSRF mitigado por `SameSite=Strict`: el browser no envía las cookies en requests iniciados desde otro origen (cross-site). RN-28 cubierta explícitamente.
- Estándar de la industria para SPAs con seguridad seria.

**Desventajas**:
- Requiere cambios en el backend (`set-cookie` en `/login`, `/refresh`, `/logout`).
- CORS debe configurarse con `allow_credentials=True` y origins explícitos (ya resuelto en este mismo PR).
- Los tests de Axios que mockean tokens necesitan actualizarse para trabajar con cookies.
- No funciona en contextos cross-domain sin `SameSite=None; Secure` (no aplica: activia-trace es single-domain).
- `SameSite=Strict` puede romper flujos OAuth o redirect-based auth: no aplica por ahora (sistema usa username/password; documentado para evaluación futura).

---

## Decisión

**Opción C — HttpOnly cookies + SameSite=Strict.**

**Justificación**: activia-trace es una plataforma académica multi-tenant que maneja datos sensibles (calificaciones, comunicaciones, honorarios). El riesgo residual de XSS con `sessionStorage` es inaceptable en un contexto de producción real. La Opción C elimina ese vector sin degradar la UX (las cookies persisten en F5) y sin la complejidad adicional de un CSRF token explícito (gracias a `SameSite=Strict`).

Los prerrequisitos de CORS (`allow_credentials=True` + `allowed_origins` lista explícita) ya estaban resueltos en el mismo change, por lo que el costo de migración es bajo.

---

## Consecuencias

### Qué cambia

**Backend**:
- `POST /api/auth/login`: además del body (mantenido por compatibilidad durante la transición), emite cookies `access_token` y `refresh_token` con `HttpOnly=True; SameSite=Strict`.
- `POST /api/auth/refresh`: emite nuevas cookies al rotar tokens. Acepta el refresh token tanto del body (`refresh_token`) como de la cookie (fallback).
- `POST /api/auth/logout`: limpia ambas cookies con `Max-Age=0`.
- `get_current_user` en `dependencies.py`: lee el token de `request.cookies.get("access_token")` con fallback a `Authorization: Bearer` para compatibilidad hacia atrás (los tests existentes siguen funcionando sin modificación).

**Frontend**:
- `api.ts`: agrega `withCredentials: true` al cliente Axios. El request interceptor ya no adjunta tokens manualmente (el browser los envía por cookie). El response interceptor de 401 (refresh automático) llama al endpoint `/api/auth/refresh` sin leer ni guardar tokens — las cookies se manejan automáticamente. Las funciones `setTokens`, `clearTokens`, `getAccessToken`, `getRefreshToken` se convierten en no-ops o devuelven `null` para no romper llamadas existentes.
- `SessionProvider.tsx`: ya no lee `getAccessToken()` para rehidratar la sesión; en su lugar llama a `GET /api/auth/me` (el browser envía la cookie automáticamente). El estado de sesión ya no guarda tokens — solo el perfil de usuario.
- `authService.ts`: `logoutSession` ya no necesita pasar `refresh_token` en el body (el backend lo lee de la cookie), pero se mantiene compatible.

### Riesgos residuales

| Riesgo | Mitigación | Estado |
|--------|-----------|--------|
| `SameSite=Strict` rompe flujos OAuth/redirect | No aplica: sistema usa username/password | Documentado para evaluación futura |
| Cross-domain: cookies no se envían sin `SameSite=None` | No aplica: activia-trace es single-domain | Fuera de scope |
| Usuarios actuales perderán sesión al desplegar | Comportamiento esperado: deben re-loguearse | Aceptado |
| Tests que mockean `sessionStorage` necesitan actualización | Actualización parte de este change | Resuelto |
| `secure=True` requiere HTTPS en producción | Cookies con `secure=True` solo en `app_env == "production"`; en dev `secure=False` | Resuelto en implementación |

### Lo que NO cambia

- El modelo de datos y los servicios de autenticación backend (sin cambios en DB ni en `auth_service`).
- La rotación de refresh tokens y la invalidación de familias (implementado en C-03, inalterado).
- CSRF token explícito (double-submit cookie): no necesario con `SameSite=Strict`. Se evalúa si se requiere compatibilidad con navegadores que no soportan `SameSite` en iteraciones futuras.
- Migración de sesiones existentes: no aplica — los usuarios en producción deberán re-loguearse una vez al desplegar.
