## Why

El sistema carece de soporte para la planificación y trazabilidad de encuentros sincrónicos (clases virtuales, reuniones) y el registro de guardias de atención. Los docentes deben gestionar esto fuera de la plataforma, perdiendo visibilidad de coordinación, incumpliendo la propiedad de auditoría completa del sistema y sin mecanismo para generar el contenido del aula virtual (bloque HTML) de forma automática.

## What Changes

- Se introducen tres nuevas entidades: `SlotEncuentro` (plantilla recurrente), `InstanciaEncuentro` (encuentro concreto) y `Guardia` (registro de guardia de atención).
- Se habilita la creación de encuentros recurrentes: al crear un `SlotEncuentro` con `cant_semanas > 0` el sistema genera automáticamente todas las `InstanciaEncuentro` del slot.
- Se habilita la creación de encuentros únicos (slot con `fecha_unica`, `cant_semanas = 0`).
- Se permite editar campos de una instancia de encuentro: `estado`, `meet_url`, `video_url`, `comentario`.
- Se expone un endpoint que genera el bloque HTML del calendario de encuentros listo para embeber en el aula virtual LMS.
- Se expone una vista de administración para que COORDINADOR/ADMIN supervisen todos los encuentros del tenant.
- TUTOR registra guardias propias; COORDINADOR/ADMIN consultan el registro global con exportación CSV.
- Se agrega migración Alembic: tablas `slot_encuentro`, `instancia_encuentro`, `guardia`.
- Nuevas rutas: `POST/GET /api/encuentros/slots`, `GET/PUT /api/encuentros/instancias/{id}`, `GET /api/encuentros/html`, `GET /api/encuentros/admin`, `POST/GET /api/guardias`, `GET /api/guardias/export`.

## Capabilities

### New Capabilities

- `encuentros`: Gestión de slots de encuentro recurrentes/únicos, instancias de encuentro derivadas, edición de estado/URLs/comentario, generación de bloque HTML para LMS, vista de administración global.
- `guardias`: Registro de guardias por tutor, consulta y exportación global para coordinación/admin.

### Modified Capabilities

_(ninguna — las capacidades existentes no cambian requisitos de especificación)_

## Impact

- **Nuevas tablas**: `slot_encuentro`, `instancia_encuentro`, `guardia` (con `tenant_id`, soft-delete, UUID, FK a `asignacion`, `materia`, `carrera`, `cohorte`).
- **Nuevos módulos Python**: `app/encuentros/`, `app/guardias/` (routers, services, repositories, models, schemas).
- **Migración Alembic**: `migrations/versions/0NN_slot_encuentro_instancia_encuentro_guardia.py`.
- **Permisos RBAC nuevos**: `encuentros:gestionar` (PROFESOR, COORDINADOR), `guardias:registrar` (TUTOR), `guardias:ver` (COORDINADOR, ADMIN).
- **Auditoría**: las acciones de creación de slots, edición de instancias y registro de guardias generan entradas en `AuditLog`.
- **Sin dependencias de servicios externos nuevos** — integración LMS es de sólo lectura; la generación HTML es local.
