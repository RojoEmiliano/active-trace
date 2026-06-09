"""
tests/test_app_startup.py — TDD tests for FastAPI app startup.
RED (5.4) → GREEN (5.5)
"""
import pytest
from httpx import AsyncClient


class TestAppStartup:
    """(GREEN 5.5) The FastAPI application instantiates and serves requests."""

    def test_app_instance_is_not_none(self, app):
        """The create_app() factory returns a non-None FastAPI instance."""
        assert app is not None

    def test_app_has_routes(self, app):
        """The app has at least one route registered (the health endpoint)."""
        routes = [r.path for r in app.routes]
        assert len(routes) > 0

    def test_health_route_registered(self, app):
        """The /health route is registered on the application."""
        routes = [r.path for r in app.routes if hasattr(r, "path")]
        assert "/health" in routes

    @pytest.mark.asyncio
    async def test_app_responds_to_request(self, async_client: AsyncClient):
        """The running app responds to HTTP requests without error."""
        response = await async_client.get("/health")
        assert response.status_code == 200
