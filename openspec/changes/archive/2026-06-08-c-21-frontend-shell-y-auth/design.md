## Context

El backend de activia-trace tiene autenticación JWT completa (C-03: login, 2FA, refresh rotation, logout, reset de contraseña) y el modelo RBAC con permisos finos (C-04). El frontend no existe. Este change crea el proyecto frontend desde cero y establece los patrones de autenticación, gestión de sesión y guard de rutas que todos los módulos posteriores de la SPA usarán.

La arquitectura frontend sigue el patrón feature-based definido en `docs/ARQUITECTURA.md §4`: cada módulo de negocio (auth, alumnos, materias, etc.) vive en `features/{nombre}/` con sus propios componentes, hooks, servicios y tipos. La capa `shared/` centraliza las utilidades transversales (cliente HTTP, componentes UI reutilizables, hooks de sesión).

**Restricciones relevantes:**
- React 19 (no `forwardRef` — refs como props directas).
- Tailwind CSS v4 con config CSS-first (`@theme`), sin `tailwind.config.ts`.
- Sin `any` en TypeScript; `strict: true` en `tsconfig`.
- Componentes < 200 LOC.
- Tokens de auth NO en `localStorage` (mitigación XSS).

## Goals / Non-Goals

**Goals:**
- Scaffold completo del proyecto frontend con toda la toolchain configurada y funcional.
- Cliente HTTP que maneje JWT, refresh transparente y 401/403 sin código repetido en cada feature.
- Pantallas de login, 2FA, recuperación de contraseña, logout operativos contra los endpoints de C-03.
- Guard de rutas que proteja rutas privadas por sesión y por permiso específico.
- Layout base con menú adaptado a permisos — extensible para todos los módulos futuros.
- Suite de tests mínima que demuestre el comportamiento del flujo de auth y del guard.

**Non-Goals:**
- Implementación de ningún módulo de negocio más allá de auth (alumnos, materias, etc. son changes posteriores).
- Diseño visual definitivo del design system — este change establece el shell funcional; la identidad visual fina se refina en fases posteriores.
- Integración real con el backend en entornos de CI de este change — los tests usan mocks de API.
- Portal del alumno (Moodle SSO, Fase 2 per ADR-001).

## Decisions

### D-01: Almacenamiento de tokens en memoria (no localStorage)

**Decisión**: el access token y el refresh token se almacenan en variables de módulo en `shared/services/api.ts`, nunca en `localStorage` ni `sessionStorage`.

**Rationale**: `localStorage` es accesible por cualquier script de la página (XSS directo). Almacenar en memoria elimina ese vector. El trade-off es que un refresh de página (F5) cierra la sesión del usuario, porque la memoria se pierde.

**Mitigación del trade-off**: al montar la app, si hay un refresh token disponible en cookie `HttpOnly` (cuando el backend lo soporte), se hace un silent refresh automático. En la implementación inicial (sin cookie HttpOnly), el usuario debe re-loguearse tras F5. Este comportamiento es aceptable para una plataforma de gestión interna de uso profesional (no consumer).

**Alternativa descartada**: cookie `HttpOnly` para ambos tokens desde el inicio. Requiere configuración de CORS/cookie de mismo dominio en backend; añade complejidad de infraestructura fuera del scope de este change.

### D-02: Singleton de Axios con interceptores para JWT y refresh

**Decisión**: un único cliente Axios instanciado en `shared/services/api.ts` con dos interceptores:
1. **Request interceptor**: adjunta `Authorization: Bearer <token>` si hay sesión.
2. **Response interceptor**: captura 401, ejecuta refresh, reintenta la request original.

**Rationale**: centralizar el manejo de auth en el cliente evita duplicar lógica en cada hook de TanStack Query. Todos los hooks de `features/*/services/` importan el mismo cliente y obtienen el comportamiento de auth automáticamente.

**Cola de requests durante refresh**: cuando el interceptor de 401 dispara el refresh, los requests concurrentes deben esperar. Se implementa con una promesa compartida (`refreshPromise`) que se crea una sola vez y se comparte entre todos los interceptores en espera. Al resolver, cada request reintenta con el nuevo token.

```
// Pseudocódigo del interceptor
let refreshPromise: Promise<string> | null = null;

apiClient.interceptors.response.use(null, async (error) => {
  if (error.response?.status === 401 && !error.config._retry) {
    error.config._retry = true;
    if (!refreshPromise) {
      refreshPromise = doRefresh().finally(() => { refreshPromise = null; });
    }
    const newToken = await refreshPromise;
    error.config.headers.Authorization = `Bearer ${newToken}`;
    return apiClient(error.config);
  }
  return Promise.reject(error);
});
```

### D-03: Contexto de sesión con React Context + hook useSession

**Decisión**: el estado de sesión del usuario (tokens, permisos, datos del perfil) se gestiona con `React.createContext` en `features/auth/` y se expone a través del hook `useSession()`.

**Estructura del contexto**:
```typescript
interface SessionContext {
  user: UserProfile | null;       // datos de GET /users/me
  permissions: string[];          // lista de "modulo:accion"
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<LoginResult>;
  logout: () => Promise<void>;
  setTokens: (access: string, refresh?: string) => void;
}
```

**Rationale**: React Context es suficiente para datos de sesión que cambian raramente (solo en login/logout/refresh) y son leídos por muchos componentes (layout, guards, menú). TanStack Query se reserva para datos del servidor que se revalidan frecuentemente.

