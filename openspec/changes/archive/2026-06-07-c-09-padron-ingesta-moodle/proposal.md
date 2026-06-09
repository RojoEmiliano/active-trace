## Why

El flujo central del producto — importar alumnos, detectar atrasos, comunicar — arranca con el padrón. Sin `VersionPadron` + `EntradaPadron` no existe base sobre la cual importar calificaciones (C-10) ni identificar atrasos (C-11). Este change habilita la ingesta del padrón vía xlsx/csv (fallback manual) e integración con Moodle Web Services, desbloqueando el camino crítico C-09 → C-10 → C-11 → C-12.

## What Changes

- Nuevos modelos ORM `VersionPadron` y `EntradaPadron` con versionado: una sola versión activa por `(materia_id, cohorte_id)`; activar una nueva desactiva la anterior sin borrarla.
- Migración Alembic `0005_version_padron_entrada_padron.py` con las tablas `version_padron` y `entrada_padron`.
- `integrations/moodle_ws.py`: cliente async para Moodle Web Services (get_enrolled_users, get_course_grades, get_course_activities). Errores de red o HTTP → `502`; retry configurable.
- Repositorios: `VersionPadronRepository`, `EntradaPadronRepository` (ambos tenant-scoped).
- `PadronService`: orquesta carga (xlsx/csv o Moodle), versionado, vaciado y activación.
- Endpoints `POST /api/v1/padron/cargar` (upload manual), `POST /api/v1/padron/sync-moodle` (sync on-demand), `POST /api/v1/padron/vaciar` (F1.5), `GET /api/v1/padron/versiones` (historial), `GET /api/v1/padron/preview` (vista previa antes de confirmar).
- Guard `padron:cargar` para carga/vaciado; `padron:ver` para consulta/historial.
- Audit `PADRON_CARGAR`, `PADRON_VACIAR`, `PADRON_SYNC_MOODLE`.

## Capabilities

### New Capabilities

- `padron-ingesta`: modelos VersionPadron + EntradaPadron, versionado activa/desactiva, import xlsx/csv, vaciado, historial de versiones, preview pre-confirmación, permiso `padron:cargar` / `padron:ver`
- `moodle-integration`: cliente `moodle_ws.py`, sync usuarios/actividades/calificaciones on-demand, manejo de errores → 502, configuración por tenant

### Modified Capabilities

_(ninguna — no cambian specs ya existentes)_

## Impact

- **Nuevos archivos**: `app/models/version_padron.py`, `app/models/entrada_padron.py`, `app/integrations/moodle_ws.py`, `app/repositories/version_padron_repo.py`, `app/repositories/entrada_padron_repo.py`, `app/services/padron_service.py`, `app/api/v1/routers/padron.py`, `alembic/versions/0005_version_padron_entrada_padron.py`
- **Modificados**: `app/models/__init__.py` (registra nuevos modelos), `app/main.py` (registra router)
- **Dependencias nuevas**: `openpyxl` (lectura xlsx), `httpx` (cliente Moodle WS async) — ya presente para tests
- **Datos sensibles**: `EntradaPadron.email` cifrado en reposo (AES-256, igual que `Usuario.email`)
- **DB**: 2 tablas nuevas (`version_padron`, `entrada_padron`), índices en `(tenant_id, materia_id, cohorte_id, activa)` y `(version_id, usuario_id)`
