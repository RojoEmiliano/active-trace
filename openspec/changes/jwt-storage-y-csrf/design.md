# Design: jwt-storage-y-csrf

**Phase**: design | **Governance**: ALTO | **Status**: designed

---

## Architecture approach

Este design presenta los tradeoffs de las 3 opciones y recomienda la **Opción C (HttpOnly cookies)**. La decisión final pertenece al equipo y debe documentarse en `docs/adr/004-jwt-token-storage.md` antes de que el agente implementador escriba código.

---

## Análisis de las 3 opciones

### Opción A — Mantener `sessionStorage` + documentar como ADR

**Qué hace**: Formalizar la decisión actual como una decisión consciente, documentar los riesgos y las mitigaciones, agregar el ADR. Sin cambios de código.

**Ventajas**:
- Cero cambios de código — riesgo de regresión mínimo.
- `sessionStorage` sobrevive a recarga de página (mejor UX que in-memory).
- La app ya funciona con este storage.

**Desventajas**:
- Los tokens siguen siendo vulnerables a XSS. Cualquier script inyectado puede leer `sessionStorage.getItem("at")`.
- RN-28 (protección CSRF) queda parcialmente cubierta — los Bearer tokens mitigan CSRF pero no XSS.

**Cuándo elegirla**: Si el contexto de despliegue tiene controles XSS estrictos (CSP muy restrictivo, dominio controlado, no se acepta contenido de usuarios) y el costo de migrar es mayor que el riesgo residual.

---

### Opción B — Migrar a in-memory (module variables, sin persistencia)

**Qué hace**: Revertir al diseño original D-01 — los tokens viven en variables de módulo en `api.ts`. Se pierden al recargar la página.

**Ventajas**:
- Máxima protección contra XSS — los tokens no son accesibles desde otro tab ni después de F5.

**Desventajas**:
- Muy mala UX: F5 cierra la sesión. El usuario tiene que loguearse después de cada recarga.
- Incompatible con SSO o cualquier redirección que haga perder el estado JS.

**Cuándo elegirla**: Aplicaciones de alta seguridad donde el refresh es aceptable. No recomendada para una SPA de uso frecuente como activia-trace.

---

### Opción C — HttpOnly cookies + SameSite=Strict (RECOMENDADA)

**Qué hace**: El backend devuelve los tokens en cookies HttpOnly. El browser las envía automáticamente con cada request. La SPA usa `withCredentials: true` en Axios. No hay tokens accesibles desde JS.

**Ventajas**:
- Tokens inaccesibles desde JS — XSS no puede leer las cookies HttpOnly.
- Las cookies sobreviven a recarga de página — misma UX que sessionStorage pero más seguras.
- CSRF mitigado por `SameSite=Strict` — el browser no envía las cookies en requests cross-site.
- RN-28 cubierta explícitamente.

**Desventajas**:
- Requiere cambios en el backend (`set-cookie` en `/login`, `/refresh`, `/logout`).
- CORS debe configurarse con `allow_credentials=True` y origins explícitos.
- Los tests de Axios que mockean tokens necesitan actualizarse.
- No funciona en contextos cross-domain sin `SameSite=None; Secure` (implica HTTPS obligatorio en prod).

**Cuándo elegirla**: Aplicaciones web estándar con dominio controlado. Es el estándar de la industria para SPAs con seguridad seria.

---

## Component / data-flow map (Opción C)

```
POST /api/v1/auth/login
  → backend: verifica credenciales
  → response: set-cookie access_token=...; HttpOnly; SameSite=Strict; Path=/
               set-cookie refresh_token=...; HttpOnly; SameSite=Strict; Path=/api/auth/refresh
  → frontend: no necesita leer tokens — browser los almacena automáticamente

GET /api/v1/analisis/ranking
  → frontend: apiClient con withCredentials: true
  → browser: envía cookies automáticamente
  → backend: middleware lee cookie access_token

POST /api/v1/auth/refresh
  → browser: envía cookie refresh_token (Path=/api/auth/refresh)
  → backend: rota tokens, devuelve nuevas cookies

POST /api/v1/auth/logout
  → backend: set-cookie access_token=; Max-Age=0 (limpiar)
              set-cookie refresh_token=; Max-Age=0
```

---

## Implementation details (Opción C)

### Backend: `backend/app/api/v1/routers/auth.py`

En el endpoint de login, modificar para agregar cookies:

```python
from fastapi.responses import JSONResponse

@router.post("/login")
async def login(body: LoginRequest, response: Response, ...):
    tokens = await auth_service.login(body)
    response.set_cookie(
        key="access_token",
        value=tokens.access_token,
        httponly=True,
        samesite="strict",
        secure=settings.app_env == "production",
        max_age=settings.access_token_expire_minutes * 60,
    )
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        samesite="strict",
        secure=settings.app_env == "production",
        path="/api/v1/auth/refresh",
        max_age=settings.refresh_token_expire_days * 86400,
    )
    return {"message": "ok"}  # No exponer tokens en body
```

El middleware de autenticación (`get_current_user`) necesita leer el token de la cookie:

```python
async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> Usuario:
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="No autenticado")
    ...
```

### Backend: `backend/app/main.py`

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,  # Lista explícita, NUNCA "*"
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Frontend: `frontend/src/shared/services/api.ts`

```typescript
// Eliminar: setTokens, clearTokens, getAccessToken, getRefreshToken
// Eliminar: lógica de sessionStorage

export const apiClient = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
  withCredentials: true,  // CRÍTICO: envía cookies con cada request
});

// Request interceptor: ya no necesita adjuntar token manualmente
// Response interceptor: el retry de 401 llama /api/v1/auth/refresh
// (sin leer refresh_token de sessionStorage — la cookie se envía automáticamente)
```

---

## Verification

```bash
# 1. En el browser: DevTools → Application → Cookies
#    después del login: access_token y refresh_token visibles con HttpOnly=true
#    → NO accesibles desde document.cookie ni sessionStorage

# 2. En DevTools Console:
#    document.cookie  → no debe mostrar access_token ni refresh_token
#    sessionStorage.getItem("at")  → null

# 3. Tests de Axios:
cd frontend && npm run test

# 4. Verify CORS headers con credentials
curl -v -X POST http://localhost:8000/api/v1/auth/login \
     -H "Content-Type: application/json" \
     -H "Origin: http://localhost:5173" \
     -d '{"email":"...","password":"..."}' 2>&1 | grep -E "set-cookie|access-control"
# Debe aparecer: Set-Cookie: access_token=...; HttpOnly
# Y: Access-Control-Allow-Credentials: true

# 5. Verificar que F5 no cierra la sesión:
#    Loguearse → recargar la página → seguir autenticado (cookie persiste en el browser)
```
