## ADDED Requirements

### Requirement: Generic repository scopes every query by tenant by default

The system SHALL provide a generic base repository that is constructed with the database session and the current `tenant_id` (resolved server-side, never from a client-supplied business parameter). Every read operation SHALL automatically apply `WHERE tenant_id = :tenant_id`. There SHALL be no default code path that reads domain data without the tenant scope.

#### Scenario: Reads are tenant-scoped

- **WHEN** a repository constructed with tenant A's context lists or fetches records
- **THEN** only records whose `tenant_id` equals tenant A are returned

#### Scenario: Tenant A cannot read tenant B's record by id

- **WHEN** a repository in tenant A's context fetches by id a record that belongs to tenant B
- **THEN** the repository returns no record (not found), and never returns tenant B's row

### Requirement: Writes are bound to the repository's tenant context

The generic repository SHALL set `tenant_id` on persisted entities from its own tenant context and SHALL NOT trust a `tenant_id` carried by the incoming object. If an object is added carrying a `tenant_id` different from the repository's context, the operation SHALL fail.

#### Scenario: Add stamps the context tenant

- **WHEN** an entity without an explicit `tenant_id` is added through a repository in tenant A's context
- **THEN** the persisted entity has `tenant_id` = tenant A

#### Scenario: Cross-tenant write is rejected

- **WHEN** an entity carrying tenant B's `tenant_id` is added through a repository in tenant A's context
- **THEN** the operation fails and nothing is persisted for tenant B

### Requirement: Reads exclude soft-deleted records by default

The generic repository SHALL exclude records with a non-null `deleted_at` from all default read operations.

#### Scenario: Soft-deleted records are hidden by default

- **WHEN** a record is soft-deleted and the repository then lists records
- **THEN** the soft-deleted record is not included in the results

### Requirement: Soft delete instead of physical delete

The generic repository SHALL provide a soft-delete operation that sets `deleted_at` to the current time, and SHALL NOT issue a physical SQL DELETE for domain records.

#### Scenario: Soft delete preserves the row physically

- **WHEN** a record is soft-deleted through the repository
- **THEN** the row still exists in the table with a non-null `deleted_at`, and no physical DELETE was executed
