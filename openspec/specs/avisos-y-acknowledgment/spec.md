## ADDED Requirements

### Requirement: publicar_aviso
El sistema SHALL permitir a un usuario con permiso `avisos:publicar` crear un aviso institucional con alcance (Global / PorMateria / PorCohorte / PorRol), severidad (Info / Advertencia / Crítico), título, cuerpo, ventana de vigencia (`inicio_en` / `fin_en`), orden de prioridad, flag `activo` y flag `requiere_ack`. El aviso queda almacenado en la tabla `aviso` con `tenant_id` del usuario autenticado (F3.5, FL-09).

#### Scenario: creacion exitosa por COORDINADOR
- **WHEN** un usuario con `avisos:publicar` envía los campos requeridos con alcance Global
- **THEN** el sistema crea el aviso con `tenant_id` del JWT, `activo=true` por defecto, y retorna 201 con el id del aviso

#### Scenario: sin permiso rechazado
- **WHEN** un usuario sin `avisos:publicar` intenta crear un aviso
- **THEN** el sistema retorna 403

#### Scenario: tenant isolation en creacion
- **WHEN** dos COORDINADORES de distintos tenants crean avisos
- **THEN** cada aviso queda asociado únicamente al `tenant_id` del creador; ninguno puede ver el del otro

#### Scenario: aviso PorMateria sin materia_id rechazado
- **WHEN** se intenta crear un aviso con `alcance=PorMateria` sin proveer `materia_id`
- **THEN** el sistema retorna 422 indicando que `materia_id` es requerido para ese alcance

#### Scenario: aviso PorCohorte sin cohorte_id rechazado
- **WHEN** se intenta crear un aviso con `alcance=PorCohorte` sin proveer `cohorte_id`
- **THEN** el sistema retorna 422 indicando que `cohorte_id` es requerido para ese alcance

---

### Requirement: editar_aviso
El sistema SHALL permitir a un usuario con `avisos:publicar` modificar todos los campos de un aviso existente del mismo tenant. La edición genera un registro de auditoría `AVISO_EDITAR`.

#### Scenario: edicion exitosa
- **WHEN** el publicador edita el título de un aviso existente de su tenant
- **THEN** el sistema actualiza el registro y retorna 200 con el aviso actualizado

#### Scenario: editar aviso de otro tenant rechazado
- **WHEN** un usuario intenta editar un aviso con id de otro tenant
- **THEN** el sistema retorna 404 (no expone existencia del recurso)

---

### Requirement: eliminar_aviso_soft_delete
El sistema SHALL realizar soft delete al eliminar un aviso: establece `activo=False` y registra `deleted_at`. Los `AcknowledgmentAviso` existentes se conservan. Requiere `avisos:publicar`.

#### Scenario: soft delete exitoso
- **WHEN** el publicador elimina un aviso activo
- **THEN** el aviso queda con `activo=False`; el feed de usuarios ya no lo muestra; los acks previos permanecen en la tabla

#### Scenario: aviso eliminado no aparece en feed
- **WHEN** se consulta el feed después del soft delete
- **THEN** el aviso eliminado no figura en los resultados

---

### Requirement: feed_avisos_por_destinatario
El sistema SHALL retornar al usuario autenticado únicamente los avisos que cumplan TODAS las condiciones siguientes (RN-18, RN-19, RN-20):
1. `tenant_id` coincide con el del usuario.
2. `activo = true`.
3. La fecha/hora actual está dentro de `[inicio_en, fin_en]` (ambos extremos inclusive; `fin_en null` = sin vencimiento).
4. El alcance aplica al usuario: Global aplica a todos; PorRol aplica si `rol_destino` está en los roles activos del usuario; PorMateria aplica si el usuario tiene asignación activa en esa materia; PorCohorte aplica si el usuario pertenece a esa cohorte.
5. Si `requiere_ack = true` y el usuario ya confirmó el aviso, el aviso NO se incluye en el feed.

Los avisos se ordenan por `orden ASC`.

#### Scenario: feed solo avisos vigentes
- **WHEN** el usuario consulta el feed y existen avisos con `inicio_en` en el futuro o `fin_en` en el pasado
- **THEN** esos avisos fuera de la ventana de vigencia no aparecen en el feed

#### Scenario: feed respeta alcance Global
- **WHEN** existe un aviso con `alcance=Global` vigente
- **THEN** aparece en el feed de cualquier usuario autenticado del tenant

