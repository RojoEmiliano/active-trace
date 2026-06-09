## Context

El modelo `Usuario` existe desde C-03 como un registro auth-only (email cifrado, password, TOTP). El modelo `UsuarioRol` (C-04) vincula usuarios con roles sin vigencia temporal. C-07 extiende `Usuario` con los campos de identidad del dominio y crea `Asignacion` — el eje del RBAC contextual y del equipo docente — reemplazando `UsuarioRol` como fuente de autorización.

La tabla `usuarios` ya existe en la DB (migration 002). La migración 006 agrega columnas, no recrea la tabla.

## Goals / Non-Goals

**Goals:**
- Extender el modelo `Usuario` con PII (dni, cuil, cbu, alias_cbu) + campos de perfil (nombre, apellidos, legajo, facturador, estado)
- Crear el modelo `Asignacion` con vigencia temporal y contexto académico
- Migrar la fuente de RBAC de `UsuarioRol` a `Asignacion` (con respeto de `desde/hasta`)
- ABM de usuarios y CRUD de asignaciones con permisos finos
- Migración 006: ALTER TABLE usuarios + CREATE TABLE asignaciones + seed permisos

**Non-Goals:**
- Eliminar la tabla `usuario_roles` (se deja como histórico; solo se desactiva su uso en RBAC)
- Migrar el dato existente de `usuario_roles` a `asignaciones` (no hay usuarios reales aún; solo seed de ADMIN)
- Importación masiva de usuarios (pertenece a C-09 padron-ingesta-moodle)
- Gestión de contraseñas de usuarios desde admin (el usuario gestiona su propia clave vía C-03)

## Decisions

### D1 — Extender `Usuario` via `ALTER TABLE` (no recrear)
La tabla `usuarios` tiene datos de seed desde C-02/C-03. La migración 006 agrega las columnas nuevas como `nullable=True` (filas existentes no tienen estos datos). El modelo Python se actualiza en `app/models/usuario.py`.

**Campos nuevos**: `nombre` (String 200), `apellidos` (String 200), `dni` (EncryptedString, nullable), `cuil` (EncryptedString, nullable), `cbu` (EncryptedString, nullable), `alias_cbu` (EncryptedString, nullable), `banco` (String 200, nullable), `regional` (String 200, nullable), `legajo` (String 100, nullable), `legajo_profesional` (String 100, nullable), `facturador` (Boolean, default False), `estado` (Enum UsuarioEstado: Activo/Inactivo, default Activo).

### D2 — `Asignacion.rol_id` → FK a `roles.id` (no enum directo)
Alternativa considerada: campo `rol` como string que referencia el nombre del rol del dominio. Descartada porque rompe la integridad referencial. Usar `rol_id → roles.id` mantiene consistencia con el RBAC existente y permite que un Rol tenga sus permisos resueltos directamente via JOIN.

### D3 — `comisiones` como `ARRAY(String)` de PostgreSQL
`comisiones` en `Asignacion` es una lista de strings (denominaciones de comisiones). ARRAY nativo de PostgreSQL es la opción más simple y directa, sin overhead de serialización JSON.

### D4 — `estado_vigencia` como `@property` Python, no columna
`estado_vigencia` es derivado puramente de `desde` y `hasta`. Almacenarlo como columna requeriría sincronización ante cambios de fecha. Se implementa como propiedad Python que devuelve `"Vigente"` o `"Vencida"` evaluando `desde <= date.today() <= (hasta or MAX_DATE)`.

### D5 — `get_permisos_efectivos` migra de `UsuarioRol` a `Asignacion`
Después de C-07, la resolución de permisos JOIN desde `Asignacion` filtrando por vigencia (`desde <= now() AND (hasta IS NULL OR hasta >= now())`). `UsuarioRol` queda en la DB pero ya no es consultada por RBAC. Los registros de ADMIN seeded en C-02 son re-seeded como `Asignacion` en migración 006.

### D6 — Migración 006 re-seedea ADMIN en `asignaciones`
Los registros `usuario_roles` existentes (usuarios ADMIN de cada tenant) se replican como `Asignacion` con `desde = CURRENT_TIMESTAMP, hasta = NULL, rol_id = id_del_rol_admin`. Esto asegura que los ADMINs existentes no pierden acceso al cambiar el RBAC a `Asignacion`.

### D7 — Unicidad parcial en `Asignacion`
Un usuario puede tener múltiples asignaciones al mismo rol en distintos contextos (materias, períodos). No hay `UNIQUE` global en `(usuario_id, rol_id)`; el scope de unicidad es de negocio, no de DB.

### D8 — Permisos nuevos: `usuarios:gestionar` (ADMIN) y `equipos:asignar` (ADMIN + COORDINADOR)
Seeded en migración 006, mismo patrón idempotente (INSERT ON CONFLICT DO NOTHING) que las migraciones anteriores.

## Risks / Trade-offs

- **[Riesgo] `get_permisos_efectivos` cambia de fuente** → Mitigation: los tests de RBAC existentes (C-04) deben seguir pasando después del cambio. El Safety Net TDD verificará el baseline antes de tocar el código.
- **[Riesgo] `usuario_roles` queda "zombie"** → Mitigation: el table queda físicamente pero `get_permisos_efectivos` ya no la lee. Se puede archivar en un C futuro. No afecta la funcionalidad.
- **[Trade-off] `facturador` como boolean en Usuario** vs. entidad separada. Elegido boolean porque es un atributo personal simple; no requiere historial de cambios propio en este scope.
- **[Trade-off] `nombre` y `apellidos` nullable en la migración** — filas seed existentes (usuarios ADMIN de C-02) quedarán con `nombre=NULL`. Aceptable porque son cuentas técnicas sin identidad real.

## Migration Plan

**Migración 006** (`006_usuarios_y_asignaciones.py`, `down_revision = 'e5f2b8c1d94a'`):

```
upgrade():
  1. ALTER TABLE usuarios ADD COLUMN nombre, apellidos, dni, cuil, cbu, alias_cbu,
     banco, regional, legajo, legajo_profesional, facturador, estado, usuario_estado enum
  2. CREATE TABLE asignaciones (id, tenant_id, usuario_id, rol_id, materia_id,
     carrera_id, cohorte_id, comisiones, responsable_id, desde, hasta, ...mixins)
  3. INSERT INTO asignaciones: re-seed desde usuario_roles los ADMIN existentes
     (desde = now(), hasta = NULL)
  4. INSERT permisos ON CONFLICT DO NOTHING: 'usuarios:gestionar', 'equipos:asignar'
  5. INSERT rol_permisos ON CONFLICT DO NOTHING: ADMIN → usuarios:gestionar,
     ADMIN + COORDINADOR → equipos:asignar

downgrade():
  1. DROP TABLE asignaciones
  2. ALTER TABLE usuarios DROP COLUMN nombre, apellidos, dni, ... (todas las nuevas)
  3. DROP tipo usuario_estado
  4. DELETE FROM permisos WHERE nombre IN ('usuarios:gestionar', 'equipos:asignar')
```

**Rollback**: aplicar downgrade de Alembic y revertir los archivos Python modificados.

## Open Questions

Ninguna. PA-01 y PA-07 ya están cerradas (D13/D14 en `09_decisiones_y_supuestos.md`).
