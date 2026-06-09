## ADDED Requirements

### Requirement: Cliente HTTP centralizado con interceptor JWT
El sistema SHALL tener un único cliente Axios instanciado en `frontend/src/shared/services/api.ts`. Este cliente SHALL adjuntar automáticamente el header `Authorization: Bearer <access_token>` a cada request cuando haya una sesión activa. El access token y el refresh token SHALL almacenarse únicamente en memoria (variable de módulo) durante la sesión; no SHALL persistirse en `localStorage` ni en `sessionStorage` para mitigar XSS. El refresh token SHALL enviarse vía cookie `HttpOnly` si el backend lo soporta; en su defecto, se almacena en memoria con la misma restricción.

#### Scenario: Header JWT adjuntado automáticamente
- **WHEN** hay una sesión activa y se realiza cualquier request HTTP a través del cliente centralizado
- **THEN** el header `Authorization: Bearer <access_token>` está presente en la request

#### Scenario: Request sin sesión no incluye header de auth
- **WHEN** no hay sesión activa (ej: en la página de login)
- **THEN** el header `Authorization` no está presente en la request

### Requirement: Refresh transparente de access token
Cuando el backend responde con HTTP 401, el cliente SHALL intentar automáticamente renovar el access token llamando a `POST /api/v1/auth/refresh`. Si el refresh es exitoso, el cliente SHALL reintentar la request original con el nuevo token, de forma transparente para el componente que hizo la llamada. Si el refresh falla (token expirado o revocado), el cliente SHALL limpiar la sesión local y redirigir al usuario a `/login`.

#### Scenario: Refresh exitoso reanuda la request original
- **WHEN** un request recibe HTTP 401 y el refresh token es válido
- **THEN** el cliente llama a `POST /api/v1/auth/refresh`, obtiene un nuevo access token, y reintenta el request original devolviendo su respuesta al llamador

#### Scenario: Refresh fallido cierra sesión
- **WHEN** un request recibe HTTP 401 y el refresh también falla con 401
- **THEN** la sesión local se limpia y el usuario es redirigido a `/login`

#### Scenario: Requests concurrentes durante refresh no duplican llamadas
- **WHEN** múltiples requests reciben 401 simultáneamente
- **THEN** se realiza una única llamada a `POST /api/v1/auth/refresh` y todos los requests quedan en cola hasta que el refresh resuelve

### Requirement: Pantalla de login
El sistema SHALL presentar una pantalla de login en la ruta `/login` con campos de email y contraseña. El formulario SHALL validarse con Zod (email con formato válido, contraseña no vacía) antes de enviar la request. Al completar el login exitosamente, el usuario SHALL ser redirigido a la ruta que intentó acceder originalmente, o a `/` si no hay ruta previa. Si el backend responde con campo `mfa_required: true`, el sistema SHALL redirigir a la pantalla de 2FA. Los errores de credenciales SHALL mostrarse inline en el formulario (no en un alert o toast separado para errores de auth).

#### Scenario: Login exitoso redirige al destino
- **WHEN** el usuario ingresa credenciales válidas y el backend responde con tokens
- **THEN** los tokens se almacenan en memoria y el usuario es redirigido a la ruta original (o a `/`)

#### Scenario: 2FA requerida redirige a pantalla de verificación
- **WHEN** el backend responde con `mfa_required: true`
- **THEN** el usuario es redirigido a la pantalla de verificación 2FA sin mostrar error

#### Scenario: Credenciales inválidas muestran error inline
- **WHEN** el backend responde con HTTP 401 o 400 en el login
- **THEN** el formulario muestra el mensaje de error junto al campo correspondiente

#### Scenario: Formulario invalida formato de email antes de enviar
- **WHEN** el usuario ingresa un email con formato inválido y hace click en "Ingresar"
- **THEN** el formulario muestra un error de validación sin realizar ninguna request HTTP

### Requirement: Pantalla de verificación 2FA
El sistema SHALL presentar una pantalla de verificación 2FA en la ruta `/login/2fa` con un campo numérico de 6 dígitos para el código TOTP. El formulario SHALL validarse (exactamente 6 dígitos) antes de enviar. Si el código es válido, el sistema SHALL completar el login almacenando los tokens y redirigiendo al destino original. Si el código es inválido, SHALL mostrar el error inline con opción de reintentar.

#### Scenario: Código TOTP válido completa el login
- **WHEN** el usuario ingresa un código TOTP válido de 6 dígitos
- **THEN** el backend responde con tokens y el usuario es redirigido a su destino

#### Scenario: Código TOTP inválido muestra error inline
- **WHEN** el backend responde con HTTP 400 o 401 al verificar el código
- **THEN** el campo muestra el error de código inválido y el usuario puede reintentar

