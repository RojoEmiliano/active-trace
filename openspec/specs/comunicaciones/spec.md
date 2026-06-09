## ADDED Requirements

### Requirement: preview_por_alumno
El sistema SHALL generar una previsualización del asunto y cuerpo del mensaje para cada alumno destinatario, resolviendo las variables de sustitución (`{{nombre_alumno}}`, `{{materia}}`, `{{comision}}`), antes de que el usuario pueda encolar el envío. No existe despacho sin previa confirmación explícita (RN-16).

#### Scenario: preview generado correctamente
- **WHEN** el usuario con `comunicacion:enviar` envía una plantilla válida con lista de alumno_ids
- **THEN** el sistema devuelve un preview por alumno con asunto y cuerpo renderizados y las variables sustituidas

#### Scenario: preview con variables no resueltas
- **WHEN** la plantilla referencia `{{variable_inexistente}}`
- **THEN** el sistema devuelve 422 indicando las variables no reconocidas

### Requirement: encolar_envio_masivo
El sistema SHALL crear una `Comunicacion` por alumno destinatario en estado `Pendiente`, todas agrupadas bajo el mismo `lote_id` UUID, cuando el usuario confirma el envío tras el preview (F3.2, RN-15).

#### Scenario: encolado exitoso
- **WHEN** el usuario con `comunicacion:enviar` confirma el envío de un lote de N alumnos
- **THEN** el sistema crea N registros `Comunicacion` en estado `Pendiente` con el mismo `lote_id` y devuelve el `lote_id`

#### Scenario: encolado sin preview previo rechazado
- **WHEN** se intenta crear comunicaciones sin pasar por el endpoint de preview
- **THEN** el sistema rechaza la solicitud con 422 (el flujo de preview es parte del contrato del endpoint)

#### Scenario: tenant isolation
- **WHEN** dos tenants diferentes tienen comunicaciones en `Pendiente`
- **THEN** cada uno ve solo sus propias comunicaciones (filtro por `tenant_id`)

### Requirement: maquina_de_estados
El sistema SHALL hacer cumplir las transiciones de estado RN-15: `Pendiente → Enviando`, `Enviando → Enviado`, `Enviando → Fallido`, `Pendiente → Cancelado`. Cualquier otra transición SHALL ser rechazada.

#### Scenario: transicion valida Pendiente a Cancelado
- **WHEN** se cancela un mensaje en estado `Pendiente`
- **THEN** el estado cambia a `Cancelado`

#### Scenario: transicion invalida desde Enviado
- **WHEN** se intenta cancelar un mensaje ya en estado `Enviado`
- **THEN** el sistema lanza error de transición inválida

#### Scenario: transicion invalida desde Cancelado
- **WHEN** se intenta aprobar un mensaje en estado `Cancelado`
- **THEN** el sistema lanza error de transición inválida

### Requirement: aprobacion_lote
El sistema SHALL permitir a un usuario con `comunicacion:aprobar` aprobar o cancelar en bloque todos los mensajes `Pendiente` de un `lote_id`, transicionando los aprobados a `Enviando` y los cancelados a `Cancelado` (F3.3, RN-17).

#### Scenario: aprobacion de lote completo
- **WHEN** el aprobador aprueba el lote_id con accion=aprobar
- **THEN** todos los mensajes `Pendiente` del lote pasan a `Enviando`

#### Scenario: cancelacion de lote completo
- **WHEN** el aprobador aprueba el lote_id con accion=cancelar
- **THEN** todos los mensajes `Pendiente` del lote pasan a `Cancelado`

#### Scenario: aprobacion sin permiso rechazada
- **WHEN** un usuario sin `comunicacion:aprobar` intenta aprobar un lote
- **THEN** el sistema devuelve 403

### Requirement: aprobacion_individual
El sistema SHALL permitir aprobar o cancelar mensajes individuales de un lote, para corrección de outliers (F3.3).

#### Scenario: cancelacion individual
- **WHEN** el aprobador cancela una `Comunicacion` individual en estado `Pendiente`
- **THEN** solo ese mensaje cambia a `Cancelado`; el resto del lote no se afecta

### Requirement: panel_seguimiento
El sistema SHALL exponer un endpoint de consulta de comunicaciones con filtros por `estado`, `lote_id`, `materia_id` y rango de fechas, para que el PROFESOR y el COORDINADOR puedan hacer seguimiento (FL-04 Parte C).

#### Scenario: filtro por estado
- **WHEN** se consulta con filtro `estado=Fallido`
- **THEN** el sistema devuelve solo las comunicaciones en estado `Fallido` del tenant

#### Scenario: filtro por lote
- **WHEN** se consulta con `lote_id` específico
- **THEN** el sistema devuelve todos los mensajes del lote con su estado actual

### Requirement: destinatario_cifrado
El sistema SHALL almacenar el email del destinatario cifrado con AES-256 (D5). El valor en base de datos es ciphertext; la búsqueda no usa el email como criterio de filtro.

#### Scenario: destinatario no expuesto en texto plano
- **WHEN** se lee una `Comunicacion` de la base de datos
- **THEN** el campo `destinatario` en la columna SQL es ciphertext, no texto legible

#### Scenario: destinatario descifrado en el modelo
- **WHEN** se accede a `comunicacion.destinatario` desde Python
- **THEN** el valor es el email en texto plano (descifrado en el descriptor del modelo)
