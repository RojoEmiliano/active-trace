## REMOVED Requirements

### Requirement: Función refreshToken() en authService
**Reason:** Dead code que viola ADR-004. El refresh del access token es responsabilidad exclusiva del interceptor en `api.ts` (interceptor de respuesta 401). Exponer una función `refreshToken(currentRefreshToken: string)` que recibe el token como parámetro lo hace accesible desde JS user-land, lo que ADR-004 prohíbe explícitamente.
**Migration:** No hay consumidores en la codebase. El interceptor en `frontend/src/shared/services/api.ts` gestiona el refresh de forma transparente. No se requiere reemplazo.
