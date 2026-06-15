# Design: fix-email-uniqueness-per-tenant

**Phase**: design | **Governance**: ALTO | **Status**: designed

---

## Architecture approach

Cambio quirúrgico en dos capas: el modelo ORM y la migración Alembic. No hay cambios en servicios, repositorios ni endpoints — la lógica de negocio ya opera con `tenant_id` correctamente; el bug estaba exclusivamente en el DDL del constraint.

El campo `email_lookup_hash` existe para búsquedas O(1) sin descifrar el campo `email` (AES-256-GCM no determinístico). Su unicidad debe ser relativa al tenant porque la identidad del sistema es `(tenant_id, email)`, no `email` global.

**Patrón de multi-tenancy row-level (Regla #9)**: todos los repositorios ya filtran por `tenant_id`. El constraint de unicidad debe ser coherente con esa semántica.

---

## Component / data-flow map

No hay cambio en flujo de datos. El único punto de cambio observable es la respuesta de la DB al hacer `INSERT` de un usuario con email duplicado:

- **Antes**: `UNIQUE constraint violation on email_lookup_hash` → 409 para cualquier duplicado, incluso cross-tenant.
- **Después**: `UNIQUE constraint violation on (tenant_id, email_lookup_hash)` → 409 solo para duplicados dentro del mismo tenant.

Flujo sin cambios:
```
POST /api/v1/admin/usuarios
  → UsuarioService.crear_usuario()
  → UsuarioRepository.add(usuario)
  → DB constraint check: (tenant_id, email_lookup_hash) unique
  → si viola → DB lanza IntegrityError → Service convierte en HTTPException 409
```

---

## Implementation details

### 1. Modelo ORM — `backend/app/models/usuario.py`

**Cambio en `__table_args__`** (líneas 60–64):

```python
# ANTES
__table_args__ = (
    # email_lookup_hash must be globally unique — one email per user system-wide.
    # This also enforces uniqueness within a tenant (since it's global unique).
    UniqueConstraint("email_lookup_hash", name="uq_usuarios_email_lookup_hash"),
)

# DESPUÉS
__table_args__ = (
    # email_lookup_hash must be unique per tenant — same email in different tenants is allowed.
    # The composite (tenant_id, email_lookup_hash) enforces the correct multi-tenant uniqueness.
    UniqueConstraint("tenant_id", "email_lookup_hash", name="uq_usuarios_tenant_email_lookup_hash"),
)
```

El campo `email_lookup_hash` mantiene su `index=True` en la columna para soportar búsquedas por hash sin el constraint de unicidad como driver de rendimiento. El constraint compuesto también genera un índice en PostgreSQL, pero el índice de columna simple es más eficiente para lookups de login donde `tenant_id` no está disponible antes de decodificar el JWT.

### 2. Migración Alembic

Archivo: `backend/alembic/versions/YYYYMMDD_HHMM_020_fix_email_uniqueness_per_tenant.py`

```python
"""fix email uniqueness per tenant

Revision ID: <nuevo_uuid_hex>
Revises: <revision_anterior>
Create Date: YYYY-MM-DD HH:MM:SS.ffffff
"""
from alembic import op

revision = '<nuevo_uuid_hex>'
down_revision = '<revision_anterior>'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Drop the global unique constraint
    op.drop_constraint(
        "uq_usuarios_email_lookup_hash",
        "usuarios",
        type_="unique",
    )
    # Create per-tenant unique constraint
    op.create_unique_constraint(
        "uq_usuarios_tenant_email_lookup_hash",
        "usuarios",
        ["tenant_id", "email_lookup_hash"],
    )


def downgrade() -> None:
    # Revert to global unique constraint
    op.drop_constraint(
        "uq_usuarios_tenant_email_lookup_hash",
        "usuarios",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_usuarios_email_lookup_hash",
        "usuarios",
        ["email_lookup_hash"],
    )
```

**Nota sobre el nombre del constraint en DB**: antes de ejecutar la migración en producción, verificar el nombre real del constraint con:
```sql
SELECT conname FROM pg_constraint
WHERE conrelid = 'usuarios'::regclass AND contype = 'u';
```
Si el nombre difiere (Alembic auto-generate puede usar nombres distintos), ajustar el `drop_constraint` o usar `op.execute("ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS uq_usuarios_email_lookup_hash")`.

### 3. Tests — `backend/tests/usuarios/`

Agregar cobertura multi-tenant en el test de unicidad de email. Buscar el archivo de test de creación de usuarios (probablemente `test_crear_usuario.py` o similar) y añadir:

```python
async def test_mismo_email_en_tenants_distintos_debe_ser_permitido(
    session: AsyncSession,
    tenant_a: Tenant,
    tenant_b: Tenant,
):
    """Mismo email en tenants distintos NO viola el constraint — multi-tenancy correcto."""
    email = "docente@utnsf.edu.ar"
    hash_email = compute_email_lookup_hash(email)

    usuario_a = Usuario(
        tenant_id=tenant_a.id,
        email_lookup_hash=hash_email,
        email=encrypt(email),
        password_hash=hash_password("pass"),
    )
    session.add(usuario_a)
    await session.commit()

    usuario_b = Usuario(
        tenant_id=tenant_b.id,
        email_lookup_hash=hash_email,
        email=encrypt(email),
        password_hash=hash_password("pass"),
    )
    session.add(usuario_b)
    # NO debe lanzar IntegrityError
    await session.commit()


async def test_mismo_email_en_mismo_tenant_debe_fallar(
    session: AsyncSession,
    tenant_a: Tenant,
):
    """Mismo email en el mismo tenant SÍ debe violar el constraint."""
    email = "docente@utnsf.edu.ar"
    hash_email = compute_email_lookup_hash(email)

    usuario_1 = Usuario(tenant_id=tenant_a.id, email_lookup_hash=hash_email, ...)
    session.add(usuario_1)
    await session.commit()

    usuario_2 = Usuario(tenant_id=tenant_a.id, email_lookup_hash=hash_email, ...)
    session.add(usuario_2)
    with pytest.raises(IntegrityError):
        await session.commit()
```

---

## Verification

### SQL — verificar constraint en DB después de la migración:
```sql
-- Debe devolver UNA fila con conname = 'uq_usuarios_tenant_email_lookup_hash'
-- y conkey apuntando a las columnas tenant_id + email_lookup_hash
SELECT conname, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'usuarios'::regclass AND contype = 'u';
```

### Alembic history — debe seguir siendo lineal:
```bash
cd backend && alembic history
# La nueva migración debe aparecer como HEAD
```

### Smoke test manual:
```bash
# Crear usuario en tenant-1
curl -X POST /api/v1/admin/usuarios \
  -H "Authorization: Bearer <token_tenant_1>" \
  -d '{"email": "test@ejemplo.com", ...}'
# → 201

# Crear usuario con MISMO email en tenant-2
curl -X POST /api/v1/admin/usuarios \
  -H "Authorization: Bearer <token_tenant_2>" \
  -d '{"email": "test@ejemplo.com", ...}'
# → 201 (no 409)

# Crear usuario con MISMO email en tenant-1 de nuevo
curl -X POST /api/v1/admin/usuarios \
  -H "Authorization: Bearer <token_tenant_1>" \
  -d '{"email": "test@ejemplo.com", ...}'
# → 409
```
