# Tasks: fix-email-uniqueness-per-tenant

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 40–60 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Safety Net

- [ ] 1.1 Correr la suite existente de usuarios antes de tocar nada: `pytest backend/tests/usuarios/ -v`. Capturar baseline (N tests passing). Si hay algún test fallando, reportar como pre-existing failure y NO continuar.
- [ ] 1.2 Verificar el nombre real del constraint en la DB con `SELECT conname FROM pg_constraint WHERE conrelid = 'usuarios'::regclass AND contype = 'u'`. Confirmar que el nombre es `uq_usuarios_email_lookup_hash`.

## Phase 2: Modelo ORM

- [ ] 2.1 En `backend/app/models/usuario.py` línea 60–64: reemplazar `UniqueConstraint("email_lookup_hash", name="uq_usuarios_email_lookup_hash")` por `UniqueConstraint("tenant_id", "email_lookup_hash", name="uq_usuarios_tenant_email_lookup_hash")`.
- [ ] 2.2 Actualizar el comentario del `__table_args__` para documentar la semántica multi-tenant: eliminar "globally unique" y reemplazar por "unique per tenant".
- [ ] 2.3 Verificar que el campo `email_lookup_hash` conserva `index=True` en la `mapped_column` (debe quedar sin cambios — el índice de columna simple apoya los lookups de login).

## Phase 3: Migración Alembic (RED → GREEN en test de migración)

- [ ] 3.1 Crear nueva migración: `alembic revision -m "fix email uniqueness per tenant"`. El archivo se crea en `backend/alembic/versions/`.
- [ ] 3.2 Renombrar el archivo siguiendo la convención date-prefixed del proyecto: `YYYYMMDD_HHMM_020_fix_email_uniqueness_per_tenant.py` (ajustar el número secuencial si hay migraciones más recientes).
- [ ] 3.3 Escribir `upgrade()`: `op.drop_constraint("uq_usuarios_email_lookup_hash", "usuarios", type_="unique")` y `op.create_unique_constraint("uq_usuarios_tenant_email_lookup_hash", "usuarios", ["tenant_id", "email_lookup_hash"])`.
- [ ] 3.4 Escribir `downgrade()`: operación inversa (drop el nuevo, recrear el original).
- [ ] 3.5 Ejecutar `alembic upgrade head` contra la DB de test → exit 0, sin errores.
- [ ] 3.6 Verificar en la DB: `SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'usuarios'::regclass AND contype = 'u'` → única fila con `uq_usuarios_tenant_email_lookup_hash`.

## Phase 4: Tests (TDD — RED → GREEN → TRIANGULATE)

- [ ] 4.1 Escribir test RED: `test_mismo_email_en_tenants_distintos_debe_ser_permitido` — crea usuario con email X en `tenant_a`, luego crea usuario con mismo email en `tenant_b`. Antes del fix, este test falla con `IntegrityError`. Documentar que falla con el error esperado.
- [ ] 4.2 Aplicar el fix del modelo + migración (phases 2 + 3). Re-correr: el test debe pasar (GREEN).
- [ ] 4.3 Escribir test de triangulación: `test_mismo_email_en_mismo_tenant_debe_fallar` — mismo email en mismo tenant debe lanzar `IntegrityError`. Este test asegura que el constraint sigue funcionando para el caso intra-tenant.
- [ ] 4.4 Correr ambos tests juntos → ambos GREEN.
- [ ] 4.5 Correr la suite completa de usuarios: `pytest backend/tests/usuarios/ -v` → mismo N de tests que el baseline, todos pasando.

## Verification

- [ ] V.1 `SELECT conname FROM pg_constraint WHERE conrelid = 'usuarios'::regclass AND contype = 'u'` → devuelve exactamente `uq_usuarios_tenant_email_lookup_hash`, ninguna otra constraint unique en la tabla.
- [ ] V.2 `alembic history` → migración aparece como HEAD, cadena lineal sin bifurcaciones.
- [ ] V.3 `pytest backend/tests/usuarios/ -v` → todos los tests pasan, incluyendo los 2 nuevos de multi-tenant.
- [ ] V.4 `grep -n "uq_usuarios_email_lookup_hash" backend/` → zero matches (el nombre viejo no debe aparecer en ningún archivo excepto el `downgrade()` de la migración).
