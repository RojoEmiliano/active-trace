## ADDED Requirements

### Requirement: worker_procesa_enviando
El worker asíncrono SHALL consumir todos los mensajes en estado `Enviando` usando `SELECT FOR UPDATE SKIP LOCKED`, despacharlos via `IEmailSender`, y registrar el resultado como `Enviado` o `Fallido` según la respuesta del proveedor.

#### Scenario: despacho exitoso
- **WHEN** el worker toma un mensaje en estado `Enviando`
- **THEN** llama a `IEmailSender.send(destinatario, asunto, cuerpo)`, registra `enviado_at` y cambia el estado a `Enviado`

#### Scenario: despacho fallido
- **WHEN** `IEmailSender.send` lanza excepción o devuelve error
- **THEN** el worker incrementa el contador de intentos y mantiene el estado en `Enviando` si quedan reintentos disponibles; cambia a `Fallido` si se agotaron

#### Scenario: concurrencia segura
- **WHEN** dos instancias del worker corren simultáneamente
- **THEN** cada mensaje es procesado exactamente una vez (SKIP LOCKED garantiza no-duplicación)

### Requirement: reintentos_limitados
El sistema SHALL reintentar el despacho de mensajes fallidos hasta `MAX_RETRIES = 3` veces. Al agotar los intentos, el mensaje pasa a `Fallido` definitivamente.

#### Scenario: reintento dentro del limite
- **WHEN** el primer intento de despacho falla y `intentos < 3`
- **THEN** el mensaje permanece en `Enviando` y será tomado en el próximo ciclo del worker

#### Scenario: agotamiento de reintentos
- **WHEN** el tercer intento falla
- **THEN** el mensaje pasa a estado `Fallido` definitivamente

### Requirement: recovery_mensajes_bloqueados
El worker SHALL detectar mensajes en estado `Enviando` con `updated_at` anterior a 10 minutos (indicativo de worker caído) y resetearlos a `Pendiente` para reintento, siempre que no hayan agotado `MAX_RETRIES`.

#### Scenario: mensaje bloqueado recuperado
- **WHEN** hay un mensaje en `Enviando` con `updated_at` > 10 min y `intentos < 3`
- **THEN** el worker lo resetea a `Pendiente` para que el flujo de aprobación lo retome

#### Scenario: mensaje bloqueado con reintentos agotados
- **WHEN** hay un mensaje en `Enviando` con `updated_at` > 10 min y `intentos >= 3`
- **THEN** el worker lo pasa a `Fallido` sin reintento

### Requirement: audit_por_envio
El worker SHALL registrar una entrada de audit log `COMUNICACION_ENVIAR` por cada mensaje efectivamente despachado (Enviado), incluyendo `actor=worker`, `tenant_id`, `comunicacion_id` y `destinatario_hash` (hash del email, no el email en texto plano).

#### Scenario: audit generado en despacho exitoso
- **WHEN** un mensaje pasa a `Enviado`
- **THEN** existe en `AuditLog` una entrada con `accion=COMUNICACION_ENVIAR`, `tenant_id` correcto y `entidad_id = comunicacion.id`
