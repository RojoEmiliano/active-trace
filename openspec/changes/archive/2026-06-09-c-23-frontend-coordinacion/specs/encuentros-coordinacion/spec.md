# Spec — encuentros-coordinacion (frontend)

Vista de administración transversal de todos los encuentros del tenant para COORDINADOR/ADMIN (F6.5).
Consume `GET /api/v1/encuentros/admin`.

---

### Requirement: Vista de administración de encuentros

El COORDINADOR/ADMIN ve todos los encuentros del tenant para supervisión y auditoría global.

#### Scenario: Listar encuentros del tenant
WHEN el usuario navega a `/coordinacion/encuentros`
THEN el sistema carga `GET /api/v1/encuentros/admin` y muestra una tabla con columnas: materia, docente, fecha, hora inicio, hora fin, estado, título, link de videoconferencia, link de grabación.

#### Scenario: Sin encuentros
WHEN el resultado es un array vacío
THEN se muestra "No hay encuentros registrados."

#### Scenario: Error de carga
WHEN el servidor devuelve un error
THEN se muestra "Error al cargar los encuentros" con botón "Reintentar".

---

### Requirement: Filtrar encuentros

El COORDINADOR filtra los encuentros por materia, estado o rango de fechas.

#### Scenario: Filtrar por estado
WHEN el usuario selecciona un estado (Programado / Realizado / Cancelado)
THEN la tabla actualiza mostrando solo los encuentros con ese estado.

#### Scenario: Filtrar por materia
WHEN el usuario selecciona una materia en el filtro
THEN la tabla actualiza mostrando solo los encuentros de esa materia.

#### Scenario: Filtrar por rango de fechas
WHEN el usuario ingresa fecha_desde y fecha_hasta
THEN la tabla se filtra client-side mostrando solo encuentros dentro del rango.
