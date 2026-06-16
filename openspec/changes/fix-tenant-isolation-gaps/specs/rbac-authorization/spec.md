## MODIFIED Requirements

### Requirement: Vigencia de asignaciones condiciona permisos
El sistema SHALL respetar la vigencia temporal de las asignaciones de roles (fecha `desde` y `hasta`). Un usuario SHALL ejercer los permisos de un rol solo mientras su asignación esté vigente (`desde <= fecha_actual <= hasta`, donde `hasta = NULL` significa abierta). Una asignación vencida no otorga permisos pero se conserva en el histórico. Las operaciones de remoción de permisos (`revocar_permiso`) y de desasignación de roles (`desasignar_rol`) SHALL usar soft delete (`deleted_at = utcnow()`) en lugar de hard delete; los registros removidos se conservan con `deleted_at IS NOT NULL` y no son considerados activos en ningún query posterior.

#### Scenario: Asignación vigente otorga permisos
- **WHEN** un usuario tiene una asignación de rol con `desde <= hoy <= hasta`
- **THEN** el guard `require_permission` reconoce los permisos de ese rol como efectivos

#### Scenario: Asignación vencida no otorga permisos
- **WHEN** un usuario tiene una asignación con `hasta < hoy`
- **THEN** el guard `require_permission` no reconoce esa asignación; si es la única fuente del permiso, retorna HTTP 403

#### Scenario: Asignación futura no otorga permisos todavía
- **WHEN** un usuario tiene una asignación con `desde > hoy`
- **THEN** el guard `require_permission` no reconoce esa asignación como vigente

#### Scenario: Revocar permiso de un rol produce soft delete, no hard delete
- **WHEN** `rol_repo.revocar_permiso(rol_id, permiso_id)` es invocado
- **THEN** el registro `RolPermiso` correspondiente recibe `deleted_at = NOW()` y permanece en la tabla; no se emite `DELETE` a la base de datos; el registro no aparece en queries posteriores de `has_permiso` ni en la resolución de permisos efectivos

#### Scenario: Desasignar rol produce soft delete, no hard delete
- **WHEN** `rol_repo.desasignar_rol(usuario_id, rol_id)` es invocado
- **THEN** el registro `UsuarioRol` correspondiente recibe `deleted_at = NOW()` y permanece en la tabla; no se emite `DELETE` a la base de datos; ese rol no aparece en queries posteriores de permisos efectivos del usuario

#### Scenario: Registro soft-deleted no es considerado en has_permiso
- **WHEN** `RolPermiso` tiene `deleted_at IS NOT NULL` para (rol_id, permiso_id)
- **THEN** `rol_repo.has_permiso(rol_id, permiso_id)` retorna `False`

## ADDED Requirements

### Requirement: Modelos RolPermiso y UsuarioRol incluyen deleted_at
Los modelos `RolPermiso` y `UsuarioRol` SHALL incluir una columna `deleted_at: datetime | None` (TIMESTAMPTZ, nullable, default NULL). Un valor NULL indica registro activo; un valor no NULL indica registro eliminado (soft-deleted). La migración correspondiente SHALL agregar estas columnas a las tablas `rol_permiso` y `usuario_rol` existentes sin modificar datos previos.

#### Scenario: Migración agrega deleted_at a rol_permiso y usuario_rol
- **WHEN** la migración `fix_soft_delete_rol_permiso_usuario_rol` es aplicada sobre una DB con datos
- **THEN** ambas tablas tienen la columna `deleted_at TIMESTAMPTZ DEFAULT NULL`; los registros existentes tienen `deleted_at = NULL`; ningún dato existente es modificado o eliminado

#### Scenario: Rollback de migración elimina las columnas
- **WHEN** `alembic downgrade -1` se ejecuta después de aplicar la migración
- **THEN** las columnas `deleted_at` son eliminadas de ambas tablas sin errores
