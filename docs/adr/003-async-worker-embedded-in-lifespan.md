# ADR-003: Async worker embedded in FastAPI lifespan

**Status**: Accepted
**Date**: 2026-06-14
**Deciders**: backend team

## Context

The initial docker-compose included a `worker` service running `app.workers.main`,
which was a no-op placeholder (infinite sleep loop). The real background worker
(`backend/workers/comunicaciones_worker.py`) was already running embedded in
the FastAPI lifespan via `asyncio.create_task`.

Two execution paths existed but only one was real:
- `backend/app/workers/main.py` — placeholder, no actual work
- `backend/workers/comunicaciones_worker.py` — real async worker, started in lifespan

## Decision

Embed the async communications worker in the FastAPI lifespan (already the case).
Delete `backend/app/workers/` (no-op placeholder). Remove the `worker` service from
`docker-compose.yml`.

The worker is started as an `asyncio.create_task` inside the `lifespan` context manager
in `backend/app/main.py`. It starts only when `N8N_WEBHOOK_URL` is configured.

## Consequences

- Single process: api + worker share one container and one Python event loop.
- Simpler infra: one less docker-compose service to manage.
- Worker lifecycle is tied to the API process (acceptable for current scale).
- If horizontal scaling of the worker becomes necessary in the future, extract
  to a standalone process at that point (ADR-004 if needed).
