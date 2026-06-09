"""
workers/main.py — Worker entrypoint placeholder.

This is a no-op placeholder for the background job worker.
The real queue technology (asyncio / ARQ / Celery) is decided in ADR-003
when the communications module (C-12) is built.

Current behavior:
  - Starts without error.
  - Logs that it is running.
  - Sleeps in an infinite loop (no-op).

Docker compose runs this as a separate service:
    command: python -m app.workers.main
"""
import asyncio
import logging

logger = logging.getLogger(__name__)


async def run_worker() -> None:
    """No-op worker loop. Replace with real queue consumer in C-12."""
    logger.info("activia-trace worker started (placeholder — no-op)")
    logger.info(
        "Worker technology (ARQ / asyncio / Celery) will be decided in ADR-003 (C-12)"
    )
    while True:
        await asyncio.sleep(60)
        logger.debug("Worker heartbeat (no-op)")


if __name__ == "__main__":
    import sys

    # Windows asyncpg compatibility — apply SelectorEventLoop policy
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    from app.core.logging import configure_logging

    configure_logging()
    asyncio.run(run_worker())
