"""
tests/test_rate_limit.py — TDD tests for login rate limiter (C-03).

RED phase: fails until core/rate_limit.py is implemented.
GREEN: implemented.
TRIANGULATE: edge cases for window, reset, successful logins.

fix-security-hardening (D-01): get_client_ip trusts X-Forwarded-For ONLY
when the direct connection comes from a configured trusted proxy IP.
"""
import time
from unittest.mock import MagicMock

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


# ---------------------------------------------------------------------------
# D-01 fix: get_client_ip — trusted proxy validation
# ---------------------------------------------------------------------------


def _make_request(client_host: str | None, forwarded_for: str | None) -> MagicMock:
    """Build a minimal mock of a FastAPI Request for get_client_ip tests."""
    req = MagicMock()
    if client_host is None:
        req.client = None
    else:
        req.client = MagicMock()
        req.client.host = client_host

    headers: dict[str, str] = {}
    if forwarded_for is not None:
        headers["X-Forwarded-For"] = forwarded_for
    req.headers = headers
    return req


def _make_settings(trusted_ips: list[str]) -> MagicMock:
    """Build a minimal settings mock with trusted_proxy_ips."""
    s = MagicMock()
    s.trusted_proxy_ips = trusted_ips
    return s


# 2.1 RED → GREEN: direct IP not trusted — ignore X-Forwarded-For
def test_get_client_ip_untrusted_proxy_ignores_xff():
    """D-01 GREEN: direct IP not in trusted_proxy_ips → return client.host, ignore X-Forwarded-For."""
    from app.core.rate_limit import get_client_ip

    req = _make_request(client_host="5.5.5.5", forwarded_for="1.2.3.4")
    settings = _make_settings(trusted_ips=["127.0.0.1"])

    result = get_client_ip(req, settings)

    assert result == "5.5.5.5", f"Expected direct IP, got {result!r}"


# 2.2 RED → GREEN: trusted proxy — use X-Forwarded-For
def test_get_client_ip_trusted_proxy_uses_xff():
    """D-01 GREEN: direct IP IS in trusted_proxy_ips → use first X-Forwarded-For value."""
    from app.core.rate_limit import get_client_ip

    req = _make_request(client_host="127.0.0.1", forwarded_for="203.0.113.5")
    settings = _make_settings(trusted_ips=["127.0.0.1"])

    result = get_client_ip(req, settings)

    assert result == "203.0.113.5", f"Expected forwarded IP, got {result!r}"


# 2.5 TRIANGULATE: multiple IPs in X-Forwarded-For chain
def test_get_client_ip_trusted_proxy_multiple_xff_takes_first():
    """D-01 TRIANGULATE: X-Forwarded-For with chain → return only the leftmost (original client) IP."""
    from app.core.rate_limit import get_client_ip

    req = _make_request(client_host="127.0.0.1", forwarded_for="1.2.3.4, 10.0.0.1")
    settings = _make_settings(trusted_ips=["127.0.0.1"])

    result = get_client_ip(req, settings)

    assert result == "1.2.3.4", f"Expected first IP in chain, got {result!r}"


# 2.6 TRIANGULATE: request.client is None
def test_get_client_ip_no_client_returns_unknown():
    """D-01 TRIANGULATE: request.client is None → return 'unknown' without raising."""
    from app.core.rate_limit import get_client_ip

    req = _make_request(client_host=None, forwarded_for=None)
    settings = _make_settings(trusted_ips=["127.0.0.1"])

    result = get_client_ip(req, settings)

    assert result == "unknown", f"Expected 'unknown', got {result!r}"
