## ADDED Requirements

### Requirement: Registrar resultado de coloquio
El sistema SHALL permitir a COORDINADOR y ADMIN registrar la nota final de un alumno en una convocatoria mediante la creación de un `ResultadoEvaluacion`. La nota (`nota_final`) es un texto libre que admite valores numéricos o cualitativos (ej. "8", "Aprobado", "Desaprobado"). Un alumno SHALL tener como máximo un resultado por convocatoria; intentar registrar un segundo resultado para el mismo par (`evaluacion_id`, `alumno_id`) SHALL responder 409.

#### Scenario: Registro exitoso de resultado
- **WHEN** COORDINADOR envía `POST /api/coloquios/convocatorias/{id}/resultados` con `alumno_id` y `nota_final`
- **THEN** el sistema crea `ResultadoEvaluacion`, responde 201 con el objeto creado y genera auditoría `COLOQUIO_RESULTADO_REGISTRAR`

#### Scenario: Rechazo por resultado duplicado
- **WHEN** ya existe un `ResultadoEvaluacion` para el par (`evaluacion_id`, `alumno_id`)
- **THEN** el sistema responde 409 indicando resultado ya registrado

#### Scenario: Rechazo por alumno no perteneciente al tenant
- **WHEN** el `alumno_id` no pertenece al tenant del solicitante
- **THEN** el sistema responde 404

#### Scenario: `nota_final` vacío es rechazado
- **WHEN** se envía `nota_final` como cadena vacía o ausente
- **THEN** el sistema responde 422

---

### Requirement: Consultar registro de resultados por convocatoria
El sistema SHALL exponer el listado consolidado de resultados finales de una convocatoria para COORDINADOR y ADMIN, mostrando por alumno: nombre, apellidos y nota final registrada.

#### Scenario: Listado de resultados con datos registrados
- **WHEN** COORDINADOR realiza `GET /api/coloquios/convocatorias/{id}/resultados`
- **THEN** el sistema responde 200 con la lista de `ResultadoEvaluacion` de esa convocatoria enriquecida con nombre y apellidos del alumno

#### Scenario: Convocatoria sin resultados aún
- **WHEN** no existen resultados para la convocatoria
- **THEN** el sistema responde 200 con array vacío

#### Scenario: Aislamiento multi-tenant en resultados
- **WHEN** COORDINADOR de tenant A consulta resultados
- **THEN** solo ve resultados de convocatorias de su propio tenant

---

### Requirement: Modificar resultado registrado
El sistema SHALL permitir a COORDINADOR y ADMIN modificar la `nota_final` de un `ResultadoEvaluacion` existente (ej. corrección de error de carga). La modificación genera un nuevo registro de auditoría.

#### Scenario: Modificación exitosa
- **WHEN** COORDINADOR envía `PATCH /api/coloquios/resultados/{resultado_id}` con nueva `nota_final`
- **THEN** el sistema actualiza el campo, responde 200 con el objeto actualizado y genera auditoría `COLOQUIO_RESULTADO_MODIFICAR`

#### Scenario: Resultado inexistente
- **WHEN** el `resultado_id` no existe o no pertenece al tenant
- **THEN** el sistema responde 404

---

### Requirement: Auditoría de operaciones de resultados
El sistema SHALL registrar en `AuditLog` toda operación de creación y modificación de resultados, incluyendo `actor_id`, `tenant_id`, código de acción y detalle JSON con `evaluacion_id` y `alumno_id` afectados.

#### Scenario: Registro de auditoría al crear resultado
- **WHEN** se registra un resultado exitosamente
- **THEN** existe un `AuditLog` con `accion=COLOQUIO_RESULTADO_REGISTRAR` con los ids correspondientes en `detalle`

#### Scenario: Registro de auditoría al modificar resultado
- **WHEN** se modifica un resultado exitosamente
- **THEN** existe un `AuditLog` con `accion=COLOQUIO_RESULTADO_MODIFICAR` con la `nota_final` anterior y nueva en `detalle`
