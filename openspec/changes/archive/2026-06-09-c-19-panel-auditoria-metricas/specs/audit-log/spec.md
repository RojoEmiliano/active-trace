## ADDED Requirements

### Requirement: AuditRepository expone métodos de lectura para reporting
El repositorio `AuditRepository` SHALL agregar métodos de consulta asíncronos para las necesidades del panel de auditoría. Los métodos de escritura existentes (`create`) no se modifican. Todos los métodos de lectura SHALL aceptar `tenant_id` como parámetro obligatorio y un filtro opcional de `materia_ids` (lista de UUIDs) para implementar el scope propio del COORDINADOR.

#### Scenario: list_log devuelve registros paginados del tenant
- **WHEN** se llama `list_log(tenant_id, offset=0, limit=200)` sin filtros adicionales
- **THEN** devuelve una tupla `(List[AuditLog], int)` donde el segundo elemento es el total de filas del tenant que satisfacen los filtros

#### Scenario: list_log filtra por materia_ids cuando se provee
- **WHEN** se llama `list_log(tenant_id, materia_ids=[uuid1, uuid2])`
- **THEN** solo se devuelven registros donde `materia_id IN (uuid1, uuid2)`

#### Scenario: metrics_acciones_por_dia agrupa por fecha
- **WHEN** se llama `metrics_acciones_por_dia(tenant_id, fecha_desde, fecha_hasta)`
- **THEN** devuelve una lista de `{fecha: date, total: int}` agrupada por `DATE(fecha_hora)` en el rango indicado

#### Scenario: metrics_comunicaciones_por_docente agrupa por actor y estado
- **WHEN** se llama `metrics_comunicaciones_por_docente(tenant_id)` filtrando por acciones de tipo `COMUNICACION_*`
- **THEN** devuelve una lista de `{actor_id: UUID, estado_comunicacion: str, total: int}` agrupada por `actor_id` y el estado derivado del código de acción

#### Scenario: metrics_interacciones_por_docente_materia agrupa por actor, materia y accion
- **WHEN** se llama `metrics_interacciones_por_docente_materia(tenant_id)`
- **THEN** devuelve una lista de `{actor_id: UUID, materia_id: UUID | None, accion: str, total: int}` con COUNT(*) por grupo

#### Scenario: Métodos de lectura no alteran registros existentes
- **WHEN** se invoca cualquier método de lectura del repositorio
- **THEN** ningún registro de `audit_log` es modificado o eliminado (los triggers de inmutabilidad siguen activos)
