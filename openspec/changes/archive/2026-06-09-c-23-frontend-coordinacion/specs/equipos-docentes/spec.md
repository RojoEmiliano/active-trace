# Spec — equipos-docentes (frontend)

Gestión de asignaciones docentes desde el panel del COORDINADOR/ADMIN.
Consume `GET/POST/PATCH /api/v1/equipos/*`.

---

### Requirement: Mis asignaciones (vista docente)

El PROFESOR/TUTOR/NEXO/COORDINADOR ve sus propias asignaciones activas con materia, rol, carrera, cohorte, vigencia y estado.

#### Scenario: Listar mis asignaciones
WHEN el usuario navega a `/coordinacion/equipos` con rol no-admin
THEN el sistema carga `GET /api/v1/equipos/mis-asignaciones` y muestra una tabla con columnas: materia, rol, carrera, cohorte, vigencia (desde/hasta), estado.

#### Scenario: Sin asignaciones
WHEN la respuesta de mis-asignaciones es un array vacío
THEN se muestra el mensaje "No tenés asignaciones activas".

---

### Requirement: Vista global de asignaciones (COORDINADOR/ADMIN)

El COORDINADOR/ADMIN ve todas las asignaciones activas del tenant con filtros.

#### Scenario: Listar todas las asignaciones
WHEN el usuario con permiso `equipos:ver` accede a la vista global
THEN el sistema carga `GET /api/v1/equipos/` y muestra la tabla con columnas: docente, rol, materia, carrera, cohorte, vigencia, estado.

#### Scenario: Filtrar por materia
WHEN el usuario selecciona una materia en el filtro
THEN la tabla se actualiza mostrando solo las asignaciones de esa materia.

---

### Requirement: Asignación masiva

El COORDINADOR asigna múltiples docentes a una combinación materia × carrera × cohorte × rol en una sola operación.

#### Scenario: Formulario de asignación masiva
WHEN el usuario navega a `/coordinacion/equipos/masiva`
THEN se muestra un formulario con campos: docentes (multi-select), materia, carrera, cohorte, rol, vigencia_desde, vigencia_hasta.

#### Scenario: Asignación exitosa
WHEN el usuario completa el formulario y confirma
THEN el sistema llama `POST /api/v1/equipos/masiva` y muestra "Asignaciones creadas correctamente" con el conteo de asignaciones generadas.

#### Scenario: Error de validación
WHEN el usuario envía el formulario sin seleccionar al menos un docente
THEN se muestra el error "Seleccioná al menos un docente".

---

### Requirement: Clonar equipo entre períodos

El COORDINADOR duplica todas las asignaciones de un equipo origen hacia una cohorte destino (FL-03 paso 2).

#### Scenario: Formulario de clonado
WHEN el usuario navega a `/coordinacion/equipos/clonar`
THEN se muestra un formulario con campos: materia origen, carrera, cohorte origen, cohorte destino, nueva vigencia_desde, nueva vigencia_hasta.

#### Scenario: Clonado exitoso
WHEN el usuario completa el formulario y confirma
THEN el sistema llama `POST /api/v1/equipos/clonar` y muestra "Equipo clonado: N asignaciones copiadas".

---

### Requirement: Modificar vigencia global del equipo

Actualiza las fechas de vigencia de todas las asignaciones de un equipo en una sola operación.

#### Scenario: Cambiar vigencia
WHEN el usuario selecciona un equipo y edita las fechas de vigencia
THEN el sistema llama `PATCH /api/v1/equipos/vigencia` y muestra "Vigencia actualizada correctamente" con el conteo de asignaciones afectadas.

---

### Requirement: Exportar equipo docente

El COORDINADOR descarga un archivo con todas las asignaciones del equipo.

#### Scenario: Trigger de descarga
WHEN el usuario hace click en "Exportar"
THEN el sistema abre la URL de `GET /api/v1/equipos/exportar` con el token de autenticación, iniciando la descarga del archivo.
