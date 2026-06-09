# Spec — monitor-coordinacion (frontend)

Monitor general (F2.7) y de seguimiento extendido (F2.9) para COORDINADOR/ADMIN.
Vista transversal de alumnos con filtros por materia, regional, comisión, cohorte, rango de fechas.
Consume `GET /api/v1/analisis/atrasados` con parámetros de filtro ampliados.

---

### Requirement: Monitor general de actividades

El COORDINADOR/ADMIN ve el estado de actividades de todos los alumnos del tenant (F2.7).

#### Scenario: Carga inicial del monitor
WHEN el usuario navega a `/coordinacion/monitor`
THEN el sistema carga los atrasados del tenant con `GET /api/v1/analisis/atrasados` y muestra una tabla con columnas: alumno, email, materia, cohorte, entregas faltantes, calificación promedio.

#### Scenario: Sin alumnos atrasados
WHEN el resultado de la consulta es un array vacío
THEN se muestra "No hay alumnos atrasados con los filtros seleccionados."

#### Scenario: Error de carga
WHEN el servidor devuelve un error
THEN se muestra "Error al cargar el monitor" con botón "Reintentar".

---

### Requirement: Filtros del monitor (F2.7)

El COORDINADOR filtra la vista del monitor por múltiples dimensiones.

#### Scenario: Filtrar por materia
WHEN el usuario selecciona una materia en el filtro
THEN la tabla actualiza mostrando solo alumnos de esa materia.

#### Scenario: Filtrar por cohorte
WHEN el usuario selecciona una cohorte
THEN la tabla actualiza mostrando solo alumnos de esa cohorte.

#### Scenario: Búsqueda libre por alumno
WHEN el usuario escribe texto en el campo de búsqueda
THEN la tabla filtra client-side mostrando solo filas cuyo nombre o email de alumno coincida.

#### Scenario: Limpiar filtros
WHEN el usuario hace click en "Limpiar filtros"
THEN todos los filtros se resetean y la tabla muestra todos los resultados.

---

### Requirement: Filtro de rango de fechas (F2.9)

El COORDINADOR acota el análisis a un período temporal específico.

#### Scenario: Filtrar por rango de fechas
WHEN el usuario selecciona fecha_desde y fecha_hasta en el filtro de período
THEN el sistema reenvía la consulta con los parámetros de fecha y la tabla se actualiza.

#### Scenario: Rango inválido
WHEN fecha_desde es posterior a fecha_hasta
THEN se muestra el error "La fecha de inicio debe ser anterior a la fecha de fin" y el filtro no se aplica.

---

### Requirement: Exportar resultados del monitor

El COORDINADOR descarga los resultados filtrados como archivo.

#### Scenario: Exportar tabla actual
WHEN el usuario hace click en "Exportar"
THEN el sistema descarga los datos actuales de la tabla como CSV o abre el endpoint de exportación en nueva pestaña.
