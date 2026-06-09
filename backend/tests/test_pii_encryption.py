"""
tests/test_pii_encryption.py — TDD tests for AES-256 GCM PII encryption utility.

D4 from design.md:
  - encrypt_pii / decrypt_pii with AESGCM
  - Non-deterministic: random 96-bit nonce per encryption
  - Format: base64(nonce || ciphertext || tag)
  - Integrity: tampered ciphertext raises error
  - Never logs plaintext or ciphertext
"""
import base64
import logging

import pytest

from app.core.security import decrypt_pii, encrypt_pii


class TestPIIEncryptionRoundTrip:
    """2.1 / 2.2 — Basic round-trip: decrypt_pii(encrypt_pii(x)) == x."""

    def test_roundtrip_simple_string(self, settings):
        plaintext = "12345678"
        ciphertext = encrypt_pii(plaintext, settings.encryption_key)
        recovered = decrypt_pii(ciphertext, settings.encryption_key)
        assert recovered == plaintext

    def test_roundtrip_empty_string(self, settings):
        plaintext = ""
        ciphertext = encrypt_pii(plaintext, settings.encryption_key)
        recovered = decrypt_pii(ciphertext, settings.encryption_key)
        assert recovered == plaintext

    def test_roundtrip_unicode(self, settings):
        plaintext = "usuario@institución.edu.ar"
        ciphertext = encrypt_pii(plaintext, settings.encryption_key)
        recovered = decrypt_pii(ciphertext, settings.encryption_key)
        assert recovered == plaintext

    def test_roundtrip_cbу(self, settings):
        plaintext = "0000156000000000000001"  # CBU-like
        ciphertext = encrypt_pii(plaintext, settings.encryption_key)
        recovered = decrypt_pii(ciphertext, settings.encryption_key)
        assert recovered == plaintext


class TestPIIEncryptionNonDeterminism:
    """2.3 — Ciphertext != plaintext; two encryptions of same plaintext differ."""

    def test_ciphertext_differs_from_plaintext(self, settings):
        plaintext = "sensitive_dni_12345678"
        ciphertext = encrypt_pii(plaintext, settings.encryption_key)
        assert ciphertext != plaintext

    def test_two_encryptions_differ(self, settings):
        plaintext = "same_plaintext"
        ct1 = encrypt_pii(plaintext, settings.encryption_key)
        ct2 = encrypt_pii(plaintext, settings.encryption_key)
        assert ct1 != ct2, "Non-deterministic encryption must produce different ciphertexts"

    def test_both_ciphertexts_decrypt_to_original(self, settings):
        plaintext = "same_plaintext"
        ct1 = encrypt_pii(plaintext, settings.encryption_key)
        ct2 = encrypt_pii(plaintext, settings.encryption_key)
        assert decrypt_pii(ct1, settings.encryption_key) == plaintext
        assert decrypt_pii(ct2, settings.encryption_key) == plaintext

    def test_ciphertext_is_valid_base64(self, settings):
        ciphertext = encrypt_pii("test_value", settings.encryption_key)
        # Should be valid base64 without error
        decoded = base64.b64decode(ciphertext)
        # nonce(12) + at least 1 byte plaintext + tag(16) = at least 29 bytes
        assert len(decoded) >= 12 + 16


class TestPIIEncryptionIntegrity:
    """2.4 — Tampered ciphertext raises error; wrong-length key fails explicitly."""

    def test_tampered_ciphertext_raises(self, settings):
        ciphertext = encrypt_pii("my_secret_dni", settings.encryption_key)
        raw = base64.b64decode(ciphertext)
        # Flip the last byte of the authentication tag
        tampered = bytearray(raw)
        tampered[-1] ^= 0xFF
        tampered_b64 = base64.b64encode(bytes(tampered)).decode()

        with pytest.raises(Exception):
            decrypt_pii(tampered_b64, settings.encryption_key)

    def test_wrong_key_raises(self, settings):
        ciphertext = encrypt_pii("my_secret_dni", settings.encryption_key)
        wrong_key = "x" * 32
        with pytest.raises(Exception):
            decrypt_pii(ciphertext, wrong_key)

    def test_key_not_32_bytes_raises(self):
        with pytest.raises((ValueError, Exception)):
            encrypt_pii("test", "short_key")

    def test_truncated_ciphertext_raises(self, settings):
        ciphertext = encrypt_pii("my_secret", settings.encryption_key)
        raw = base64.b64decode(ciphertext)
        truncated = base64.b64encode(raw[:5]).decode()
        with pytest.raises(Exception):
            decrypt_pii(truncated, settings.encryption_key)


class TestPIIEncryptionNoLogs:
    """2.5 — Helper does NOT log plaintext or ciphertext."""

    def test_encrypt_does_not_log(self, settings, caplog):
        plaintext = "super_secret_12345"
        with caplog.at_level(logging.DEBUG, logger="app.core.security"):
            encrypt_pii(plaintext, settings.encryption_key)
        for record in caplog.records:
            assert plaintext not in record.message
            assert plaintext not in str(record.args)

    def test_decrypt_does_not_log(self, settings, caplog):
        plaintext = "super_secret_12345"
        ciphertext = encrypt_pii(plaintext, settings.encryption_key)
        with caplog.at_level(logging.DEBUG, logger="app.core.security"):
            decrypt_pii(ciphertext, settings.encryption_key)
        for record in caplog.records:
            assert plaintext not in record.message
            assert ciphertext not in record.message
