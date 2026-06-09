"""
api/v1/routers/health.py — Health-check endpoint.

GET /health
  - Reports application liveness (status: "ok" when the process is running).
  - Reports database readiness (database: "up" | "down") by executing SELECT 1.
  - NEVER crashes on DB failure — degrades gracefully and always returns 200.
"""
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Response schema for GET /health."""

    status: str
    database: str


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application health check",
    description=(
        "Returns the liveness status of the application and the readiness "
        "of the database connection. Always responds 200 — even if the database "
        "is unreachable (reports 'down' instead of crashing)."
    ),
)
async def health_check(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    """Check application liveness and database readiness."""
    database_status = await _check_database(db)
    return HealthResponse(status="ok", database=database_status)


async def _check_database(db: AsyncSession) -> str:
    """Execute SELECT 1 to verify database connectivity.

    Returns:
        "up" if the database responded successfully.
        "down" if any error occurred (connection refused, timeout, etc.).
    """
    try:
        await db.execute(text("SELECT 1"))
        return "up"
    except Exception as exc:
        logger.warning(
            "Database health check failed",
            extra={"error": str(exc)},
        )
        return "down"
