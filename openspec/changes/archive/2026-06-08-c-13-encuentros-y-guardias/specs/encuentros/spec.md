## ADDED Requirements

### Requirement: Crear slot de encuentro recurrente
El sistema SHALL permitir a un usuario con permiso `encuentros:gestionar` crear un `SlotEncuentro` con recurrencia semanal definiendo materia, día de la semana, horario, fecha de inicio y cantidad de semanas (`cant_semanas ∈ [1, 52]`). Al crear el slot, el sistema SHALL generar automáticamente `cant_semanas` instancias de `InstanciaEncuentro`, una por semana a partir de `fecha_inicio`, en la misma transacción (RN-13). Cada instancia se crea con estado `Programado`.

#### Scenario: Creación de slot recurrente genera todas las instancias
- **WHEN** un PROFESOR con `encuentros:gestionar` envía `POST /api/encuentros/slots` con `cant_semanas=4`, `fecha_inicio=2026-03-02`, `dia_semana=Lunes`
- **THEN** el sistema crea 1 `SlotEncuentro` y 4 `InstanciaEncuentro` con fechas 2026-03-02, 2026-03-09, 2026-03-16, 2026-03-23, todas en estado `Programado`, todas con `tenant_id` del token

#### Scenario: cant_semanas fuera del rango es rechazada
- **WHEN** se envía `cant_semanas=0` en una solicitud de slot recurrente
- **THEN** el sistema responde HTTP 422 (Unprocessable Entity) con mensaje de validación

#### Scenario: cant_semanas=53 es rechazada
- **WHEN** se envía `cant_semanas=53`
- **THEN** el sistema responde HTTP 422

#### Scenario: Tenant isolation en creación de slot
- **WHEN** se crea un slot correctamente
- **THEN** el `SlotEncuentro` y todas sus `InstanciaEncuentro` tienen `tenant_id` igual al del usuario autenticado, sin excepciones

---

### Requirement: Crear encuentro único
El sistema SHALL permitir crear un `SlotEncuentro` para una fecha puntual (sin recurrencia) enviando `fecha_unica` con fecha válida y `cant_semanas=0`. En este caso SHALL generarse exactamente una `InstanciaEncuentro` con la fecha especificada.

#### Scenario: Encuentro único genera exactamente una instancia
- **WHEN** se envía `POST /api/encuentros/slots` con `cant_semanas=0` y `fecha_unica=2026-04-15`
- **THEN** se crea 1 `SlotEncuentro` y exactamente 1 `InstanciaEncuentro` con `fecha=2026-04-15` y estado `Programado`

#### Scenario: Envío sin fecha_unica cuando cant_semanas=0 es inválido
- **WHEN** se envía `cant_semanas=0` sin `fecha_unica`
- **THEN** el sistema responde HTTP 422

---

### Requirement: Editar instancia de encuentro
El sistema SHALL permitir a un usuario con permiso `encuentros:gestionar` actualizar los campos `estado`, `meet_url`, `video_url` y `comentario` de una `InstanciaEncuentro` existente mediante `PUT /api/encuentros/instancias/{id}`. El campo `video_url` solo puede establecerse cuando `estado = Realizado`. No se permiten modificar fecha, hora ni slot padre.

#### Scenario: Marcar encuentro como realizado y agregar grabación
- **WHEN** se envía `PUT /api/encuentros/instancias/{id}` con `estado=Realizado` y `video_url=https://...`
- **THEN** la instancia se actualiza con `estado=Realizado` y `video_url` guardado, retorna HTTP 200

#### Scenario: video_url se rechaza si estado no es Realizado
- **WHEN** se envía `video_url` con `estado=Programado`
- **THEN** el sistema responde HTTP 422 con mensaje indicando la restricción

#### Scenario: Instancia de otro tenant no puede ser editada
- **WHEN** se intenta editar una instancia cuyo `tenant_id` difiere del token autenticado
- **THEN** el sistema responde HTTP 404 (sin revelar existencia)

#### Scenario: Cancelar encuentro
- **WHEN** se envía `estado=Cancelado`
- **THEN** la instancia queda en estado `Cancelado` y retorna HTTP 200

---

### Requirement: Generar bloque HTML para aula virtual
El sistema SHALL exponer `GET /api/encuentros/html?asignacion_id={id}` que retorne un fragmento HTML (content-type `text/html`) con el listado de instancias de encuentro de esa asignación, incluyendo fecha, hora, título, estado y enlace a grabación si existe. El bloque SHALL estar ordenado por fecha ascendente. Solo instancias no canceladas deben aparecer por defecto.

#### Scenario: Generación de bloque HTML con encuentros
- **WHEN** se llama `GET /api/encuentros/html?asignacion_id={id}` y existen 3 instancias no canceladas
- **THEN** el sistema retorna HTTP 200 con `Content-Type: text/html` y un fragmento HTML con las 3 instancias ordenadas por fecha

#### Scenario: Bloque HTML sin encuentros retorna fragmento vacío
- **WHEN** no existen instancias para la asignación
- **THEN** el sistema retorna HTTP 200 con un fragmento HTML indicando que no hay encuentros programados

#### Scenario: Acceso sin permiso es rechazado
- **WHEN** un usuario sin `encuentros:gestionar` accede al endpoint
- **THEN** el sistema responde HTTP 403

---

### Requirement: Vista de administración global de encuentros
El sistema SHALL exponer `GET /api/encuentros/admin` accesible con permiso `encuentros:ver` (COORDINADOR, ADMIN), que retorne todas las instancias de encuentro del tenant con filtros opcionales por `materia_id`, `estado` y rango de fechas. El resultado SHALL incluir información del slot padre y del docente responsable (asignacion_id).

#### Scenario: Coordinador ve todos los encuentros del tenant
- **WHEN** un COORDINADOR llama `GET /api/encuentros/admin`
- **THEN** retorna HTTP 200 con todas las instancias del tenant, sin importar qué docente las creó

#### Scenario: Filtro por estado funciona correctamente
- **WHEN** se llama con `estado=Realizado`
- **THEN** solo retorna instancias con `estado=Realizado`

#### Scenario: PROFESOR sin permiso encounters:ver recibe 403
- **WHEN** un PROFESOR llama `GET /api/encuentros/admin`
- **THEN** el sistema responde HTTP 403

#### Scenario: Filtros por materia_id y rango de fechas
- **WHEN** se llama con `materia_id={id}&fecha_desde=2026-03-01&fecha_hasta=2026-03-31`
- **THEN** retorna solo instancias de esa materia dentro del rango de fechas especificado

---

### Requirement: Listar slots e instancias propias
El sistema SHALL exponer `GET /api/encuentros/slots` que retorne los slots del usuario autenticado (filtrado por su `asignacion_id`) y `GET /api/encuentros/slots/{slot_id}/instancias` con las instancias del slot.

#### Scenario: PROFESOR lista solo sus slots
- **WHEN** un PROFESOR llama `GET /api/encuentros/slots`
- **THEN** retorna solo los slots cuyo `asignacion_id` corresponde a una asignación vigente del PROFESOR en el tenant

#### Scenario: Listar instancias de un slot propio
- **WHEN** se llama `GET /api/encuentros/slots/{slot_id}/instancias` y el slot pertenece al PROFESOR
- **THEN** retorna HTTP 200 con todas las instancias del slot ordenadas por fecha

#### Scenario: Listar instancias de un slot ajeno retorna 404
- **WHEN** el PROFESOR intenta listar instancias de un slot que no le pertenece
- **THEN** el sistema responde HTTP 404
