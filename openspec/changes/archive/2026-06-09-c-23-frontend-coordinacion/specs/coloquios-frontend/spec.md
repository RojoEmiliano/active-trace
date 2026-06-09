# Spec — coloquios-frontend (frontend)

Panel de coloquios para COORDINADOR/ADMIN: métricas, convocatorias, importación de alumnos (F7.1–F7.4).
Consume `GET/POST/PATCH/DELETE /api/v1/coloquios/*`.

---

### Requirement: Panel de métricas de coloquios (F7.1)

El COORDINADOR/ADMIN ve un resumen ejecutivo del estado de los coloquios del tenant.

#### Scenario: Mostrar métricas
WHEN el usuario navega a `/coordinacion/coloquios`
THEN el sistema carga `GET /api/v1/coloquios/metricas` y muestra KPI cards con: total de alumnos cargados, instancias activas, reservas activas, notas registradas.

#### Scenario: Error al cargar métricas
WHEN el servidor devuelve un error
THEN se muestra "Error al cargar las métricas" con botón "Reintentar".

---

### Requirement: Listado de convocatorias (F7.4)

El COORDINADOR ve todas las convocatorias activas con sus métricas operativas.

#### Scenario: Listar convocatorias
WHEN el usuario accede al panel de coloquios
THEN el sistema carga `GET /api/v1/coloquios/convocatorias` y muestra una tabla con columnas: materia, instancia, días disponibles, convocados, reservas activas, cupos libres.

#### Scenario: Sin convocatorias
WHEN no hay convocatorias
THEN se muestra "No hay convocatorias activas. Creá la primera."

---

### Requirement: Crear convocatoria (F7.3)

El COORDINADOR crea una nueva convocatoria de coloquio definiendo sus parámetros.

#### Scenario: Formulario de creación
WHEN el usuario hace click en "Nueva convocatoria"
THEN se muestra un formulario con campos: materia, nombre de instancia (ej. "Coloquio Final"), días disponibles con cupos, fecha de cierre.

#### Scenario: Convocatoria creada exitosamente
WHEN el usuario completa el formulario y confirma
THEN el sistema llama `POST /api/v1/coloquios/convocatorias` y agrega la convocatoria a la tabla con mensaje "Convocatoria creada correctamente".

#### Scenario: Validación — campos requeridos
WHEN el usuario intenta crear sin materia o sin nombre de instancia
THEN se muestran los errores de validación y el submit no se ejecuta.

---

### Requirement: Importar alumnos a convocatoria (F7.2)

El COORDINADOR carga el padrón de alumnos habilitados para una convocatoria.

#### Scenario: Formulario de importación
WHEN el usuario hace click en "Importar alumnos" de una convocatoria
THEN se muestra un file input para cargar el padrón de alumnos habilitados.

#### Scenario: Importación exitosa
WHEN el usuario selecciona un archivo y confirma
THEN el sistema llama `POST /api/v1/coloquios/convocatorias/{id}/alumnos` y muestra "Alumnos importados: N registros procesados."

#### Scenario: Error en importación
WHEN el archivo tiene formato incorrecto o el servidor devuelve error
THEN se muestra "Error al importar alumnos. Verificá el formato del archivo."

---

### Requirement: Editar convocatoria

El COORDINADOR modifica los datos de una convocatoria existente.

#### Scenario: Editar convocatoria
WHEN el usuario hace click en "Editar" sobre una convocatoria
THEN se muestra el formulario pre-poblado con los datos actuales.

#### Scenario: Convocatoria actualizada
WHEN el usuario modifica y confirma
THEN el sistema llama `PATCH /api/v1/coloquios/convocatorias/{id}` y muestra "Convocatoria actualizada correctamente."