#### Scenario: feed respeta alcance PorRol
- **WHEN** existe un aviso con `alcance=PorRol` y `rol_destino=TUTOR`
- **THEN** solo aparece en el feed de usuarios con rol TUTOR activo; no aparece para un ALUMNO

#### Scenario: feed respeta alcance PorCohorte
- **WHEN** existe un aviso con `alcance=PorCohorte` y `cohorte_id=X`
- **THEN** solo aparece para usuarios que pertenecen a la cohorte X

#### Scenario: feed respeta alcance PorMateria
- **WHEN** existe un aviso con `alcance=PorMateria` y `materia_id=Y`
- **THEN** solo aparece para usuarios con asignación activa en la materia Y

#### Scenario: aviso ya confirmado no aparece en feed
- **WHEN** el usuario ya hizo ack de un aviso con `requiere_ack=true`
- **THEN** ese aviso no aparece en su feed

#### Scenario: aviso sin ack requerido aparece aunque haya sido visto
- **WHEN** un aviso tiene `requiere_ack=false`
- **THEN** aparece en el feed mientras esté vigente, independientemente de si el usuario lo vio antes

#### Scenario: ordenamiento por campo orden
- **WHEN** hay múltiples avisos vigentes
- **THEN** se retornan ordenados por `orden ASC`

---

### Requirement: confirmar_lectura_ack
El sistema SHALL registrar que el usuario autenticado confirmó un aviso específico cuando este tiene `requiere_ack=true`. La operación es idempotente: si ya existe un ack del usuario para ese aviso, responde 200 sin error ni duplicado. Genera auditoría `AVISO_ACK`.

#### Scenario: ack exitoso
- **WHEN** el usuario hace POST a `/api/avisos/{id}/ack` sobre un aviso con `requiere_ack=true`
- **THEN** se crea un `AcknowledgmentAviso` con `confirmado_at=now()` y el sistema retorna 200

#### Scenario: ack idempotente
- **WHEN** el usuario llama a `/api/avisos/{id}/ack` dos veces sobre el mismo aviso
- **THEN** el sistema retorna 200 en ambas llamadas; solo existe un registro en `acknowledgment_aviso`

#### Scenario: ack en aviso sin requiere_ack
- **WHEN** el usuario intenta hacer ack de un aviso con `requiere_ack=false`
- **THEN** el sistema retorna 422 indicando que el aviso no requiere confirmación

#### Scenario: ack en aviso de otro tenant
- **WHEN** el usuario intenta hacer ack de un aviso con id de otro tenant
- **THEN** el sistema retorna 404

---

### Requirement: contadores_ack
El sistema SHALL exponer un endpoint que devuelva para un aviso dado: `total_confirmados` (COUNT de `AcknowledgmentAviso`) y `total_destinatarios_estimados` (calculado en tiempo real según el scope del aviso). Requiere `avisos:publicar`. Los valores NO son campos almacenados en `Aviso`.

#### Scenario: contadores correctos
- **WHEN** un aviso PorRol tiene 5 usuarios con ese rol y 3 han confirmado
- **THEN** el endpoint retorna `{"total_confirmados": 3, "total_destinatarios_estimados": 5}`

#### Scenario: contadores de otro tenant rechazados
- **WHEN** un usuario solicita los contadores de un aviso de otro tenant
- **THEN** el sistema retorna 404

#### Scenario: contadores sin permiso rechazados
- **WHEN** un usuario sin `avisos:publicar` intenta ver los contadores
- **THEN** el sistema retorna 403

---

### Requirement: auditoria_avisos
El sistema SHALL registrar en el audit log las siguientes acciones: `AVISO_PUBLICAR` (creación), `AVISO_EDITAR` (modificación), `AVISO_ELIMINAR` (soft delete), `AVISO_ACK` (confirmación de lectura). Cada registro incluye `actor_id`, `tenant_id` y contexto relevante.

#### Scenario: auditoria en creacion
- **WHEN** se crea un aviso exitosamente
- **THEN** existe un registro `AVISO_PUBLICAR` en el audit log con el `id` del aviso y el `actor_id`

#### Scenario: auditoria en ack
- **WHEN** un usuario confirma un aviso
- **THEN** existe un registro `AVISO_ACK` en el audit log con `aviso_id` y `usuario_id`
