## ADDED Requirements

### Requirement: Crear tarea interna
Un usuario con permiso `tareas:gestionar` SHALL poder crear una tarea interna, indicando el docente asignado (`asignado_a`), la descripción y opcionalmente la materia y un `contexto_id`. La tarea se crea en estado **Pendiente**. El campo `asignado_por` se toma siempre de la sesión autenticada.

#### Scenario: Alta exitosa de tarea
- **WHEN** un usuario autenticado con `tareas:gestionar` envía `POST /api/tareas` con `asignado_a`, `descripcion` y `materia_id` válidos dentro de su tenant
- **THEN** el sistema crea la tarea en estado `Pendiente`, asigna `asignado_por` desde la sesión, retorna `201 Created` con el recurso completo incluyendo `id`, `estado` y timestamps

#### Scenario: Alta sin materia (tarea institucional)
- **WHEN** el usuario omite `materia_id` en el cuerpo de la petición
- **THEN** el sistema crea la tarea con `materia_id = null` y retorna `201 Created`

#### Scenario: Alta con asignado_a de otro tenant
- **WHEN** el `asignado_a` no pertenece al mismo tenant del usuario autenticado
- **THEN** el sistema retorna `422 Unprocessable Entity` y no crea la tarea

#### Scenario: Intento sin permiso tareas:gestionar
- **WHEN** un usuario autenticado sin el permiso `tareas:gestionar` intenta crear una tarea
- **THEN** el sistema retorna `403 Forbidden`

---

### Requirement: Listar mis tareas asignadas (F8.1)
Un usuario con permiso `tareas:gestionar` SHALL poder obtener el listado de tareas donde `asignado_a` coincide con su `usuario_id` de sesión. El listado DEBE estar paginado y filtrable por `estado` y `materia_id`.

#### Scenario: Listado de mis tareas
- **WHEN** el usuario autenticado llama `GET /api/tareas/mis-tareas`
- **THEN** el sistema retorna únicamente las tareas donde `asignado_a = usuario_id_sesion` dentro del tenant, ordenadas por fecha de creación descendente, con paginación

#### Scenario: Filtro por estado
- **WHEN** el usuario llama `GET /api/tareas/mis-tareas?estado=Pendiente`
- **THEN** el sistema retorna solo las tareas en estado `Pendiente` asignadas al usuario

#### Scenario: Filtro por materia
- **WHEN** el usuario llama `GET /api/tareas/mis-tareas?materia_id=<uuid>`
- **THEN** el sistema retorna solo las tareas de esa materia asignadas al usuario

#### Scenario: Aislamiento de tenant
- **WHEN** el usuario consulta sus tareas
- **THEN** el sistema NUNCA retorna tareas de otro tenant aunque existan registros con el mismo `asignado_a` UUID

---

### Requirement: Asignar / delegar tarea a otro docente (F8.2)
Un usuario con permiso `tareas:gestionar` SHALL poder reasignar una tarea existente a otro docente del mismo tenant. La operación registra trazabilidad: el campo `asignado_por` mantiene al creador original y se registra en el log de auditoría.

#### Scenario: Delegación exitosa
- **WHEN** el usuario envía `PATCH /api/tareas/{id}/asignar` con un `asignado_a` válido del mismo tenant
- **THEN** el sistema actualiza `asignado_a`, registra la acción en `AuditLog` con código `TAREA_DELEGAR` y retorna `200 OK` con el recurso actualizado

#### Scenario: Delegación a usuario de otro tenant
- **WHEN** el `asignado_a` enviado no pertenece al tenant de la tarea
- **THEN** el sistema retorna `422 Unprocessable Entity` y no modifica la tarea

#### Scenario: Delegación de tarea Resuelta
- **WHEN** el usuario intenta reasignar una tarea en estado `Resuelta`
- **THEN** el sistema retorna `409 Conflict` con mensaje que indica que la tarea ya está cerrada

---

### Requirement: Cambiar estado de tarea
Un usuario con permiso `tareas:gestionar` SHALL poder cambiar el estado de una tarea según las transiciones permitidas. Las transiciones válidas son:

| Desde | Hacia |
|-------|-------|
| Pendiente | En progreso |
| Pendiente | Cancelada |
| En progreso | Resuelta |
| En progreso | Cancelada |
| En progreso | Pendiente |

Las transiciones a estados fuera de la tabla anterior DEBEN ser rechazadas.

#### Scenario: Transición válida Pendiente → En progreso
- **WHEN** el usuario envía `PATCH /api/tareas/{id}/estado` con `{"estado": "En progreso"}` sobre una tarea en estado `Pendiente`
- **THEN** el sistema actualiza el estado, registra en `AuditLog` con código `TAREA_ESTADO_CAMBIAR` y retorna `200 OK`

