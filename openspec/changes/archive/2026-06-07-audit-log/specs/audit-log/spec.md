# Spec: audit-log

Introduced by change `audit-log` (C-05).

## ADDED Requirements

### Requirement: Tabla AuditLog append-only
El sistema SHALL mantener una tabla `audit_log` de inserción exclusiva que registre toda acción significativa. La tabla no tendrá métodos de actualización ni eliminación en ninguna capa del sistema. El enforcement de inmutabilidad SHALL aplicarse a dos niveles: capa aplicación (repositorio sin métodos `update`/`delete`) y capa base de datos (trigger PostgreSQL que lanza excepción en `UPDATE` o `DELETE`).

#### Scenario: Registro creado por helper
- **WHEN** el helper `audit()` es invocado con actor, tenant, acción y detalle
- **THEN** se inserta una fila en `audit_log` con todos los campos informados, timestamp UTC generado por el servidor, e `id` UUID autogenerado

#### Scenario: Actualización bloqueada en DB
- **WHEN** se ejecuta un `UPDATE` directo sobre la tabla `audit_log` en PostgreSQL
- **THEN** el trigger `tg_audit_log_no_update` lanza `EXCEPTION 'audit_log is immutable'` y la operación falla

#### Scenario: Eliminación bloqueada en DB
- **WHEN** se ejecuta un `DELETE` directo sobre la tabla `audit_log` en PostgreSQL
- **THEN** el trigger `tg_audit_log_no_delete` lanza `EXCEPTION 'audit_log is immutable'` y la operación falla

#### Scenario: Repositorio solo expone `create`
- **WHEN** un servicio intenta invocar un método de mutación sobre `AuditRepository`
- **THEN** el método no existe — el repositorio no lo expone

### Requirement: Esquema de campos de AuditLog
La tabla `audit_log` SHALL almacenar los siguientes campos. Todos los campos excepto los opcionales marcados son NOT NULL.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | UUID | PK autogenerado |
| `tenant_id` | UUID FK | Tenant al que pertenece la acción |
| `actor_id` | UUID FK | Usuario que ejecutó la acción (siempre el usuario real) |
| `impersonado_id` | UUID FK? | Usuario impersonado (NULL si no hay impersonación) |
| `materia_id` | UUID FK? | Materia asociada (NULL si no aplica) |
| `accion` | VARCHAR(100) | Código de acción estandarizado (ver catálogo) |
| `detalle` | JSONB? | Información adicional estructurada de la acción |
| `filas_afectadas` | INTEGER | Cantidad de filas afectadas (0 si no aplica) |
| `ip` | VARCHAR(45)? | Dirección IP del request (IPv4 o IPv6) |
| `user_agent` | TEXT? | User-Agent del request |
| `fecha_hora` | TIMESTAMPTZ | Timestamp UTC del momento de la acción (server-generated) |

#### Scenario: Acción sin impersonación
- **WHEN** el helper `audit()` es invocado sin `impersonado_id`
- **THEN** la fila registrada tiene `impersonado_id = NULL`

#### Scenario: Acción sin materia asociada
- **WHEN** el helper `audit()` es invocado sin `materia_id`
- **THEN** la fila registrada tiene `materia_id = NULL`

#### Scenario: Índice por tenant y fecha
- **WHEN** se realiza una consulta de audit log filtrada por `tenant_id` y `fecha_hora`
- **THEN** el índice compuesto `(tenant_id, fecha_hora)` es utilizado por el query planner

### Requirement: Helper `audit()` como función async
El sistema SHALL proveer una función async `audit(session, *, actor_id, tenant_id, accion, ...)` usable desde cualquier Service. El helper SHALL agregar el `AuditLog` a la sesión sin hacer commit — el caller controla la transacción. El helper SHALL propagar excepciones si ocurre un error de base de datos (fail loud, no silencioso).

#### Scenario: Helper registra acción con campos completos
- **WHEN** `audit()` es invocado con `actor_id`, `tenant_id`, `accion="PADRON_CARGAR"`, `filas_afectadas=150`, `detalle={"archivo": "padron_2026.csv"}`
- **THEN** se agrega a la sesión un `AuditLog` con todos los campos correctamente poblados

#### Scenario: Helper propaga error de DB
- **WHEN** `audit()` es invocado y la inserción falla (ej: FK constraint violation)
- **THEN** el helper lanza la excepción sin suprimirla

#### Scenario: Helper no hace commit automático
- **WHEN** `audit()` es invocado correctamente pero la transacción es revertida por el caller
- **THEN** el registro no queda en la tabla

### Requirement: Migración 004 crea tabla, trigger y permisos
La migración `004_audit_log.py` SHALL crear: (1) la tabla `audit_log` con todos sus campos e índices, (2) la función `fn_audit_log_immutable` y los triggers `tg_audit_log_no_update` / `tg_audit_log_no_delete`, (3) el permiso `impersonacion:usar` en la tabla `permisos`. La migración SHALL ser idempotente (INSERT ON CONFLICT DO NOTHING para datos de seed).

#### Scenario: Migración aplicable en entorno limpio
- **WHEN** `alembic upgrade head` se ejecuta sobre una DB con las migraciones 001-003 aplicadas
- **THEN** la tabla `audit_log`, sus índices y los triggers son creados sin errores

#### Scenario: Rollback de migración
- **WHEN** `alembic downgrade -1` se ejecuta después de aplicar 004
- **THEN** la tabla `audit_log`, los triggers y la función son eliminados; los permisos de seed insertados son revertidos
