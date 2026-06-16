# Tasks: repo-clean-up

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 350–500 |
| 400-line budget risk | Medium–High |
| Chained PRs recommended | No |
| Suggested split | Single PR (8 ordered commits) |
| Delivery strategy | single-pr |
| Chain strategy | size-exception |

Decision needed before apply: No
Chained PRs recommended: No
Chain strategy: size-exception
400-line budget risk: Medium

**Rationale**: Most edits are mechanical renames and import-path updates; actual logic changes are small (F7 inbox fix, F9 hook move). The 30-file flat-layout migration (C7) is the main risk — grep-verified import sweeps keep each commit self-contained. Single PR is acceptable with the `size:exception` flag because the bulk is generated/mechanical diff.

### Suggested Work Units

| Unit | Goal | Likely PR | Notes |
|------|------|-----------|-------|
| 1 | C1–C4: housekeeping + infra fixes | Single PR | Low-risk; no logic |
| 2 | C5–C8: code migrations | Single PR (cont.) | Run tests between C5/C6/C7/C8 |

---

## Phase 1: Dead File Removal (Commit C1)

- [ ] 1.1 Delete `backend/=42.0.0` (stray pip artifact).
- [ ] 1.2 Delete `backend/app/api/v1/auth/.gitkeep`.
- [ ] 1.3 Verify: `find backend/ -name "=42.0.0"` and `find backend/ -name ".gitkeep"` return empty.

## Phase 2: Worker Consolidation (Commit C2)

- [ ] 2.1 Delete `backend/app/workers/` directory and all its contents.
- [ ] 2.2 Remove `worker` service block from `docker-compose.yml`.
- [ ] 2.3 Create `docs/adr/003-async-worker-embedded-in-lifespan.md` with status `Accepted` — records decision to embed async worker in FastAPI lifespan; no separate worker process.
- [ ] 2.4 Verify: `ls backend/app/workers/` exits non-zero; `docker-compose config --services` omits `worker`; ADR file readable.

## Phase 3: Config / Infra Fixes (Commits C3 + C4)

- [ ] 3.1 `docker-compose.yml`: replace any hardcoded credentials with `${VAR:-default}` substitution (e.g. `${POSTGRES_PASSWORD:-changeme}`).
- [ ] 3.2 `docker-compose.yml`: remove top-level `version:` key.
- [ ] 3.3 `Makefile`: replace `env.example` references with `.env.example` (add leading dot).
- [ ] 3.4 `.env.example`: add `N8N_WEBHOOK_URL` and `WORKER_INTERVAL_SECONDS` declarations if absent.
- [ ] 3.5 Verify: `grep -n "^version:" docker-compose.yml` returns empty; `grep "env.example" Makefile` shows `.env.example`; both vars present in `.env.example`.

## Phase 4: Repository Layer (Commit C6)

- [ ] 4.1 `git mv backend/app/repositories/inbox_repository.py backend/app/repositories/inbox_repo.py`
- [ ] 4.2 `git mv backend/app/repositories/fecha_academica_repository.py backend/app/repositories/fecha_academica_repo.py`
- [ ] 4.3 `git mv backend/app/repositories/programa_materia_repository.py backend/app/repositories/programa_materia_repo.py`
- [ ] 4.4 Update all import sites for the three renamed files (grep `_repository` → zero matches after).
- [ ] 4.5 In `backend/app/repositories/inbox_repo.py`: remove `from fastapi import HTTPException` import (line ~21).
- [ ] 4.6 In `backend/app/repositories/inbox_repo.py`: change `marcar_leido` to return `MensajeInterno | None` (return `None` when message not found, not raise).
- [ ] 4.7 In `backend/app/services/inbox_service.py`: add `HTTPException(status_code=404, detail="Mensaje no encontrado en el hilo")` raise when `repo.marcar_leido` returns `None`.
- [ ] 4.8 Verify: `grep "HTTPException" backend/app/repositories/inbox_repo.py` → empty; `grep -r "_repository" backend/app/` → zero.

## Phase 5: Frontend Shared Hooks Migration (Commit C8)

- [ ] 5.1 Create `frontend/src/shared/hooks/` directory.
- [ ] 5.2 Move `useMaterias`, `useCohortes`, `useUsuariosAdmin` function definitions from `frontend/src/features/admin/hooks/useAdmin.ts` to `frontend/src/shared/hooks/index.ts` (or individual files).
- [ ] 5.3 Add re-exports of the three hooks back in `frontend/src/features/admin/hooks/useAdmin.ts` for backward compatibility.
- [ ] 5.4 Update import paths in consumer files to `@/shared/hooks`:
  - `frontend/src/features/guardias/GuardiasPage.tsx` (useMaterias)
  - `frontend/src/features/equipos/EquiposPage.tsx` (useMaterias, useCohortes, useUsuariosAdmin)
  - `frontend/src/features/finanzas/LiquidacionesPage.tsx` (useCohortes)
  - `frontend/src/features/finanzas/HistorialPage.tsx` (useCohortes)
  - `frontend/src/features/inbox/InboxPage.tsx` (useUsuariosAdmin x2)
  - `frontend/src/features/finanzas/FacturasPage.tsx` (useUsuariosAdmin)
- [ ] 5.5 Run `tsc --noEmit` in `frontend/` → exit 0.
- [ ] 5.6 Verify: `grep -rn "export.*function useMaterias\|export.*function useCohortes\|export.*function useUsuariosAdmin" frontend/src/features/admin/` → no primary definitions (re-exports only).

