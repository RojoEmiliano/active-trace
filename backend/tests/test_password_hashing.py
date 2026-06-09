"""
tests/test_password_hashing.py — TDD tests for Argon2id password hashing (C-03).

RED phase: these tests FAIL until hash_password/verify_password are implemented.
GREEN phase: implemented in core/security.py.
TRIANGULATE phase: additional edge cases.
"""
import pytest


def test_verify_correct_password():
    """GREEN: verify_password(p, hash_password(p)) is True."""
    from app.core.security import hash_password, verify_password

    password = "SuperSecret123!"
    hashed = hash_password(password)
    assert verify_password(password, hashed) is True


def test_verify_incorrect_password():
    """TRIANGULATE: wrong password returns False."""
    from app.core.security import hash_password, verify_password

    hashed = hash_password("CorrectPassword!")
    assert verify_password("WrongPassword!", hashed) is False


def test_hashes_are_non_deterministic():
    """TRIANGULATE: two hashes of the same password differ (salt)."""
    from app.core.security import hash_password, verify_password

    password = "SamePassword!"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    assert hash1 != hash2
    # But both verify correctly
    assert verify_password(password, hash1) is True
    assert verify_password(password, hash2) is True


def test_hash_format_is_argon2id():
    """TRIANGULATE: hash has Argon2id format ($argon2id$) and doesn't contain password."""
    from app.core.security import hash_password

    password = "TestPassword123!"
    hashed = hash_password(password)
    assert "$argon2id$" in hashed
    assert password not in hashed
