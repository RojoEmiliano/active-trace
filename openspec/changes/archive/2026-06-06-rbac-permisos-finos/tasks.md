## 1. Modelos SQLAlchemy

- [x] 1.1 Crear `backend/app/models/permiso.py` — modelo `Permiso` (id UUID PK, nombre único `modulo:accion`, descripcion opcional, timestamps, sin tenant_id — catálogo global)
- [x] 1.2 Crear `backend/app/models/rol.py` — modelo `Rol` (id UUID PK, tenant_id FK, nombre único por tenant, descripcion, timestamps, soft-delete) + tabla asociativa `RolPermiso` (rol_id FK, permiso_id FK, PK compuesta)
- [x] 1.3 Registrar `Permiso`, `Rol`, `RolPermiso` en `backend/app/models/__init__.py`

## 2. Migración Alembic 003

- [x] 2.1 Crear `backend/alembic/versions/20260606_XXXX_003_rbac.py` con `upgrade()` que crea tablas `permiso`, `rol`, `rol_permiso` con índices apropiados (índice compuesto en `rol_permiso(rol_id, permiso_id)`, índice en `rol(tenant_id, nombre)`)
- [x] 2.2 Agregar seed idempotente en `upgrade()`: insertar catálogo completo de `Permiso` (todos los strings `modulo:accion` de la matriz §3.3) con `INSERT ... ON CONFLICT DO NOTHING`
- [x] 2.3 Agregar seed de roles base: para cada tenant existente, insertar los 7 roles del dominio (ALUMNO, TUTOR, PROFESOR, COORDINADOR, NEXO, ADMIN, FINANZAS) con `INSERT ... ON CONFLICT DO NOTHING`
- [x] 2.4 Agregar seed de `RolPermiso`: insertar la matriz base de `03_actores_y_roles.md §3.3` para cada rol/tenant seeded, con `INSERT ... ON CONFLICT DO NOTHING`
- [x] 2.5 Implementar `downgrade()` que elimina las tablas en orden inverso
- [x] 2.6 Verificar que `alembic upgrade head` completa sin errores y `alembic downgrade -1` revierte limpiamente

## 3. Repositories

- [x] 3.1 Crear `backend/app/repositories/permiso_repo.py` — `PermisoRepository` con `get_all()`, `get_by_id()`, `get_by_nombre()`; hereda de `BaseRepository`; sin scope de tenant (catálogo global)
- [x] 3.2 Crear `backend/app/repositories/rol_repo.py` — `RolRepository` con `get_all(tenant_id)`, `get_by_id(tenant_id, rol_id)`, `get_by_nombre(tenant_id, nombre)`, `create()`, `soft_delete()`; scope de tenant siempre activo
- [x] 3.3 Agregar a `RolRepository`: `add_permiso(rol_id, permiso_id)`, `remove_permiso(rol_id, permiso_id)`, `get_permisos(rol_id)`
- [x] 3.4 Agregar a `RolRepository`: `get_permisos_efectivos(usuario_id, tenant_id)` — query que une `Asignacion` (vigentes: `desde <= now <= hasta`) → `Rol` → `RolPermiso` → `Permiso`, retorna `set[str]` de nombres de permiso

## 4. Servicio RBAC

- [x] 4.1 Crear `backend/app/services/rbac_service.py` — `RBACService` con:
  - `get_permisos_efectivos(usuario_id, tenant_id, db) -> set[str]`
  - `tiene_permiso(usuario_id, tenant_id, permiso: str, db) -> bool`
  - `list_roles(tenant_id, db)`, `create_rol(tenant_id, data, db)`, `delete_rol(tenant_id, rol_id, db)`
  - `list_permisos(db)`, `add_permiso_a_rol(tenant_id, rol_id, permiso_id, db)`, `remove_permiso_de_rol(tenant_id, rol_id, permiso_id, db)`

## 5. Guard `require_permission`

