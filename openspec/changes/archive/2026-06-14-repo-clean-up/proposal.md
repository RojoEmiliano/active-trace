# Proposal: repo-clean-up

**Change**: `repo-clean-up`
**Type**: maintenance (no feature changes)
**Governance**: BAJO (structural hygiene; no domain logic changes)
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

The repository has accumulated structural debt across the backend, frontend, and
infra layers: a stray pip artifact under version control, two competing worker
packages (one of them a no-op that docker-compose actually runs), inconsistent
naming conventions, a layer violation in `InboxRepository`, hidden cross-feature
coupling in the frontend, and several config/tooling mismatches.

None of this breaks production today, but each item is a trap for the next
developer: docker-compose runs a worker that does nothing, repository imports
fail because of a naming mismatch, and new modules don't know which of two
organization patterns to follow. The cost compounds — every new feature added on
top of an ambiguous convention deepens the drift.

**Why now**: the project is at GATE 4 with three parallel agents about to fan out
(Backend Core / Backend Aux / Frontend). Fixing the conventions and removing the
dead paths *before* that fan-out prevents the drift from being copied into 20+ new
files. This is the cheapest possible moment to pay down this debt.

**Success looks like**:
- Zero stray/dead files under version control.
- One worker package, one startup path, ADR-003 closed.
- Repository naming, frontend shared-hook imports, and test config each have a
  single source of truth.
