## Why

Durante la revisión profesional (post-review C-32 a C-41) se detectaron 4 violaciones al aislamiento multi-tenant en el backend: dos de severidad ALTA y dos de severidad MEDIA. Estas brechas permiten que un request de un tenant acceda a datos de otro tenant, violando la propiedad de seguridad fundamental del sistema. Deben corregirse antes de continuar construyendo funcionalidad sobre una base insegura.

## What Changes

- **`factura_service.py:68`** (ALTO): Reemplazar `session.get(Usuario, data.usuario_id)` — que carga por PK global sin scope de tenant — por `UsuarioRepository(session, tenant_id).get_by_id(data.usuario_id)`.
- **`rol_repo.py:107,151`** (ALTO): Eliminar `session.delete()` sobre `RolPermiso` y `UsuarioRol` (hard delete). Agregar columna `deleted_at` a ambas entidades, migración Alembic, y reemplazar por soft delete. Esto restaura la propiedad audit append-only.
- **`equipo_service.py:294-302`** (MEDIO): Reemplazar accesos directos `session.get(Materia, materia_id)` con check post-facto de `tenant_id` en Python por uso de `MateriaRepository`, `CarreraRepository` y `CohorteRepository` que aplican scope automático.
- **`auth_service.py:398`** (MEDIO): Agregar filtro `UsuarioRol.tenant_id == usuario.tenant_id` al query de `get_me_profile()` que actualmente lee roles sin restricción de tenant.

## Capabilities

### New Capabilities

- `tenant-isolation`: Corrección de brechas de aislamiento multi-tenant en services y repositories; incluye soft delete en `RolPermiso`/`UsuarioRol` y scope automático de tenant en todos los accesos a DB.

### Modified Capabilities

- `rbac-authorization`: El comportamiento de remoción de permisos y roles cambia de hard delete a soft delete; el query de `get_me_profile()` agrega filtro de tenant.
- `usuarios-y-asignaciones`: El acceso a `Usuario` desde `factura_service` se redirige vía repository con scope de tenant.
- `equipos-docentes`: Los lookups de `Materia`, `Carrera` y `Cohorte` en `equipo_service` pasan a usar repositories con scope automático.

## Impact

**Archivos modificados:**
- `backend/app/services/factura_service.py` — línea 68
- `backend/app/repositories/rol_repo.py` — líneas 107 y 151
- `backend/app/services/equipo_service.py` — líneas 294-302
- `backend/app/services/auth_service.py` — línea 398

**Modelos afectados:**
- `RolPermiso` — nueva columna `deleted_at` (nullable timestamp)
- `UsuarioRol` — nueva columna `deleted_at` (nullable timestamp)

**Migraciones:**
- 1 migración Alembic: agrega `deleted_at` a `rol_permiso` y `usuario_rol`

**APIs / contratos externos:** Sin cambios en endpoints ni en schemas Pydantic de respuesta. Los cambios son internos a la capa de persistencia y servicio.

**Tests:** Nuevos tests unitarios/de integración para cada fix (4 suites de tests).

**Governance: CRÍTICO** — afecta aislamiento multi-tenant. Requiere aprobación explícita antes de implementar.
