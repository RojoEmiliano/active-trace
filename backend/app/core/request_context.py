"""app/core/request_context.py — ContextVars para datos de request disponibles en cualquier capa.

Permite que audit() capture IP y user_agent sin que los servicios tengan que
recibirlos como parámetros. La middleware los setea al inicio de cada request;
la propagación es automática dentro del mismo task async.
"""
from __future__ import annotations

from contextvars import ContextVar

current_request_ip: ContextVar[str | None] = ContextVar("current_request_ip", default=None)
current_request_ua: ContextVar[str | None] = ContextVar("current_request_ua", default=None)
