## Why

C-01 dejó el esqueleto ejecutable (FastAPI + SQLAlchemy async + DB) con los slots transversales de `core/` reservados pero vacíos. Antes de poder modelar cualquier entidad de dominio (usuarios, materias, calificaciones, liquidaciones), el sistema necesita su cimiento de datos: la raíz `Tenant`, el mixin base que toda tabla de dominio hereda, el repository genérico que garantiza el aislamiento multi-tenant **por defecto**, y la utilidad de cifrado AES-256 para la PII. Sin esta base, cualquier modelo posterior repetiría (y eventualmente rompería) las invariantes de seguridad fundacionales: aislamiento de tenant, soft delete y cifrado en reposo.

Es el cimiento de datos del producto y un dominio **CRÍTICO**: un fallo en el scope de tenant o en el cifrado es una fuga de datos entre instituciones o de PII sensible, no un bug cosmético.

## What Changes

- **Modelo `Tenant`** raíz (tabla `tenants`): UUID v4 como PK, `slug` único, `nombre`, `estado`, timestamps y soft delete. Es la única tabla que **no** lleva `tenant_id` (es la raíz del aislamiento).
- **Mixin base de dominio** (`TenantMixin` + `TimestampMixin` + soft delete): aporta `id` (UUID v4), `tenant_id` (FK → `tenants`, NOT NULL), `created_at`, `updated_at`, `deleted_at` (nullable). Toda entidad de dominio futura hereda de él.
- **Repository genérico** con scope de tenant **SIEMPRE activo por defecto**: cada query filtra por `tenant_id` y por `deleted_at IS NULL` sin que el llamador tenga que recordarlo. El bypass del scope es explícito, nunca implícito. Un query sin scope de tenant es un bug que falla en code review.
- **Utilidad de cifrado AES-256 en reposo** (`core/security.py` — solo el helper `encrypt`/`decrypt` de PII; JWT/Argon2 son C-03): cifra/descifra atributos marcados `[cifrado]` (DNI, CUIL, CBU, alias_cbu, email PII) usando `ENCRYPTION_KEY` de Settings. Nunca expone texto plano en logs ni respuestas.
- **Soft delete transversal**: `deleted_at TIMESTAMPTZ NULL` en todos los modelos de dominio; el borrado físico está prohibido. El repository genérico filtra por defecto los registros borrados y expone un `soft_delete()`.
- **Setup Alembic + Migración 001**: configura el entorno Alembic async (heredado de C-01) y crea la **única** migración de este change: `001_tenant` con **solo** la tabla `tenants`.
- **`core/tenancy.py`** se completa con el mixin y el resolver base de tenant (placeholder reservado en C-01).

## Capabilities

### New Capabilities
- `tenant-model`: la entidad raíz `Tenant` (tabla `tenants`), su ciclo de vida (estado activo/inactivo), unicidad de `slug`, soft delete y la migración Alembic 001 que la materializa.
- `domain-base-mixin`: el mixin base que toda entidad de dominio hereda — `id` UUID v4, `tenant_id` FK, timestamps `created_at`/`updated_at` y `deleted_at` para soft delete.
- `tenant-scoped-repository`: el repository genérico cuyo scope de tenant está activo por defecto en cada query; aislamiento garantizado (tenant A nunca ve datos de tenant B) y filtrado de soft delete por defecto.
- `pii-encryption`: la utilidad de cifrado/descifrado AES-256 en reposo para atributos PII, con round-trip determinista y prohibición de exponer texto plano en logs o respuestas.

### Modified Capabilities
<!-- Ninguna. C-01 no archivó specs en openspec/specs/; este change introduce capacidades nuevas, no modifica requisitos existentes. -->

## Impact

- **Código backend nuevo/llenado**:
  - `backend/app/models/tenant.py` (modelo `Tenant`).
  - `backend/app/models/mixins.py` (o dentro de `core/tenancy.py`): `TenantMixin`, `TimestampMixin`, `SoftDeleteMixin`.
  - `backend/app/core/tenancy.py`: completado (mixin + resolver base de tenant).
  - `backend/app/core/security.py`: helper `encrypt_pii`/`decrypt_pii` AES-256 (solo PII; JWT/Argon2 → C-03).
  - `backend/app/repositories/base.py`: `BaseRepository` genérico tenant-scoped.
  - `backend/alembic/versions/001_*.py`: migración de la tabla `tenants`.
- **Tests nuevos** (DB real, sin mocks): aislamiento multi-tenant, soft delete, round-trip de cifrado AES-256, mixin de timestamps.
- **Configuración**: usa `ENCRYPTION_KEY` (32 chars, ya validado en `core/config.py` de C-01). No agrega variables nuevas.
- **Dependencias**: agrega la librería de cifrado (p. ej. `cryptography`) a `pyproject.toml` si no estaba.
- **Habilita** los changes que modelan dominio: C-03 (auth/usuarios), C-04 (RBAC), C-05 (audit-log), C-06 (estructura académica) y siguientes heredan el mixin y el repository.
- **Governance CRÍTICO**: las decisiones de scope de tenant, soft delete y cifrado requieren aprobación humana explícita antes de escribir código en apply.
