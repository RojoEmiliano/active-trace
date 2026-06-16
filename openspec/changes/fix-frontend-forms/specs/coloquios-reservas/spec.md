## MODIFIED Requirements

### Requirement: Reservar turno en convocatoria de coloquio
El sistema SHALL permitir a un ALUMNO autenticado reservar un turno en una convocatoria de coloquio siempre que: (a) el alumno esté habilitado en esa convocatoria, (b) existan cupos disponibles (`cupos_libres > 0`), y (c) el alumno no tenga ya una reserva activa en la misma convocatoria. La operación de decremento de cupo SHALL ser atómica (SELECT FOR UPDATE o equivalente) para evitar condiciones de carrera entre reservas concurrentes.

La interfaz de reserva SHALL presentar las convocatorias disponibles en un selector (`<select>`) poblado via `useConvocatorias()`. Se PROHÍBE exponer el UUID de convocatoria como campo de texto libre al alumno.

#### Scenario: Reserva exitosa con cupo disponible
- **WHEN** ALUMNO habilitado selecciona una convocatoria del selector y envía `POST /api/coloquios/convocatorias/{id}/reservas` con cupos disponibles
- **THEN** el sistema crea `ReservaEvaluacion` con `estado=Activa` para el `alumno_id` tomado de la sesión JWT, responde 201 con la reserva creada y genera auditoría `COLOQUIO_RESERVA_CREAR`

#### Scenario: Convocatorias disponibles mostradas en selector
- **WHEN** el ALUMNO accede a la página de reserva de coloquios
- **THEN** el sistema muestra un `<select>` con las convocatorias disponibles obtenidas de `useConvocatorias()`; no se muestra ningún input de texto libre para UUID

#### Scenario: Sin convocatorias disponibles
- **WHEN** `useConvocatorias()` devuelve lista vacía
- **THEN** el sistema muestra un mensaje informativo y el botón de reserva está deshabilitado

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