## Phase 6: Frontend Test Utils Extraction (Commit C8, same as Phase 5)

- [ ] 6.1 Create `frontend/tests/utils.ts` with a single exported `createTestQueryClient` function.
- [ ] 6.2 Create `frontend/tests/config.ts` exporting `BASE_URL` (or equivalent base URL constant).
- [ ] 6.3 Update all test files that define `createTestQueryClient` inline to import from `frontend/tests/utils.ts` instead.
- [ ] 6.4 Update all test files that define `BASE_URL` inline to import from `frontend/tests/config.ts` instead.
- [ ] 6.5 Verify: `grep -rn "createTestQueryClient" frontend/tests/` shows definition in exactly one file; `grep -rn "createTestQueryClient" frontend/src/` shows no definitions (imports only).

## Phase 7: Migration File Renames (Commit C5)

- [ ] 7.1 Capture current `alembic history` output as baseline (save to temp file for diff).
- [ ] 7.2 Rename the 8 numeric-prefix migration files in `backend/alembic/versions/` to `YYYYMMDD_NNN_<slug>.py` convention (order-preserving timestamps; do NOT touch revision/down_revision content).
- [ ] 7.3 Rename the second `013_` file to `014_` prefix (`013_add_mensajeria_interna` → `014_add_mensajeria_interna`); choose a date-timestamp that places it after `013_auditoria_panel_seed` lexically.
- [ ] 7.4 Run `alembic history` again and diff against baseline — revision IDs must be byte-identical.
- [ ] 7.5 Run `alembic upgrade head` on a throwaway DB → exit 0.
- [ ] 7.6 Verify: `ls backend/alembic/versions/` shows all files match `^\d{8}_\d+_.*\.py$`; no two files share the same numeric prefix.

## Phase 8: Flat Layout Migration — tareas / encuentros / guardias (Commit C7)

> Execute per-domain (tareas first, then encuentros, then guardias). Run domain tests after each domain before moving to the next.

### 8a — tareas (most complex: includes model move)

- [ ] 8.1 `git mv backend/app/tareas/models.py backend/app/models/tarea.py`
- [ ] 8.2 `git mv backend/app/tareas/router.py backend/app/api/v1/routers/tareas.py`
- [ ] 8.3 `git mv backend/app/tareas/service.py backend/app/services/tarea_service.py`
- [ ] 8.4 `git mv backend/app/tareas/repository.py backend/app/repositories/tarea_repo.py`
- [ ] 8.5 `git mv backend/app/tareas/schemas.py backend/app/schemas/tarea.py`
- [ ] 8.6 Update `backend/app/models/__init__.py` line ~109: `from app.tareas.models` → `from app.models.tarea` (removes workaround comment).
- [ ] 8.7 Update internal imports within `tarea_service.py`, `tarea_repo.py`, `tareas.py` (router) to use flat paths.
- [ ] 8.8 Update `backend/app/main.py` router import for tareas (lines ~128-132) to `from app.api.v1.routers.tareas import router as tareas_router`.
- [ ] 8.9 Update test files in `backend/tests/tareas/` (6 files) — rewrite import paths to flat layout.
- [ ] 8.10 Run `pytest tests/tareas/` → green.

### 8b — encuentros

- [ ] 8.11 `git mv backend/app/encuentros/router.py backend/app/api/v1/routers/encuentros.py`
- [ ] 8.12 `git mv backend/app/encuentros/service.py backend/app/services/encuentro_service.py`
- [ ] 8.13 `git mv backend/app/encuentros/repository.py backend/app/repositories/encuentro_repo.py`
- [ ] 8.14 `git mv backend/app/encuentros/schemas.py backend/app/schemas/encuentro.py` (if exists; skip if already flat)
- [ ] 8.15 Update internal imports within moved files; update main.py router import for encuentros.
- [ ] 8.16 Update `backend/tests/encuentros/test_service.py` import paths.
- [ ] 8.17 Run `pytest tests/encuentros/` → green.

### 8c — guardias

- [ ] 8.18 `git mv backend/app/guardias/router.py backend/app/api/v1/routers/guardias.py`
- [ ] 8.19 `git mv backend/app/guardias/service.py backend/app/services/guardia_service.py`
- [ ] 8.20 `git mv backend/app/guardias/repository.py backend/app/repositories/guardia_repo.py`
- [ ] 8.21 `git mv backend/app/guardias/schemas.py backend/app/schemas/guardia.py` (if exists; skip if already flat)
- [ ] 8.22 Update internal imports within moved files; update main.py router import for guardias.
- [ ] 8.23 Update `backend/tests/guardias/test_service.py` import paths.
- [ ] 8.24 Run `pytest tests/guardias/` → green.

### 8d — finalize

- [ ] 8.25 Delete now-empty `backend/app/tareas/`, `backend/app/encuentros/`, `backend/app/guardias/` directories.
- [ ] 8.26 Grep: `grep -rn "app\.tareas\|app\.encuentros\|app\.guardias" backend/` → zero matches.
- [ ] 8.27 Smoke: `python -c "from app.main import app"` from `backend/` → exit 0.
- [ ] 8.28 Verify `grep -n "workaround\|force.*import\|noqa.*alembic" backend/app/models/__init__.py` → no match.
