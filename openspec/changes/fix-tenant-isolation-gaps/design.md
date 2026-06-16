## Context

El sistema es una plataforma multi-tenant estricta donde cada fila de cada tabla lleva `tenant_id`. La arquitectura define que los `Repositories` aplican el scope de tenant **automáticamente**: cualquier query que bypass al repository y acceda directamente a la sesión de SQLAlchemy omite ese scope.

La revisión de código post-C-32 identificó 4 puntos donde Services y Repositories rompen ese invariante:

| # | Archivo | Línea | Severidad | Tipo de violación |
|---|---------|-------|-----------|-------------------|
| 1 | `factura_service.py` | 68 | ALTO | `session.get()` PK global — bypass completo del repo |
| 2 | `rol_repo.py` | 107, 151 | ALTO | Hard delete de `RolPermiso`/`UsuarioRol` — viola soft-delete y audit |
| 3 | `equipo_service.py` | 294-302 | MEDIO | `session.get()` + check post-facto de `tenant_id` en Python |
| 4 | `auth_service.py` | 398 | MEDIO | Query a `UsuarioRol` sin filtro `tenant_id` |

---

## Goals / Non-Goals

**Goals:**
- Eliminar las 4 violaciones de aislamiento
- Restaurar la propiedad de soft-delete + audit append-only en `RolPermiso` y `UsuarioRol`
- Cada acceso a DB queda dentro de un repository con scope automático de tenant
- Cobertura de test ≥ 1 escenario por violación (TDD estricto)

**Non-Goals:**
- Refactorizar la arquitectura de `RolRepository` ni `FacturaService` más allá del fix puntual
- Agregar nuevos endpoints ni modificar contratos de API existentes
- Modificar el modelo de `Asignacion` (ya tiene soft delete correcto)

---

## Decisions

### D-1: Fix 1 — `factura_service.py:68` → usar `UsuarioRepository`

**Decisión**: Reemplazar `await self._session.get(Usuario, data.usuario_id)` por:
```python
from app.repositories.usuario_repo import UsuarioRepository
repo = UsuarioRepository(self._session, self._tenant_id)
usuario = await repo.get_by_id(data.usuario_id)
```

**Alternativas descartadas**:
- Agregar `AND usuario.tenant_id == self._tenant_id` al get post-facto: mantiene el pattern incorrecto (session.get sin scope); descartado.
- Agregar un query raw con filtro: correcto en comportamiento pero crea deuda — el repo ya hace esto; usar el repo es la forma canónica.

**Impacto**: Si `UsuarioRepository.get_by_id()` no existe o devuelve `None` cuando `tenant_id` no coincide, el servicio retorna 422 correctamente (el código existente ya maneja `usuario is None`).

---

### D-2: Fix 2 — `rol_repo.py:107,151` → soft delete en `RolPermiso` y `UsuarioRol`

**Decisión**:
1. Agregar columna `deleted_at: datetime | None` a los modelos `RolPermiso` y `UsuarioRol`.
2. Migración Alembic: `ALTER TABLE rol_permiso ADD COLUMN deleted_at TIMESTAMP WITH TIME ZONE`; ídem para `usuario_rol`.
3. Reemplazar `await self._session.delete(rp)` por `rp.deleted_at = utcnow()`.
4. Ajustar las queries existentes de `RolPermiso` y `UsuarioRol` que deben ignorar registros soft-deleted: agregar `WHERE deleted_at IS NULL` en los queries de `has_permiso`, `revocar_permiso`, `asignar_rol`, `desasignar_rol`.

**Alternativas descartadas**:
- Mantener hard delete pero agregar entrada en `audit_log`: cumple auditoría pero viola el principio append-only de datos; descartado.
- Usar el campo `activo: bool` en lugar de `deleted_at`: no consistente con el resto del proyecto donde todos los modelos usan `deleted_at`; descartado.

**Migración**: Una sola migración `fix_soft_delete_rol_permiso_usuario_rol` que agrega las dos columnas, nullable, default NULL. No requiere backfill (los registros existentes continúan activos con `deleted_at = NULL`).

**Rollback**: `DROP COLUMN deleted_at` en ambas tablas. Los registros que fueron soft-deleted durante el período no se restauran (ya estaban eliminados lógicamente).

---

### D-3: Fix 3 — `equipo_service.py:294-302` → usar repos con scope automático

**Decisión**: Reemplazar los tres `session.get()` por llamadas a los repositories correspondientes:
```python
# Antes (pattern incorrecto):
mat = await self._session.get(Materia, materia_id)
if mat is None or mat.tenant_id != self._tenant_id: raise HTTPException(404, ...)

# Después (pattern correcto):
from app.repositories.materia_repo import MateriaRepository
mat = await MateriaRepository(self._session, self._tenant_id).get_by_id(materia_id)
if mat is None: raise HTTPException(404, ...)
```

