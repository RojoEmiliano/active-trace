# repo-clean-up Specification

**Change**: repo-clean-up | **Type**: maintenance | **Governance**: BAJO

## Purpose

Define what MUST be true after the repo-clean-up change is applied across 8 commit groups. This spec describes observable outcomes only — no implementation detail.

---

## Requirements

### Requirement: Dead File Removal

The repository MUST NOT contain `backend/=42.0.0` (stray pip artifact) or `backend/app/api/v1/auth/.gitkeep`.

#### Scenario: Stray pip artifact absent

- GIVEN the repo-clean-up branch is checked out
- WHEN `find backend/ -name "=42.0.0"` is executed
- THEN no file is returned

#### Scenario: .gitkeep absent

- GIVEN the repo-clean-up branch is checked out
- WHEN `find backend/ -name ".gitkeep"` is executed
- THEN no file is returned

---

### Requirement: Worker Consolidation

`backend/app/workers/` MUST be deleted. The `worker` service entry MUST NOT exist in `docker-compose.yml`. An ADR (ADR-003) MUST exist documenting the decision to embed the async worker in the FastAPI lifespan. `pyproject.toml` packages.find MUST include `workers*` so future package discovery does not break.

#### Scenario: workers package removed

- GIVEN the repo-clean-up branch is checked out
- WHEN `ls backend/app/workers/` is executed
- THEN the command returns a non-zero exit code (directory absent)

#### Scenario: docker-compose has no worker service

- GIVEN the repo-clean-up branch is checked out
- WHEN `docker-compose config --services` is executed
- THEN `worker` is NOT in the output

#### Scenario: ADR-003 exists and is closed

- GIVEN the repo-clean-up branch is checked out
- WHEN `cat docs/adr/003-*.md` is read
- THEN the file contains status `Accepted` and records the decision "async worker embedded in FastAPI lifespan"

---

### Requirement: Config and Infra Hygiene

`docker-compose.yml` MUST use environment variable substitution (`${POSTGRES_PASSWORD:-changeme}`) for all credentials — no hardcoded secrets. The deprecated `version:` key MUST be absent. `Makefile` MUST reference `.env.example` (not `env.example`). `.env.example` MUST declare `N8N_WEBHOOK_URL` and `WORKER_INTERVAL_SECONDS`.

#### Scenario: No hardcoded credentials

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep -n "password" docker-compose.yml` is executed
- THEN every match uses `${...}` substitution syntax

#### Scenario: version key absent

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep -n "^version:" docker-compose.yml` is executed
- THEN no match is returned

#### Scenario: Makefile points to correct env file

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep "env.example" Makefile` is executed
- THEN the result contains `.env.example` (with the leading dot)

#### Scenario: .env.example declares required vars

- GIVEN the repo-clean-up branch is checked out
- WHEN `.env.example` is read
- THEN `N8N_WEBHOOK_URL` and `WORKER_INTERVAL_SECONDS` are both present

---

### Requirement: Repository Layer Naming

The three backend repository files that use the `_repository.py` suffix MUST be renamed to `_repo.py`. All import sites MUST be updated so the application starts without `ImportError`.

#### Scenario: Old suffix absent

- GIVEN the repo-clean-up branch is checked out
- WHEN `find backend/ -name "*_repository.py"` is executed
- THEN no file is returned

#### Scenario: Application starts cleanly

- GIVEN the renamed files are in place and imports updated
- WHEN `uvicorn app.main:app --dry-run` (or equivalent import check) is executed
- THEN exit code is 0

---

### Requirement: InboxRepository Layer Compliance

`InboxRepository` MUST extend `BaseRepository`. `InboxRepository` MUST NOT import or raise `HTTPException` directly. HTTP error responses for 404 (message thread not found) MUST be raised in `inbox_service.py`.

#### Scenario: InboxRepository inherits BaseRepository

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep "class InboxRepository" backend/app/repositories/inbox_repo.py` is executed
- THEN the result shows `InboxRepository(BaseRepository[...])`

#### Scenario: No HTTPException in repository

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep "HTTPException" backend/app/repositories/inbox_repo.py` is executed
- THEN no match is returned

#### Scenario: 404 raised in service

- GIVEN a message thread ID that does not exist
- WHEN the inbox service method is called
- THEN `HTTPException(status_code=404)` is raised from `inbox_service.py`, not from the repository

---

### Requirement: Frontend Shared Hooks

`useMaterias`, `useCohortes`, and `useUsuariosAdmin` MUST reside under `frontend/src/shared/hooks/`. No feature module under `@/features/admin/` MUST export or re-export these hooks as their primary definition. All import sites across all feature modules MUST resolve to `@/shared/hooks/`.

#### Scenario: Hooks present in shared location

- GIVEN the repo-clean-up branch is checked out
- WHEN `ls frontend/src/shared/hooks/` is executed
- THEN `useMaterias`, `useCohortes`, and `useUsuariosAdmin` (files or exports) are present

#### Scenario: No broken imports

- GIVEN the hooks are moved and imports updated
- WHEN `tsc --noEmit` is executed in `frontend/`
- THEN exit code is 0 with no TS errors related to these hooks

#### Scenario: No primary definition remains in admin feature

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep -rn "export.*function useMaterias\|export.*function useCohortes\|export.*function useUsuariosAdmin" frontend/src/features/admin/` is executed
- THEN no match is returned