- [x] 5.1 Crear `backend/app/core/permissions.py` — función `require_permission(permiso: str)` que retorna una FastAPI Dependency:
  - Inyecta `current_user = Depends(get_current_user)` y `db = Depends(get_db)`
  - Llama a `rbac_service.tiene_permiso(current_user.id, current_user.tenant_id, permiso, db)`
  - Si False → `raise HTTPException(status_code=403, detail="Permiso insuficiente")`
  - Si True → retorna `None` (la firma del endpoint usa `_: None = Depends(require_permission(...))`
- [x] 5.2 Exportar `require_permission` desde `backend/app/core/dependencies.py` para uso uniforme en todos los routers

## 6. Schemas Pydantic

- [x] 6.1 Crear `backend/app/schemas/rbac.py` con schemas:
  - `PermisoOut(id, nombre, descripcion)`
  - `RolCreate(nombre, descripcion?)` — con `extra='forbid'`
  - `RolOut(id, nombre, descripcion, permisos: list[PermisoOut])`
  - `RolPermisoAssign(permiso_id: UUID)` — con `extra='forbid'`

## 7. Router RBAC

- [x] 7.1 Crear `backend/app/api/v1/routers/rbac.py` con endpoints:
  - `GET /rbac/permisos` — lista catálogo global; requiere `rbac:admin`
  - `GET /rbac/roles` — lista roles del tenant; requiere `rbac:admin`
  - `POST /rbac/roles` — crea rol en tenant; requiere `rbac:admin`
  - `DELETE /rbac/roles/{rol_id}` — soft-delete; requiere `rbac:admin`
  - `POST /rbac/roles/{rol_id}/permisos` — asigna permiso a rol; requiere `rbac:admin`
  - `DELETE /rbac/roles/{rol_id}/permisos/{permiso_id}` — desasigna; requiere `rbac:admin`
- [x] 7.2 Registrar el router RBAC en `backend/app/main.py` bajo el prefijo `/api/v1`
- [x] 7.3 Agregar `rbac:admin` al catálogo de permisos seed (si no está incluido en 2.2) y asignarlo al rol ADMIN

## 8. Tests — Repositorios y Servicio RBAC (TDD)

- [x] 8.1 Crear `backend/tests/test_rbac_repositories.py`:
  - Test: `PermisoRepository.get_all()` retorna el catálogo seeded
  - Test: `RolRepository.get_all(tenant_id)` retorna solo roles del tenant
  - Test: `RolRepository.get_by_nombre` con nombre inexistente → `None`
  - Test: `RolRepository.get_permisos_efectivos` para usuario sin asignaciones vigentes → `set()` vacío
  - Test: `RolRepository.get_permisos_efectivos` para usuario con 2 roles vigentes → unión de permisos
  - Test: asignación vencida (`hasta < now`) no contribuye a permisos efectivos
  - Test: asignación futura (`desde > now`) no contribuye a permisos efectivos
- [x] 8.2 Crear `backend/tests/test_rbac_service.py`:
  - Test: `RBACService.tiene_permiso` → True cuando el usuario tiene el permiso
  - Test: `RBACService.tiene_permiso` → False cuando el usuario no tiene el permiso
  - Test: `RBACService.create_rol` → duplicado en tenant → lanza excepción 409
  - Test: `RBACService.add_permiso_a_rol` → permiso inexistente → lanza excepción 422
  - Test: tenant isolation — rol de tenant A no es visible en tenant B

## 9. Tests — Guard `require_permission` (TDD)

- [x] 9.1 Crear `backend/tests/test_rbac_guard.py`:
  - Test: endpoint con `require_permission("X")` → usuario con permiso X → HTTP 200
  - Test: endpoint con `require_permission("X")` → usuario sin permiso X → HTTP 403 (no 401)
  - Test: endpoint con `require_permission("X")` → token inválido → HTTP 401 (de `get_current_user`)
  - Test: endpoint con `require_permission("X")` → usuario con múltiples roles uno de los cuales tiene X → HTTP 200 (unión)
  - Test: usuario con asignación vencida para rol con permiso X → HTTP 403

## 10. Tests — Router RBAC (TDD)

- [x] 10.1 Crear `backend/tests/test_rbac_router.py`:
  - Test: `GET /api/v1/rbac/permisos` con ADMIN → HTTP 200 + lista
  - Test: `GET /api/v1/rbac/permisos` sin `rbac:admin` → HTTP 403
  - Test: `POST /api/v1/rbac/roles` con ADMIN → HTTP 201 + rol creado
  - Test: `POST /api/v1/rbac/roles` con nombre duplicado → HTTP 409
  - Test: `POST /api/v1/rbac/roles` sin `rbac:admin` → HTTP 403
  - Test: `DELETE /api/v1/rbac/roles/{rol_id}` con ADMIN → HTTP 204
  - Test: `POST /api/v1/rbac/roles/{rol_id}/permisos` con permiso válido → HTTP 201
  - Test: `POST /api/v1/rbac/roles/{rol_id}/permisos` con permiso inexistente → HTTP 422
  - Test: tenant A no puede ver ni modificar roles de tenant B

## 11. Tests E2E — Flujo completo RBAC

- [x] 11.1 Crear `backend/tests/test_rbac_e2e.py`:
  - Test: usuario ALUMNO no puede acceder a endpoint de `calificaciones:importar` → HTTP 403
  - Test: usuario PROFESOR puede acceder a endpoint de `calificaciones:importar` → HTTP 200
  - Test: usuario con dos roles (PROFESOR + COORDINADOR) tiene la unión de permisos de ambos
  - Test: ADMIN puede crear un rol custom, asignarle permisos, y un usuario con ese rol puede ejercerlos
  - Test: desasignar permiso de rol → el usuario deja de tener el permiso en el siguiente request
  - Test: `(propio)` semantics — guard pasa con el permiso base; el Service devuelve solo los datos del propio usuario

## 12. Verificación de cobertura y LOC

- [x] 12.1 Ejecutar `pytest backend/tests/ -v --cov=backend/app --cov-report=term-missing` y verificar ≥80% líneas, ≥90% reglas de negocio (tests 8-11)
- [x] 12.2 Verificar que ningún archivo backend supera 500 LOC (`wc -l` sobre los archivos nuevos)
- [x] 12.3 Verificar que `rbac_service.py` no accede directamente a la DB (solo vía repositories)
- [x] 12.4 Verificar que el router `rbac.py` no contiene lógica de negocio (solo orquesta Service + respuestas)