#### Scenario: Acceso directo a /login/2fa sin pasar por login redirige a /login
- **WHEN** el usuario navega directamente a `/login/2fa` sin sesión de 2FA pendiente
- **THEN** es redirigido a `/login`

### Requirement: Pantalla de recuperación de contraseña
El sistema SHALL presentar en la ruta `/forgot-password` un formulario con campo de email para solicitar el reset. Tras el envío exitoso, SHALL mostrar un mensaje de confirmación genérico (sin confirmar si el email existe o no en el sistema). En la ruta `/reset-password?token=<token>` SHALL mostrarse el formulario de nueva contraseña con confirmación de contraseña. Si las contraseñas no coinciden, el error SHALL mostrarse inline antes de enviar.

#### Scenario: Solicitud de reset con email válido
- **WHEN** el usuario ingresa un email y envía el formulario
- **THEN** el sistema llama a `POST /api/v1/auth/password-reset/request` y muestra un mensaje de confirmación genérico

#### Scenario: Formulario de nueva contraseña con token válido
- **WHEN** el usuario accede a `/reset-password?token=<token>` con un token válido e ingresa contraseñas coincidentes
- **THEN** el sistema llama a `POST /api/v1/auth/password-reset/confirm` y redirige a `/login` con mensaje de éxito

#### Scenario: Contraseñas no coinciden muestran error inline
- **WHEN** el usuario ingresa contraseñas distintas en el formulario de reset
- **THEN** se muestra error de validación inline sin realizar ningún request HTTP

### Requirement: Guard de rutas por sesión y permisos
El sistema SHALL proteger todas las rutas privadas con un guard que verifique la existencia de sesión activa. Si no hay sesión, el guard SHALL redirigir a `/login` preservando la ruta original como parámetro de `redirect`. Si la sesión existe pero el usuario no tiene el permiso requerido por la ruta, el guard SHALL redirigir a `/forbidden`. Los permisos del usuario SHALL resolverse desde el endpoint `GET /api/v1/users/me` al inicio de la sesión.

#### Scenario: Sin sesión redirige a login con redirect
- **WHEN** el usuario navega a una ruta privada sin sesión activa
- **THEN** es redirigido a `/login?redirect=<ruta-original>`

#### Scenario: Sin permiso requerido redirige a forbidden
- **WHEN** el usuario autenticado navega a una ruta que requiere un permiso que no tiene
- **THEN** es redirigido a `/forbidden`

#### Scenario: Con sesión y permiso correcto renderiza la página
- **WHEN** el usuario autenticado tiene el permiso requerido por la ruta
- **THEN** se renderiza el componente de la página sin redirección

### Requirement: Layout principal con menú adaptado a permisos
El sistema SHALL renderizar un layout principal (sidebar + topbar + área de contenido) para todas las rutas autenticadas. El menú lateral SHALL mostrar únicamente los ítems para los que el usuario tiene al menos un permiso en el módulo correspondiente. Los ítems del menú que el usuario no puede acceder no SHALL mostrarse (ocultos, no deshabilitados). La sesión del usuario (nombre, rol) SHALL mostrarse en la topbar.

#### Scenario: Ítems de menú filtrados por permisos
- **WHEN** el usuario tiene permisos solo para módulos X e Y
- **THEN** el menú lateral muestra únicamente los ítems de X e Y; el resto no aparece en el DOM

#### Scenario: Información de sesión visible en topbar
- **WHEN** el usuario está autenticado
- **THEN** la topbar muestra el nombre del usuario y su rol principal

### Requirement: Logout
El sistema SHALL proveer un botón de logout accesible desde el layout principal. Al hacer click, SHALL llamar a `POST /api/v1/auth/logout` para revocar el refresh token en el backend, limpiar los tokens en memoria y redirigir al usuario a `/login`. El logout SHALL funcionar aunque el request al backend falle (limpia la sesión local igualmente).

#### Scenario: Logout exitoso limpia sesión y redirige
- **WHEN** el usuario hace click en "Cerrar sesión"
- **THEN** se llama a `POST /api/v1/auth/logout`, se limpia la sesión en memoria y se redirige a `/login`

#### Scenario: Logout con fallo de red limpia sesión igualmente
- **WHEN** el usuario hace click en "Cerrar sesión" y el request falla por error de red
- **THEN** la sesión local se limpia y el usuario es redirigido a `/login` de todas formas

### Requirement: Página de acceso denegado
El sistema SHALL renderizar una página en la ruta `/forbidden` que informe al usuario que no tiene permisos para acceder al recurso solicitado, con un enlace para volver al inicio.

#### Scenario: Página /forbidden accesible para usuarios autenticados
- **WHEN** un usuario autenticado navega a `/forbidden`
- **THEN** se muestra la página de acceso denegado con un enlace a `/`
