## ADDED Requirements

### Requirement: Registrar guardia
El sistema SHALL permitir a un usuario con permiso `guardias:registrar` (TUTOR) crear un registro de `Guardia` propio mediante `POST /api/guardias`, especificando `materia_id`, `carrera_id`, `cohorte_id`, `dia`, `horario`, `estado` y `comentarios`. El sistema SHALL asociar el registro a la `asignacion_id` del usuario autenticado y al `tenant_id` del token.

#### Scenario: TUTOR registra guardia exitosamente
- **WHEN** un TUTOR envía `POST /api/guardias` con campos válidos
- **THEN** el sistema crea un registro de `Guardia` con `asignacion_id` del TUTOR, `tenant_id` del token, retorna HTTP 201 con el registro creado

#### Scenario: Guardia sin materia_id válida es rechazada
- **WHEN** se envía `materia_id` que no existe o no pertenece al tenant
- **THEN** el sistema responde HTTP 422 o HTTP 404

#### Scenario: PROFESOR sin permiso guardias:registrar recibe 403
- **WHEN** un PROFESOR (sin ese permiso) intenta crear una guardia
- **THEN** el sistema responde HTTP 403

#### Scenario: Tenant isolation en registro de guardia
- **WHEN** se registra una guardia exitosamente
- **THEN** la `Guardia` tiene `tenant_id` igual al del usuario autenticado

---

### Requirement: Listar guardias propias
El sistema SHALL permitir a un TUTOR listar sus propias guardias mediante `GET /api/guardias`, filtradas por `asignacion_id` del usuario autenticado. Opcionalmente puede filtrar por `estado`, `materia_id` y rango de fechas.

#### Scenario: TUTOR lista sus guardias
- **WHEN** un TUTOR llama `GET /api/guardias`
- **THEN** retorna HTTP 200 con solo las guardias cuya `asignacion_id` corresponde al TUTOR autenticado

#### Scenario: Filtro por estado
- **WHEN** se llama con `estado=Realizada`
- **THEN** retorna solo guardias con `estado=Realizada`

---

### Requirement: Consulta global de guardias
El sistema SHALL permitir a usuarios con permiso `guardias:ver` (COORDINADOR, ADMIN) consultar todas las guardias del tenant mediante `GET /api/guardias` con filtros opcionales por `asignacion_id` (tutor), `materia_id`, `carrera_id`, `cohorte_id`, `estado` y rango de fechas (`creada_desde`, `creada_hasta`).

#### Scenario: COORDINADOR ve todas las guardias del tenant
- **WHEN** un COORDINADOR llama `GET /api/guardias`
- **THEN** retorna HTTP 200 con todas las guardias del tenant, sin importar qué tutor las registró

#### Scenario: Filtro por tutor (asignacion_id)
- **WHEN** se llama con `asignacion_id={id}`
- **THEN** retorna solo las guardias de ese tutor

#### Scenario: Filtro por carrera_id y cohorte_id
- **WHEN** se llama con `carrera_id={id}&cohorte_id={id}`
- **THEN** retorna solo guardias de esa carrera y cohorte

#### Scenario: Tenant isolation en consulta global
- **WHEN** un COORDINADOR consulta todas las guardias
- **THEN** solo retorna guardias cuyo `tenant_id` coincide con el del token

---

### Requirement: Exportar guardias a CSV
El sistema SHALL exponer `GET /api/guardias/export` accesible con permiso `guardias:ver` (COORDINADOR, ADMIN), que retorne un archivo CSV con todas las guardias del tenant (con los mismos filtros que la consulta global). El CSV SHALL incluir columnas: tutor, materia, carrera, cohorte, dia, horario, estado, comentarios, creada_at. La respuesta SHALL tener `Content-Type: text/csv` y `Content-Disposition: attachment; filename="guardias.csv"`.

#### Scenario: Exportación exitosa retorna CSV descargable
- **WHEN** un COORDINADOR llama `GET /api/guardias/export`
- **THEN** el sistema retorna HTTP 200 con `Content-Type: text/csv`, `Content-Disposition: attachment; filename="guardias.csv"` y filas con los datos de las guardias del tenant

#### Scenario: Exportación con filtros aplica correctamente
- **WHEN** se llama con `estado=Realizada`
- **THEN** el CSV contiene solo guardias en estado `Realizada`

#### Scenario: Exportación sin guardias retorna CSV con solo encabezados
- **WHEN** no existen guardias en el tenant
- **THEN** el sistema retorna HTTP 200 con CSV que contiene únicamente la fila de encabezados

#### Scenario: TUTOR sin permiso guardias:ver recibe 403
- **WHEN** un TUTOR llama `GET /api/guardias/export`
- **THEN** el sistema responde HTTP 403