#### Scenario: Transición válida En progreso → Resuelta
- **WHEN** el usuario envía `PATCH /api/tareas/{id}/estado` con `{"estado": "Resuelta"}` sobre una tarea en estado `En progreso`
- **THEN** el sistema actualiza el estado, genera registro de auditoría y retorna `200 OK`

#### Scenario: Transición inválida directo a Resuelta desde Pendiente
- **WHEN** el usuario intenta cambiar el estado de `Pendiente` a `Resuelta` directamente
- **THEN** el sistema retorna `422 Unprocessable Entity` con mensaje de transición inválida y no modifica la tarea

#### Scenario: Intento de cambio sobre tarea de otro tenant
- **WHEN** el id de la tarea corresponde a otro tenant
- **THEN** el sistema retorna `404 Not Found`

---

### Requirement: Agregar comentario a tarea (workflow asincrónico)
Un usuario con permiso `tareas:gestionar` SHALL poder agregar comentarios a cualquier tarea del tenant a la que tenga acceso. Los comentarios forman un hilo cronológico y son inmutables una vez creados.

#### Scenario: Agregar comentario exitoso
- **WHEN** el usuario envía `POST /api/tareas/{id}/comentarios` con `texto` no vacío
- **THEN** el sistema crea el `ComentarioTarea` con `autor_id` tomado de la sesión, `creado_at` con timestamp servidor y retorna `201 Created`

#### Scenario: Comentario en tarea inexistente
- **WHEN** el `id` de la tarea no existe en el tenant del usuario
- **THEN** el sistema retorna `404 Not Found`

#### Scenario: Listado de comentarios de una tarea
- **WHEN** el usuario llama `GET /api/tareas/{id}/comentarios`
- **THEN** el sistema retorna todos los comentarios de esa tarea ordenados por `creado_at` ascendente

#### Scenario: Inmutabilidad de comentarios
- **WHEN** un usuario intenta actualizar o eliminar un comentario ya creado
- **THEN** el sistema retorna `405 Method Not Allowed`

---

### Requirement: Administración global de tareas (F8.3)
Un usuario con rol COORDINADOR o ADMIN (y permiso `tareas:gestionar`) SHALL poder obtener el listado completo de tareas del tenant, con filtros por `asignado_a`, `asignado_por`, `materia_id`, `estado` y búsqueda libre por `descripcion`. El resultado DEBE estar paginado.

#### Scenario: Vista global sin filtros
- **WHEN** un COORDINADOR llama `GET /api/tareas` sin parámetros
- **THEN** el sistema retorna todas las tareas del tenant con paginación

#### Scenario: Filtro por docente asignado
- **WHEN** el COORDINADOR llama `GET /api/tareas?asignado_a=<uuid>`
- **THEN** el sistema retorna solo las tareas asignadas a ese docente

#### Scenario: Filtro por estado y materia combinados
- **WHEN** el COORDINADOR llama `GET /api/tareas?estado=Pendiente&materia_id=<uuid>`
- **THEN** el sistema retorna las tareas en estado `Pendiente` de esa materia

#### Scenario: Búsqueda libre por descripción
- **WHEN** el COORDINADOR llama `GET /api/tareas?q=<texto>`
- **THEN** el sistema retorna tareas cuya `descripcion` contenga el texto (case-insensitive, sin regex)

#### Scenario: Un docente sin rol COORDINADOR intenta acceder a la vista global
- **WHEN** un PROFESOR llama `GET /api/tareas` (global)
- **THEN** el sistema retorna `403 Forbidden` si no tiene el permiso de vista global, o retorna solo sus propias tareas (según la granularidad de permisos implementada)

---

### Requirement: Auditoría de acciones sobre tareas
El sistema SHALL registrar en `AuditLog` toda acción significativa sobre tareas y comentarios, incluyendo la `materia_id` cuando esté disponible y el `actor_id` desde la sesión.

#### Scenario: Auditoría al crear tarea
- **WHEN** se crea una tarea exitosamente
- **THEN** el sistema registra un `AuditLog` con `accion = TAREA_CREAR`, `actor_id`, `tenant_id`, `materia_id` (si aplica) y `detalle` con el `id` de la tarea creada

#### Scenario: Auditoría al cambiar estado
- **WHEN** el estado de una tarea cambia exitosamente
- **THEN** el sistema registra `accion = TAREA_ESTADO_CAMBIAR` con estado anterior y nuevo en `detalle`

#### Scenario: Auditoría al delegar
- **WHEN** se reasigna una tarea exitosamente
- **THEN** el sistema registra `accion = TAREA_DELEGAR` con los `usuario_id` anterior y nuevo en `detalle`
