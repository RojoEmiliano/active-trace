# Spec: estructura-academica

Introduced by change `c-06-estructura-academica` (C-06).

## Requirements

### Requirement: Gestión de Carreras
El sistema SHALL proveer un ABM de `Carrera` en `/api/v1/admin/carreras` protegido con `require_permission("estructura:gestionar")`. Cada carrera pertenece exclusivamente a un tenant (`tenant_id`). El par `(tenant_id, codigo)` SHALL ser único. Una carrera SHALL poder activarse y desactivarse; una carrera inactiva SHALL rechazar la creación de nuevas cohortes.

#### Scenario: Crear carrera exitosamente
- **WHEN** un ADMIN hace `POST /api/v1/admin/carreras` con `{ "codigo": "TUPAD", "nombre": "Tecnicatura Universitaria en Programación" }`
- **THEN** el sistema retorna HTTP 201 con la carrera creada en estado `Activa` y registra `CARRERA_CREAR` en `audit_log`

#### Scenario: Código duplicado en el mismo tenant retorna 409
- **WHEN** ya existe una carrera con `codigo = "TUPAD"` en el tenant
- **AND** un ADMIN intenta crear otra con el mismo código
- **THEN** el sistema retorna HTTP 409 con mensaje de error descriptivo

#### Scenario: Código duplicado en otro tenant es válido
- **WHEN** existe una carrera con `codigo = "TUPAD"` en el tenant A
- **AND** un ADMIN del tenant B crea una carrera con `codigo = "TUPAD"`
- **THEN** el sistema retorna HTTP 201 — la unicidad es por tenant

#### Scenario: Desactivar carrera
- **WHEN** un ADMIN hace `PATCH /api/v1/admin/carreras/{id}` con `{ "estado": "Inactiva" }`
- **THEN** el sistema retorna HTTP 200, la carrera queda `Inactiva` y registra `CARRERA_MODIFICAR` en `audit_log`

#### Scenario: Crear cohorte en carrera inactiva retorna 422
- **WHEN** una carrera tiene `estado = Inactiva`
- **AND** un ADMIN intenta crear una `Cohorte` con `carrera_id` apuntando a esa carrera
- **THEN** el sistema retorna HTTP 422 con error indicando que la carrera está inactiva

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `estructura:gestionar` hace cualquier request a `/api/v1/admin/carreras`
- **THEN** el sistema retorna HTTP 403

#### Scenario: Aislamiento multi-tenant en listado
- **WHEN** un ADMIN del tenant A hace `GET /api/v1/admin/carreras`
- **THEN** el sistema retorna solo las carreras del tenant A, nunca las de tenant B

---

### Requirement: Gestión de Cohortes
El sistema SHALL proveer un ABM de `Cohorte` en `/api/v1/admin/cohortes` protegido con `require_permission("estructura:gestionar")`. Cada cohorte pertenece a exactamente una `Carrera` (FK `carrera_id` obligatoria). El trío `(tenant_id, carrera_id, nombre)` SHALL ser único. El campo `vig_hasta` nullable representa vigencia abierta.

#### Scenario: Crear cohorte exitosamente
- **WHEN** un ADMIN hace `POST /api/v1/admin/cohortes` con `{ "carrera_id": "<uuid>", "nombre": "MAR-2026", "anio": 2026, "vig_desde": "2026-03-01" }`
- **THEN** el sistema retorna HTTP 201 con la cohorte en estado `Activa`, `vig_hasta = null` y registra `COHORTE_CREAR` en `audit_log`

#### Scenario: Nombre duplicado en la misma carrera retorna 409
- **WHEN** ya existe una cohorte `"MAR-2026"` para `carrera_id = X` en el tenant
- **AND** un ADMIN intenta crear otra con el mismo nombre y `carrera_id`
- **THEN** el sistema retorna HTTP 409

#### Scenario: Mismo nombre en carrera distinta es válido
- **WHEN** existe una cohorte `"MAR-2026"` para `carrera_id = A`
- **AND** un ADMIN crea una cohorte `"MAR-2026"` para `carrera_id = B`
- **THEN** el sistema retorna HTTP 201 — la unicidad incluye `carrera_id`

#### Scenario: Carrera no existente retorna 404
- **WHEN** un ADMIN crea una cohorte con `carrera_id` que no corresponde a ninguna carrera del tenant
- **THEN** el sistema retorna HTTP 404

---

### Requirement: Gestión de Materias
El sistema SHALL proveer un ABM de `Materia` en `/api/v1/admin/materias` protegido con `require_permission("estructura:gestionar")`. El catálogo de materias es único por tenant — el par `(tenant_id, codigo)` SHALL ser único. La materia representa la asignatura del plan académico; los nombres de aulas Moodle (ej.: "Programación – Python") son texto libre en otros módulos, no una entidad separada.

#### Scenario: Crear materia exitosamente
- **WHEN** un ADMIN hace `POST /api/v1/admin/materias` con `{ "codigo": "PROG_I", "nombre": "Programación I" }`
- **THEN** el sistema retorna HTTP 201 con la materia en estado `Activa` y registra `MATERIA_CREAR` en `audit_log`

#### Scenario: Código duplicado en el mismo tenant retorna 409
- **WHEN** ya existe una materia con `codigo = "PROG_I"` en el tenant
- **AND** un ADMIN intenta crear otra con el mismo código
- **THEN** el sistema retorna HTTP 409

#### Scenario: Código duplicado en otro tenant es válido
- **WHEN** existe `codigo = "PROG_I"` en tenant A
- **AND** un ADMIN del tenant B crea una materia con el mismo código
- **THEN** el sistema retorna HTTP 201

#### Scenario: Desactivar materia
- **WHEN** un ADMIN hace `PATCH /api/v1/admin/materias/{id}` con `{ "estado": "Inactiva" }`
- **THEN** el sistema retorna HTTP 200 y la materia queda `Inactiva`

#### Scenario: Listar materias activas
- **WHEN** un ADMIN hace `GET /api/v1/admin/materias?estado=Activa`
- **THEN** el sistema retorna solo materias en estado `Activa` del tenant del actor

---

### Requirement: Migración 005 crea tablas y permiso
La migración `005_estructura_academica.py` SHALL crear: (1) las tablas `carrera`, `cohorte` y `materia` con todos sus campos, índices únicos y FK, (2) el permiso `estructura:gestionar` en la tabla `permisos`. La migración SHALL ser idempotente (INSERT ON CONFLICT DO NOTHING para el seed del permiso).

#### Scenario: Migración aplicable sobre 004
- **WHEN** `alembic upgrade head` se ejecuta sobre una DB con las migraciones 001-004 aplicadas
- **THEN** las tres tablas, sus índices únicos y el permiso de seed son creados sin errores

#### Scenario: Rollback de migración
- **WHEN** `alembic downgrade -1` se ejecuta después de aplicar 005
- **THEN** las tres tablas y el permiso de seed son eliminados sin errores
