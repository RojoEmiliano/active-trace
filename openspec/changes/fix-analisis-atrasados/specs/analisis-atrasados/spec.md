## MODIFIED Requirements

### Requirement: Cómputo de alumnos atrasados
El sistema SHALL calcular, para una combinación de materia + cohorte del usuario autenticado, qué alumnos están atrasados según RN-06: tiene actividades faltantes O tiene nota registrada inferior al umbral configurado en `UmbralMateria`. Requiere permiso `atrasados:ver`.

El endpoint acepta un parámetro opcional `asignacion_id`. Si se provee, el sistema SHALL usar exclusivamente el umbral de esa asignación para evaluar RN-06. Si no se provee, el sistema aplica el primer umbral disponible encontrado para la materia+cohorte (comportamiento legacy, no determinístico en escenarios multi-docente).

La comparación de nota numérica con el umbral SHALL realizarse normalizando ambos operandos a `Decimal` para evitar errores de representación de punto flotante. Un alumno con nota exactamente igual al umbral SHALL ser considerado aprobado (no atrasado).

#### Scenario: Alumno con actividades faltantes es marcado como atrasado
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` para una materia/cohorte con alumnos que tienen actividades en el padrón pero sin calificación registrada
- **THEN** esos alumnos aparecen en la lista de atrasados con motivo "actividad_faltante"

#### Scenario: Alumno con nota por debajo del umbral es marcado como atrasado
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` y un alumno tiene nota registrada pero inferior al umbral de la materia
- **THEN** ese alumno aparece en la lista de atrasados con motivo "nota_insuficiente"

#### Scenario: Alumno con todas las actividades aprobadas no es atrasado
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` y un alumno tiene todas las actividades calificadas con nota >= umbral
- **THEN** ese alumno no aparece en la lista de atrasados

#### Scenario: Sin permiso retorna 403
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` sin el permiso `atrasados:ver`
- **THEN** el sistema responde 403 Forbidden

#### Scenario: Nota exactamente en el umbral es aprobada (no atrasada)
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` y un alumno tiene `nota_numerica = 60.0` con `umbral_pct = 60`
- **THEN** ese alumno NO aparece en la lista de atrasados (nota igual al umbral = aprobado)

#### Scenario: Nota justo debajo del umbral es insuficiente (atrasado)
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` y un alumno tiene `nota_numerica = 59.99` con `umbral_pct = 60`
- **THEN** ese alumno aparece en la lista de atrasados con motivo "nota_insuficiente"

#### Scenario: Con asignacion_id se usa el umbral de esa asignación específica
- **WHEN** se solicita `GET /api/v1/analisis/atrasados?asignacion_id=<id>` y esa asignación tiene `umbral_pct = 70`
- **THEN** todos los alumnos son evaluados contra umbral 70, independientemente de otros docentes con umbrales distintos en la misma materia

#### Scenario: Múltiples docentes con umbrales distintos — cada uno ve sus propios resultados
- **WHEN** DocA tiene `umbral_pct=60` y DocB tiene `umbral_pct=70` en la misma materia/cohorte
- **AND** DocA solicita `GET /api/v1/analisis/atrasados?asignacion_id=<asignacion_docA>`
- **THEN** los alumnos se evalúan con umbral 60 (no con el umbral de DocB)

#### Scenario: Sin asignacion_id preserva comportamiento legacy
- **WHEN** se solicita `GET /api/v1/analisis/atrasados` sin `asignacion_id`
- **THEN** el sistema responde correctamente usando el primer umbral disponible (comportamiento retrocompatible)
