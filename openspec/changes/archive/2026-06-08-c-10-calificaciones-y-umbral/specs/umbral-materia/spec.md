## ADDED Requirements

### Requirement: Configurar umbral de aprobación por asignación
El sistema SHALL permitir al PROFESOR configurar el porcentaje mínimo aprobatorio (`umbral_pct`) y el conjunto de valores textuales aprobatorios (`valores_aprobatorios`) para su asignación en una materia. El scope es por `asignacion_id`: el umbral de un docente NO afecta los cálculos de otro docente en la misma materia. El valor por defecto es `umbral_pct=60` y `valores_aprobatorios=["Satisfactorio", "Supera lo esperado"]`.

#### Scenario: Crear umbral para una asignación
- **WHEN** `POST /api/v1/umbral` con `{asignacion_id, materia_id, umbral_pct, valores_aprobatorios}`
- **THEN** el sistema crea `UmbralMateria` con los valores indicados y retorna 201

#### Scenario: Actualizar umbral existente
- **WHEN** `PUT /api/v1/umbral/{id}` con nuevo `umbral_pct`
- **THEN** el sistema actualiza el umbral y retorna 200

#### Scenario: Umbral no encontrado → usa defaults
- **WHEN** se importan calificaciones para una asignación sin `UmbralMateria` configurado
- **THEN** el sistema aplica `umbral_pct=60` y `valores_aprobatorios` por defecto sin error

#### Scenario: Umbral de un docente no afecta a otro
- **WHEN** DocA tiene `umbral_pct=70` y DocB tiene `umbral_pct=50` en la misma materia
- **THEN** las calificaciones importadas por DocA usan 70 y las de DocB usan 50, sin interferencia

### Requirement: Consultar umbral vigente de una asignación
El sistema SHALL exponer el `UmbralMateria` actual de una asignación vía `GET /api/v1/umbral?asignacion_id=<id>`. Si no existe umbral configurado, retorna los valores por defecto.

#### Scenario: Obtener umbral configurado
- **WHEN** `GET /api/v1/umbral?asignacion_id=<id>` y existe `UmbralMateria`
- **THEN** retorna el `UmbralMateria` con sus valores actuales

#### Scenario: Obtener umbral cuando no está configurado
- **WHEN** `GET /api/v1/umbral?asignacion_id=<id>` y no existe `UmbralMateria`
- **THEN** retorna objeto con `umbral_pct=60` y `valores_aprobatorios` por defecto (no crea registro)
