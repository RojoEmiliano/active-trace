## ADDED Requirements

### Requirement: Domain base mixin provides identity and tenant scope

The system SHALL provide a composable base mixin that every domain entity inherits. The mixin SHALL contribute: an `id` of type UUID v4 as primary key, a `tenant_id` column that is a NOT NULL foreign key to `tenants.id`, and the timestamp and soft-delete columns. The `tenant_id` column SHALL be indexed.

#### Scenario: A domain entity inherits the mixin

- **WHEN** a domain model is defined inheriting the base mixin and its table is created
- **THEN** the table has an `id` UUID primary key, a NOT NULL `tenant_id` foreign key to `tenants.id` with an index, `created_at`, `updated_at`, and `deleted_at` columns

#### Scenario: tenant_id is required on domain entities

- **WHEN** a domain entity that inherits the mixin is persisted without a `tenant_id`
- **THEN** the database rejects the insert with a NOT NULL violation

### Requirement: UUID v4 primary key generated client-side

The base mixin SHALL generate the `id` as a UUID v4 by default at object construction time (client-side), so the identifier is known before flush.

#### Scenario: id is available before flush

- **WHEN** a domain entity is instantiated but not yet flushed to the database
- **THEN** its `id` is already populated with a valid UUID v4

### Requirement: Timestamp columns

The base mixin SHALL set `created_at` on insert and SHALL update `updated_at` automatically on every update. `created_at` SHALL NOT change after creation.

#### Scenario: Timestamps on creation

- **WHEN** a domain entity is first persisted
- **THEN** both `created_at` and `updated_at` are set to the creation time

#### Scenario: updated_at changes on update

- **WHEN** a persisted domain entity is modified and saved
- **THEN** `updated_at` is refreshed to the modification time and `created_at` remains unchanged

### Requirement: Soft-delete column

The base mixin SHALL provide a nullable `deleted_at` timestamp column. A null `deleted_at` SHALL mean the record is active.

#### Scenario: New records are active

- **WHEN** a domain entity is created
- **THEN** its `deleted_at` is null