Aplicar el mismo patrón para `Carrera` y `Cohorte`.

**Ventaja clave**: El check `if mat.tenant_id != self._tenant_id` desaparece — el repo lo hace implícitamente. Si el recurso pertenece a otro tenant, el repo devuelve `None` y el 404 es correcto.

**Repos requeridos**: `MateriaRepository`, `CarreraRepository`, `CohorteRepository` — verificar que `get_by_id()` exista en cada uno antes de implementar; si no existe, agregarlo como parte de este change.

---

### D-4: Fix 4 — `auth_service.py:398` → agregar filtro `tenant_id` al query de `UsuarioRol`

**Decisión**: Agregar `UsuarioRol.tenant_id == usuario.tenant_id` al WHERE del query existente:
```python
# Antes:
_select(UsuarioRol).where(UsuarioRol.usuario_id == usuario.id)

# Después:
_select(UsuarioRol).where(
    UsuarioRol.usuario_id == usuario.id,
    UsuarioRol.tenant_id == usuario.tenant_id,
)
```

**Nota**: Verificar que `UsuarioRol` tenga columna `tenant_id` en el modelo. Si `UsuarioRol` no tiene `tenant_id`, la alternativa es hacer el join desde `usuario.tenant_id` usando el rol como intermediario (rol ya tiene `tenant_id`). La decisión final depende del modelo; documentar en tasks.

**Alternativa preferida si `UsuarioRol` no tiene `tenant_id`**: Reemplazar el query directo a `UsuarioRol` por una llamada a `RolRepository.get_roles_de_usuario(usuario_id)` que ya aplica scope de tenant.

---

## Risks / Trade-offs

**[Riesgo] Migración de `deleted_at` en tablas con datos existentes**
→ Mitigación: columna nullable con default NULL — sin backfill requerido. Los registros existentes siguen activos. La migración es non-destructiva.

**[Riesgo] Queries existentes de `RolPermiso`/`UsuarioRol` que no filtran `deleted_at IS NULL`**
→ Mitigación: auditar TODOS los queries existentes sobre estas tablas antes de cerrar el fix. Incluir en tasks una revisión exhaustiva de todos los `select(RolPermiso)` y `select(UsuarioRol)` en el repo.

**[Riesgo] `UsuarioRepository.get_by_id()`, `MateriaRepository.get_by_id()`, etc. pueden no existir**
→ Mitigación: la task de cada fix incluye verificar la existencia del método; si falta, la task lo crea como parte del fix (no como work separado).

**[Riesgo] El fix 4 puede romper tests existentes de `get_me_profile()` si los fixtures no incluyen `tenant_id` en `UsuarioRol`**
→ Mitigación: el Safety Net del ciclo TDD corre los tests existentes ANTES de modificar; cualquier falla pre-existente se reporta al orquestador sin modificar.

**[Trade-off] Soft delete en `RolPermiso`/`UsuarioRol` incrementa costo de queries**
→ El WHERE `deleted_at IS NULL` agrega un predicado. Dado el volumen esperado (decenas de roles/permisos por tenant), el costo es despreciable. Si se convierte en un issue de performance en el futuro, se puede agregar un índice parcial `WHERE deleted_at IS NULL`.

---

## Migration Plan

1. Crear migración Alembic `fix_soft_delete_rol_permiso_usuario_rol`:
   - `ALTER TABLE rol_permiso ADD COLUMN deleted_at TIMESTAMPTZ DEFAULT NULL`
   - `ALTER TABLE usuario_rol ADD COLUMN deleted_at TIMESTAMPTZ DEFAULT NULL`
2. Aplicar fix en código (fixes 1-4, en paralelo dado que son independientes).
3. Correr tests unitarios e de integración. Todos deben ser verdes antes de marcar el change completo.
4. Deploy: `alembic upgrade head` → servidor reinicia con nuevo código.

**Rollback**:
- Código: revertir commits (los fixes son aislados, rollback por fix es posible).
- DB: `alembic downgrade -1` elimina las columnas `deleted_at`. Los registros que fueron soft-deleted en el período serán visibles nuevamente (comportamiento correcto para rollback de emergencia).

---

## Open Questions

- **OQ-1**: ¿`UsuarioRol` tiene columna `tenant_id` en el modelo actual? Si no, el fix 4 requiere una estrategia alternativa (join vía rol). Resolver al inicio de la task de fix 4.
- **OQ-2**: ¿`MateriaRepository`, `CarreraRepository` y `CohorteRepository` exponen `get_by_id(id)`? Si alguno no lo tiene, crearlo en la misma task.
- **OQ-3**: ¿Existe algún seed o fixture de test que inserte datos en `RolPermiso` o `UsuarioRol` usando hard delete como teardown? Si sí, actualizar el fixture para usar soft delete.
