## Why

El backend de activia-trace tiene auth completo (C-03) y estructura de permisos RBAC (C-04), pero no existe ninguna interfaz de usuario. Sin el shell frontend con autenticación operativa, los cambios de backend no pueden validarse en un flujo E2E real ni entregarse a los usuarios. Este change establece la SPA base sobre la que se construirá todo el frontend del producto.

## What Changes

- Scaffolding del proyecto frontend: React 19 + TypeScript + Vite, estructura feature-based, Tailwind CSS v4, TanStack Query, React Hook Form + Zod, Axios.
- Cliente HTTP centralizado (`@/shared/services/api`) con interceptor JWT, refresh transparente de access token, manejo de 401 (redirect a login) y 403 (pantalla de acceso denegado).
- Pantalla de login (email + contraseña) que consume el endpoint `POST /api/v1/auth/login`.
- Pantalla de 2FA (TOTP) que se activa cuando el backend responde con `mfa_required: true`.
- Pantalla de recuperación de contraseña (solicitud de reset + formulario de nueva contraseña).
- Guard de rutas: redirige a `/login` si no hay sesión activa; redirige a `/forbidden` si no se tiene el permiso requerido por la ruta.
- Layout principal con menú lateral que se adapta dinámicamente a los permisos de la sesión del usuario.
- Logout: limpia tokens locales y revoca el refresh token en el backend.
- Tests: render de `LoginPage`, flujo de auth (mock de API), guard redirige sin sesión, refresh transparente.

## Capabilities

### New Capabilities

- `frontend-shell`: Scaffolding base del proyecto SPA — Vite, TypeScript, Tailwind CSS v4, TanStack Query, estructura de directorios feature-based, configuración de rutas.
- `frontend-auth`: Flujo de autenticación del lado del cliente — login, 2FA, recuperación de contraseña, logout, gestión segura de tokens (access + refresh con rotación), guard de rutas por permiso, menú adaptado a la sesión.

### Modified Capabilities

<!-- No hay specs existentes que cambien en este change — es el primer change de frontend. -->

## Impact

- **Nuevo directorio**: `frontend/` en la raíz del repositorio.
- **Dependencias nuevas**: `react@19`, `react-router-dom`, `@tanstack/react-query`, `react-hook-form`, `zod`, `axios`, `tailwindcss@4`, TypeScript, Vite y sus plugins.
- **Endpoints consumidos** (ya existen en el backend, C-03):
  - `POST /api/v1/auth/login`
  - `POST /api/v1/auth/login/mfa`
  - `POST /api/v1/auth/refresh`
  - `POST /api/v1/auth/logout`
  - `POST /api/v1/auth/password-reset/request`
  - `POST /api/v1/auth/password-reset/confirm`
  - `GET /api/v1/users/me` (para cargar permisos de la sesión)
- **Sin cambios en el backend**: este change es frontend puro. No agrega ni modifica endpoints.
- **Sin impacto en datos**: no modifica el schema de la base de datos.
