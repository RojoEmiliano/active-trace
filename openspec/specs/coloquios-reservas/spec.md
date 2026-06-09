## ADDED Requirements

### Requirement: Reservar turno en convocatoria de coloquio
El sistema SHALL permitir a un ALUMNO autenticado reservar un turno en una convocatoria de coloquio siempre que: (a) el alumno esté habilitado en esa convocatoria, (b) existan cupos disponibles (`cupos_libres > 0`), y (c) el alumno no tenga ya una reserva activa en la misma convocatoria. La operación de decremento de cupo SHALL ser atómica (SELECT FOR UPDATE o equivalente) para evitar condiciones de carrera entre reservas concurrentes.

#### Scenario: Reserva exitosa con cupo disponible
- **WHEN** ALUMNO habilitado envía `POST /api/coloquios/convocatorias/{id}/reservas` y existen cupos disponibles
- **THEN** el sistema crea `ReservaEvaluacion` con `estado=Activa` para el `alumno_id` tomado de la sesión JWT, responde 201 con la reserva creada y genera auditoría `COLOQUIO_RESERVA_CREAR`

#### Scenario: Rechazo por cupo agotado (409 Conflict)
- **WHEN** ALUMNO habilitado intenta reservar y los cupos disponibles son cero
- **THEN** el sistema responde 409 con mensaje indicando cupo agotado y no crea ninguna reserva

#### Scenario: Rechazo por alumno no habilitado en la convocatoria
- **WHEN** un ALUMNO que no fue importado a la convocatoria intenta reservar
- **THEN** el sistema responde 403

#### Scenario: Rechazo por reserva duplicada activa
- **WHEN** ALUMNO que ya tiene una reserva activa en la convocatoria intenta reservar de nuevo
- **THEN** el sistema responde 409 indicando reserva ya existente

#### Scenario: El `alumno_id` proviene exclusivamente de la sesión JWT
- **WHEN** el body de la reserva contiene un campo `alumno_id` diferente al del token
- **THEN** el sistema ignora el campo del body y registra la reserva con el `alumno_id` de la sesión

---

### Requirement: Cancelar reserva propia
El sistema SHALL permitir a un ALUMNO cancelar su propia reserva activa. Al cancelar, la `ReservaEvaluacion` cambia a `estado=Cancelada`. No se realiza hard delete. El cupo liberado queda disponible para otros alumnos en consultas posteriores de cupos libres.

#### Scenario: Cancelación exitosa de reserva propia
- **WHEN** ALUMNO envía `DELETE /api/coloquios/reservas/{reserva_id}` siendo propietario de la reserva activa
- **THEN** el sistema actualiza `estado=Cancelada`, responde 204 y el cupo queda disponible en métricas posteriores

#### Scenario: Rechazo si el alumno intenta cancelar una reserva de otro alumno
- **WHEN** ALUMNO intenta cancelar una `reserva_id` que pertenece a otro alumno
- **THEN** el sistema responde 403

#### Scenario: Rechazo si la reserva ya está cancelada
- **WHEN** el id referencia una reserva con `estado=Cancelada`
- **THEN** el sistema responde 404

---

### Requirement: Consultar reservas propias (ALUMNO)
El sistema SHALL permitir a un ALUMNO listar sus reservas activas en todas las convocatorias del tenant, incluyendo datos de la convocatoria (materia, instancia, días disponibles).

#### Scenario: Listado de reservas propias
- **WHEN** ALUMNO realiza `GET /api/coloquios/mis-reservas`
- **THEN** el sistema responde 200 con las reservas activas del alumno autenticado, enriquecidas con datos de la convocatoria

#### Scenario: Sin reservas activas
- **WHEN** el alumno no tiene reservas activas
- **THEN** el sistema responde 200 con array vacío

---

### Requirement: Agenda de reservas activas (COORDINADOR/ADMIN)
El sistema SHALL exponer una vista de todas las reservas activas del tenant, filtrable por convocatoria (`evaluacion_id`), permitiendo a COORDINADOR y ADMIN supervisar la agenda consolidada de turnos.

#### Scenario: Agenda con reservas activas
- **WHEN** COORDINADOR realiza `GET /api/coloquios/reservas?evaluacion_id={id}`
- **THEN** el sistema responde 200 con todas las `ReservaEvaluacion` activas de esa convocatoria incluyendo datos del alumno (nombre, apellidos)

#### Scenario: Filtro obligatorio por convocatoria no aplicado
- **WHEN** COORDINADOR consulta sin filtro de `evaluacion_id`
- **THEN** el sistema responde 200 con todas las reservas activas del tenant (paginadas)

#### Scenario: Aislamiento multi-tenant en agenda
- **WHEN** COORDINADOR de tenant A consulta la agenda
- **THEN** solo ve reservas de alumnos de su propio tenant

---

### Requirement: Atomicidad en reserva de cupos concurrentes
El sistema SHALL garantizar que dos ALUMNOs que reservan simultáneamente el último cupo disponible no generen un estado de cupos negativos. Solo uno de los dos SHALL obtener reserva exitosa (201); el otro SHALL recibir 409.

#### Scenario: Concurrencia en el último cupo
- **WHEN** dos solicitudes de reserva llegan simultáneamente y solo queda un cupo
- **THEN** exactamente una reserva es creada con `estado=Activa` y la otra solicitud recibe 409, sin inconsistencias en el conteo de cupos
