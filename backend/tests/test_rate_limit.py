"""
tests/test_rate_limit.py — TDD tests for login rate limiter (C-03).

RED phase: fails until core/rate_limit.py is implemented.
GREEN: implemented.
TRIANGULATE: edge cases for window, reset, successful logins.
"""
import time

import pytest
from fastapi import HTTPException


def setup_function():
    """Reset rate limiter state before each test."""
    from app.core.rate_limit import reset
    reset()


def test_5_failures_in_60s_block_6th():
    """GREEN: 5 failures for (ip, email) in 60s → 6th attempt gets 429."""
    from app.core.rate_limit import check_login_rate_limit, record_failed_login

    ip = "1.2.3.4"
    email = "test@example.com"

    for _ in range(5):
        record_failed_login(ip, email)

    with pytest.raises(HTTPException) as exc_info:
        check_login_rate_limit(ip, email)

    assert exc_info.value.status_code == 429


def test_4_failures_allow_5th():
    """GREEN: 4 failures do not block the 5th attempt."""
    from app.core.rate_limit import check_login_rate_limit, record_failed_login

    ip = "1.2.3.4"
    email = "test@example.com"

    for _ in range(4):
        record_failed_login(ip, email)

    # Should not raise — 4 < 5
    check_login_rate_limit(ip, email)


def test_different_email_independent_counters():
    """TRIANGULATE: different emails have independent counters."""
    from app.core.rate_limit import check_login_rate_limit, record_failed_login

    ip = "1.2.3.4"

    for _ in range(5):
        record_failed_login(ip, "blocked@example.com")

    # Different email should not be blocked
    check_login_rate_limit(ip, "other@example.com")


def test_different_ip_independent_counters():
    """TRIANGULATE: different IPs have independent counters."""
    from app.core.rate_limit import check_login_rate_limit, record_failed_login

    email = "test@example.com"

    for _ in range(5):
        record_failed_login("1.2.3.4", email)

    # Different IP should not be blocked
    check_login_rate_limit("9.9.9.9", email)


def test_reset_clears_all_state():
    """TRIANGULATE: reset() puts all counters to zero."""
    from app.core.rate_limit import check_login_rate_limit, record_failed_login, reset

    ip = "1.2.3.4"
    email = "test@example.com"

    for _ in range(5):
        record_failed_login(ip, email)

    reset()

    # Should not raise after reset
    check_login_rate_limit(ip, email)


def test_window_expiry(monkeypatch):
    """TRIANGULATE: attempts older than 60s are discarded."""
    import app.core.rate_limit as rl
    from app.core.rate_limit import check_login_rate_limit, record_failed_login

    ip = "1.2.3.4"
    email = "test@example.com"

    # Simulate 5 failures 61 seconds ago
    old_time = time.monotonic() - 61
    key = (ip, email)
    rl._login_attempts[key] = [old_time] * 5

    # Should not be blocked — all attempts are outside the window
    check_login_rate_limit(ip, email)
