# Tasks — core-models-y-tenancy (C-02)

> Governance **CRÍTICO**: este change toca multi-tenancy, soft delete y cifrado.
> NO escribir código sin aprobación humana del diseño. Strict TDD (RED → GREEN → TRIANGULATE).
> Tests sin mocks de DB: usar `DATABASE_URL_TEST` (Postgres real / contenedor efímero).
> Una sola migración Alembic en este change (001: solo `tenants`).

## 1. Setup y dependencias

- [x] 1.1 Agregar `cryptography` (pyca) a `backend/pyproject.toml` y sincronizar el entorno
- [x] 1.2 Verificar que `Settings.encryption_key` (32 chars) y `database_url_test` ya existen en `core/config.py` (heredado de C-01); confirmar fixture de DB de test en `tests/conftest.py`
- [x] 1.3 Confirmar que `alembic/env.py` (async) descubre `Base.metadata` y puede generar/aplicar migraciones

## 2. Cifrado PII AES-256 (RED → GREEN → TRIANGULATE)

- [x] 2.1 RED: `tests/test_pii_encryption.py` — round-trip `decrypt_pii(encrypt_pii(x)) == x` (falla: helper no existe)
- [x] 2.2 GREEN: implementar `encrypt_pii`/`decrypt_pii` en `core/security.py` con AESGCM (clave = `encryption_key.encode()`, validar 32 bytes), formato `base64(nonce||ciphertext||tag)`, nonce aleatorio de 96 bits
- [x] 2.3 TRIANGULATE: ciphertext ≠ plaintext; dos cifrados del mismo plaintext difieren (nonce aleatorio); ambos descifran al original
- [x] 2.4 TRIANGULATE: descifrar ciphertext manipulado lanza error (integridad GCM); clave que no produce 32 bytes falla explícito
- [x] 2.5 Verificar que el helper NO loggea plaintext ni ciphertext (revisión + test de ausencia de log)
- [x] 2.6 RED→GREEN: `EncryptedString` (SQLAlchemy `TypeDecorator`) que cifra en `process_bind_param` y descifra en `process_result_value`; test de round-trip vía ORM (DB en columna = ciphertext, valor leído = plaintext)

## 3. Mixins base de dominio (RED → GREEN → TRIANGULATE)

- [x] 3.1 RED: `tests/test_mixins.py` — un modelo de prueba que hereda los mixins expone `id` UUID v4 antes del flush (falla: mixins no existen)
- [x] 3.2 GREEN: implementar `UUIDPrimaryKeyMixin` (`id` UUID v4, `default=uuid4`, PK), `TimestampMixin` (`created_at`, `updated_at` con `onupdate`), `SoftDeleteMixin` (`deleted_at` nullable) y `TenantMixin` (`tenant_id` FK→`tenants.id`, NOT NULL, indexado) en `models/mixins.py` (re-exportados desde `core/tenancy.py`)
- [x] 3.3 TRIANGULATE timestamps: `created_at`/`updated_at` seteados al crear; al actualizar `updated_at` cambia y `created_at` no
- [x] 3.4 TRIANGULATE: insertar entidad de dominio sin `tenant_id` → NOT NULL violation; `deleted_at` nulo en registro nuevo
- [x] 3.5 Verificar que el `tenant_id` queda indexado (inspección del schema/metadata)

## 4. Modelo Tenant + Migración 001 (RED → GREEN → TRIANGULATE)

- [x] 4.1 RED: `tests/test_tenant_model.py` — crear `Tenant` con `slug`+`nombre` persiste con UUID v4, `estado`=Activo, timestamps (falla: modelo no existe)
- [x] 4.2 GREEN: implementar `Tenant` en `models/tenant.py` heredando `UUIDPrimaryKeyMixin + TimestampMixin + SoftDeleteMixin` (NO `TenantMixin`); columnas `slug` (unique, not null), `nombre` (not null), `estado` (enum Activo|Inactivo, default Activo)
- [x] 4.3 GREEN: registrar `Tenant` en `models/__init__.py` para que Alembic lo descubra
- [x] 4.4 GREEN: generar y editar `alembic/versions/001_tenant.py` — crea SOLO la tabla `tenants` (columnas D1 + unique de `slug` + índices base); `down_revision = None`
- [x] 4.5 TRIANGULATE: `slug` duplicado → uniqueness violation; tabla `tenants` no tiene columna `tenant_id` pero sí `created_at`/`updated_at`/`deleted_at`
- [x] 4.6 TRIANGULATE: cambiar `estado` a Inactivo persiste y refresca `updated_at` sin borrar la fila
- [x] 4.7 Verificar migración: `alembic upgrade head` crea `tenants` con unique de `slug` y ninguna otra tabla de dominio; `alembic downgrade base` la elimina limpio

## 5. Repository genérico tenant-scoped (RED → GREEN → TRIANGULATE)

- [x] 5.1 RED: `tests/test_base_repository.py` — repo con contexto de tenant A lista solo filas de A (falla: repo no existe). Usar un modelo de prueba con el mixin completo + su tabla de test
- [x] 5.2 GREEN: implementar `BaseRepository[ModelT]` en `repositories/base.py` recibiendo `AsyncSession` + `tenant_id`; métodos `get_by_id`, `list`, `add`, `soft_delete`, `exists`, todos con `WHERE tenant_id = :tenant_id AND deleted_at IS NULL` por defecto
- [x] 5.3 GREEN: `add` setea `tenant_id` desde el contexto del repo; si el objeto trae `tenant_id` distinto → error (defensa cross-tenant write)
- [x] 5.4 TRIANGULATE aislamiento: sembrar tenant A y B; `get_by_id` de un id de B desde contexto A devuelve None (no la fila de B); `list` desde A no incluye filas de B
- [x] 5.5 TRIANGULATE write: `add` sin `tenant_id` explícito estampa el del contexto; `add` con `tenant_id` de B en contexto A falla y no persiste nada
- [x] 5.6 TRIANGULATE soft delete: `soft_delete` setea `deleted_at`; lecturas por defecto no traen la fila; query directa a la tabla la encuentra con `deleted_at` no nulo (sin DELETE físico)
- [x] 5.7 Documentar que el bypass de scope (operaciones de plataforma / repo de `Tenant`) es explícito y excepcional, nunca la ruta por defecto

## 6. Completar slots core/ y cierre

- [x] 6.1 Completar `core/tenancy.py`: re-exportar mixins + resolver base de tenant (a partir de un `tenant_id` provisto server-side; la extracción del claim JWT es C-03)
- [x] 6.2 Confirmar que `core/security.py` solo agregó el cifrado PII (JWT/Argon2/2FA intactos → C-03) y que `dependencies.py` no implementó `get_tenant` real todavía (depende de JWT de C-03)
- [x] 6.3 Correr la suite completa con DB real; verificar cobertura ≥80% líneas y ≥90% en reglas de negocio (aislamiento, soft delete, cifrado)
- [x] 6.4 Verificar ≤500 LOC por archivo backend en todos los archivos nuevos/modificados
- [x] 6.5 Revisión de seguridad (governance CRÍTICO): scope de tenant ON por defecto, sin DELETE físico, PII nunca en claro en logs/respuestas; surfacear para aprobación humana
