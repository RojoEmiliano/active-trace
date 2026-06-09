## Why

El flujo central del PROFESOR (importar → analizar → comunicar) está incompleto: C-11 expone quién está atrasado pero no hay forma de notificar a esos alumnos desde el sistema. C-12 cierra ese loop agregando la cola de emails con aprobación, completando el camino crítico `C-01 → … → C-12`.

## What Changes

- **Nuevo modelo `Comunicacion`** (E21): destinatario cifrado AES-256, `lote_id` para agrupar envíos masivos, máquina de estados RN-15 (Pendiente → Enviando → Enviado / Fallido / Cancelado).
- **Plantillas con variables de sustitución**: asunto y cuerpo con `{{nombre_alumno}}`, `{{materia}}`, `{{comision}}` resueltos por alumno en el momento del preview.
- **Preview obligatorio** (RN-16): el endpoint genera la previsualización por alumno antes de encolar; no existe despacho sin confirmación explícita.
- **Cola de envío masivo** (F3.2): endpoint `POST /api/v1/comunicaciones/` crea una `Comunicacion` por destinatario en estado `Pendiente`, agrupadas bajo un `lote_id`.
- **Aprobación por lote o individual** (F3.3 / RN-17): endpoint de aprobación requiere `comunicacion:aprobar`; transiciona de `Pendiente` → `Enviando` los mensajes aprobados, o `Pendiente` → `Cancelado` los rechazados.
- **Worker asíncrono** (`workers/comunicaciones_worker.py`): tarea periódica que consume mensajes en `Enviando`, despacha via SMTP/N8N y registra resultado (`Enviado` u `Error`). Reintento configurable.
- **Panel de seguimiento**: endpoint `GET /api/v1/comunicaciones/` con filtros por estado, lote, materia y rango de fechas.
- **Audit** `COMUNICACION_ENVIAR` en cada envío efectivo.
- **Migración Alembic**: tabla `comunicaciones` + ENUM `comunicacion_estado`.
- **Nuevos permisos semilla**: `comunicacion:enviar` y `comunicacion:aprobar`.

## Capabilities

### New Capabilities
- `comunicaciones`: cola de mensajes salientes a alumnos — modelo Comunicacion, preview por alumno, plantillas, máquina de estados RN-15, endpoints CRUD+aprobación, audit.
- `worker-despacho`: worker asíncrono que consume la cola en estado Enviando y cierra el ciclo Pendiente→Enviado/Fallido con reintentos.

### Modified Capabilities
<!-- Ninguna: C-11 no tiene spec de comunicaciones, este change la crea desde cero. -->

## Impact

- **Nuevo archivo**: `backend/app/models/comunicacion.py` (E21, AES-256 en destinatario).
- **Nuevo worker**: `backend/workers/comunicaciones_worker.py` (independiente del flujo principal, errores no rompen el servidor).
- **Nuevos repositorios y servicios**: `comunicacion_repo.py`, `comunicacion_service.py`.
- **Nuevo router**: `backend/app/api/v1/routers/comunicaciones.py` (`comunicacion:enviar`, `comunicacion:aprobar`).
- **Migración Alembic**: `0NN_comunicacion.py`.
- **Seeds RBAC**: permisos `comunicacion:enviar` (PROFESOR, COORDINADOR, ADMIN) y `comunicacion:aprobar` (COORDINADOR, ADMIN).
- **Dependencias externas**: SMTP o N8N para despacho efectivo; el worker usa la misma config que el resto del sistema.
- **Desbloquea**: `C-22 frontend-academico-docente` (GATE 10).
