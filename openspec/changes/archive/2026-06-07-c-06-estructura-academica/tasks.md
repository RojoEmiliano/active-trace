## 1. Modelos SQLAlchemy

- [x] 1.1 Crear `backend/app/models/carrera.py` — modelo `Carrera` con TenantMixin, campos `codigo`, `nombre`, `estado` (enum Activa/Inactiva), índice único `(tenant_id, codigo)`
- [x] 1.2 Crear `backend/app/models/cohorte.py` — modelo `Cohorte` con TenantMixin, FK `carrera_id`, campos `nombre`, `anio`, `vig_desde`, `vig_hasta`, `estado`, índice único `(tenant_id, carrera_id, nombre)`
- [x] 1.3 Crear `backend/app/models/materia.py` — modelo `Materia` con TenantMixin, campos `codigo`, `nombre`, `estado`, índice único `(tenant_id, codigo)`
- [x] 1.4 Exportar los tres modelos en `backend/app/models/__init__.py`

## 2. Migración 005

- [x] 2.1 Crear `backend/alembic/versions/005_estructura_academica.py` — `down_revision` apunta a `004_audit_log`, crea tablas `carrera`, `cohorte`, `materia` con campos, FK, índices únicos
- [x] 2.2 Agregar seed de permiso `estructura:gestionar` (INSERT ON CONFLICT DO NOTHING) y asignarlo al rol ADMIN en todos los tenants existentes
- [x] 2.3 Implementar `downgrade()` — elimina tablas en orden inverso y revierte el seed

## 3. Schemas Pydantic

- [x] 3.1 Crear `backend/app/schemas/carrera.py` — `CarreraCreate`, `CarreraUpdate` (patch parcial), `CarreraRead` con `model_config = ConfigDict(extra='forbid')`
- [x] 3.2 Crear `backend/app/schemas/cohorte.py` — `CohorteCreate`, `CohorteUpdate`, `CohorteRead`
- [x] 3.3 Crear `backend/app/schemas/materia.py` — `MateriaCreate`, `MateriaUpdate`, `MateriaRead`

## 4. Repositories

- [x] 4.1 Crear `backend/app/repositories/carrera_repo.py` — `CarreraRepository` con métodos: `create`, `get_by_id`, `list` (filtro por estado), `update`, y verificación de unicidad `codigo` por tenant
- [x] 4.2 Crear `backend/app/repositories/cohorte_repo.py` — `CohorteRepository` con métodos: `create`, `get_by_id`, `list` (filtro por carrera/estado), `update`, verificación de unicidad `(carrera_id, nombre)` y validación de carrera activa
- [x] 4.3 Crear `backend/app/repositories/materia_repo.py` — `MateriaRepository` con métodos: `create`, `get_by_id`, `list` (filtro por estado), `update`, verificación de unicidad `codigo` por tenant

## 5. Servicios

- [x] 5.1 Crear `backend/app/services/carrera_service.py` — `CarreraService`: validar unicidad antes de crear/actualizar, llamar a `audit()` con código `CARRERA_CREAR`/`CARRERA_MODIFICAR`, retornar 409 en duplicado
- [x] 5.2 Crear `backend/app/services/cohorte_service.py` — `CohorteService`: validar carrera activa antes de crear, validar unicidad `(carrera_id, nombre)`, `audit()` con `COHORTE_CREAR`/`COHORTE_MODIFICAR`, 409/422 según caso
- [x] 5.3 Crear `backend/app/services/materia_service.py` — `MateriaService`: validar unicidad antes de crear/actualizar, `audit()` con `MATERIA_CREAR`/`MATERIA_MODIFICAR`, retornar 409 en duplicado

## 6. Routers

- [x] 6.1 Crear `backend/app/api/v1/routers/admin/__init__.py` si no existe
- [x] 6.2 Crear `backend/app/api/v1/routers/admin/carreras.py` — endpoints: `POST /`, `GET /`, `GET /{id}`, `PATCH /{id}`, todos con `require_permission("estructura:gestionar")`
- [x] 6.3 Crear `backend/app/api/v1/routers/admin/cohortes.py` — endpoints: `POST /`, `GET /` (con filtro `?carrera_id=`), `GET /{id}`, `PATCH /{id}`, todos con `require_permission("estructura:gestionar")`
- [x] 6.4 Crear `backend/app/api/v1/routers/admin/materias.py` — endpoints: `POST /`, `GET /`, `GET /{id}`, `PATCH /{id}`, todos con `require_permission("estructura:gestionar")`
- [x] 6.5 Registrar los tres routers en `backend/app/api/v1/router.py` bajo prefijos `/admin/carreras`, `/admin/cohortes`, `/admin/materias`

## 7. Tests — Modelos y Migración

- [x] 7.1 Crear `backend/tests/test_carrera_model.py` — validar campos requeridos, unicidad a nivel SQLAlchemy, soft delete
- [x] 7.2 Crear `backend/tests/test_cohorte_model.py` — validar FK carrera_id obligatoria, unicidad `(carrera_id, nombre)`, campos de vigencia
- [x] 7.3 Crear `backend/tests/test_materia_model.py` — validar campos requeridos, unicidad a nivel SQLAlchemy

## 8. Tests — Repositories y Servicios

- [x] 8.1 Crear `backend/tests/test_carrera_repo.py` — CRUD, unicidad por tenant (mismo código en distintos tenants es válido), lista filtrada por estado
- [x] 8.2 Crear `backend/tests/test_cohorte_repo.py` — CRUD, unicidad `(tenant, carrera, nombre)`, validación de carrera activa, mismo nombre en carreras distintas es válido
- [x] 8.3 Crear `backend/tests/test_materia_repo.py` — CRUD, unicidad por tenant, lista filtrada por estado
- [x] 8.4 Crear `backend/tests/test_carrera_service.py` — 409 en código duplicado, audit llamado, no lanza excepciones silenciosamente
- [x] 8.5 Crear `backend/tests/test_cohorte_service.py` — 422 en carrera inactiva, 409 en nombre duplicado, audit llamado
- [x] 8.6 Crear `backend/tests/test_materia_service.py` — 409 en código duplicado, audit llamado

## 9. Tests — Routers (E2E)

- [x] 9.1 Crear `backend/tests/test_carreras_router.py` — crear exitoso (201), código duplicado (409), sin permiso (403), aislamiento multi-tenant en listado
- [x] 9.2 Crear `backend/tests/test_cohortes_router.py` — crear exitoso (201), carrera inactiva (422), nombre duplicado en misma carrera (409), mismo nombre en carrera distinta (201), carrera inexistente (404), sin permiso (403)
- [x] 9.3 Crear `backend/tests/test_materias_router.py` — crear exitoso (201), código duplicado (409), desactivar (200), listar filtrado por estado, sin permiso (403), aislamiento multi-tenant

## 10. Verificación final

- [x] 10.1 Ejecutar `pytest backend/tests/ -v` — todos los tests nuevos en verde, sin regresiones en tests existentes (C-01 a C-05)
- [x] 10.2 Verificar cobertura: `pytest --cov=backend/app --cov-report=term-missing` — ≥80% líneas globales, ≥90% reglas de negocio de este change
- [x] 10.3 Confirmar que `alembic upgrade head` y `alembic downgrade -1` se ejecutan sin errores en un entorno limpio
