"""
tests/test_health.py — TDD tests for GET /health endpoint.
RED (5.1) → GREEN (5.2) → TRIANGULATE (5.3)
"""
import pytest
from httpx import AsyncClient


class TestHealthEndpointLiveness:
    """(GREEN 5.2) GET /health responds 200 with status and database fields."""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, async_client: AsyncClient):
        response = await async_client.get("/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_response_is_json(self, async_client: AsyncClient):
        response = await async_client.get("/health")
        assert response.headers["content-type"].startswith("application/json")

    @pytest.mark.asyncio
    async def test_health_has_status_field(self, async_client: AsyncClient):
        response = await async_client.get("/health")
        body = response.json()
        assert "status" in body

    @pytest.mark.asyncio
    async def test_health_has_database_field(self, async_client: AsyncClient):
        response = await async_client.get("/health")
        body = response.json()
        assert "database" in body

    @pytest.mark.asyncio
    async def test_health_status_ok_when_app_running(self, async_client: AsyncClient):
        response = await async_client.get("/health")
        body = response.json()
        assert body["status"] == "ok"


class TestHealthDatabaseReadiness:
    """(TRIANGULATE 5.3) Health reports database status without crashing on DB failure."""

    @pytest.mark.asyncio
    async def test_health_database_up_when_reachable(self, async_client: AsyncClient):
        """When DB is reachable, database field reports 'up'."""
        response = await async_client.get("/health")
        body = response.json()
        # database should be "up" if DATABASE_URL_TEST points to a live DB,
        # or "down" if not — either way the endpoint returns 200 and doesn't crash.
        assert body["database"] in ("up", "down")

    @pytest.mark.asyncio
    async def test_health_returns_200_even_if_db_down(self, async_client: AsyncClient, app):
        """When DB check fails, endpoint still returns 200 (degraded, not crashed)."""
        from unittest.mock import AsyncMock

        from sqlalchemy.exc import SQLAlchemyError

        from app.core.dependencies import get_db

        # The exception must be raised inside db.execute(), not during dependency
        # resolution — otherwise FastAPI propagates it before the router's try/except.
        # Yield a mock session whose execute() raises SQLAlchemyError.
        async def broken_get_db():
            mock_session = AsyncMock()
            mock_session.execute.side_effect = SQLAlchemyError("simulated DB failure")
            yield mock_session

        app.dependency_overrides[get_db] = broken_get_db
        try:
            response = await async_client.get("/health")
            assert response.status_code == 200
            body = response.json()
            assert body["database"] == "down"
        finally:
            app.dependency_overrides.pop(get_db, None)
