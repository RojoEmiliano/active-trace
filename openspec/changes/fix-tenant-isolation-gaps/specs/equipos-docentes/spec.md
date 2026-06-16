## MODIFIED Requirements

### Requirement: Clonar equipo entre períodos (cohortes)
El sistema SHALL proveer `POST /api/v1/equipos/clonar` que implemente RN-12: duplica todas las asignaciones vigentes de una tripleta `(materia_id, carrera_id, cohorte_id)` origen hacia una tripleta destino con nuevas fechas (`desde_nuevo`, `hasta_nuevo`). Los campos copiados son: `usuario_id`, `rol_id`, `comisiones`, `responsable_id`. El `tenant_id` del destino es el del usuario autenticado. Requiere `equipos:asignar`. Genera audit `EQUIPO_CLONAR`. La validación de existencia de `materia_id`, `carrera_id` y `cohorte_id` SHALL realizarse usando los Repositories correspondientes (`MateriaRepository`, `CarreraRepository`, `CohorteRepository`) con scope automático de `tenant_id`, nunca mediante `session.get()` directo con check post-facto.

#### Scenario: Clonar equipo crea asignaciones en cohorte destino
- **WHEN** un COORDINADOR hace `POST /api/v1/equipos/clonar` con cohorte origen (3 asignaciones vigentes) y cohorte destino
- **THEN** el sistema retorna HTTP 201 con las 3 nuevas asignaciones creadas en la cohorte destino, y registra `EQUIPO_CLONAR` en audit_log

#### Scenario: Origen sin asignaciones vigentes retorna lista vacía
- **WHEN** la tripleta origen no tiene asignaciones vigentes
- **THEN** el sistema retorna HTTP 200 con lista vacía (no es un error)

#### Scenario: Cohorte destino inexistente retorna 404
- **WHEN** `cohorte_id_destino` no existe en el tenant
- **THEN** el sistema retorna HTTP 404

#### Scenario: Aislamiento: solo asignaciones del tenant del actor
- **WHEN** el actor pertenece al tenant A y especifica como origen una cohorte del tenant B
- **THEN** el sistema no encuentra asignaciones en origen (cross-tenant invisible), retorna lista vacía sin error

#### Scenario: Validación de contexto usa repositories con scope de tenant
- **WHEN** `equipo_service._validar_contexto_existe()` es invocada con `materia_id`, `carrera_id` y `cohorte_id`
- **THEN** cada entidad es buscada mediante su Repository con `tenant_id` del actor; si alguna pertenece a otro tenant, el Repository retorna `None` y el servicio levanta HTTP 404 — nunca usa `session.get()` directo ni verifica `mat.tenant_id` en Python post-fetch