- `InboxRepository` respects the layering contract (rule #11).
- docker-compose and tooling configs reflect reality (no deprecated keys, no
  hardcoded secrets, no broken package discovery).

---

## 2. Scope (grouped by commit)

All 19 findings ship in **one maintenance PR**, organized into logical commits so
review stays focused and any single commit can be reverted in isolation.

### Commit 1 — `chore(repo): remove stray and dead files`
- **F1 [HIGH]** `git rm backend/=42.0.0` — stray pip redirect artifact.
- **F12 [LOW]** `git rm frontend/src/features/auth/components/.gitkeep` — dir now
  has `SessionProvider.tsx`; placeholder is dead.
- **F16 [LOW]** Move `backend/.agents/skills/two-factor-authentication-best-practices/`
  to root `.agents/skills/`.
- **F17 [LOW]** Add `.engram/` to `.gitignore` and `git rm -r --cached .engram/`.

### Commit 2 — `refactor(comunicacion): consolidate worker, close ADR-003`
- **F2 [MEDIUM]** Delete `backend/app/workers/` (the no-op package, incl. dead
  ADR-003 reference — covers **F14**). Remove the `worker` service from
  `docker-compose.yml`. The real worker (`backend/workers/comunicaciones_worker.py`)
  already starts via FastAPI lifespan when `n8n_webhook_url` is set — that is the
  intended single startup path.
- Write/close **ADR-003** documenting the decision: *"async worker embebido en el
  lifespan de FastAPI"* — status Accepted/Closed.
- **F15 [LOW]** Add `"workers*"` to `[tool.setuptools.packages.find].include` in
  `backend/pyproject.toml` so the real worker package is discoverable on
  `pip install -e .`.

### Commit 3 — `fix(config): cors, env vars, makefile path`
- **F4 [MEDIUM]** Add `cors_allowed_origins: list[str]` to `Settings`
  (`app/core/config.py`), default `["*"]` for dev, read it in
  `_register_middleware()` instead of the hardcoded wildcard. Remove the TODO.
- **F11 [LOW]** Fix `Makefile`: `env.example` → `.env.example`.
- **F13 [LOW]** Add `N8N_WEBHOOK_URL` and `WORKER_INTERVAL_SECONDS` (commented)
  to `backend/.env.example`.

### Commit 4 — `chore(infra): docker-compose hygiene`
- **F18 [LOW]** Replace hardcoded `changeme` credentials with
  `${POSTGRES_PASSWORD:-changeme}` variable substitution.
- **F19 [LOW]** Remove the deprecated `version: "3.9"` key.

### Commit 5 — `refactor(repositories): naming + layering`
- **F8 [MEDIUM]** Rename `fecha_academica_repository.py` →
  `fecha_academica_repo.py`, `programa_materia_repository.py` →
  `programa_materia_repo.py`, `inbox_repository.py` → `inbox_repo.py`. Update all
  imports.
- **F7 [MEDIUM]** Make `InboxRepository` extend `BaseRepository[HiloMensaje]`;
  remove the `from fastapi import HTTPException` import; move the
  `HTTPException(404)` raise from the repo to `inbox_service.py`.

### Commit 6 — `refactor(frontend): shared hooks + test config`
- **F9 [MEDIUM]** Move `useMaterias`, `useCohortes`, `useUsuariosAdmin` from
  `@/features/admin/hooks/useAdmin` to `@/shared/hooks/`, re-export, and update
  the ~5 consuming features (`guardias`, `coordinacion`, `inbox`, `finanzas`).
  Remove `shared/hooks/.gitkeep`.
- **F5 [MEDIUM]** Extract `createTestQueryClient()` to
  `frontend/src/tests/utils/createTestQueryClient.ts`; import in the 4–5 test
  helpers.
- **F10 [MEDIUM]** Extract `BASE_URL` to `frontend/src/tests/config.ts`; import
  it in the 15 feature test files (and `mocks/handlers.ts`).

### Commit 7 — `chore(migrations): rename to date-prefixed convention`
- **F3 [MEDIUM]** Rename the 8 numeric-only migrations to the date-prefixed
  convention and resolve the `013_*` filename collision. **Cosmetic only** — the
  Alembic DAG is chained by `revision`/`down_revision` IDs, not filenames, so no
  revision IDs change.

### Commit 8 (decision-dependent) — see §5
- **F6 [MEDIUM]** Self-contained module packages. Recommended path: **ADR
  documenting the flat layout as the canonical convention + migrate the 3
  outliers**. Pending user decision (§5).

---

## 3. Out of scope

- **No feature changes.** No new endpoints, no behavior changes, no schema
  changes. Migrations are renamed, never rewritten; revision IDs are untouched.
- **No worker logic changes.** We consolidate to the real worker and the lifespan
  startup path; we do not modify the worker's behavior, retry logic, or queue
  semantics.
- **No CORS policy tightening for prod.** We add the *mechanism*
  (`cors_allowed_origins` setting) and keep `["*"]` as the dev default. Choosing
  prod origins is an ops/deploy decision, not part of this change.
- **No test coverage expansion.** We deduplicate test helpers; we do not add new
  tests beyond what's needed to keep the suite green after refactors.
- **No dependency upgrades.** `pyproject.toml` change is limited to package
  discovery (`include`), not version bumps.
- **No RBAC, tenancy, or auth changes.**

---

## 4. Risks

| Risk | Finding | Mitigation |
|------|---------|------------|
| **Migration renames break Alembic if revision IDs touched.** | F3 | Rename *files only*; never edit `revision`/`down_revision`. Verify `alembic history` and `alembic upgrade head` on a fresh DB before/after. |
| **`013_*` collision resolution picks wrong order.** | F3 | The DAG order comes from `down_revision`, not filename. Read both files' `down_revision` to assign correct date-prefix ordering; the rename must preserve the existing chain. |
| **Cross-feature hook move breaks imports across 5 features.** | F9 | Move + re-export in one atomic commit; run `tsc --noEmit` and the frontend test suite. Keep a thin re-export in the old `admin/hooks` path only if needed to avoid a wide blast radius (decide during apply). |
| **`InboxRepository` refactor changes error surface.** | F7 | Moving the 404 raise to the service must preserve the same HTTP response. Add/keep a test asserting the 404 path still returns `404` with the same detail. Extending `BaseRepository` adds tenant scoping — verify existing inbox queries already scope by tenant so behavior is unchanged. |
| **Repository renames miss an import.** | F8 | Grep for every `_repository` import before renaming; run backend test suite + import smoke after. |
| **Deleting `backend/app/workers/` breaks an unknown importer.** | F2 | Grep for `app.workers` references repo-wide before deletion; the no-op is only referenced by docker-compose, which is removed in the same commit. |
| **docker-compose var substitution changes dev onboarding.** | F18 | Keep `:-changeme` default so `docker compose up` still works with zero env setup. |

**Sequencing note**: commits 1–4 are independent and low-risk. Commits 5–7 carry
the real refactor risk and should each be verified (tests green) before moving on.
Commit 8 only proceeds after the §5 decision.

---

## 5. Decision required — Finding #6 (self-contained modules)

`tareas/`, `encuentros/`, `guardias/` are self-contained packages (own
`models.py`, `repository.py`, `service.py`, `schemas.py`, `router.py`). Every
other module uses the **flat layout**: models in `app/models/` (24 files), repos
in `app/repositories/`, services in `app/services/`. `app/models/__init__.py`
already carries a workaround (`from app.tareas.models import ...  # noqa: F401`)
to register the module models with Alembic.

### Evidence
- Flat layout is the **dominant** pattern: 24 model files + a full
  `repositories/` and `services/` tree vs 3 self-contained outliers.
- The flat layout *already* contains `encuentros.py` and `guardia.py` model
  files — so for at least two of the three outliers, models exist in **both**
  places, which is actively confusing.
- CLAUDE.md and `docs/ARQUITECTURA.md` describe the flat Clean Architecture
  layout (Routers → Services → Repositories → Models) as the project contract.

### Option A — Document the exception via ADR (cheap, low-risk)
Write an ADR stating "self-contained modules are an accepted exception for
`tareas/encuentros/guardias`" and stop.
- **Pro**: zero code movement, zero regression risk, ships today.
- **Con**: *enshrines two competing patterns as both-valid*. The next developer
  still doesn't have a single rule. The duplicate `encuentros.py`/`guardia.py`
  model files remain. The Alembic registration workaround stays. This documents
  the drift rather than removing it — it's a band-aid, not a fix, and it
  contradicts the contract in CLAUDE.md.

### Option B — Migrate the 3 outliers to flat layout (the right fix)
Move models → `app/models/`, repos → `app/repositories/`, services →
`app/services/`, schemas → `app/schemas/`, routers → `app/routers/`; delete the
self-contained packages; remove the `models/__init__.py` workaround.
- **Pro**: **one** canonical convention, matching CLAUDE.md and the other 21
  modules. Removes the duplicate model files and the Alembic workaround. New
  modules now have an unambiguous template — critical given the imminent
  3-agent fan-out.
- **Con**: larger diff, real regression risk (imports, Alembic registration,
  router wiring), needs full backend suite green. The migration is mechanical
  but touches ~15–18 files.

### Recommendation: **Option B**, but as a *separate follow-up change*, not in this PR.

Rationale: this maintenance PR is `single-pr` and already large. Option B is the
only fix that actually resolves the ambiguity (Option A merely blesses it), and
the imminent agent fan-out makes a single canonical layout valuable. But Option B
is a structural migration with genuine regression risk that deserves its own
focused review and test cycle — bundling it into a 7-commit hygiene PR would blow
the review budget and couple a risky refactor to trivial cleanups.

**Proposed resolution**:
1. In *this* PR, write the ADR declaring the **flat layout as canonical** and
   note the 3 outliers as a tracked migration debt (commit 8 = ADR only).
2. Open a follow-up change `flat-layout-migration` to execute Option B with its
   own spec/design/tasks and a dedicated test pass.

If the user prefers to keep this a true one-shot, fold the Option B migration into
commit 8 of this PR and accept the larger review surface. **Awaiting user decision
on whether Option B runs here (commit 8) or as a follow-up change.**

---

## 6. Next phases

- `sdd-spec` and `sdd-design` can run in parallel from this proposal.
- `sdd-design` should resolve §5 (ADR content + whether Option B is in-scope here).
