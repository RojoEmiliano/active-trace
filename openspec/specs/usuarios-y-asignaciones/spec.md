# Spec: usuarios-y-asignaciones

Introduced by change `usuarios-y-asignaciones` (C-07).

## Requirements

### Requirement: Extensión del modelo Usuario con campos de identidad
El sistema SHALL extender la entidad `Usuario` (existente desde C-03) con los campos de identidad y perfil del dominio. Los campos PII (`dni`, `cuil`, `cbu`, `alias_cbu`) SHALL almacenarse cifrados con AES-256 GCM (`EncryptedString`). El campo `estado` SHALL controlar si el usuario puede autenticarse (`Activo`) o está inhabilitado (`Inactivo`). Los campos de identidad son opcionales en la DB (nullable) para compatibilidad con cuentas técnicas existentes.

#### Scenario: Crear usuario con todos los campos de identidad
- **WHEN** un ADMIN hace `POST /api/v1/admin/usuarios` con nombre, apellidos, email, dni, cuil, legajo y facturador
- **THEN** el sistema retorna HTTP 201 con el usuario creado en estado `Activo`, los campos PII son retornados en plaintext por la API (desencriptados) y registra `USUARIO_CREAR` en `audit_log`

#### Scenario: Email duplicado en el mismo tenant retorna 409
- **WHEN** ya existe un usuario con el mismo email en el tenant
- **AND** un ADMIN intenta crear otro usuario con ese email
- **THEN** el sistema retorna HTTP 409

#### Scenario: Email duplicado en otro tenant es válido
- **WHEN** existe un usuario con `email = "x@example.com"` en el tenant A
- **AND** un ADMIN del tenant B crea un usuario con el mismo email
- **THEN** el sistema retorna HTTP 201 — la unicidad es por tenant

#### Scenario: Desactivar usuario
- **WHEN** un ADMIN hace `PATCH /api/v1/admin/usuarios/{id}` con `{ "estado": "Inactivo" }`
- **THEN** el sistema retorna HTTP 200, el usuario queda `Inactivo` y registra `USUARIO_MODIFICAR` en `audit_log`

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `usuarios:gestionar` hace cualquier request a `/api/v1/admin/usuarios`
- **THEN** el sistema retorna HTTP 403

#### Scenario: Aislamiento multi-tenant en listado
- **WHEN** un ADMIN del tenant A hace `GET /api/v1/admin/usuarios`
- **THEN** el sistema retorna solo los usuarios del tenant A

#### Scenario: PII no expuesta en logs ni respuestas intermedias
- **WHEN** se crea o modifica un usuario con campos PII
- **THEN** los valores de `dni`, `cuil`, `cbu`, `alias_cbu` no aparecen en texto plano en ningún log de aplicación ni en el campo `detalle` del audit_log

---

### Requirement: Gestión de Asignaciones rol↔contexto con vigencia temporal
El sistema SHALL proveer un CRUD de `Asignacion` en `/api/v1/asignaciones` protegido con `require_permission("equipos:asignar")`. Cada asignación vincula un `usuario_id` con un `rol_id` dentro de un contexto académico (materia, carrera, cohorte, comisiones). Las asignaciones tienen vigencia temporal (`desde` obligatorio, `hasta` nullable = abierta). Una asignación vencida SHALL conservarse en el histórico pero no otorgar permisos efectivos.

#### Scenario: Crear asignación exitosamente
- **WHEN** un ADMIN o COORDINADOR hace `POST /api/v1/asignaciones` con `usuario_id`, `rol_id`, `materia_id` y `desde`
- **THEN** el sistema retorna HTTP 201 con la asignación creada y `estado_vigencia = "Vigente"`, registra `ASIGNACION_CREAR` en `audit_log`

#### Scenario: `estado_vigencia` es Vencida cuando `hasta < hoy`
- **WHEN** una asignación tiene `hasta = 2025-01-01` y la fecha actual es posterior
- **THEN** la respuesta de la API incluye `estado_vigencia = "Vencida"` para esa asignación

#### Scenario: `estado_vigencia` es Vigente cuando `hasta` es null
- **WHEN** una asignación tiene `hasta = null`
- **THEN** la respuesta incluye `estado_vigencia = "Vigente"` independientemente de la fecha

#### Scenario: Asignación vencida no otorga permisos al usuario
- **WHEN** un usuario tiene solo asignaciones con `hasta < hoy` para el rol PROFESOR
- **AND** el usuario hace un request a un endpoint protegido con `require_permission("calificaciones:importar")`
- **THEN** el sistema retorna HTTP 403

#### Scenario: Asignación vigente sí otorga permisos
- **WHEN** un usuario tiene una asignación vigente (`desde <= hoy <= hasta`) para el rol PROFESOR
- **AND** el usuario hace un request a un endpoint con `require_permission("calificaciones:importar")`
- **THEN** el sistema procesa el request normalmente

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `equipos:asignar` hace `POST /api/v1/asignaciones`
- **THEN** el sistema retorna HTTP 403

#### Scenario: Aislamiento multi-tenant en listado de asignaciones
- **WHEN** un ADMIN del tenant A hace `GET /api/v1/asignaciones`
- **THEN** el sistema retorna solo asignaciones del tenant A

---

### Requirement: Migración 006 extiende usuarios y crea asignaciones
La migración `006_usuarios_y_asignaciones.py` SHALL: (1) agregar columnas de identidad y PII a la tabla `usuarios` existente, (2) crear la tabla `asignaciones` con todos sus campos, FKs e índices, (3) re-seedear las asignaciones ADMIN existentes desde `usuario_roles` (preservando acceso), (4) insertar los permisos `usuarios:gestionar` y `equipos:asignar` idempotentemente.

#### Scenario: Migración aplicable sobre 005
- **WHEN** `alembic upgrade head` se ejecuta sobre una DB con las migraciones 001-005 aplicadas
- **THEN** las columnas nuevas en `usuarios`, la tabla `asignaciones`, los permisos y las asignaciones re-seeded son creados sin errores

#### Scenario: Rollback de migración
- **WHEN** `alembic downgrade -1` se ejecuta después de aplicar 006
- **THEN** las columnas agregadas, la tabla `asignaciones` y los permisos seeded son eliminados sin errores y los usuarios ADMIN siguen teniendo acceso (via `usuario_roles` que permanece intacta)
