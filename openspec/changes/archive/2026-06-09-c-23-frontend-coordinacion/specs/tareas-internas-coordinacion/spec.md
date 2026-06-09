# Spec — tareas-internas-coordinacion (frontend)

Vista global de tareas para el COORDINADOR/ADMIN con workflow asincrónico (F8.3, FL-05).
Consume `GET/POST/PATCH /api/v1/tareas/*`.

---

### Requirement: Vista global de tareas

El COORDINADOR ve todas las tareas del tenant con filtros por docente, materia y estado.

#### Scenario: Listar todas las tareas
WHEN el usuario navega a `/coordinacion/tareas`
THEN el sistema carga `GET /api/v1/tareas/` y muestra una tabla con columnas: título, docente asignado, materia, estado, fecha de creación.

#### Scenario: Filtrar tareas por estado
WHEN el usuario selecciona un estado en el filtro (Abierta / En progreso / Completada / Cerrada)
THEN la tabla actualiza mostrando solo las tareas con ese estado.

#### Scenario: Filtrar tareas por docente
WHEN el usuario escribe un nombre en el campo de búsqueda
THEN la tabla filtra las tareas cuyo docente asignado coincide (filtro client-side).

---

### Requirement: Crear tarea

El COORDINADOR crea una nueva tarea asignándola a un docente con contexto académico.

#### Scenario: Formulario de creación
WHEN el usuario hace click en "Nueva tarea"
THEN se muestra un formulario con campos: título, descripción, docente asignado (select de docentes), materia asociada (select), criterio de cierre.

#### Scenario: Tarea creada exitosamente
WHEN el usuario completa el formulario y confirma
THEN el sistema llama `POST /api/v1/tareas/` y agrega la tarea a la tabla con mensaje "Tarea creada y asignada correctamente".

#### Scenario: Validación — campos requeridos
WHEN el usuario intenta crear sin título o sin docente asignado
THEN se muestran los errores correspondientes.

---

### Requirement: Cambiar estado de tarea

El COORDINADOR actualiza el estado de una tarea como parte del workflow de cierre.

#### Scenario: Cambiar estado
WHEN el usuario selecciona un nuevo estado en el dropdown de una tarea
THEN el sistema llama `PATCH /api/v1/tareas/{id}/estado` y refleja el nuevo estado en la fila.

#### Scenario: Error al cambiar estado
WHEN el servidor devuelve un error al actualizar el estado
THEN se muestra el mensaje "Error al actualizar el estado. Intentá de nuevo."

---

### Requirement: Comentarios de tarea

El COORDINADOR lee los comentarios de una tarea y puede agregar observaciones.

#### Scenario: Ver comentarios
WHEN el usuario hace click en "Ver comentarios" de una tarea
THEN el sistema carga `GET /api/v1/tareas/{id}/comentarios` y muestra el hilo de comentarios ordenado por fecha.

#### Scenario: Agregar comentario
WHEN el usuario escribe un comentario y hace click en "Enviar"
THEN el sistema llama `POST /api/v1/tareas/{id}/comentarios` y agrega el comentario al hilo.

#### Scenario: Sin comentarios
WHEN la tarea no tiene comentarios
THEN se muestra "Aún no hay comentarios en esta tarea."
