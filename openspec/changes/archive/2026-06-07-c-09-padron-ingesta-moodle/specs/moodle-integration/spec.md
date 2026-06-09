## ADDED Requirements

### Requirement: Cliente Moodle Web Services (moodle_ws.py)
El sistema SHALL proveer un cliente async `MoodleWSClient` en `app/integrations/moodle_ws.py` capaz de llamar a los endpoints estándar de Moodle WS: `core_enrol_get_enrolled_users`, `gradereport_user_get_grade_items`. Timeout configurable (default 10s). Errores de red o HTTP non-2xx MUST lanzar `HTTPException(502)` con mensaje descriptivo. El cliente MUST reintentar 1 vez antes de propagar el error.

#### Scenario: Llamada exitosa retorna datos de Moodle
- **WHEN** `MoodleWSClient.get_enrolled_users(course_id)` es llamado y Moodle responde 200
- **THEN** el cliente retorna la lista de usuarios enrollados como objetos Python

#### Scenario: Moodle responde error de red → 502
- **WHEN** Moodle no es alcanzable (timeout o connection refused) tras el reintento
- **THEN** el cliente lanza `HTTPException(status_code=502, detail="Moodle WS no disponible")` en lugar de propagar la excepción de red

#### Scenario: Moodle responde HTTP 4xx/5xx → 502
- **WHEN** Moodle responde con un código de error HTTP (401, 403, 500, etc.)
- **THEN** el cliente lanza `HTTPException(502)` incluyendo el status code original en el detalle

---

### Requirement: Sync on-demand con Moodle
El sistema SHALL proveer `POST /api/v1/padron/sync-moodle` que dispare una sincronización de alumnos inscriptos del curso Moodle correspondiente a la `(materia_id, cohorte_id)` indicada, creando una nueva `VersionPadron` con las entradas resultantes. Requiere `padron:cargar`. Genera audit `PADRON_SYNC_MOODLE`.

#### Scenario: Sync exitosa crea VersionPadron nueva
- **WHEN** un COORDINADOR hace `POST /api/v1/padron/sync-moodle` con materia_id y cohorte_id
- **THEN** el sistema llama a Moodle WS, crea una nueva VersionPadron activa con los alumnos sincronizados, retorna HTTP 201 con la nueva versión y el conteo de entradas

#### Scenario: Moodle no disponible retorna 502
- **WHEN** el cliente Moodle WS falla tras el reintento
- **THEN** el sistema retorna HTTP 502 sin modificar el padrón existente

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `padron:cargar` intenta la sync
- **THEN** el sistema retorna HTTP 403
