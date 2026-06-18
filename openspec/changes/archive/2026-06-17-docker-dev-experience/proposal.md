# Proposal: docker-dev-experience

## Intent

`docker compose up` (no flags) starts only postgres + api — the frontend is missing. A new developer has no obvious entry point. The three compose files are undocumented, so it's unclear which one to use and why. This change makes the full dev stack start with a single command and documents the infrastructure in the README.

## Scope

### In Scope
- Add `frontend` service to `docker-compose.yml` (port 3000) so `docker compose up` starts the complete stack
- Update `Makefile` help text to reflect the new stack; add `logs` and `shell-api` convenience targets
- Rewrite README startup section: Docker-first quickstart + a concise table explaining all 3 compose files and the Makefile

### Out of Scope
- Changes to `docker-compose.override.yml` or `docker-compose.prod.yml`
- Changes to backend/frontend Dockerfiles or `entrypoint.sh`
- CI/CD pipeline setup
- Any backend or frontend application code

## Capabilities

### New Capabilities
- None

### Modified Capabilities
- None

## Approach

1. Copy the `frontend` service block from `docker-compose.prod.yml` into `docker-compose.yml`, changing `ports: "80:80"` → `ports: "3000:80"` (avoids privilege requirement, signals it's the dev frontend).
2. No `VITE_API_BASE_URL` needed — `nginx.conf` already proxies `/api/*` → `api:8000`.
3. Update Makefile help text; add two targets.
4. Rewrite README "Inicio rápido" section with: quickstart commands, URL table, and a compose-files reference table.

## Affected Areas

| Area | Impact | Description |
|------|--------|-------------|
| `docker-compose.yml` | Modified | Add `frontend` service on port 3000 |
| `Makefile` | Modified | Update help; add `logs`, `shell-api` |
| `README.md` | Modified | Rewrite startup section |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| Port 3000 conflict with local Node dev server | Low | Developer can kill `npm run dev` or change the port mapping |
| Frontend build slows down `make up` on first run | Low | Acceptable — multi-stage build is already fast; documented in README |

## Rollback Plan

All changes are to config/docs files. Revert via `git checkout docker-compose.yml Makefile README.md`.

## Dependencies

- None

## Success Criteria

- [ ] `docker compose up --build` starts postgres, api, and frontend without errors
- [ ] `http://localhost:3000` serves the React app
- [ ] `http://localhost:3000/api/health` returns 200 (nginx proxy working)
- [ ] README explains the 3 compose files in ≤10 lines