**Alternativa descartada**: Zustand o Redux para el estado de sesión. Son apropiados para estado complejo y dinámico; la sesión es simple y poco frecuente — Context es idiomático en React para este caso.

### D-04: Guard de rutas como componente wrapper `<RequireAuth>`

**Decisión**: el guard se implementa como componente `<RequireAuth permission="modulo:accion">` que envuelve las rutas en el router. Sin permiso especificado, solo verifica sesión activa.

```typescript
// Uso en el router
<Route path="/alumnos" element={
  <RequireAuth permission="alumnos:ver">
    <AlumnosPage />
  </RequireAuth>
} />
```

**Rationale**: es el patrón idiomático de React Router v6 y mantiene la declaración de permisos colocada junto a la definición de rutas, que es donde vive la intención. Alternativa (loader-based guards de React Router 6.4+) agrega complejidad sin beneficio claro para este uso.

### D-05: Menú lateral basado en mapa de capacidades

**Decisión**: el menú lateral se define como un array de `MenuItem` en la capa de configuración:

```typescript
interface MenuItem {
  label: string;
  icon: string;
  path: string;
  requiredPermission: string;  // "modulo:accion" — cualquiera del módulo
}
```

Al renderizar, se filtra el array por `permissions.includes(item.requiredPermission)`. Los ítems que el usuario no puede ver no están en el DOM (no solo ocultos con CSS).

**Rationale**: mantener la lógica de visibilidad en una capa de datos en lugar de en el template hace que agregar nuevos módulos no requiera modificar el componente de layout — solo agregar una entrada al array.

### D-06: Tailwind CSS v4 — configuración CSS-first

**Decisión**: la configuración del design system (colores, tipografía, espaciado) vive en el CSS principal vía `@theme`. No se crea `tailwind.config.ts`.

```css
/* src/index.css */
@import "tailwindcss";

@theme {
  --color-brand-500: #0f5f97;
  --color-brand-600: #0a4d7d;
  --font-sans: "Inter", ui-sans-serif, system-ui;
}
```

**Rationale**: es el modelo canónico de Tailwind v4. La config JS era un workaround necesario en v3; v4 lo elimina completamente. Mantener la restricción explícita en CLAUDE.md evita que futuros agentes creen config JS por inercia.

## Risks / Trade-offs

**[Riesgo] Pérdida de sesión en F5** → la sesión en memoria no sobrevive un refresh de página. Mitigación: mensaje de feedback claro al recargar ("Tu sesión ha expirado, por favor volvé a ingresar"). Solución definitiva: cookie HttpOnly (fuera de scope de este change; se puede agregar en C-02 si el backend la soporta).

**[Riesgo] React 19 en producción es relativamente reciente** → los plugins de Vite y algunas bibliotecas pueden tener incompatibilidades. Mitigación: fijar versiones exactas en `package.json` en el scaffold inicial; testear el build de producción como parte de los criterios de done.

**[Riesgo] El endpoint `GET /api/v1/users/me` no existe aún en C-03/C-04** → los permisos del usuario se necesitan para el guard y el menú. Mitigación: verificar la existencia del endpoint antes de la implementación; si no existe, crearlo como tarea de setup (es un endpoint trivial dado que el modelo RBAC ya está).

**[Riesgo] 2FA: la ruta `/login/2fa` necesita estado transitorio del paso 1** → si el usuario navega directamente a `/login/2fa`, no hay contexto de qué usuario está verificando. Mitigación: el estado transitorio (por ejemplo, un `preAuthToken` temporal emitido por el backend en el paso 1) se guarda en el SessionContext hasta completar el login de 2FA. Si no hay estado transitorio, redirigir a `/login`.

## Migration Plan

Este change crea un proyecto nuevo en `frontend/` — no hay migración de código existente. El directorio `frontend/` no existe en la rama actual.

**Pasos de instalación:**
1. `npm create vite@latest frontend -- --template react-ts` en la raíz del repo.
2. Instalar dependencias adicionales.
3. Configurar `tsconfig.json` con `strict: true`.
4. Configurar Tailwind v4 según instrucciones oficiales de v4.
5. Implementar estructura feature-based, cliente HTTP y flujo de auth.
6. Ejecutar tests y build de producción para validar.

**Rollback**: el directorio `frontend/` es completamente nuevo. Revertir es eliminar el directorio.

## Open Questions

**OQ-C21-01**: ¿El backend de C-03 emite un `preAuthToken` en el paso 1 del login cuando 2FA está activa, o la verificación 2FA usa la misma sesión de la request? Si no hay token intermedio, el cliente frontend necesita almacenar el email temporalmente para correlacionar el paso 2. → Verificar en la implementación de C-03 antes de implementar la pantalla de 2FA.

**OQ-C21-02**: ¿El endpoint `GET /api/v1/users/me` ya existe en C-03 o C-04 y devuelve la lista de permisos del usuario (`permissions: string[]`)? Si no, debe crearse como prerequisito. → Verificar antes de implementar el guard de rutas.

**OQ-C21-03**: ¿El backend soporta cookie `HttpOnly` para el refresh token (CORS configurado para same-origin o con `credentials: true`)? Esto determina si el "silent refresh" en F5 es implementable ahora o en un change futuro.
