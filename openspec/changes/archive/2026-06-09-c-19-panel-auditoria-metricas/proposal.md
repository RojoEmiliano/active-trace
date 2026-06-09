## Why

El sistema ya registra toda acción significativa en `audit_log` (C-05), pero no existe ningún endpoint ni vista que exponga esa información. COORDINADOR y ADMIN carecen de herramientas para supervisar la actividad docente, detectar inactividad y auditar comunicaciones fallidas. Este change implementa la capa de lectura sobre `AuditLog` que convierte el log en un panel de supervisión operativo (Épica 9 — F9.1 + F9.2).

## What Changes

- **Nuevo endpoint** `GET /api/v1/auditoria/panel` — devuelve métricas agregadas de uso:
  - Acciones por día (serie temporal), filtrable por rango de fechas, materia y usuario.
  - Estado de comunicaciones por docente (Pendiente / Enviando / Enviado / Error / Cancelado).
  - Interacciones por docente × materia (conteo por tipo de acción).
  - Log de últimas N acciones (configurable, defecto 200).
- **Nuevo endpoint** `GET /api/v1/auditoria/log` — log completo con paginación y filtros: rango de fechas, materia, usuario, acción.
- **Guard de acceso** `auditoria:ver` (ADMIN: acceso global; COORDINADOR: solo registros donde `materia_id` pertenece a sus asignaciones activas — scope propio).
- **No se crean escrituras nuevas** — todo lee la tabla `audit_log` existente.
- **No hay cambios de schema** — el modelo `AuditLog` y la migración 004 no se modifican.

## Capabilities

### New Capabilities

- `panel-auditoria`: Panel de supervisión y métricas de uso sobre `AuditLog`. Incluye agregaciones temporales, estado de comunicaciones por docente, interacciones por docente × materia y log paginado de acciones recientes. Expone los endpoints `GET /api/v1/auditoria/panel` y `GET /api/v1/auditoria/log` protegidos por `auditoria:ver` con scope diferenciado por rol.

### Modified Capabilities

- `audit-log`: Se agregan nuevos requerimientos de lectura (queries de reporting y paginación) sobre la tabla existente. Los requerimientos de inmutabilidad y escritura no cambian. El spec existente solo cubre la capa de escritura — este change extiende el contrato con la capa de lectura.

## Impact

- **Backend**:
  - `backend/app/api/v1/auditoria/` — router nuevo con dos endpoints.
  - `backend/app/services/auditoria_service.py` — lógica de agregación y filtrado.
  - `backend/app/repositories/audit_repository.py` — extensión con métodos de lectura (actualmente solo tiene `create`).
  - `backend/app/schemas/auditoria.py` — Pydantic v2 DTOs con `extra='forbid'`.
  - Seed: permiso `auditoria:ver` en tabla `permisos` (migración o script de seed).
- **Dependencias**: C-05 (audit-log implementado, modelo existente), C-03 (RBAC — para validar `auditoria:ver`), C-07 (usuarios y asignaciones — para resolver scope propio del COORDINADOR).
- **Sin cambios de schema** — no se requiere migración de Alembic para este change.
