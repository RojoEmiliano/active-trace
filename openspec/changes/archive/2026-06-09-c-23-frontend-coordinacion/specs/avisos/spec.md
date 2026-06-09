# Spec — avisos (frontend)

ABM de avisos del sistema desde el panel del COORDINADOR/ADMIN (F3.5, FL-09).
Consume `GET/POST/PUT/DELETE /api/v1/avisos/*`.

---

### Requirement: Listado de avisos

El COORDINADOR/ADMIN ve todos los avisos del tenant con su estado y métricas de acknowledgment.

#### Scenario: Listar avisos activos e inactivos
WHEN el usuario navega a `/coordinacion/avisos`
THEN el sistema carga `GET /api/v1/avisos/` y muestra una tabla con columnas: título, alcance, severidad, vigencia (desde/hasta), activo, requiere_ack, conteo de confirmaciones.

#### Scenario: Sin avisos
WHEN la respuesta de avisos es un array vacío
THEN se muestra el mensaje "No hay avisos creados. Creá el primero con el botón de abajo."

---

### Requirement: Crear aviso

El COORDINADOR crea un nuevo aviso con todos sus atributos configurables.

#### Scenario: Formulario de creación
WHEN el usuario hace click en "Nuevo aviso"
THEN se muestra un formulario con campos: título, cuerpo (textarea), alcance (global/materia/cohorte), materia (condicional), cohorte (condicional), roles destinatarios (multi-select), severidad (select), fecha_inicio, fecha_fin, orden, activo (toggle), requiere_ack (toggle).

#### Scenario: Aviso creado exitosamente
WHEN el usuario completa el formulario con título y cuerpo y confirma
THEN el sistema llama `POST /api/v1/avisos/` y agrega el aviso a la tabla con mensaje "Aviso creado correctamente".

#### Scenario: Validación — campos requeridos
WHEN el usuario intenta crear un aviso sin título o sin cuerpo
THEN se muestran los errores de validación correspondientes y el submit no se ejecuta.

---

### Requirement: Editar aviso

El COORDINADOR modifica los atributos de un aviso existente.

#### Scenario: Editar aviso
WHEN el usuario hace click en "Editar" sobre un aviso
THEN se muestra el formulario pre-poblado con los datos actuales del aviso.

#### Scenario: Aviso actualizado exitosamente
WHEN el usuario modifica campos y confirma
THEN el sistema llama `PUT /api/v1/avisos/{id}` y muestra "Aviso actualizado correctamente".

---

### Requirement: Eliminar aviso

El COORDINADOR elimina un aviso del sistema.

#### Scenario: Confirmación antes de eliminar
WHEN el usuario hace click en "Eliminar" sobre un aviso
THEN se muestra un diálogo de confirmación con el texto "¿Eliminar este aviso? Esta acción no se puede deshacer."

#### Scenario: Aviso eliminado exitosamente
WHEN el usuario confirma la eliminación
THEN el sistema llama `DELETE /api/v1/avisos/{id}` y remueve el aviso de la tabla.

---

### Requirement: Ver contadores de acknowledgment

El COORDINADOR consulta cuántos usuarios confirmaron la lectura de un aviso.

#### Scenario: Ver contadores
WHEN el usuario hace click en el conteo de ACKs de un aviso
THEN el sistema carga `GET /api/v1/avisos/{id}/acks` y muestra los contadores: confirmados, pendientes.
