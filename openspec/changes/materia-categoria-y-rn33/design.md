# Design: materia-categoria-y-rn33

**Phase**: design | **Governance**: MEDIO | **Status**: designed

---

## Architecture approach

El change sigue el patrón estándar de la base de código: modelo ORM → migración Alembic → schema Pydantic → router delega a service → service usa repository. No se introduce ninguna capa nueva.

La decisión clave es usar `VARCHAR(50) NULLABLE` libre (free-text) en lugar de un enum PostgreSQL. Rationale: los valores de categoría los controla el tenant, y agregar un enum al schema requeriría migraciones adicionales cada vez que un tenant agrega una categoría nueva. El mapeo `materia.categoria → salario_plus.grupo` es responsabilidad del service, que hace un match por string.

Para evitar el N+1 al cargar categorías en `calcular_periodo()`, el helper `_get_asignaciones_vigentes()` se extiende para hacer JOIN con `Materia` y traer `categoria` junto con la asignación.

---

## Component / data-flow map

```
POST /api/v1/admin/materias
  → MateriaCreate (schema, incluye categoria?)
  → materias_router.crear_materia()
  → MateriaRepository.create({..., categoria: str | None})
  → INSERT INTO materia (..., categoria) VALUES (...)

POST /api/v1/liquidaciones/calcular
  → LiquidacionService.calcular_periodo(req)
  → _get_asignaciones_vigentes()         ← JOIN materia ON asig.materia_id = materia.id
  → for each (asig, rol, facturador, categoria):
      plus_vigentes filtrado por (rol, categoria)    ← grupo string match
      monto_plus = Σ plus.monto × n_comisiones_para_esa_categoria
```

---

## Implementation details

### 1. Modelo `backend/app/models/materia.py`

Agregar después del campo `estado`:

```python
categoria: Mapped[str | None] = mapped_column(
    String(50),
    nullable=True,
    comment="Categoría de la materia para cálculo de plus salarial (RN-33). "
            "Libre texto; el tenant es responsable de alinear con salario_plus.grupo.",
)
```

No modificar `__init__` ni `__repr__` (el campo nullable sin default no necesita ajuste).

### 2. Migración `backend/alembic/versions/<timestamp>_020_materia_categoria.py`

```python
def upgrade() -> None:
    op.add_column(
        "materia",
        sa.Column("categoria", sa.String(50), nullable=True,
                  comment="Categoría de la materia para cálculo de plus salarial (RN-33)"),
    )

def downgrade() -> None:
    op.drop_column("materia", "categoria")
```

Nombrar el archivo siguiendo el patrón existente: `20260615_0001_020_materia_categoria.py`.

### 3. Schemas `backend/app/schemas/materia.py`

En `MateriaCreate`:
```python
categoria: str | None = Field(
    default=None,
    max_length=50,
    description="Categoría para cálculo de plus salarial (RN-33). Opcional.",
)
```

En `MateriaUpdate` (mismo campo, igual de opcional):
```python
categoria: str | None = Field(default=None, max_length=50)
```

En `MateriaRead` (incluir en response):
```python
categoria: str | None
```

### 4. Service `backend/app/services/liquidacion_service.py`

Extender `_get_asignaciones_vigentes()` para traer la categoría de cada materia:

```python
from app.models.materia import Materia

async def _get_asignaciones_vigentes(
    self, cohorte_id: uuid.UUID, ref: date
) -> list[tuple[Asignacion, str, bool, str | None]]:
    """Devuelve (Asignacion, rol_nombre, facturador, materia_categoria)."""
    stmt = (
        select(Asignacion, Rol.nombre, Usuario.facturador, Materia.categoria)
        .join(Rol, Rol.id == Asignacion.rol_id)
        .join(Usuario, Usuario.id == Asignacion.usuario_id)
        .outerjoin(Materia, Materia.id == Asignacion.materia_id)
        .where(
            and_(
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.deleted_at.is_(None),
                Asignacion.cohorte_id == cohorte_id,
                Asignacion.desde <= ref,
                or_(Asignacion.hasta.is_(None), Asignacion.hasta >= ref),
                Usuario.deleted_at.is_(None),
            )
        )
    )
    result = await self._session.execute(stmt)
    return [(row[0], row[1], row[2], row[3]) for row in result.all()]
```

Actualizar `calcular_periodo()` para agrupar por categoría:

```python
# Agrupar asignaciones por (usuario_id, rol_nombre, categoria)
docentes: dict[uuid.UUID, dict] = {}
for asig, rol_nombre, facturador, categoria in asignaciones:
    uid = asig.usuario_id
    cat_key = categoria or "sin_categoria"
    if uid not in docentes:
        docentes[uid] = {
            "rol": rol_nombre,
            "facturador": facturador,
            "n_por_categoria": {},
        }
    docentes[uid]["n_por_categoria"][cat_key] = (
        docentes[uid]["n_por_categoria"].get(cat_key, 0) + 1
    )

# Para cada docente, calcular plus por grupo/categoria
for usuario_id, info in docentes.items():
    ...
    monto_plus = Decimal("0")
    for cat_key, n_comisiones in info["n_por_categoria"].items():
        monto_plus += sum(
            Decimal(str(p.monto)) * n_comisiones
            for p in plus_vigentes
            if p.rol == rol_nombre and (p.grupo == cat_key or p.grupo is None)
        )
```

Actualizar el docstring de `calcular_periodo()` eliminando la nota de limitación y documentando el nuevo comportamiento.

---

## Verification

```bash
# 1. Verificar que la migración aplica limpia
cd backend && alembic upgrade head

# 2. Verificar que el campo aparece en el response
curl -s -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/admin/materias" | python -m json.tool | grep categoria

# 3. Verificar tests de liquidación
pytest backend/tests/test_liquidacion_service.py -v --tb=short

# 4. Suite completa
pytest backend/ --cov=app --cov-report=term-missing -q
```

Query SQL para verificar la columna en producción:
```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'materia' AND column_name = 'categoria';
```
