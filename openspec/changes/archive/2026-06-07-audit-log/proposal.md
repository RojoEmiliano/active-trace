## Why

activia-trace se llama *trace* porque **todo audita**. Sin la capa de auditoría, ninguna acción del sistema tiene trazabilidad: no se puede saber quién importó calificaciones, quién cerró una liquidación ni quién operó bajo impersonación. C-05 implementa esa infraestructura de base — el `AuditLog` append-only y el mecanismo de impersonación — sobre la cual todos los módulos posteriores registrarán sus acciones.

## What Changes

- Tabla `audit_log` — registro inmutable E-AUD: actor, usuario impersonado, materia, acción (código estandarizado), detalle JSON, filas afectadas, IP, user-agent, timestamp.
- **Append-only a dos niveles**: sin `update`/`delete` en repositorio ni endpoints; trigger PostgreSQL que bloquea operaciones de mutación directo en la tabla.
- Helper `audit()` como función callable (no decorator) usable desde cualquier Service para registrar acciones con código estandarizado (`CALIFICACIONES_IMPORTAR`, `PADRON_CARGAR`, etc.).
- **Impersonación**: endpoint `POST /auth/impersonar/{target_id}` requiere permiso `impersonacion:usar`; devuelve access token con claim `impersonated_id`. `get_current_user` extrae el contexto de impersonación y lo expone como `ImpersonationContext`. Todo audit log bajo impersonación registra `actor_id` = usuario real, `impersonado_id` = usuario impersonado.
- `POST /auth/impersonar/finalizar` — devuelve token normal sin `impersonated_id`, registra `IMPERSONACION_FINALIZAR`.
- Migración `004_audit_log.py` (C-04 ya consumió 003).
- Tests: append-only enforcement (DB y app), atribución bajo impersonación, helper registra acción con todos los campos.

## Capabilities

### New Capabilities

- `audit-log`: Modelo `AuditLog` append-only, helper `audit()`, migración 004, enforcement a nivel DB (trigger) y app (sin métodos de mutación en repo).
- `impersonacion`: Endpoints `POST /auth/impersonar/{target_id}` y `/finalizar`; claim `impersonated_id` en JWT; `ImpersonationContext` en `get_current_user`; códigos `IMPERSONACION_INICIAR` / `IMPERSONACION_FINALIZAR` en audit log.

### Modified Capabilities

- `rbac-authorization`: se agrega el permiso `impersonacion:usar` al catálogo y se asigna al rol ADMIN en el seed. La resolución de permisos no cambia — solo se añade un nuevo string al catálogo existente.

## Impact

- **Nuevos archivos**: `backend/app/models/audit_log.py`, `backend/app/repositories/audit_repo.py`, `backend/app/services/audit_service.py`, `backend/app/core/audit.py` (helper), `backend/alembic/versions/20260606_XXXX_004_audit_log.py`.
- **Modificados**: `backend/app/core/dependencies.py` — `get_current_user` expone `ImpersonationContext`; `backend/app/api/v1/routers/auth.py` — dos endpoints nuevos de impersonación; `backend/app/models/__init__.py` — registrar `AuditLog`.
- **Sin breaking changes** en las API existentes. Los endpoints de auth actuales no cambian de firma.
- **Dependencia de C-04**: requiere el guard `require_permission("impersonacion:usar")`.
