# Proposal: fix-email-uniqueness-per-tenant

**Change**: `fix-email-uniqueness-per-tenant`
**Type**: bugfix
**Governance**: ALTO (modifica constraint de unicidad en tabla de usuarios — operación con riesgo en DB)
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

El constraint de unicidad sobre `email_lookup_hash` en la tabla `usuarios` es actualmente GLOBAL:

```python
# backend/app/models/usuario.py línea 63
UniqueConstraint("email_lookup_hash", name="uq_usuarios_email_lookup_hash"),
```

Esto significa que si el mismo email se registra en dos tenants distintos, el segundo intento falla con una violación de constraint de PostgreSQL que el sistema convierte en un 409 opaco. El error no tiene ninguna relación con un conflicto real de negocio — el sistema es explícitamente multi-tenant, y la KB (04_modelo_de_datos.md) establece que la unicidad de email aplica POR tenant, no globalmente.

El diseño correcto es un constraint compuesto sobre `(tenant_id, email_lookup_hash)`. Esto permite que `profesor@utnsf.edu.ar` exista tanto en el tenant `UTN-SF` como en el tenant `UTN-BA` como usuarios distintos y completamente independientes. Sin este fix, cualquier docente o coordinador que opere en más de una institución queda bloqueado del sistema — un escenario real en el contexto de la plataforma.

El impacto adicional: tests existentes de unicidad de email que no incluyan multi-tenancy en sus datos de prueba están verificando el constraint equivocado, dando falsa confianza.

**Success looks like**:
- `POST /api/v1/admin/usuarios` con el mismo email en dos tenants distintos retorna 201 en ambos casos, no 409.
- `POST /api/v1/admin/usuarios` con el mismo email en EL MISMO tenant retorna 409.
- `alembic upgrade head` en una DB limpia completa sin errores.
- `pytest tests/usuarios/` verde sin regresar ningún test existente.
- El test de email duplicado incluye cobertura multi-tenant: mismo email en tenants distintos NO debe fallar.

---

## 2. Scope

### Commit 1 — `fix(usuarios): unicidad email por tenant — constraint compuesto`

**`backend/app/models/usuario.py` (línea 60–64)**:
- Reemplazar `UniqueConstraint("email_lookup_hash", name="uq_usuarios_email_lookup_hash")` por `UniqueConstraint("tenant_id", "email_lookup_hash", name="uq_usuarios_tenant_email_lookup_hash")`.
- Actualizar el comentario del `__table_args__` para reflejar el cambio semántico.

**`backend/alembic/versions/` — nueva migración**:
- Crear `YYYYMMDD_HHMM_020_fix_email_uniqueness_per_tenant.py` (o el número secuencial que corresponda).
- `upgrade()`: `op.drop_constraint("uq_usuarios_email_lookup_hash", "usuarios", type_="unique")` + `op.create_unique_constraint("uq_usuarios_tenant_email_lookup_hash", "usuarios", ["tenant_id", "email_lookup_hash"])`.
- `downgrade()`: operación inversa — drop el nuevo constraint, recrear el viejo.

**`backend/tests/usuarios/`**:
- Agregar o extender test de email duplicado para cubrir el caso multi-tenant: crear usuario con email X en tenant A, crear usuario con el mismo email X en tenant B — debe retornar 201, no 409.
- Verificar que el caso intra-tenant sigue retornando 409.

---

## 3. Out of Scope

- No se modifica la lógica de login (`email_lookup_hash` sigue siendo HMAC-SHA256 del email normalizado — correcto).
- No se cambia el `email_lookup_hash` del campo ni su índice simple (el índice `index=True` en la columna permanece para la búsqueda rápida por hash).
- No se modifica ninguna otra tabla ni política de tenancy.
- No se toca el cifrado de PII (el campo `email` en sí sigue siendo AES-256-GCM).

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| La migración falla si hay violaciones del constraint nuevo en datos existentes (dos usuarios con el mismo email en el mismo tenant ya en la DB). | Correr la migración en un dump de la DB de staging antes de producción. En desarrollo la DB es efímera; en producción coordinar con operaciones. |
| `drop_constraint` por nombre puede fallar si el nombre del constraint en la DB difiere del definido en el modelo (Alembic a veces genera nombres distintos en auto-generate). | Verificar el nombre real con `\d usuarios` en psql antes de la migración. Alternativa: usar `op.execute("ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS uq_usuarios_email_lookup_hash")`. |
| Tests que mockean tenancy o usan el mismo tenant para todos los usuarios pueden no detectar regresiones reales. | Asegurar que el test multi-tenant usa dos `tenant_id` distintos con sus respectivos registros en la tabla `tenants`. |
