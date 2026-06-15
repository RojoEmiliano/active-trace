# Proposal: jwt-storage-y-csrf

**Change**: `jwt-storage-y-csrf`
**Type**: decision
**Governance**: ALTO
**Delivery**: single PR (opción elegida)
**Status**: proposed

---

## 1. Intent

Este change es ante todo una **decisión de arquitectura de seguridad** que el equipo debe tomar explícitamente antes de que se escriba una sola línea de código. La implementación que siga (sea cual sea la opción elegida) debe documentarse como ADR y es la que se implementa en este change.

**Problema P7 — Token storage**: `frontend/src/shared/services/api.ts` almacena los tokens JWT de acceso y refresh en `sessionStorage`. El comentario en el archivo dice explícitamente que es un "upgrade from pure in-memory (D-01) for development convenience" y que la decisión "nunca se formalizó". En producción, `sessionStorage` es accesible desde JavaScript — cualquier XSS que inyecte un script malicioso en la SPA puede leer los tokens y usarlos para llamadas autenticadas. Este es el vector de ataque más común en SPAs con JWT en storage.

**Problema P8 — CSRF**: La regla de negocio RN-28 especifica protección contra CSRF. La implementación actual usa Bearer token en el header `Authorization`, lo que naturalmente mitiga CSRF (los navegadores no envían headers custom automáticamente). Sin embargo, si la decisión de storage migra a cookies HttpOnly (que es la mejor práctica para XSS), el CSRF se vuelve relevante y hay que implementarlo explícitamente.

Los dos problemas están acoplados: la respuesta a P7 determina si P8 requiere acción.

Este change produce: (a) el ADR que documenta la decisión y sus tradeoffs, y (b) la implementación de la opción elegida. Las tasks están escritas para la **Opción C (HttpOnly cookies)**, que es la recomendada por el diseño. El equipo puede elegir la Opción A (mantener sessionStorage + ADR) si decide que el riesgo de XSS es aceptable en su contexto.

**IMPORTANTE: Este change requiere una DECISIÓN EXPLÍCITA del equipo antes de implementar.** El cambio de storage es cross-cutting: afecta login, refresh, logout, y potencialmente la configuración del backend (CORS con `allow_credentials`). No se debe implementar sin consenso.

**Success looks like**:
- Existe un ADR en `docs/adr/004-jwt-token-storage.md` que documenta la decisión tomada, sus tradeoffs y la justificación.
- La opción elegida está implementada completamente (frontend + backend si aplica).
- Los tests de frontend existentes en `frontend/src/tests/` siguen verdes.
- No hay tokens en `sessionStorage` en producción (si se elige opción B o C).

---

## 2. Scope

### Commit 1: `docs(adr): 004 — decisión de JWT token storage y CSRF`
- `docs/adr/004-jwt-token-storage.md` — NUEVO: ADR con las 3 opciones, sus tradeoffs y la opción elegida

### (Si se elige Opción C — HttpOnly cookies)

### Commit 2: `feat(auth): backend — set-cookie en login y refresh`
- `backend/app/api/v1/routers/auth.py` — modificar los endpoints de `POST /login` y `POST /refresh` para devolver las tokens en cookies HttpOnly + SameSite=Strict además del body (o en lugar del body, según la decisión)
- `backend/app/main.py` — verificar que CORS tiene `allow_credentials=True` y que `allow_origins` no sea `"*"`

### Commit 3: `refactor(ui): api.ts — migrar de sessionStorage a cookies`
- `frontend/src/shared/services/api.ts` — eliminar las funciones `setTokens`, `clearTokens`, `getAccessToken`, `getRefreshToken` y la lógica de `sessionStorage`; adaptar los interceptors de Axios para que confíen en las cookies (el browser las envía automáticamente con `withCredentials: true`)

### Commit 4: `refactor(ui): useSession — adaptar a cookie-based auth`
- `frontend/src/features/auth/hooks/useSession.ts` y el `SessionProvider` correspondiente — adaptar el estado de sesión para que no dependa de leer tokens de `sessionStorage`

---

## 3. Out of Scope

- Implementar 2FA o rotación de refresh token — ya implementado en C-03.
- Migrar tokens existentes en `sessionStorage` de usuarios actuales — al desplegar, los usuarios deberán loguearse nuevamente.
- Implementar CSRF con double-submit cookie (ya que SameSite=Strict mitiga la mayoría de los vectores; si el equipo requiere compatibilidad con navegadores viejos, se evalúa en una iteración posterior).
- Cambios en el modelo de DB o en los servicios de autenticación backend.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| HttpOnly cookies no son accesibles desde JS → dificulta saber si el usuario está autenticado para la UI | El backend puede exponer un endpoint `GET /api/auth/me` (sin token en header, usando cookie) que la SPA llama al montar para saber si hay sesión activa |
| `SameSite=Strict` puede romper flujos OAuth o redirect-based auth | No aplica por ahora — el sistema usa username/password; documentar en el ADR |
| CORS con `allow_credentials=True` requiere que `allow_origins` sea una lista explícita, no `"*"` | Verificar `backend/app/main.py` — el middleware CORS actual puede tener `"*"` que es incompatible con `allow_credentials` |
| Tests de frontend que mockean `sessionStorage` fallarán con la migración | Actualizar los mocks en `frontend/src/tests/` al migrar; leer `frontend/src/tests/apiInterceptor.test.ts` antes de implementar |
| La decisión de storage puede tener implicaciones en el diseño de `refresh` si el refresh token también va en cookie | Definir en el ADR si ambos tokens van en cookies o solo el refresh va en cookie HttpOnly y el access token va en memoria |
