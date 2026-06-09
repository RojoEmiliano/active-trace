"""
core/logging.py — Structured JSON logging configurator.

Sets up the root logger to emit one JSON line per event, with fields:
  - timestamp (ISO-8601)
  - level
  - message
  - logger (name of the originating logger)
  - extra fields passed via LogRecord extras

IMPORTANT: Never log secrets or PII in plain text.
Call configure_logging() once at application startup (before the first log call).
"""
import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    """Formats a LogRecord as a single-line JSON object."""

    # Fields from LogRecord that we do NOT want to include verbatim
    # (they are either redundant or noise in structured logging)
    _EXCLUDED_ATTRS: frozenset[str] = frozenset(
        {
            "args",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "msg",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        # Base structured fields
        log_record: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Include exception info if present
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)

        # Include any extra fields added by the caller (e.g. request_id, tenant_id)
        for key, value in record.__dict__.items():
            if key not in self._EXCLUDED_ATTRS and not key.startswith("_"):
                log_record[key] = value

        return json.dumps(log_record, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Replace the root logger's handler with a JSON-formatted stream handler.

    Args:
        level: Logging level string (DEBUG, INFO, WARNING, ERROR, CRITICAL).
               Defaults to "INFO".

    Call once at application startup:
        from app.core.logging import configure_logging
        configure_logging(level=settings.log_level)
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Remove existing handlers to avoid duplicate output
    root_logger.handlers.clear()

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setLevel(numeric_level)
    handler.setFormatter(JsonFormatter())
    root_logger.addHandler(handler)

    # Silence noisy third-party loggers that spam at DEBUG level
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
