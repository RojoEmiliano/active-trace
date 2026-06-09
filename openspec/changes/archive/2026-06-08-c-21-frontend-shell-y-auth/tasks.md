## 1. Scaffold del proyecto frontend

- [x] 1.1 Crear el proyecto Vite + React 19 + TypeScript en `frontend/` con `npm create vite@latest frontend -- --template react-ts`
- [x] 1.2 Instalar dependencias de producción: `react-router-dom`, `@tanstack/react-query`, `react-hook-form`, `zod`, `axios`, `@hookform/resolvers`
- [x] 1.3 Instalar Tailwind CSS v4 y su plugin de Vite (`@tailwindcss/vite`) según la guía oficial de v4
- [x] 1.4 Configurar `tsconfig.json` con `strict: true`, `noImplicitAny: true`, paths alias `@/*` → `src/*`
- [x] 1.5 Configurar `vite.config.ts` con el plugin de Tailwind v4 y el alias `@/` para `src/`
- [x] 1.6 Crear `frontend/src/index.css` con `@import "tailwindcss"` y bloque `@theme` con variables base de color y tipografía
- [x] 1.7 Limpiar el scaffolding por defecto de Vite (borrar `App.css`, resetear `App.tsx` a mínimo)

## 2. Estructura de directorios feature-based

- [x] 2.1 Crear `frontend/src/features/auth/` con subdirectorios `components/`, `hooks/`, `services/`, `types/`, `pages/`
- [x] 2.2 Crear `frontend/src/shared/services/` con `api.ts` (cliente Axios vacío por ahora)
- [x] 2.3 Crear `frontend/src/shared/components/` y `frontend/src/shared/hooks/`
- [x] 2.4 Crear `frontend/src/app/` para la configuración del router y el árbol raíz de la app

## 3. Cliente HTTP centralizado

- [x] 3.1 Implementar el singleton de Axios en `shared/services/api.ts` con `baseURL` desde variable de entorno `VITE_API_BASE_URL`
- [x] 3.2 Implementar el request interceptor que adjunta `Authorization: Bearer <token>` cuando hay sesión activa
- [x] 3.3 Implementar el response interceptor que captura HTTP 401, ejecuta el refresh y reintenta la request original
- [x] 3.4 Implementar la cola de requests concurrentes durante el refresh (variable `refreshPromise` compartida) para evitar múltiples llamadas a `/auth/refresh`
- [x] 3.5 Implementar el fallback del interceptor de 401: si el refresh falla, limpiar tokens en memoria y redirigir a `/login`

## 4. Contexto de sesión (SessionContext)

- [x] 4.1 Definir los tipos en `features/auth/types/`: `UserProfile`, `SessionContextType`, `LoginResult` (con discriminated union para `mfa_required`)
- [x] 4.2 Crear `features/auth/hooks/useSession.ts` con `React.createContext` y el hook `useSession()` que lanza error si se usa fuera del provider
- [x] 4.3 Implementar `features/auth/components/SessionProvider.tsx` con el estado de sesión (`user`, `permissions`, `isAuthenticated`, `isLoading`)
- [x] 4.4 Implementar la función `login()` en el provider: llama a `POST /api/v1/auth/login`, almacena tokens en memoria vía `setTokens`, retorna `{ success }` o `{ mfaRequired: true }`
- [x] 4.5 Implementar la función `logout()`: llama a `POST /api/v1/auth/logout` (ignora errores de red), limpia tokens y resetea el estado del contexto
- [x] 4.6 Implementar la función `setTokens(accessToken, refreshToken?)` que actualiza las variables de módulo en `api.ts` (exponer función desde el módulo del cliente)
- [x] 4.7 Llamar a `GET /api/v1/users/me` tras login exitoso para cargar `user` y `permissions` en el contexto
- [x] 4.8 Envolver el árbol raíz de la app en `<SessionProvider>` en `app/`

## 5. Router y guard de rutas

- [x] 5.1 Configurar React Router DOM en `app/router.tsx` con rutas públicas (`/login`, `/login/2fa`, `/forgot-password`, `/reset-password`) y el layout privado
- [x] 5.2 Implementar el componente `shared/components/RequireAuth.tsx` que verifica `isAuthenticated`; si no hay sesión, redirige a `/login?redirect=<ruta-actual>`
- [x] 5.3 Extender `RequireAuth` para aceptar prop `permission?: string` y redirigir a `/forbidden` si el usuario no tiene el permiso
- [x] 5.4 Aplicar `<RequireAuth>` a todas las rutas privadas en el router
- [x] 5.5 Configurar lazy loading para todos los componentes de página con `React.lazy` + `<Suspense>`

