## ADDED Requirements

### Requirement: Listar hilos del inbox propio
Cualquier usuario autenticado SHALL poder obtener sus hilos de mensajes mediante `GET /api/inbox`. Solo se retornan hilos donde el usuario es participante. Los hilos se ordenan por `creado_at` descendente. Cada hilo incluye: asunto, creador, estado (abierto/cerrado) y cantidad de mensajes no leídos.

#### Scenario: Listar hilos con participación
- **WHEN** un usuario autenticado hace `GET /api/inbox`
- **THEN** el sistema responde 200 con la lista de hilos donde el usuario figura como participante, acotada al tenant del JWT

#### Scenario: Inbox vacío
- **WHEN** un usuario autenticado hace `GET /api/inbox` y no tiene hilos
- **THEN** el sistema responde 200 con lista vacía

#### Scenario: No retorna hilos de otros participantes
- **WHEN** un usuario autenticado hace `GET /api/inbox`
- **THEN** el sistema solo retorna hilos donde ese usuario específico es participante, nunca hilos de otros usuarios

### Requirement: Crear nuevo hilo de mensajes
Cualquier usuario autenticado SHALL poder crear un nuevo hilo mediante `POST /api/inbox`. El hilo requiere: asunto, cuerpo del primer mensaje, y lista de `destinatario_ids` (UUIDs de usuarios del mismo tenant). El creador es automáticamente participante del hilo. No se puede crear un hilo con destinatarios de otro tenant.

#### Scenario: Crear hilo exitosamente
- **WHEN** un usuario autenticado hace `POST /api/inbox` con asunto, cuerpo y destinatarios válidos del mismo tenant
- **THEN** el sistema crea el hilo, agrega al creador y destinatarios como participantes, crea el primer mensaje, y responde 201 con el hilo creado

#### Scenario: Destinatario de otro tenant rechazado
- **WHEN** un usuario autenticado intenta crear un hilo con un `destinatario_id` que pertenece a otro tenant
- **THEN** el sistema responde 422 o 404 (el usuario destino no existe en el tenant)

#### Scenario: Crear hilo sin autenticación rechazado
- **WHEN** se hace `POST /api/inbox` sin JWT válido
- **THEN** el sistema responde 401

### Requirement: Responder en un hilo
Un participante del hilo SHALL poder agregar un mensaje mediante `POST /api/inbox/{hilo_id}/mensajes`. El cuerpo del mensaje es texto plano. Solo participantes del hilo pueden responder. Un hilo cerrado no acepta nuevos mensajes.

#### Scenario: Responder en hilo propio exitosamente
- **WHEN** un participante del hilo hace `POST /api/inbox/{hilo_id}/mensajes` con un cuerpo válido
- **THEN** el sistema crea el mensaje con `leido_at = null` y responde 201 con el mensaje creado

#### Scenario: No participante no puede responder
- **WHEN** un usuario que no es participante del hilo hace `POST /api/inbox/{hilo_id}/mensajes`
- **THEN** el sistema responde 403

#### Scenario: Hilo cerrado no acepta mensajes
- **WHEN** se intenta agregar un mensaje a un hilo con `cerrado = true`
- **THEN** el sistema responde 422

#### Scenario: Hilo de otro tenant no accesible
- **WHEN** un usuario autenticado intenta acceder a un `hilo_id` que pertenece a otro tenant
- **THEN** el sistema responde 404

### Requirement: Marcar mensaje como leído
Un participante del hilo SHALL poder marcar un mensaje como leído mediante `PATCH /api/inbox/{hilo_id}/mensajes/{id}/leer`. Solo participantes del hilo pueden hacer esta operación. Marcar un mensaje ya leído es idempotente (no falla).

#### Scenario: Marcar mensaje no leído como leído
- **WHEN** un participante del hilo hace `PATCH /api/inbox/{hilo_id}/mensajes/{id}/leer` sobre un mensaje con `leido_at = null`
- **THEN** el sistema setea `leido_at = now()` y responde 200 con el mensaje actualizado

#### Scenario: Idempotencia: marcar ya leído no falla
- **WHEN** un participante hace `PATCH /api/inbox/{hilo_id}/mensajes/{id}/leer` sobre un mensaje ya leído
- **THEN** el sistema responde 200 sin modificar `leido_at`

#### Scenario: No participante no puede marcar lectura
- **WHEN** un usuario que no es participante del hilo intenta marcar lectura
- **THEN** el sistema responde 403

### Requirement: Soft delete en hilos y mensajes
Los hilos y mensajes MUST usar soft delete. Ningún registro se elimina físicamente. La eliminación lógica no está expuesta vía API en el scope de C-20.

#### Scenario: Registros marcados con deleted_at
- **WHEN** se realiza cualquier operación de "borrado" lógico sobre un hilo o mensaje
- **THEN** el campo `deleted_at` se setea con el timestamp actual y el registro no aparece en queries normales

### Requirement: Aislamiento multi-tenant en mensajería
Todos los endpoints de inbox MUST filtrar por `tenant_id` del JWT. Un usuario nunca puede acceder a hilos ni mensajes de otro tenant.

#### Scenario: Query de inbox acotado al tenant
- **WHEN** cualquier endpoint de inbox recibe una petición autenticada
- **THEN** todos los queries aplican `WHERE tenant_id = <tenant_del_jwt>` y nunca retornan datos de otros tenants
