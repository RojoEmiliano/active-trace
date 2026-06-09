## ADDED Requirements

### Requirement: Tenant root entity

The system SHALL provide a `Tenant` entity, persisted in the `tenants` table, that acts as the root of multi-tenant isolation. The `tenants` table SHALL be the only domain table that does NOT carry a `tenant_id` column (a tenant is not scoped by itself). Each `Tenant` SHALL have a UUID v4 primary key (`id`), a unique URL-safe `slug`, a human-readable `nombre`, and an `estado` lifecycle value (Activo | Inactivo) defaulting to Activo.

#### Scenario: Create a tenant with valid attributes

- **WHEN** a `Tenant` is created with a unique `slug` and a `nombre`
- **THEN** it is persisted with a generated UUID v4 `id`, `estado` = Activo, and populated `created_at` / `updated_at` timestamps

#### Scenario: Slug uniqueness is enforced

- **WHEN** a second `Tenant` is created with a `slug` that already exists
- **THEN** the database rejects it with a uniqueness violation and the duplicate is not persisted

#### Scenario: Tenant table carries no tenant_id

- **WHEN** the `tenants` table schema is inspected
- **THEN** it has no `tenant_id` column (it is the isolation root) but it does have `created_at`, `updated_at` and `deleted_at`

### Requirement: Tenant lifecycle state

A `Tenant` SHALL expose an `estado` of Activo or Inactivo. The state SHALL be modifiable without deleting the record.

#### Scenario: Deactivate a tenant

- **WHEN** an existing tenant's `estado` is set to Inactivo
- **THEN** the record persists with `estado` = Inactivo and `updated_at` is refreshed, and the row is not removed

### Requirement: Tenant migration 001

The system SHALL create the `tenants` table via a single Alembic migration `001` that creates ONLY the `tenants` table, its unique constraint on `slug`, and its base indexes. No other domain table SHALL be created in this migration.

#### Scenario: Apply migration 001

- **WHEN** `alembic upgrade head` is run on an empty database
- **THEN** the `tenants` table exists with columns `id`, `slug`, `nombre`, `estado`, `created_at`, `updated_at`, `deleted_at` and a unique index on `slug`, and no other domain table is created

#### Scenario: Rollback migration 001

- **WHEN** `alembic downgrade base` is run
- **THEN** the `tenants` table is dropped cleanly
