# Spec: impersonacion

Introduced by change `audit-log` (C-05).

## ADDED Requirements

### Requirement: Endpoint de inicio de impersonación
El sistema SHALL proveer `POST /api/v1/auth/impersonar/{target_id}` que permita a un usuario con permiso `impersonacion:usar` obtener un access token con claim `impersonated_id`. El endpoint SHALL verificar que el usuario destino pertenece al mismo tenant que el actor. La identidad del actor SHALL extraerse exclusivamente del JWT — nunca de parámetros del body ni de headers adicionales.

#### Scenario: ADMIN inicia impersonación exitosamente
- **WHEN** un usuario con permiso `impersonacion:usar` hace `POST /api/v1/auth/impersonar/{target_id}` con `target_id` de un usuario activo del mismo tenant
- **THEN** el sistema retorna HTTP 200 con un `TokenResponse` cuyo `access_token` contiene el claim `impersonated_id = target_id`, registra `IMPERSONACION_INICIAR` en `audit_log`, y no emite nuevo refresh token

#### Scenario: Permiso faltante retorna 403
- **WHEN** un usuario sin permiso `impersonacion:usar` intenta el endpoint
- **THEN** el sistema retorna HTTP 403

#### Scenario: Usuario destino de otro tenant retorna 404
- **WHEN** el `target_id` pertenece a un usuario de otro tenant
- **THEN** el sistema retorna HTTP 404 (como si el usuario no existiera — no revelar existencia cross-tenant)

#### Scenario: Usuario destino no existe retorna 404
- **WHEN** el `target_id` no corresponde a ningún usuario
- **THEN** el sistema retorna HTTP 404

#### Scenario: Auto-impersonación retorna 422
- **WHEN** el `target_id` es igual al `actor_id` del JWT
- **THEN** el sistema retorna HTTP 422

### Requirement: Endpoint de finalización de impersonación
El sistema SHALL proveer `POST /api/v1/auth/impersonar/finalizar` que reciba un token con `impersonated_id` activo y retorne un nuevo access token sin ese claim. El endpoint SHALL registrar `IMPERSONACION_FINALIZAR` en el audit log.

#### Scenario: Finalización exitosa
- **WHEN** un usuario con token de impersonación activa hace `POST /api/v1/auth/impersonar/finalizar`
- **THEN** el sistema retorna HTTP 200 con un `TokenResponse` cuyo `access_token` no contiene `impersonated_id`, y registra `IMPERSONACION_FINALIZAR` en `audit_log`

#### Scenario: Finalización sin impersonación activa es no-op
- **WHEN** un usuario con token regular (sin `impersonated_id`) llama al endpoint
- **THEN** el sistema retorna HTTP 200 con un token regular (sin cambios) — no es un error

### Requirement: JWT de impersonación
El access token emitido por `POST /auth/impersonar/{target_id}` SHALL contener el claim estándar `impersonated_id: <UUID>` además de los claims habituales. El claim `sub` SHALL siempre ser el UUID del usuario real (actor). El claim `impersonated_id` identificará al usuario impersonado. No se emitirá refresh token nuevo para la sesión impersonada.

#### Scenario: Claims del token de impersonación
- **WHEN** un token de impersonación es decodificado
- **THEN** `sub` = UUID del actor, `tenant_id` = tenant del actor, `impersonated_id` = UUID del usuario impersonado, `exp` = 15 minutos desde emisión (duración estándar del access token)

#### Scenario: Token de impersonación expira sin renovación especial
- **WHEN** un token de impersonación expira
- **THEN** el usuario debe re-autenticarse o llamar a `/auth/impersonar/finalizar` y usar el refresh token original para obtener una sesión limpia

### Requirement: ImpersonationContext como dependency FastAPI
El sistema SHALL proveer una FastAPI Dependency `get_impersonation_context` que retorne un `ImpersonationContext` con el usuario real (`actor`) y el usuario impersonado (`impersonated`, si aplica). Esta dependency SHALL ser opcional — los routers que necesiten consciencia de impersonación la usarán; el resto seguirá usando `get_current_user` sin cambios.

#### Scenario: Contexto sin impersonación activa
- **WHEN** `get_impersonation_context` es invocado con un token sin `impersonated_id`
- **THEN** retorna `ImpersonationContext(actor=<usuario>, impersonated=None)`

#### Scenario: Contexto con impersonación activa
- **WHEN** `get_impersonation_context` es invocado con un token con `impersonated_id` válido
- **THEN** retorna `ImpersonationContext(actor=<usuario_real>, impersonated=<usuario_impersonado>)` cargado desde DB

#### Scenario: get_current_user no cambia con impersonación
- **WHEN** `get_current_user` es invocado con un token de impersonación
- **THEN** retorna el usuario real (actor), ignorando el claim `impersonated_id` — sin cambios en el comportamiento existente

### Requirement: Auditoría de acciones bajo impersonación
Toda acción registrada en `audit_log` mientras hay una sesión de impersonación activa SHALL registrar `actor_id = UUID del usuario real` e `impersonado_id = UUID del usuario impersonado`. El campo `actor_id` SHALL nunca ser el usuario impersonado — siempre el usuario autenticado real.

#### Scenario: Audit bajo impersonación registra ambos usuarios
- **WHEN** un ADMIN impersonando a ALUMNO realiza una acción que genera un audit log
- **THEN** la fila tiene `actor_id = UUID del ADMIN` e `impersonado_id = UUID del ALUMNO`

#### Scenario: Audit sin impersonación solo tiene actor
- **WHEN** un usuario sin impersonación activa realiza una acción
- **THEN** la fila tiene `actor_id = UUID del usuario` e `impersonado_id = NULL`
