"""
app/integrations/moodle_ws.py — Cliente async para Moodle Web Services (C-09).

Provee MoodleWSClient para llamar a los endpoints estándar de Moodle WS:
  - get_enrolled_users(course_id): alumnos inscriptos en un curso
  - get_course_grades(course_id): ítems de calificación (usado por C-10)

Errores de red o HTTP non-2xx → reintento 1 vez → HTTPException(502).
"""
from __future__ import annotations

import httpx
from fastapi import HTTPException


class MoodleWSClient:
    """Cliente async para la API REST de Moodle Web Services.

    Args:
        base_url: URL base del Moodle (ej. https://moodle.example.com)
        token: token de acceso a la API de Moodle WS
        timeout: timeout en segundos para cada request (default 10)
    """

    _WS_PATH = "/webservice/rest/server.php"

    def __init__(self, base_url: str, token: str, timeout: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout

    async def get_enrolled_users(self, course_id: int) -> list[dict]:
        """Retorna los usuarios inscriptos en el curso con ID `course_id`."""
        return await self._call(
            "core_enrol_get_enrolled_users",
            {"courseid": course_id},
        )

    async def get_course_grades(self, course_id: int) -> list[dict]:
        """Retorna los ítems de calificación del curso (usado por C-10)."""
        result = await self._call(
            "gradereport_user_get_grade_items",
            {"courseid": course_id},
        )
        if isinstance(result, dict) and "usergrades" in result:
            return result["usergrades"]
        return result if isinstance(result, list) else []

    async def _call(self, function: str, params: dict) -> list | dict:
        url = f"{self._base_url}{self._WS_PATH}"
        payload = {
            "wstoken": self._token,
            "wsfunction": function,
            "moodlewsrestformat": "json",
            **params,
        }
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(url, data=payload)
                if resp.status_code < 400:
                    data = resp.json()
                    if isinstance(data, dict) and "exception" in data:
                        raise HTTPException(
                            status_code=502,
                            detail=f"Moodle WS error: {data.get('message', data['exception'])}",
                        )
                    return data
                last_exc = HTTPException(
                    status_code=502,
                    detail=f"Moodle WS respondió {resp.status_code}",
                )
            except HTTPException:
                raise
            except httpx.RequestError as exc:
                last_exc = exc
            if attempt == 0:
                continue
        raise HTTPException(
            status_code=502,
            detail=f"Moodle WS no disponible: {last_exc}",
        )
