# Tasks: jwt-storage-y-csrf

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~200 (ADR + backend auth.py + frontend api.ts + frontend useSession) |
| Suggested split | Single PR |

---

## GATE OBLIGATORIO: Decisión de equipo antes de continuar

**ANTES de ejecutar cualquier tarea de implementación, el equipo debe:**

1. Leer `design.md` de este change — sección "Análisis de las 3 opciones"
2. Elegir explícitamente una opción (A, B o C)
3. Escribir `docs/adr/004-jwt-token-storage.md` documentando la decisión
4. Comunicar al agente implementador cuál opción se elige

**Las tareas de implementación de este archivo están escritas para Opción C (HttpOnly cookies).** Si el equipo elige Opción A, solo ejecutar Phase 1 (ADR). Si elige Opción B, las tasks de frontend son distintas (solo revertir a module variables).

---

## Phase 1: ADR (mandatorio independientemente de la opción elegida)

- [ ] 1.1 Leer `frontend/src/shared/services/api.ts` completo — entender el token storage actual
- [ ] 1.2 Leer `frontend/src/tests/apiInterceptor.test.ts` — identificar qué tests dependen de `sessionStorage` o de `getAccessToken()`/`setTokens()`
- [ ] 1.3 Leer `backend/app/api/v1/routers/auth.py` para entender los endpoints de login, refresh y logout actuales
- [ ] 1.4 Leer `backend/app/main.py` para verificar la configuración de CORS actual (`allow_origins`, `allow_credentials`)
- [ ] 1.5 Crear `docs/adr/004-jwt-token-storage.md` con estructura:
  - Contexto (problema P7 + P8)
  - Opciones consideradas (A, B, C con pros/contras)
  - Decisión tomada y justificación
  - Consecuencias (qué cambia, qué riesgos quedan)

**Si la decisión es Opción A: marcar las fases 2-4 como `[N/A]` y terminar aquí.**

---

## Phase 2: Backend — HttpOnly cookies (solo Opción C)

- [ ] 2.1 Leer `backend/app/core/dependencies.py` para localizar `get_current_user` y entender cómo extrae el token hoy (probablemente de `Authorization: Bearer`)
- [ ] 2.2 Leer `backend/app/core/config.py` para verificar qué settings existen para CORS (`allowed_origins`) y si hay una lista explícita o un wildcard
- [ ] 2.3 Modificar el endpoint `POST /api/v1/auth/login` en `backend/app/api/v1/routers/auth.py` para llamar `response.set_cookie(...)` con `httponly=True, samesite="strict"` para ambos tokens
- [ ] 2.4 Modificar el endpoint `POST /api/v1/auth/refresh` para actualizar las cookies con los nuevos tokens rotados
- [ ] 2.5 Modificar el endpoint de logout (si existe) para limpiar las cookies (`Max-Age=0`)
- [ ] 2.6 Modificar `get_current_user` en `backend/app/core/dependencies.py` para leer el token de `request.cookies.get("access_token")` en lugar del header `Authorization: Bearer`
- [ ] 2.7 Verificar/actualizar el middleware CORS en `backend/app/main.py`:
  - `allow_credentials=True`
  - `allow_origins` debe ser una lista explícita (no `"*"` — incompatible con `allow_credentials`)
  - Si `allow_origins` es `"*"` actualmente, configurar `settings.allowed_origins` con la URL del frontend

## Phase 3: Frontend — migración de sessionStorage a cookies (solo Opción C)

- [ ] 3.1 Leer `frontend/src/features/auth/` completo para entender cómo `SessionProvider` usa los tokens hoy
- [ ] 3.2 Modificar `frontend/src/shared/services/api.ts`:
  - Eliminar `KEY_ACCESS`, `KEY_REFRESH`, las funciones `setTokens`, `clearTokens`, `getAccessToken`, `getRefreshToken`
  - Agregar `withCredentials: true` al `axios.create()`
  - Simplificar el request interceptor (ya no necesita leer token y adjuntarlo — el browser lo hace con la cookie)
  - Simplificar el response interceptor de 401: el retry de refresh solo necesita llamar al endpoint `/refresh`; no hay que leer ni guardar tokens manualmente
- [ ] 3.3 Modificar `frontend/src/features/auth/hooks/useSession.ts` y el `SessionProvider`:
  - Si el provider leía el token de `sessionStorage` al montar para saber si hay sesión activa: reemplazar por una llamada `GET /api/v1/auth/me` o equivalente (endpoint que verifica la cookie)
  - Si el backend no tiene un `GET /api/auth/me` accesible: agregarlo en esta iteración o usar la info del login response

## Phase 4: Tests de frontend (solo Opción C)

- [ ] 4.1 Ejecutar `npm run test` en `frontend/` — capturar baseline de tests fallando por los cambios
- [ ] 4.2 Actualizar `frontend/src/tests/apiInterceptor.test.ts`: eliminar mocks de `sessionStorage` y `getAccessToken`; mockear el comportamiento de cookies donde sea necesario
- [ ] 4.3 Ejecutar `npm run test` — todos los tests pasan

## Phase 5: Tests de backend (solo Opción C)

- [ ] 5.1 Ejecutar `pytest backend/ -q --tb=short` — identificar tests que fallan por el cambio en `get_current_user` (ahora lee cookie en vez de header `Authorization`)
- [ ] 5.2 Actualizar los tests afectados: los que usaban `headers={"Authorization": f"Bearer {token}"}` deben usar `cookies={"access_token": token}` en el cliente de test, o los que usan `override_dependency` para `get_current_user` siguen funcionando sin cambios
- [ ] 5.3 `pytest backend/ -q` — suite completa verde

## Verification

- [ ] V1 ADR existe en `docs/adr/004-jwt-token-storage.md` con la decisión documentada
- [ ] V2 (si Opción C) Login: cookies `access_token` y `refresh_token` aparecen en DevTools → Application → Cookies con `HttpOnly=true`
- [ ] V3 (si Opción C) `document.cookie` en la consola del browser NO muestra los tokens
- [ ] V4 (si Opción C) Recargar la página después de loguearse: el usuario sigue autenticado
- [ ] V5 (si Opción C) `pytest backend/ -q` verde
- [ ] V6 (si Opción C) `cd frontend && npm run test` verde
