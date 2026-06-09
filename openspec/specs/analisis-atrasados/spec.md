## ADDED Requirements

### Requirement: Cómputo de alumnos atrasados
El sistema SHALL calcular, para una combinación de materia + cohorte del usuario autenticado, qué alumnos están atrasados según RN-06: tiene actividades faltantes O tiene nota registrada inferior al umbral configurado en `UmbralMateria`. Requiere permiso `atrasados:ver`.

#### Scenario: Alumno con actividades faltantes es marcado como atrasado
- **WHEN** se solicita `GET /api/analisis/atrasados` para una materia/cohorte con alumnos que tienen actividades en el padrón pero sin calificación registrada
- **THEN** esos alumnos aparecen en la lista de atrasados con motivo "actividad_faltante"

#### Scenario: Alumno con nota por debajo del umbral es marcado como atrasado
- **WHEN** se solicita `GET /api/analisis/atrasados` y un alumno tiene nota registrada pero inferior al umbral de la materia
- **THEN** ese alumno aparece en la lista de atrasados con motivo "nota_insuficiente"

#### Scenario: Alumno con todas las actividades aprobadas no es atrasado
- **WHEN** se solicita `GET /api/analisis/atrasados` y un alumno tiene todas las actividades calificadas con nota >= umbral
- **THEN** ese alumno no aparece en la lista de atrasados

#### Scenario: Sin permiso retorna 403
- **WHEN** se solicita `GET /api/analisis/atrasados` sin el permiso `atrasados:ver`
- **THEN** el sistema responde 403 Forbidden

---

### Requirement: Ranking de actividades aprobadas
El sistema SHALL producir un ranking de alumnos ordenado por cantidad de actividades aprobadas, excluyendo alumnos sin ninguna aprobada (RN-09). Requiere permiso `atrasados:ver`.

#### Scenario: Ranking excluye alumnos sin ninguna actividad aprobada
- **WHEN** se solicita `GET /api/analisis/ranking` para una materia/cohorte donde algunos alumnos no tienen ninguna actividad aprobada
- **THEN** esos alumnos no aparecen en el ranking

#### Scenario: Ranking ordena por cantidad de aprobadas descendente
- **WHEN** se solicita `GET /api/analisis/ranking`
- **THEN** la lista retorna ordenada de mayor a menor cantidad de actividades aprobadas

---

### Requirement: Reporte rápido por materia
El sistema SHALL proveer métricas consolidadas de una materia/cohorte: total de alumnos, cantidad de atrasados, porcentaje de aprobación por actividad, y tendencias básicas. Requiere permiso `atrasados:ver`.

#### Scenario: Reporte con datos cargados
- **WHEN** se solicita `GET /api/analisis/reporte` con materia/cohorte que tiene calificaciones importadas
- **THEN** el sistema retorna totales de alumnos, atrasados, aprobados y tasa de aprobación general

#### Scenario: Reporte sin datos cargados
- **WHEN** se solicita `GET /api/analisis/reporte` para una materia sin calificaciones importadas
- **THEN** el sistema retorna un objeto con todos los contadores en 0 y un indicador `sin_datos: true`

---

### Requirement: Notas finales agrupadas
El sistema SHALL calcular una nota final por alumno agrupando las actividades seleccionadas, y permitir exportar el resultado como CSV. Requiere permiso `atrasados:ver`.

#### Scenario: Cálculo de nota final por alumno
- **WHEN** se solicita `GET /api/analisis/notas-finales` para una materia/cohorte
- **THEN** el sistema retorna, por alumno, el listado de actividades y la nota promedio/final agrupada

#### Scenario: Exportación como CSV
- **WHEN** se solicita `GET /api/analisis/notas-finales?formato=csv`
- **THEN** el sistema responde con `Content-Type: text/csv` y `Content-Disposition: attachment; filename="notas_finales_*.csv"`

---

### Requirement: Exportar TPs sin corregir
El sistema SHALL cruzar el reporte de finalización LMS con las calificaciones importadas para identificar entregas de escala textual finalizadas por el alumno pero sin calificación registrada (RN-07, RN-08). Solo aplica a actividades de escala textual. Requiere permiso `atrasados:ver`.

#### Scenario: Actividad textual finalizada sin calificación aparece en la lista
- **WHEN** se solicita `GET /api/analisis/tps-sin-corregir` y un alumno tiene una actividad textual con estado "finalizado" en el reporte LMS pero sin calificación en el sistema
- **THEN** esa entrega aparece en la lista de posibles TPs sin corregir

#### Scenario: Actividad numérica sin calificación no aparece
- **WHEN** se solicita `GET /api/analisis/tps-sin-corregir` y un alumno tiene una actividad numérica sin calificación
- **THEN** esa actividad NO aparece en la lista (RN-08: solo escala textual)

#### Scenario: Exportación del listado como CSV
- **WHEN** se solicita `GET /api/analisis/tps-sin-corregir?formato=csv`
- **THEN** el sistema descarga un CSV con alumno, actividad, fecha de finalización LMS
