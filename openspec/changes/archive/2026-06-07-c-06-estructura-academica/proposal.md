## Why

Las entidades raíz del dominio académico — `Carrera`, `Cohorte` y `Materia` — son el cimiento sobre el que se apoyan todos los módulos posteriores (usuarios, padrones, calificaciones, liquidaciones, encuentros). Sin ellas no existe el contexto académico que relaciona alumnos, docentes y trabajo.

## What Changes

- **Nuevo modelo `Carrera`**: programa académico del tenant. Atributos: `codigo` (único por tenant), `nombre`, `estado` (Activa/Inactiva). Una carrera inactiva no admite nuevas cohortes ni inscripciones.
- **Nuevo modelo `Cohorte`**: camada de estudiantes dentro de una carrera. Atributos: `carrera_id` (FK obligatoria), `nombre` (ej.: "MAR-2026"), `anio`, `vig_desde`, `vig_hasta`, `estado`. Unicidad `(tenant_id, carrera_id, nombre)`.
- **Nuevo modelo `Materia`**: catálogo académico único por tenant. Atributos: `codigo` (único por tenant, ej.: `PROG_I`), `nombre`, `estado`. Una materia puede pertenecer a varias carreras/cohortes vía Asignación (C-07).
- **ABM endpoints** (`/api/v1/admin/carreras`, `/api/v1/admin/cohortes`, `/api/v1/admin/materias`) protegidos con `estructura:gestionar` (ADMIN únicamente).
- **Nuevo permiso** `estructura:gestionar` en el catálogo RBAC, asignado al rol ADMIN en el seed.
- **Migración 005** (`carrera`, `cohorte`, `materia`): crea las tres tablas, índices, restricciones de unicidad y seed del permiso.
- **Soft delete** en los tres modelos: desactivación via `estado = Inactiva`, nunca hard delete.

## Capabilities

### New Capabilities
- `estructura-academica`: ciclo de vida completo de Carrera, Cohorte y Materia — ABM con aislamiento multi-tenant, reglas de estado, unicidad y auditoría.

### Modified Capabilities
- `rbac-authorization`: adición del permiso `estructura:gestionar` al catálogo global.

## Impact

- **Modelos nuevos**: `backend/app/models/carrera.py`, `cohorte.py`, `materia.py`
- **Repositories nuevos**: `backend/app/repositories/carrera_repo.py`, `cohorte_repo.py`, `materia_repo.py`
- **Schemas nuevos**: `backend/app/schemas/carrera.py`, `cohorte.py`, `materia.py`
- **Routers nuevos**: `backend/app/api/v1/routers/admin/carreras.py`, `cohortes.py`, `materias.py`
- **Migración nueva**: `backend/alembic/versions/005_estructura_academica.py`
- **Tests nuevos**: `backend/tests/test_carrera_*.py`, `test_cohorte_*.py`, `test_materia_*.py`
- **Sin cambios** en módulos anteriores (C-01 a C-05); los módulos posteriores (C-07+) referenciarán estas entidades como FK.