## 6. Layout principal

- [x] 6.1 Implementar `shared/components/AppLayout.tsx` (< 200 LOC) con sidebar, topbar y slot de contenido (`<Outlet />`)
- [x] 6.2 Definir el array de configuración del menú `app/menuConfig.ts` con entradas `{ label, icon, path, requiredPermission }`
- [x] 6.3 Implementar `shared/components/Sidebar.tsx` que filtra el menuConfig por los permisos de la sesión y renderiza solo los ítems accesibles
- [x] 6.4 Implementar `shared/components/Topbar.tsx` con nombre de usuario, rol y botón de logout
- [x] 6.5 Implementar la página `/forbidden` en `shared/components/ForbiddenPage.tsx` con mensaje y enlace a `/`

## 7. Pantallas de autenticación

- [x] 7.1 Implementar `features/auth/pages/LoginPage.tsx`: formulario con React Hook Form + Zod (validación de email y contraseña no vacía), llama al `login()` del SessionContext, maneja redirección post-login y error inline
- [x] 7.2 Implementar `features/auth/pages/MfaPage.tsx`: campo numérico de 6 dígitos para TOTP, validación de formato, llama a `POST /api/v1/auth/login/mfa`, maneja redirección a destino o error inline; redirige a `/login` si no hay estado 2FA pendiente
- [x] 7.3 Implementar `features/auth/pages/ForgotPasswordPage.tsx`: campo de email, llama a `POST /api/v1/auth/password-reset/request`, muestra mensaje de confirmación genérico
- [x] 7.4 Implementar `features/auth/pages/ResetPasswordPage.tsx`: lee `token` del query param, formulario de nueva contraseña + confirmación con validación inline de coincidencia, llama a `POST /api/v1/auth/password-reset/confirm`, redirige a `/login` con mensaje de éxito

## 8. Servicio de auth (capa de API)

- [x] 8.1 Implementar `features/auth/services/authService.ts` con las funciones: `loginWithPassword()`, `verifyMfa()`, `refreshToken()`, `logoutSession()`, `requestPasswordReset()`, `confirmPasswordReset()`; todas usan el cliente de `shared/services/api.ts`
- [x] 8.2 Implementar `features/auth/services/userService.ts` con `getCurrentUser()` que llama a `GET /api/v1/users/me` y retorna `UserProfile` con `permissions`
- [x] 8.3 Definir los tipos Zod para las respuestas de la API de auth (`LoginResponse`, `MfaResponse`, `UserMeResponse`) y exportar los tipos inferidos

## 9. Tests

- [x] 9.1 Instalar Vitest + `@testing-library/react` + `@testing-library/user-event` + `msw` (Mock Service Worker) como devDependencies
- [x] 9.2 Configurar `vitest.config.ts` con `jsdom` como entorno de test y el alias `@/`
- [x] 9.3 Configurar MSW handlers en `frontend/src/tests/mocks/handlers.ts` para los endpoints de auth
- [x] 9.4 Test: `LoginPage` renderiza el formulario con campos de email y contraseña y botón de submit
- [x] 9.5 Test: `LoginPage` muestra error inline cuando el mock de API devuelve 401
- [x] 9.6 Test: flujo de login exitoso almacena tokens (verificar que `useSession().isAuthenticated` es `true` después)
- [x] 9.7 Test: `RequireAuth` redirige a `/login` cuando no hay sesión activa
- [x] 9.8 Test: `RequireAuth` con `permission="alumnos:ver"` redirige a `/forbidden` cuando el usuario no tiene el permiso
- [x] 9.9 Test: el interceptor de refresh reintenta la request original con el nuevo token tras recibir 401 (mock del endpoint de refresh)
- [x] 9.10 Test: requests concurrentes que reciben 401 llaman a `/auth/refresh` una sola vez y todas obtienen el nuevo token

## 10. Validación final

- [x] 10.1 Ejecutar `tsc --noEmit` y verificar que no hay errores de TypeScript
- [x] 10.2 Ejecutar `vite build` y verificar que el build de producción genera chunks separados por página (code splitting)
- [x] 10.3 Ejecutar la suite de tests con `vitest run` y verificar que todos pasan
- [x] 10.4 Verificar que ningún archivo `.tsx` supera las 200 líneas de código
- [x] 10.5 Verificar que no existe `tailwind.config.ts` ni `tailwind.config.js` en `frontend/`
- [x] 10.6 Verificar que `coverage` de tests alcanza al menos el 80% de líneas en `features/auth/`
