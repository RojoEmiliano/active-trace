"""
tests/test_moodle_ws.py — TDD tests para MoodleWSClient (C-09, Task 10.4).

Tests unitarios; mockean httpx — no requieren DB ni red real.

Strict TDD:
  RED:  llamada exitosa retorna lista
  GREEN: implementar
  TRIANGULATE:
    - timeout → HTTPException 502
    - HTTP 500 → 502
    - retry: segundo intento exitoso tras RequestError
    - Moodle excepción en JSON → 502
"""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import HTTPException

from app.integrations.moodle_ws import MoodleWSClient


BASE_URL = "https://moodle.example.com"
TOKEN = "testtoken"
COURSE_ID = 42


def _mock_response(status_code: int = 200, json_data=None) -> MagicMock:
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data if json_data is not None else []
    return resp


class TestMoodleWSClient:

    @pytest.mark.asyncio
    async def test_llamada_exitosa_retorna_lista(self):
        """RED → GREEN: llamada exitosa retorna lista de usuarios."""
        expected = [{"id": 1, "firstname": "Ana", "lastname": "G", "email": "ana@ex.com"}]

        with patch("httpx.AsyncClient") as MockClient:
            mock_ctx = AsyncMock()
            MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.post = AsyncMock(return_value=_mock_response(200, expected))

            client = MoodleWSClient(BASE_URL, TOKEN)
            result = await client.get_enrolled_users(COURSE_ID)

        assert result == expected

    @pytest.mark.asyncio
    async def test_timeout_lanza_502(self):
        """TRIANGULATE: timeout → HTTPException 502 tras 2 intentos."""
        with patch("httpx.AsyncClient") as MockClient:
            mock_ctx = AsyncMock()
            MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.post = AsyncMock(side_effect=httpx.ReadTimeout("timed out"))

            client = MoodleWSClient(BASE_URL, TOKEN, timeout=1.0)

            with pytest.raises(HTTPException) as exc_info:
                await client.get_enrolled_users(COURSE_ID)

        assert exc_info.value.status_code == 502

    @pytest.mark.asyncio
    async def test_http_500_lanza_502(self):
        """TRIANGULATE: Moodle responde 500 → HTTPException 502."""
        with patch("httpx.AsyncClient") as MockClient:
            mock_ctx = AsyncMock()
            MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.post = AsyncMock(return_value=_mock_response(500))

            client = MoodleWSClient(BASE_URL, TOKEN)

            with pytest.raises(HTTPException) as exc_info:
                await client.get_enrolled_users(COURSE_ID)

        assert exc_info.value.status_code == 502

    @pytest.mark.asyncio
    async def test_retry_segundo_intento_exitoso(self):
        """TRIANGULATE: primer intento falla con RequestError, segundo succeeds."""
        expected = [{"id": 2, "firstname": "Luis", "lastname": "P", "email": "luis@ex.com"}]
        call_count = 0

        async def _flaky_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise httpx.ConnectError("connection refused")
            return _mock_response(200, expected)

        with patch("httpx.AsyncClient") as MockClient:
            mock_ctx = AsyncMock()
            MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.post = _flaky_post

            client = MoodleWSClient(BASE_URL, TOKEN)
            result = await client.get_enrolled_users(COURSE_ID)

        assert result == expected
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_moodle_excepcion_en_json_lanza_502(self):
        """TRIANGULATE: Moodle retorna JSON con 'exception' → HTTPException 502."""
        error_payload = {"exception": "dml_missing_record_exception", "message": "Record not found"}

        with patch("httpx.AsyncClient") as MockClient:
            mock_ctx = AsyncMock()
            MockClient.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            MockClient.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.post = AsyncMock(return_value=_mock_response(200, error_payload))

            client = MoodleWSClient(BASE_URL, TOKEN)

            with pytest.raises(HTTPException) as exc_info:
                await client.get_enrolled_users(COURSE_ID)

        assert exc_info.value.status_code == 502
        assert "Record not found" in exc_info.value.detail
