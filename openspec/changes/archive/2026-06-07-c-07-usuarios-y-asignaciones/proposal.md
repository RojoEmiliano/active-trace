## Why

Sin `Usuario` y `Asignacion`, ningún módulo downstream puede atribuir acciones a una persona, filtrar datos por rol ni respetar la vigencia de asignaciones docentes. Este change establece la identidad de usuario y el modelo de asignación rol↔contexto — el eje del RBAC y del seguimiento de equipos docentes.

## What Changes

- Nuevo modelo `Usuario` con PII cifrada en reposo: `email`, `dni`, `cuil`, `cbu`, `alias_cbu` via `EncryptedString` TypeDecorator (AES-256 GCM ya implementado en `security.py`). El par `(tenant_id, email)` es único — implementado con un hash HMAC determinístico columna `email_hash` para permitir lookups O(1) sobre datos cifrados (patrón ya existente en `security.py`).
- Nuevo modelo `Asignacion` (Usuario ↔ Rol ↔ contexto académico: `materia_id`, `carrera_id`, `cohorte_id`, `comisiones`). El campo `estado_vigencia` es una **propiedad Python derivada** (`desde <= hoy <= hasta`), no una columna almacenada.
- ABM de usuarios: `POST/GET/PATCH /api/v1/admin/usuarios` — protegido con `require_permission("usuarios:gestionar")` (solo ADMIN).
- CRUD de asignaciones: `POST/GET/PATCH/DELETE /api/v1/asignaciones` — protegido con `require_permission("equipos:asignar")` (ADMIN + COORDINADOR).
- Migración **006** (no 005 — ese número ya fue usado por `estructura_academica`).
- Seed de permisos en migración 006: `usuarios:gestionar` (ADMIN), `equipos:asignar` (ADMIN + COORDINADOR).

## Capabilities

### New Capabilities
- `usuarios-y-asignaciones`: Identidad de usuario con PII cifrada, ABM de usuarios y CRUD de asignaciones rol↔contexto con vigencia temporal.

### Modified Capabilities
- `rbac-authorization`: Se agregan dos nuevos permisos al catálogo — `usuarios:gestionar` y `equipos:asignar` — con sus seeds en la migración 006.

## Impact

- **Nuevos archivos**: `backend/app/models/usuario.py`, `backend/app/models/asignacion.py`, repos, services y routers correspondientes, `backend/alembic/versions/006_usuarios_y_asignaciones.py`.
- **`backend/app/models/__init__.py`**: se agregan exports de `Usuario`, `Asignacion`.
- **`backend/app/main.py`**: se registran los nuevos routers.
- **`openspec/specs/rbac-authorization/spec.md`**: delta para agregar `usuarios:gestionar` y `equipos:asignar`.
- **Dependencias de código**: todos los módulos downstream que referencien `Usuario` o `Asignacion` (C-08 en adelante) asumen que este change está completo.
