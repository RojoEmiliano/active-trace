# Design: repo-clean-up

**Phase**: design | **Governance**: BAJO | **Delivery**: single PR (8 commits) | **Status**: designed

This design covers the HOW for the structural-debt cleanup. It resolves proposal §5 (F6 self-contained modules) as **IN SCOPE** per user decision: migrate `tareas/`, `encuentros/`, `guardias/` to the canonical flat layout in THIS PR.

---

## Architecture approach

No new patterns. This change **enforces the existing canonical layout** documented in `CLAUDE.md` / `docs/ARQUITECTURA.md`: a single Clean-Architecture flat layout where each concern lives in its own top-level package:

```
app/models/{name}.py            ORM models
app/repositories/{name}_repo.py  data access (tenant-scoped, extends BaseRepository)
app/services/{name}_service.py   business logic
app/schemas/{name}.py            Pydantic DTOs
app/api/v1/routers/{name}.py     HTTP routers
```

The three self-contained packages (`app/tareas/`, `app/encuentros/`, `app/guardias/`) are the ONLY deviation in the codebase. Flat is dominant (24 models, ~30 services, ~31 repos already flat). The cleanup dissolves the deviation rather than enshrining it via ADR.

Layering rule reaffirmed (rule #11): Routers → Services → Repositories → Models, unidirectional. The InboxRepository refactor (F7) closes the one place where a Repository reaches up into the HTTP layer.

---

## Component / data-flow map

No data flow changes. No schema changes. No endpoint contract changes. Every refactor is **import-path and file-location only**, plus one exception-ownership move (F7). The router registration graph in `app/main.py` stays identical in behavior; only the import source lines change for the three migrated modules.

---

## 1. Flat layout migration (F6) — the dominant work

### 1.1 Current state (verified)

| Package | Has own `models.py`? | Internal files | Registered in `main.py` |
|---|---|---|---|
| `app/encuentros/` | **No** — imports `app.models.encuentros` | `router, service, repository, schemas, __init__` | `from app.encuentros.router import router` |
| `app/guardias/` | **No** — imports `app.models.guardia` | `router, service, repository, schemas, __init__` | `from app.guardias.router import router` |
| `app/tareas/` | **Yes** — `app/tareas/models.py` (Tarea, ComentarioTarea, EstadoTarea) | `router, service, repository, schemas, models, __init__` | `from app.tareas.router import router` |

Key correction to the proposal's assumption: **there is NO model duplication.** `app/models/encuentros.py` and `app/models/guardia.py` are the *only* model definitions for those two domains — the packages already import from flat. The "duplication" risk only applies to `tareas`, whose models live in `app/tareas/models.py` and are pulled into the registry via the workaround at `app/models/__init__.py:109` (`from app.tareas.models import ...`).

So the migration is asymmetric:
- **encuentros / guardias**: move 4 files each (`router, service, repository, schemas`) into the flat dirs. No model move.
- **tareas**: move 4 files PLUS relocate `models.py` → `app/models/tarea.py` and fix the registry import.

### 1.2 Target file map

**encuentros** (model already flat — leave `app/models/encuentros.py` untouched):
```
app/encuentros/router.py      → app/api/v1/routers/encuentros.py
app/encuentros/service.py     → app/services/encuentro_service.py
app/encuentros/repository.py  → app/repositories/encuentro_repo.py
app/encuentros/schemas.py     → app/schemas/encuentro.py
app/encuentros/__init__.py    → delete (package removed)
```

**guardias** (model already flat — leave `app/models/guardia.py` untouched):
```
app/guardias/router.py      → app/api/v1/routers/guardias.py
app/guardias/service.py     → app/services/guardia_service.py
app/guardias/repository.py  → app/repositories/guardia_repo.py
app/guardias/schemas.py     → app/schemas/guardia.py
app/guardias/__init__.py    → delete
```

**tareas** (model moves too):
```
app/tareas/models.py     → app/models/tarea.py
app/tareas/router.py     → app/api/v1/routers/tareas.py
app/tareas/service.py    → app/services/tarea_service.py
app/tareas/repository.py → app/repositories/tarea_repo.py
app/tareas/schemas.py    → app/schemas/tarea.py
app/tareas/__init__.py   → delete
```

Naming follows the existing flat convention: singular `{domain}_service.py` / `{domain}_repo.py` / `{domain}.py` schema, plural router file matching the URL prefix (`encuentros.py`, `guardias.py`, `tareas.py` — consistent with `calificaciones.py`, `avisos.py`, etc.).

### 1.3 Import rewrites required

Internal cross-references inside the moved files (verified via grep):
- `app/tareas/router.py`: `from app.tareas.models` → `app.models.tarea`; `from app.tareas.schemas` → `app.schemas.tarea`; `from app.tareas.service` → `app.services.tarea_service`
- `app/tareas/service.py`: `from app.tareas.models` → `app.models.tarea`; `from app.tareas.repository` → `app.repositories.tarea_repo`; `from app.tareas.schemas` → `app.schemas.tarea`
- `app/tareas/schemas.py`: `from app.tareas.models` → `app.models.tarea`
- `app/tareas/repository.py`: `from app.tareas.models` → `app.models.tarea`
- `app/encuentros/router.py`: `from app.encuentros.schemas` → `app.schemas.encuentro`; `from app.encuentros.service` → `app.services.encuentro_service` (note: `from app.models.encuentros` and `from app.repositories.asignacion_repo` stay — already flat)
- `app/encuentros/service.py`: `from app.encuentros.repository` → `app.repositories.encuentro_repo`; `from app.encuentros.schemas` → `app.schemas.encuentro` (`from app.models.encuentros` stays)
- `app/guardias/router.py`: `from app.guardias.schemas` → `app.schemas.guardia`; `from app.guardias.service` → `app.services.guardia_service`
- `app/guardias/service.py`: `from app.guardias.repository` → `app.repositories.guardia_repo`; `from app.guardias.schemas` → `app.schemas.guardia`

Registry / app wiring:
- `app/models/__init__.py:109`: `from app.tareas.models import Tarea, ComentarioTarea, EstadoTarea` → `from app.models.tarea import Tarea, ComentarioTarea, EstadoTarea`. This **removes the cross-package workaround** — the registry now imports from `app.models.*` uniformly. (encuentros/guardia lines 85–92 already correct, untouched.)
- `app/main.py:128–132`:
  - `from app.encuentros.router import router as encuentros_router` → `from app.api.v1.routers.encuentros import router as encuentros_router`
  - `from app.guardias.router import router as guardias_router` → `from app.api.v1.routers.guardias import router as guardias_router`
  - `from app.tareas.router import router as tareas_router` → `from app.api.v1.routers.tareas import router as tareas_router`
  - `include_router(...)` lines stay unchanged (same variable names).

### 1.4 Test import updates (the real regression surface)

Tests import directly from the old packages. These MUST be rewritten in the same commit as the move (otherwise the suite breaks):
- `tests/tareas/*` — `helpers.py`, `test_comentarios.py`, `test_tarea_estado.py`, `test_tarea_create.py`, `test_listado.py`, `test_tarea_asignacion.py`: `from app.tareas.{models,service,repository,schemas}` → flat paths.
- `tests/guardias/test_service.py`: `from app.guardias.{schemas,service}` → `app.schemas.guardia` / `app.services.guardia_service`.
- `tests/encuentros/test_service.py`: `from app.encuentros.{schemas,service}` → `app.schemas.encuentro` / `app.services.encuentro_service`.

The test *directories* (`tests/tareas/`, `tests/encuentros/`, `tests/guardias/`) can stay where they are — test layout is grouped by domain and is not part of the app-package convention. Only the import lines inside them change.

### 1.5 Migration mechanics & ordering

Because `services` import `repositories` and `schemas`, and the router imports `service`, do each domain as an atomic unit: move all files for a domain + rewrite their internal imports + rewrite `main.py`/registry lines + rewrite that domain's test imports, all in one commit. Run the domain's tests before moving to the next domain. Use `git mv` to preserve history.

Risk: a stray import from old path left anywhere → `ImportError` at app startup. Mitigation: after all three domains migrated, grep the entire repo for `app.tareas`, `app.encuentros`, `app.guardias` — expected result is ZERO matches (the package dirs no longer exist). Then run the full suite + `python -c "import app.main"` as a smoke check.

Risk (SQLAlchemy mapper): moving `tareas/models.py` could break mapper configuration if any string-based relationship references the old module path. Verified: `Tarea` relationships use class-name strings (`"Usuario"`, `"ComentarioTarea"`), not module paths — safe. The `__tablename__` values (`tarea`, `comentario_tarea`) and enum `name=` are unchanged, so **no Alembic migration is needed** (table identity is preserved; only the Python import path changes).

---

## 2. InboxRepository refactor (F7)

### 2.1 Problem (verified)

`app/repositories/inbox_repository.py` imports `from fastapi import HTTPException` and `marcar_leido` raises `HTTPException(404)` (lines 21, 207). A Repository raising an HTTP exception violates rule #11 (HTTP concerns belong to the Router/Service boundary, not data access).

### 2.2 Tenant-scoping pre-check (BaseRepository compatibility)

Every InboxRepository query already filters by `self._tenant_id` and `deleted_at IS NULL` (verified across all 5 read methods). The models `HiloMensaje`, `MensajeInterno`, `ParticipanteHilo` carry `tenant_id` and (hilo/mensaje) `deleted_at`. So adopting `BaseRepository`'s default scoping introduces **no behavior change** for the generic methods.

Caveat: `BaseRepository[ModelT]` is bound to a SINGLE model (`get_by_id`, `list`, `add`, `soft_delete` operate on `self._model`). InboxRepository spans THREE models and has bespoke multi-model queries (joins on `ParticipanteHilo`). The generic CRUD surface is a poor fit for most inbox methods.

### 2.3 Decision — ADR-INBOX-01

**Do NOT force InboxRepository to extend `BaseRepository[SomeModel]`.** It is a legitimate multi-aggregate repository (hilo + mensaje + participante). Forcing a single `ModelT` would either pick an arbitrary model or require fighting the generic API. The proposal's "extend BaseRepository" goal is satisfied in spirit by the rule it was protecting: **no HTTP concerns in the repository.**

Concretely:
1. **Remove** `from fastapi import HTTPException` from `inbox_repository.py`.
2. **Change `marcar_leido`** to NOT raise. It already calls `get_mensaje_del_hilo` which returns `None` for a missing/cross-tenant/deleted message. Make `marcar_leido` return `MensajeInterno | None` (return `None` when the message is not found instead of raising).
3. **Move the 404 to `inbox_service.marcar_leido`**: after calling the repo, if the result is `None`, raise `HTTPException(status_code=404, detail="Mensaje no encontrado en el hilo")`. This preserves the EXACT same HTTP response (status 404, same detail string) — no contract change for the endpoint at `PATCH /api/v1/inbox/{hilo_id}/mensajes/{mensaje_id}/leer`.

Rejected alternative — *make InboxRepository extend `BaseRepository[HiloMensaje]`*: rejected because the repo's primary operations are multi-model and the generic CRUD methods would be unused dead surface or actively misleading. The rule being enforced (#11) is about the HTTP-leak, not about literal inheritance.

Rejected alternative — *raise a domain exception (e.g. `MensajeNotFoundError`) in the repo and translate in the service*: viable and cleaner long-term, but introduces a new exception type and a translation layer for a single call site. For a BAJO-governance cleanup this is over-engineering; return-`None` + service-raises matches the existing pattern already used by `responder_hilo` (`get_hilo_si_participante` returns `None`, service raises 403). Consistency wins.

### 2.4 Resulting flow
```
Router (inbox.py)  →  Service (inbox_service.marcar_leido)  →  Repo (returns Mensaje | None)
                          └─ if None → raise HTTPException(404)   └─ pure data access, no HTTP
```

---

## 3. Repository filename normalization (F8)

Rename 3 files from `_repository.py` to `_repo.py` (dominant convention — 28 of 31 repos already use `_repo.py`):
```
app/repositories/inbox_repository.py            → inbox_repo.py
app/repositories/fecha_academica_repository.py  → fecha_academica_repo.py
app/repositories/programa_materia_repository.py → programa_materia_repo.py
```
Use `git mv`. Then grep for importers of each (`from app.repositories.inbox_repository`, etc.) and update. Known importers: `app/services/inbox_service.py:22` (and the F7 work touches the same file — do F7 and F8 for inbox in the same commit to avoid a double edit). Grep `_repository` repo-wide before and after; expected ZERO `repositories.*_repository` import matches after.

---

## 4. Frontend shared hooks migration (F9)

### 4.1 Verified state

All admin hooks live in ONE file: `frontend/src/features/admin/hooks/useAdmin.ts`. Three of them are consumed cross-feature:
- `useMaterias` — used by `guardias/pages/GuardiasPage.tsx`, `coordinacion/equipos/pages/EquiposPage.tsx`
- `useCohortes` — used by `finanzas/pages/LiquidacionesPage.tsx`, `finanzas/pages/HistorialPage.tsx`, `coordinacion/equipos/pages/EquiposPage.tsx`
- `useUsuariosAdmin` — used by `inbox/pages/InboxPage.tsx` (2 call sites), `finanzas/pages/FacturasPage.tsx`, `coordinacion/equipos/pages/EquiposPage.tsx`

There is no `frontend/src/shared/hooks/` directory yet — it must be created.

### 4.2 Design decision — ADR-HOOKS-01

The hidden coupling is that non-admin features reach into `@/features/admin/hooks/useAdmin`. The fix: promote the three shared hooks to `@/shared/hooks` and have feature pages import from there.

Complication: each hook depends on an admin **service** (`getMaterias` from `../services/materiaService`, `getCohortes` from `../services/cohorteService`, `getUsuarios` from `../services/usuarioAdminService`). Moving the hook means either moving those services too (large blast radius — services are heavily used inside admin) or importing them across the boundary from the shared hook.

**Decision**: move ONLY the three hook functions to `frontend/src/shared/hooks/`, and have the shared hooks import their data-fetch functions from the admin services via the existing `@/features/admin/services/*` alias. This is acceptable because the cross-feature coupling we are removing is *page → admin/hooks*; the *shared-hook → admin-service* dependency is a single, explicit, intentional edge (a shared hook is allowed to depend on a feature's public service). Splitting the services too would balloon a BAJO cleanup into a service-layer reshuffle — out of proportion.

Concrete layout:
```
frontend/src/shared/hooks/useMaterias.ts   → export useMaterias (imports getMaterias from @/features/admin/services/materiaService)
frontend/src/shared/hooks/useCohortes.ts   → export useCohortes (imports getCohortes from @/features/admin/services/cohorteService)
frontend/src/shared/hooks/useUsuarios.ts   → export useUsuariosAdmin (imports getUsuarios from @/features/admin/services/usuarioAdminService)
```
(Or a single `frontend/src/shared/hooks/index.ts` barrel if the project prefers — match whatever `@/shared` already does; verified `@/shared/services/api` exists so the alias is configured.)

**Backward-compat re-export**: keep `useAdmin.ts` re-exporting the three hooks from their new `@/shared/hooks` location so admin's OWN pages (which legitimately use them) don't all need edits AND nothing breaks if a missed importer remains. Then update the 5 cross-feature files to import from `@/shared/hooks` directly. The re-export is the safety net; the direct-import updates are the actual decoupling.

Rejected alternative — *direct path update only, no re-export*: riskier — any missed importer becomes a build break, and admin's own pages would also need edits. The thin re-export costs 3 lines and removes that risk. Once verified, the re-export can be dropped in a future change (tracked as debt, not done here).

### 4.3 Files to edit
- Create: `frontend/src/shared/hooks/useMaterias.ts`, `useCohortes.ts`, `useUsuarios.ts` (+ optional barrel).
- Edit `useAdmin.ts`: replace the three local hook definitions with re-exports from `@/shared/hooks`.
- Edit 5 consumer pages to import from `@/shared/hooks`: `guardias/GuardiasPage.tsx`, `inbox/InboxPage.tsx`, `coordinacion/equipos/EquiposPage.tsx`, `finanzas/LiquidacionesPage.tsx`, `finanzas/HistorialPage.tsx`, `finanzas/FacturasPage.tsx`. (6 files total — Equipos uses all three.)
- Run `tsc --noEmit` + frontend tests after.

---

## 5. Migration file rename strategy (F3)

### 5.1 Verified revision chain (this is the load-bearing fact)

The DAG order comes from `down_revision`, NOT filenames. Verified chain through the numeric-prefixed files:
```
005 e5f2b8c1d94a → 006 a3c7f1e8d02b → ... → 009 e1f2a3b4c5d6 → 010 f2a3b4c5d6e7
→ 011 a1b2c3d4e5f6 → 012 b3c4d5e6f7a8 → 013_auditoria_panel_seed c19a0001b002
→ 013_add_mensajeria_interna c1d2e3f4a5b6 → ...
```

### 5.2 The `013_` "collision" is NOT a real DAG conflict

Two files share the `013_` prefix: `013_auditoria_panel_seed.py` (rev `c19a0001b002`, down=`b3c4d5e6f7a8`=012) and `013_add_mensajeria_interna.py` (rev `c1d2e3f4a5b6`, down=`c19a0001b002`=auditoria_panel_seed). They are **sequential**, not parallel — `add_mensajeria_interna` depends on `auditoria_panel_seed`. The collision is purely cosmetic filename numbering. (Note: `010_avisos` and a `010 tareas` historically shared revision `f2a3b4c5d6e7` per the comment in `011`, but on disk only `010_avisos_acknowledgment.py` exists for that prefix — not in scope to touch revision IDs.)

### 5.3 Rename approach (filename only, revision IDs untouched)

Rename to the date-prefix convention already used by the newer files (`YYYYMMDD_HHMM_NNN_slug.py`). The 8 numeric-only files and their target ordering-preserving names:

| Current filename | rev | down_rev | New filename (order-preserving) |
|---|---|---|---|
| `005_estructura_academica.py` | e5f2b8c1d94a | 4b7e9a2f1c38 | `20260607_0210_005_estructura_academica.py` |
| `006_usuarios_y_asignaciones.py` | a3c7f1e8d02b | e5f2b8c1d94a | `20260607_0310_006_usuarios_y_asignaciones.py` |
| `009_coloquios.py` | e1f2a3b4c5d6 | d9e4f6a1b203 | `20260608_0200_009_coloquios.py` |
| `010_avisos_acknowledgment.py` | f2a3b4c5d6e7 | e1f2a3b4c5d6 | `20260608_0300_010_avisos_acknowledgment.py` |
| `011_programa_materia_fecha_academica.py` | a1b2c3d4e5f6 | f2a3b4c5d6e7 | `20260608_0400_011_programa_materia_fecha_academica.py` |
| `012_tarea_comentario_tarea.py` | b3c4d5e6f7a8 | a1b2c3d4e5f6 | `20260608_0500_012_tarea_comentario_tarea.py` |
| `013_auditoria_panel_seed.py` | c19a0001b002 | b3c4d5e6f7a8 | `20260608_0600_013_auditoria_panel_seed.py` |
| `013_add_mensajeria_interna.py` | c1d2e3f4a5b6 | c19a0001b002 | `20260608_0700_014_add_mensajeria_interna.py` |

The `013_` collision is resolved by numbering `add_mensajeria_interna` as `014` in the new filename (it is genuinely the next link in the chain). Dates/times chosen only to sort BETWEEN the existing date-prefixed neighbors (008 = `20260608_0100`, 007 = `20260608_0001`); exact timestamps are cosmetic — the only hard requirement is lexical sort order matching the revision DAG order. **Adjust the chosen timestamps during apply if they collide lexically with existing date-prefixed files** (e.g. `20260607_0200_005_version_padron` already exists — pick `0210`+ to sort after it).

### 5.4 Safety protocol
- Use `git mv` — filename only. NEVER edit `revision`, `down_revision`, or any code inside the files.
- **Before**: capture `alembic history` output (the linear chain).
- **After**: run `alembic history` again — output MUST be byte-identical to before (history is keyed on revision IDs, not filenames). Then `alembic upgrade head` against a throwaway DB to confirm the chain still resolves.
- If `alembic history` differs → a revision ID was accidentally touched → revert.

---

## 6. Commit ordering & dependencies

Independent low-risk commits first; risky/import-heavy commits last. Verified dependency: the flat-layout migration (F6) must NOT be interleaved with F8 inbox-repo rename in a way that double-edits `inbox_service.py`.

| # | Commit | Depends on | Test gate |
|---|---|---|---|
| C1 | `chore(repo): rm stray pip artifact, .gitkeep, move .agents, gitignore .engram` | — | none (file ops) |
| C2 | `refactor(comunicacion): delete no-op worker, drop compose worker svc, ADR-003` | — | grep `app.workers` = 0; app imports |
| C3 | `fix(config): cors_allowed_origins, Makefile .env.example, env vars` | — | settings load |
| C4 | `chore(infra): compose password default, drop version key` | — | compose config validate |
| C5 | `chore(migrations): date-prefix 8 migrations, resolve 013 collision` | — | `alembic history` identical + upgrade head |
| C6 | `refactor(repositories): rename 3 *_repository→*_repo; InboxRepository drop HTTPException, move 404 to service` | — | backend suite green (inbox tests) |
| C7 | `refactor(layout): migrate tareas/encuentros/guardias to flat layout` | C6 (inbox_repo rename done first so no path churn) | full backend suite + `import app.main` smoke |
| C8 | `refactor(frontend): promote shared hooks to @/shared, extract test config` | — | `tsc --noEmit` + frontend tests |

Ordering rationale:
- **C5 before C7**: migration renames are isolated to `alembic/versions/`; doing them before the big Python move keeps the F6 commit's diff free of migration noise.
- **C6 before C7**: F8 renames `inbox_repository.py`→`inbox_repo.py` and F7 edits `inbox_service.py`. C7 (flat layout) does NOT touch inbox. Keeping C6 first means C7's diff is purely the three-module move with zero overlap.
- **C7 is the highest-risk commit**: do each of the three domains as an atomic sub-step within the commit (move + rewrite imports + rewrite that domain's tests), running that domain's tests before the next. Commit only when all three pass and `python -c "import app.main"` succeeds.
- **C8 (frontend)** is independent of all backend commits — can be done any time.

**Test policy**: run the relevant suite BETWEEN commits for C5, C6, C7, C8 (the risky ones). C1–C4 are file/config ops — a single full-suite run at the end suffices for them. Do NOT defer all testing to the end: C7's regression surface (test import paths) is exactly the kind that a final-only run makes hard to bisect.

---

## ADR summary

- **ADR-003** (written in C2, referenced from proposal): "async worker embebido en lifespan FastAPI" — the canonical worker runs in `main.py` lifespan; the standalone `app/workers/` package is a no-op and is deleted. Decision belongs to C2, not this design's core, but recorded here for traceability.
- **ADR-INBOX-01**: InboxRepository stays a multi-aggregate repo; the rule #11 fix is removing the HTTP leak (return `None`, service raises 404), NOT forcing `BaseRepository[ModelT]` inheritance. Rejected: single-model inheritance (dead generic surface); domain exception type (over-engineering for one call site).
- **ADR-HOOKS-01**: three shared hooks promoted to `@/shared/hooks`; they keep an explicit dependency on admin services; `useAdmin.ts` re-exports for backward-compat. Rejected: moving services too (blast radius); no re-export (build-break risk).
- **ADR-LAYOUT-01** (resolves proposal §5): flat layout is canonical; the three self-contained packages are dissolved IN THIS PR (Option B), not deferred. encuentros/guardias have no model duplication (models already flat); only `tareas/models.py` relocates to `app/models/tarea.py`, removing the `models/__init__.py` cross-package workaround. No Alembic migration needed (table identity preserved).

---

## Risks & assumptions

- **R1 (C7 import leak)**: a missed `app.tareas|encuentros|guardias` import → startup `ImportError`. Mitigation: post-migration repo-wide grep must return ZERO; smoke `import app.main`.
- **R2 (SQLAlchemy mapper)**: moving `tareas/models.py` could break string-based relationships. Verified safe — relationships use class-name strings, not module paths; tablenames unchanged.
- **R3 (migration sort)**: chosen date-prefix timestamps must sort lexically to match the revision DAG and not collide with existing date-prefixed files. Mitigation: adjust timestamps at apply time; verify with `alembic history` diff.
- **R4 (frontend re-export drift)**: leaving the re-export in `useAdmin.ts` is intentional debt (clean removal deferred). Documented, not a defect.
- **A1**: `@/shared` path alias is configured (verified: `@/shared/services/api` is referenced in CLAUDE.md conventions).
- **A2**: no consumer outside the 5/6 identified files imports the three migrated hooks or the three packages — backed by repo-wide grep, but apply must re-grep before deleting the old package dirs.
- **A3**: this PR's total changed-line budget is non-trivial (C7 + C8 touch ~30 files between moves and import edits). Most lines are mechanical moves/renames (`git mv` keeps them out of the diff body). Flagged for the Review Workload Forecast in sdd-tasks — chained PRs may be warranted if the reviewer budget is strict.
