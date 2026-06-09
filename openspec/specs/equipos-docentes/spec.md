# Spec: equipos-docentes

> Capacidad sincronizada desde `c-08-equipos-docentes` (2026-06-07).
> Gestión de equipos docentes sobre el modelo `Asignacion` existente.

## Requirements

### Requirement: Vista de mis asignaciones (docente autenticado)
El sistema SHALL proveer un endpoint `GET /api/v1/equipos/mis-asignaciones` que retorne las asignaciones del usuario autenticado en el tenant activo, incluyendo todos los campos de contexto académico (materia, carrera, cohorte, comisiones, rol, vigencia, estado_vigencia). No requiere permiso adicional más allá de la autenticación con JWT válido. Los resultados pueden ser filtrados por estado, materia, rol, carrera y cohorte mediante query params.

#### Scenario: Docente ve sus propias asignaciones
- **WHEN** un PROFESOR autenticado hace `GET /api/v1/equipos/mis-asignaciones`
- **THEN** el sistema retorna HTTP 200 con la lista de sus asignaciones (vigentes y vencidas) en el tenant del JWT, incluyendo `estado_vigencia` calculado

#### Scenario: Filtro por vigentes
- **WHEN** un PROFESOR hace `GET /api/v1/equipos/mis-asignaciones?vigentes_only=true`
- **THEN** el sistema retorna solo las asignaciones con `desde <= hoy AND (hasta IS NULL OR hasta >= hoy)`

#### Scenario: Usuario sin asignaciones retorna lista vacía
- **WHEN** un usuario autenticado sin ninguna asignación hace `GET /api/v1/equipos/mis-asignaciones`
- **THEN** el sistema retorna HTTP 200 con lista vacía

---

### Requirement: Listado y filtrado de asignaciones del equipo (gestión)
El sistema SHALL proveer `GET /api/v1/equipos` protegido con `require_permission("equipos:asignar")` que liste todas las asignaciones activas del tenant con soporte de filtros por `materia_id`, `carrera_id`, `cohorte_id`, `usuario_id`, `rol_id` y `vigentes_only`. Implementa la vista de gestión para COORDINADOR y ADMIN (F4.3).

#### Scenario: Listado sin filtros retorna todas las asignaciones del tenant
- **WHEN** un ADMIN hace `GET /api/v1/equipos`
- **THEN** el sistema retorna HTTP 200 con todas las asignaciones no soft-deleted del tenant

#### Scenario: Filtro por cohorte
- **WHEN** un COORDINADOR hace `GET /api/v1/equipos?cohorte_id=<uuid>`
- **THEN** el sistema retorna solo las asignaciones asociadas a esa cohorte

#### Scenario: Sin permiso retorna 403
- **WHEN** un PROFESOR (sin `equipos:asignar`) hace `GET /api/v1/equipos`
- **THEN** el sistema retorna HTTP 403

#### Scenario: Aislamiento multi-tenant
- **WHEN** un ADMIN del tenant A hace `GET /api/v1/equipos`
- **THEN** el sistema retorna solo asignaciones del tenant A, nunca del tenant B

---

### Requirement: Asignación masiva de docentes
El sistema SHALL proveer `POST /api/v1/equipos/masiva` que cree múltiples `Asignacion` en una transacción atómica. El body incluye: lista de `usuario_id[]` (1–50), `rol_id`, `materia_id`, `carrera_id`, `cohorte_id`, `comisiones[]`, `desde`, `hasta` (opcional), `responsable_id` (opcional). Si alguna creación falla, toda la operación se revierte. Requiere `equipos:asignar`. Genera una entrada de audit `EQUIPO_ASIGNACION_MASIVA` con la lista de `asignacion_id[]` creados.