---

### Requirement: Frontend Test Utilities

`createTestQueryClient` MUST be defined in a single shared test utility file (e.g. `frontend/tests/utils.ts` or equivalent). `BASE_URL` (or equivalent base URL constant used in tests) MUST be extracted to `frontend/tests/config.ts`. No test file MUST define `createTestQueryClient` inline.

#### Scenario: Shared test util exists

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep -rn "createTestQueryClient" frontend/tests/` is executed
- THEN the definition appears in exactly one file

#### Scenario: BASE_URL constant centralised

- GIVEN the repo-clean-up branch is checked out
- WHEN `cat frontend/tests/config.ts` is read
- THEN a `BASE_URL` (or named equivalent) constant is present

#### Scenario: No inline duplicate definitions

- GIVEN the repo-clean-up branch is checked out
- WHEN `grep -rn "createTestQueryClient" frontend/src/` is executed
- THEN no definition (only imports) is found

---

### Requirement: Migration File Naming Convention

All Alembic migration files MUST follow the `YYYYMMDD_NNN_<slug>.py` date-prefix convention. No two migration files MUST share the same numeric prefix. Revision IDs (`revision`, `down_revision`) inside each file MUST remain unchanged.

#### Scenario: All files are date-prefixed

- GIVEN the repo-clean-up branch is checked out
- WHEN `ls backend/alembic/versions/` is executed
- THEN every file matches `^\d{8}_\d+_.*\.py$`

#### Scenario: 013_ collision resolved

- GIVEN the repo-clean-up branch is checked out
- WHEN `ls backend/alembic/versions/ | grep "_013_\|^013_"` is executed
- THEN at most one file matches (or both match distinct date prefixes)

#### Scenario: Revision IDs untouched

- GIVEN the renamed migration files
- WHEN `alembic history` is executed
- THEN the full chain is present with no missing or duplicate revisions

#### Scenario: Upgrade succeeds on clean DB

- GIVEN a fresh empty PostgreSQL test database
- WHEN `alembic upgrade head` is executed
- THEN exit code is 0 and all migrations apply without error

---

### Requirement: Flat Layout Migration (tareas / encuentros / guardias)

The self-contained packages `backend/app/tareas/`, `backend/app/encuentros/`, and `backend/app/guardias/` MUST be dissolved. Their models, services, repositories, and routers MUST be relocated to the canonical flat directories: `app/models/`, `app/services/`, `app/repositories/`, `app/api/v1/routers/`. Duplicate model files (encuentros.py, guardia.py already in `app/models/`) MUST be consolidated to a single canonical file — no duplication. Router registrations in `app/main.py` or the API router MUST reference the relocated files. The `__init__.py` Alembic-registration workaround in `app/models/` MUST be removed once consolidation eliminates the need for it.

#### Scenario: Self-contained packages absent

- GIVEN the repo-clean-up branch is checked out
- WHEN `ls backend/app/tareas backend/app/encuentros backend/app/guardias` is executed
- THEN all three commands return non-zero (directories absent)

#### Scenario: Models present in flat location

- GIVEN the migration is complete
- WHEN `ls backend/app/models/` is executed
- THEN `tarea.py`, `encuentro.py`, and `guardia.py` (or equivalent consolidated names) are present exactly once

#### Scenario: No duplicate model definitions

- GIVEN the migration is complete
- WHEN `grep -rn "class Tarea\|class Encuentro\|class Guardia" backend/app/` is executed
- THEN each class name appears in exactly one file

#### Scenario: Routers registered correctly

- GIVEN the migration is complete
- WHEN the application starts (`uvicorn app.main:app`)
- THEN all previously available endpoints under `/tareas`, `/encuentros`, and `/guardias` paths respond with the same HTTP status codes as before

#### Scenario: No broken imports after migration

- GIVEN all imports updated to flat paths
- WHEN `python -c "from app.main import app"` is executed from `backend/`
- THEN exit code is 0

#### Scenario: Alembic __init__ workaround removed

- GIVEN the migration is complete
- WHEN `grep -n "workaround\|force.*import\|noqa.*alembic" backend/app/models/__init__.py` is executed
- THEN no match is returned (workaround lines absent)
