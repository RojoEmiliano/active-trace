"""
app/core/rate_limit.py — In-memory rate limiter for login brute-force protection (C-03).

Strategy: sliding-window, keyed by (ip, email), only counts failed login attempts (401s).
Threshold: 5 failures within 60 seconds → 429 Too Many Requests.
Resets via reset() — deterministic for tests.

Design (D-RATE-LIMIT, design.md):
  - dict[(ip, email) -> list[timestamp]]
  - On each failed login: append timestamp, clean entries > 60s old
  - Before each login attempt: check count; if ≥5 → 429 BEFORE validating credentials
  - Successful logins do NOT count and do NOT decrement the counter
  - reset() clears all state (used between tests for determinism)

Known trade-off: in-memory only — not shared across multiple API instances.
Acceptable for MVP single-instance deployment (Easypanel). Migrate to Redis at scale.
"""
from __future__ import annotations

import time
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

if TYPE_CHECKING:
    from app.core.config import Settings

# ---------------------------------------------------------------------------
# Internal state — module-level singleton
# ---------------------------------------------------------------------------

_WINDOW_SECONDS: float = 60.0
_MAX_FAILURES: int = 5

# Key: (ip, normalized_email) -> list of epoch timestamps of failed attempts
_login_attempts: dict[tuple[str, str], list[float]] = {}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def check_login_rate_limit(ip: str, email: str) -> None:
    """Check if the (ip, email) pair has exceeded the failure threshold.

    Call this BEFORE validating credentials. If the threshold is exceeded,
    raises HTTP 429 — the caller should NOT proceed to credential validation.

    Args:
        ip: Client IP address string.
        email: The email from the login request body (normalized to lowercase).

    Raises:
        HTTPException(429): If the pair has >= 5 failures in the last 60 seconds.
    """
    key = _make_key(ip, email)
    _clean_window(key)
    if len(_login_attempts.get(key, [])) >= _MAX_FAILURES:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please try again later.",
        )


def record_failed_login(ip: str, email: str) -> None:
    """Record a failed login attempt for (ip, email).

    Call this ONLY when the login results in a 401 (wrong password or unknown email).
    Do NOT call for successful logins.

    Args:
        ip: Client IP address string.
        email: The email from the login request body (normalized to lowercase).
    """
    key = _make_key(ip, email)
    _clean_window(key)
    if key not in _login_attempts:
        _login_attempts[key] = []
    _login_attempts[key].append(time.monotonic())


def reset() -> None:
    """Clear all rate-limit state.

    Used between tests to ensure deterministic isolation. Also useful for
    administrative reset without restarting the process.
    """
    _login_attempts.clear()


def get_client_ip(request: Request, settings: "Settings") -> str:
    """Extract the real client IP from a FastAPI Request.

    Only trusts X-Forwarded-For when the direct TCP connection comes from an
    IP listed in ``settings.trusted_proxy_ips`` (D-01 fix).  This prevents an
    attacker from bypassing the rate limiter by spoofing the header when
    connecting directly to the API (i.e. without going through the reverse proxy).

    Logic:
      - If ``request.client`` is None → return ``"unknown"`` (safety guard).
      - If ``request.client.host`` IS in ``trusted_proxy_ips``:
          → use the leftmost value of the ``X-Forwarded-For`` header (real client IP).
      - Otherwise:
          → use ``request.client.host`` directly (ignore any XFF header).

    Args:
        request:  The FastAPI Request object.
        settings: Application settings carrying ``trusted_proxy_ips``.

    Returns:
        Client IP as string. Falls back to ``"unknown"`` if unavailable.
    """
    if request.client is None:
        return "unknown"

    direct_ip = request.client.host

    if direct_ip in settings.trusted_proxy_ips:
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Take the leftmost (original client) IP from the chain
            return forwarded_for.split(",")[0].strip()

    return direct_ip


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _make_key(ip: str, email: str) -> tuple[str, str]:
    """Normalize and create the dict key."""
    return (ip, email.lower().strip())


def _clean_window(key: tuple[str, str]) -> None:
    """Remove timestamps older than WINDOW_SECONDS from the key's list."""
    if key not in _login_attempts:
        return
    cutoff = time.monotonic() - _WINDOW_SECONDS
    _login_attempts[key] = [t for t in _login_attempts[key] if t > cutoff]
    if not _login_attempts[key]:
        del _login_attempts[key]
