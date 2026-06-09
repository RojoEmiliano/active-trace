## ADDED Requirements

### Requirement: Crear convocatoria de coloquio
El sistema SHALL permitir a COORDINADOR y ADMIN crear una convocatoria de evaluación oral definiendo materia, cohorte, instancia descriptiva (nombre libre), tipo fijo `Coloquio`, días disponibles (entero positivo) y cupos por día (entero positivo). La convocatoria queda en estado activo al crearse. El `tenant_id` SHALL provenir exclusivamente de la sesión autenticada.

#### Scenario: Creación exitosa con datos válidos
- **WHEN** COORDINADOR envía `POST /api/coloquios/convocatorias` con `materia_id`, `cohorte_id`, `instancia`, `dias_disponibles` y `cupos_por_dia` válidos
- **THEN** el sistema crea el registro `Evaluacion` con `tipo=Coloquio`, responde 201 con el objeto creado y genera un registro de auditoría `COLOQUIO_CREAR`

#### Scenario: Rechazo por materia inexistente o de otro tenant
- **WHEN** se envía un `materia_id` que no pertenece al tenant del solicitante
- **THEN** el sistema responde 404 y no crea ningún registro

#### Scenario: Rechazo por campos inválidos
- **WHEN** `dias_disponibles` o `cupos_por_dia` son cero o negativos
- **THEN** el sistema responde 422 con detalle de validación

#### Scenario: Rechazo si el rol no tiene permiso `coloquios:gestionar`
- **WHEN** un usuario con rol ALUMNO o PROFESOR intenta crear una convocatoria
- **THEN** el sistema responde 403

---

### Requirement: Importar alumnos habilitados a una convocatoria
El sistema SHALL permitir a COORDINADOR y ADMIN cargar o actualizar el conjunto de alumnos habilitados para una convocatoria. La operación es upsert: si el alumno ya existía en la convocatoria, no se duplica. El parámetro de referencia es el `usuario_id` del ALUMNO. Los datos de nombre/email se toman del registro de usuario existente; no se desnormalizan en `Evaluacion`.

#### Scenario: Importación exitosa de alumnos habilitados
- **WHEN** COORDINADOR envía `POST /api/coloquios/convocatorias/{id}/alumnos` con una lista de `usuario_id` válidos
- **THEN** el sistema vincula los alumnos a la convocatoria, responde 200 con el total de alumnos vinculados y genera auditoría `COLOQUIO_ALUMNO_IMPORTAR`

#### Scenario: Alumnos de otro tenant son rechazados
- **WHEN** se incluye un `usuario_id` que no pertenece al tenant
- **THEN** el sistema responde 422 indicando los ids inválidos y no realiza ningún cambio

#### Scenario: Lista vacía no modifica el estado
- **WHEN** se envía una lista vacía de `usuario_id`
- **THEN** el sistema responde 200 con total 0 sin modificar datos existentes

---

### Requirement: Listar convocatorias con métricas operativas
El sistema SHALL exponer un listado paginado de convocatorias activas del tenant con las métricas: materia, instancia, días disponibles, total de alumnos convocados, reservas activas y cupos libres. Los cupos libres son calculados como `dias_disponibles * cupos_por_dia - reservas_activas`.

#### Scenario: Listado para tenant con convocatorias activas
- **WHEN** COORDINADOR realiza `GET /api/coloquios/convocatorias`
- **THEN** el sistema responde 200 con lista de convocatorias incluyendo métricas operativas calculadas al momento de la consulta

#### Scenario: Tenant sin convocatorias devuelve lista vacía
- **WHEN** no existen convocatorias activas para el tenant
- **THEN** el sistema responde 200 con array vacío

#### Scenario: Aislamiento multi-tenant
- **WHEN** COORDINADOR de tenant A consulta el listado
- **THEN** solo ve convocatorias de su propio tenant; nunca las de otros tenants

---

### Requirement: Administración global de convocatorias (ADMIN)
El sistema SHALL permitir a ADMIN consultar todas las convocatorias del tenant con filtros por materia y cohorte, editar una convocatoria existente (modificar `instancia`, `dias_disponibles`, `cupos_por_dia`) y cerrar (soft delete) una convocatoria. Al cerrar una convocatoria se cancelan automáticamente todas las reservas activas asociadas.

#### Scenario: Edición exitosa de convocatoria
- **WHEN** ADMIN envía `PATCH /api/coloquios/convocatorias/{id}` con campos modificados válidos
- **THEN** el sistema actualiza el registro y responde 200 con el objeto actualizado

#### Scenario: Cierre de convocatoria cancela reservas activas
- **WHEN** ADMIN envía `DELETE /api/coloquios/convocatorias/{id}`
- **THEN** el sistema realiza soft delete de la convocatoria, cancela todas las `ReservaEvaluacion` con `estado=Activa` asociadas y responde 204

#### Scenario: Edición de convocatoria inexistente
- **WHEN** se envía un `id` que no existe o no pertenece al tenant
- **THEN** el sistema responde 404

---

### Requirement: Panel de métricas globales de coloquios
El sistema SHALL exponer un endpoint de métricas agregadas para COORDINADOR y ADMIN con: total de alumnos cargados en convocatorias activas, número de convocatorias activas, total de reservas activas y total de notas registradas en `ResultadoEvaluacion`.

#### Scenario: Métricas con datos activos
- **WHEN** COORDINADOR realiza `GET /api/coloquios/metricas`
- **THEN** el sistema responde 200 con `total_alumnos_convocados`, `convocatorias_activas`, `reservas_activas` y `notas_registradas` calculados a partir del estado actual de la base de datos

#### Scenario: Métricas en sistema sin convocatorias
- **WHEN** no existen convocatorias activas
- **THEN** todos los contadores responden con valor 0

---

### Requirement: Auditoría de operaciones de convocatoria
El sistema SHALL registrar en `AuditLog` toda operación de creación, importación de alumnos y cierre de convocatoria, incluyendo `actor_id`, `tenant_id`, código de acción y detalle JSON con el `evaluacion_id` afectado.

#### Scenario: Registro de auditoría al crear convocatoria
- **WHEN** se crea una convocatoria exitosamente
- **THEN** existe un registro `AuditLog` con `accion=COLOQUIO_CREAR` y `detalle` conteniendo el `evaluacion_id`

#### Scenario: Registro de auditoría al importar alumnos
- **WHEN** se importan alumnos a una convocatoria
- **THEN** existe un registro `AuditLog` con `accion=COLOQUIO_ALUMNO_IMPORTAR` y `filas_afectadas` con la cantidad de alumnos vinculados