#### Scenario: Asignación masiva exitosa crea N asignaciones en una transacción
- **WHEN** un COORDINADOR hace `POST /api/v1/equipos/masiva` con 3 usuario_ids válidos
- **THEN** el sistema retorna HTTP 201 con la lista de asignaciones creadas (3 objetos), registra `EQUIPO_ASIGNACION_MASIVA` en audit_log

#### Scenario: Si un usuario_id es inexistente, toda la operación revierte
- **WHEN** el body incluye 2 usuario_ids válidos y 1 inexistente
- **THEN** el sistema retorna HTTP 404, no se crea ninguna asignación

#### Scenario: Lista vacía de usuario_ids es rechazada
- **WHEN** el body contiene `usuario_ids: []`
- **THEN** el sistema retorna HTTP 422

#### Scenario: Más de 50 usuario_ids es rechazado
- **WHEN** el body contiene 51 o más usuario_ids
- **THEN** el sistema retorna HTTP 422

---

### Requirement: Clonar equipo entre períodos (cohortes)
El sistema SHALL proveer `POST /api/v1/equipos/clonar` que implemente RN-12: duplica todas las asignaciones vigentes de una tripleta `(materia_id, carrera_id, cohorte_id)` origen hacia una tripleta destino con nuevas fechas (`desde_nuevo`, `hasta_nuevo`). Los campos copiados son: `usuario_id`, `rol_id`, `comisiones`, `responsable_id`. El `tenant_id` del destino es el del usuario autenticado. Requiere `equipos:asignar`. Genera audit `EQUIPO_CLONAR`.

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

---

### Requirement: Modificar vigencia del equipo en bloque
El sistema SHALL proveer `PATCH /api/v1/equipos/vigencia` que actualice `desde` y/o `hasta` de todas las asignaciones no soft-deleted de una tripleta `(materia_id, carrera_id, cohorte_id)`. Requiere `equipos:asignar`. Genera audit `EQUIPO_VIGENCIA_MODIFICAR` con la cantidad de registros actualizados.

#### Scenario: Actualizar hasta de todas las asignaciones de un equipo
- **WHEN** un COORDINADOR hace `PATCH /api/v1/equipos/vigencia` con `materia_id`, `carrera_id`, `cohorte_id` y `hasta: "2026-12-31"`
- **THEN** el sistema actualiza `hasta` de todas las asignaciones de esa tripleta y retorna HTTP 200 con `{"actualizadas": N}`

#### Scenario: Si la tripleta no tiene asignaciones, retorna 0 actualizadas
- **WHEN** la tripleta no tiene asignaciones activas
- **THEN** el sistema retorna HTTP 200 con `{"actualizadas": 0}`

---

### Requirement: Exportar equipo a CSV
El sistema SHALL proveer `GET /api/v1/equipos/exportar` que retorne un archivo CSV descargable con las asignaciones de una tripleta `(materia_id, carrera_id, cohorte_id)` o, si no se especifican filtros, de todo el tenant. Las columnas son: `asignacion_id`, `usuario_email`, `usuario_nombre`, `usuario_apellidos`, `rol`, `materia`, `carrera`, `cohorte`, `comisiones`, `desde`, `hasta`, `estado_vigencia`. Requiere `equipos:asignar`.

#### Scenario: Export con filtro de cohorte retorna CSV
- **WHEN** un COORDINADOR hace `GET /api/v1/equipos/exportar?cohorte_id=<uuid>`
- **THEN** el sistema retorna HTTP 200 con `Content-Type: text/csv`, `Content-Disposition: attachment; filename="equipo-<cohorte_id>.csv"` y las filas correspondientes

#### Scenario: Sin filtros exporta todo el tenant
- **WHEN** el request no incluye filtros de contexto
- **THEN** el sistema retorna todas las asignaciones activas del tenant en formato CSV

#### Scenario: Sin permiso retorna 403
- **WHEN** un PROFESOR (sin `equipos:asignar`) hace `GET /api/v1/equipos/exportar`
- **THEN** el sistema retorna HTTP 403
