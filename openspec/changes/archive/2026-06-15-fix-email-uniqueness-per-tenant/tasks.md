# Tasks: fix-email-uniqueness-per-tenant

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 40–60 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Safety Net

- [x] 1.1 Correr la suite existente de usuarios antes de tocar nada: `pytest backend/tests/test_usuario_model.py -v`. Capturar baseline (N tests passing). Si hay algún test fallando, reportar como pre-existing failure y NO continuar.
  - **Resultado**: 5 tests passing, 0 failures. Baseline confirmado.
- [x] 1.2 Verificar el nombre real del constraint en la DB con `SELECT conname FROM pg_constraint WHERE conrelid = 'usuarios'::regclass AND contype = 'u'`. Confirmar que el nombre es `uq_usuarios_email_lookup_hash`.
  - **Resultado**: Confirmado. El constraint en el Docker postgres es `uq_usuarios_email_lookup_hash`. El nombre coincide exactamente.

## Phase 2: Modelo ORM

- [x] 2.1 En `backend/app/models/usuario.py` línea 60–64: reemplazar `UniqueConstraint("email_lookup_hash", name="uq_usuarios_email_lookup_hash")` por `UniqueConstraint("tenant_id", "email_lookup_hash", name="uq_usuarios_tenant_email_lookup_hash")`.
- [x] 2.2 Actualizar el comentario del `__table_args__` para documentar la semántica multi-tenant: eliminar "globally unique" y reemplazar por "unique per tenant".
- [x] 2.3 Verificar que el campo `email_lookup_hash` conserva `index=True` en la `mapped_column` (debe quedar sin cambios — el índice de columna simple apoya los lookups de login).
  - **Resultado**: Verificado. `index=True` en línea 78 del modelo — sin cambios.

## Phase 3: Migración Alembic (RED → GREEN en test de migración)

- [x] 3.1 Crear nueva migración. El archivo se crea en `backend/alembic/versions/`.
- [x] 3.2 Renombrar el archivo siguiendo la convención date-prefixed del proyecto: `20260615_2100_020_fix_email_uniqueness_per_tenant.py`.
- [x] 3.3 Escribir `upgrade()`: `op.execute("ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS uq_usuarios_email_lookup_hash")` y `op.create_unique_constraint("uq_usuarios_tenant_email_lookup_hash", "usuarios", ["tenant_id", "email_lookup_hash"])`.
- [x] 3.4 Escribir `downgrade()`: operación inversa (drop el nuevo, recrear el original).
- [x] 3.5 Ejecutar `alembic upgrade head` contra la DB de test → exit 0, sin errores.
  - **Resultado**: Migración aplicada exitosamente en local Windows PostgreSQL y Docker postgres. Exit 0.
- [x] 3.6 Verificar en la DB: `SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'usuarios'::regclass AND contype = 'u'` → única fila con `uq_usuarios_tenant_email_lookup_hash`.
  - **Resultado**: `uq_usuarios_tenant_email_lookup_hash | UNIQUE (tenant_id, email_lookup_hash)` — ✅

## Phase 4: Tests (TDD — RED → GREEN → TRIANGULATE)

- [x] 4.1 Escribir test RED: `test_mismo_email_en_tenants_distintos_debe_ser_permitido` — crea usuario con email X en `tenant_a`, luego crea usuario con mismo email en `tenant_b`. Antes del fix, este test falla con `IntegrityError`. Documentar que falla con el error esperado.
  - **RED confirmado**: Test falló con `UniqueViolationError: duplicate key value violates unique constraint "uq_usuarios_email_lookup_hash"`.
- [x] 4.2 Aplicar el fix del modelo + migración (phases 2 + 3). Re-correr: el test debe pasar (GREEN).
  - **GREEN confirmado**: Test pasa. 7/7 tests passing.
- [x] 4.3 Escribir test de triangulación: `test_mismo_email_en_mismo_tenant_debe_fallar` — mismo email en mismo tenant debe lanzar `IntegrityError`. Este test asegura que el constraint sigue funcionando para el caso intra-tenant.
- [x] 4.4 Correr ambos tests juntos → ambos GREEN.
  - **Resultado**: Ambos passing. `test_mismo_email_en_tenants_distintos_debe_ser_permitido` ✅ y `test_mismo_email_en_mismo_tenant_debe_fallar` ✅
- [x] 4.5 Correr la suite completa de usuarios: `pytest backend/tests/test_usuario_model.py -v` → mismo N de tests que el baseline, todos pasando.
  - **Resultado**: 7 tests passing (5 baseline + 2 nuevos). ✅

## Verification

- [x] V.1 `SELECT conname FROM pg_constraint WHERE conrelid = 'usuarios'::regclass AND contype = 'u'` → devuelve exactamente `uq_usuarios_tenant_email_lookup_hash`, ninguna otra constraint unique en la tabla.
  - **Resultado**: Confirmado en Docker postgres y local Windows PostgreSQL. ✅
- [x] V.2 `alembic history` → migración aparece como HEAD, cadena lineal sin bifurcaciones.
  - **Resultado**: `d4e5f6a7b8c9 -> e0f1a2b3c4d5 (head), 020 — fix email uniqueness per tenant.` ✅
- [x] V.3 `pytest backend/tests/test_usuario_model.py -v` → todos los tests pasan, incluyendo los 2 nuevos de multi-tenant.
  - **Resultado**: 7/7 passing. ✅
- [x] V.4 `grep -n "uq_usuarios_email_lookup_hash" backend/` → aparece solo en migration 002 (origen histórico), migration 020 upgrade/downgrade, y ningún otro archivo de la app.
  - **Resultado**: El nombre viejo solo aparece en `002_auth.py` (migración histórica — correcto), `020_fix_email_uniqueness_per_tenant.py` (upgrade y downgrade — correcto), ningún otro archivo. ✅
