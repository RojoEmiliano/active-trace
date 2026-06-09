## Why

C-03 entrega autenticación pero ningún endpoint puede todavía controlar *qué* puede hacer el usuario autenticado. C-04 introduce el modelo RBAC con permisos finos (`modulo:accion`) que todos los changes posteriores (C-05 audit, C-06 estructura académica, etc.) necesitan para declarar sus propias restricciones de acceso.

## What Changes

- Tablas nuevas: `Rol`, `Permiso` (`modulo:accion`), `RolPermiso` — catálogo administrable por tenant, sin valores hardcodeados en código.
- Seed de la matriz base: 7 roles del dominio (ALUMNO, TUTOR, PROFESOR, COORDINADOR, NEXO, ADMIN, FINANZAS) con sus permisos iniciales derivados de `knowledge-base/03_actores_y_roles.md §3.3`.
- Resolución de permisos efectivos server-side por request: unión de todos los roles del usuario, acotada por `tenant_id` y vigencia de asignaciones.
- FastAPI Dependency `require_permission("modulo:accion")`: declara el permiso en cada endpoint; fail-closed (sin permiso explícito → 403, nunca 401).
- Migración Alembic `003_rbac.py`: crea las tablas e inserta el seed de la matriz base.
- Tests: usuario sin permiso → 403, unión de roles, distinción `(propio)` vs global, catálogo administrable vía API.

## Capabilities

### New Capabilities

- `rbac-catalog`: Catálogo administrable de roles y permisos — tablas `Rol`, `Permiso`, `RolPermiso`, seed de la matriz base, migración 003.
- `rbac-authorization`: Resolución de permisos efectivos server-side y guard `require_permission("modulo:accion")` como FastAPI Dependency; comportamiento fail-closed.

### Modified Capabilities

<!-- No hay specs existentes aún — openspec/specs/ todavía no existe en esta fase del proyecto -->

## Impact

- **Backend — nuevos archivos**: `models/rol.py`, `models/permiso.py`, `repositories/rol_repo.py`, `repositories/permiso_repo.py`, `services/rbac_service.py`, `core/permissions.py` (guard + resolución), `api/v1/routers/rbac.py` (catálogo CRUD para ADMIN), `alembic/versions/003_rbac.py`.
- **Backend — modificados**: `core/dependencies.py` (expone `require_permission`), `main.py` (registra router RBAC), `models/__init__.py`.
- **Tests nuevos**: `tests/test_rbac_catalog.py`, `tests/test_rbac_guard.py`, `tests/test_rbac_resolution.py`.
- **Sin impacto en frontend** en este change (C-21 es quien consume el modelo de permisos desde el cliente).
- **Dependencias técnicas**: `pyotp` no requerida; `python-jose` / `argon2-cffi` ya presentes desde C-03.
