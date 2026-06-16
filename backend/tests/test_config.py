"""
Tests for core/config.py — Settings (Pydantic v2 / pydantic-settings).
TDD: RED → GREEN → TRIANGULATE
"""
import pytest
from pydantic import ValidationError


class TestSettingsValidLoad:
    """(GREEN) Settings instantiates with valid environment."""

    def test_settings_instantiate_with_valid_env(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)

        from app.core.config import Settings

        s = Settings()
        assert s.database_url == "postgresql+asyncpg://u:p@localhost:5432/db"
        assert s.access_token_expire_minutes == 15  # default value

    def test_access_token_expire_minutes_default(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)

        from app.core.config import Settings

        s = Settings()
        assert s.access_token_expire_minutes == 15

    def test_access_token_expire_minutes_custom(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)
        monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")

        from app.core.config import Settings

        s = Settings()
        assert s.access_token_expire_minutes == 60


class TestSettingsValidationErrors:
    """(TRIANGULATE) Settings fails clearly on missing/invalid variables."""

    def test_missing_database_url_raises(self, monkeypatch):
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)

        from app.core.config import Settings

        with pytest.raises((ValidationError, ValueError)):
            Settings()

    def test_secret_key_too_short_raises(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "tooshort")
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)

        from app.core.config import Settings

        with pytest.raises((ValidationError, ValueError)):
            Settings()

    def test_encryption_key_wrong_length_raises(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "tooshort")

        from app.core.config import Settings

        with pytest.raises((ValidationError, ValueError)):
            Settings()

    def test_invalid_type_access_token_expire_raises(self, monkeypatch):
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)
        monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "not_a_number")

        from app.core.config import Settings

        with pytest.raises((ValidationError, ValueError)):
            Settings()


class TestAllowedOriginsValidator:
    """(TRIANGULATE) allowed_origins field_validator handles str and list inputs."""

    def test_allowed_origins_from_comma_string(self, monkeypatch):
        """A comma-separated string env value is split into a list of stripped origins."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)
        monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.com,https://b.com")

        from app.core.config import Settings

        s = Settings()
        assert s.allowed_origins == ["https://a.com", "https://b.com"]

    def test_allowed_origins_default(self, monkeypatch):
        """Without ALLOWED_ORIGINS set, the default includes localhost dev ports."""
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@localhost:5432/db")
        monkeypatch.setenv("SECRET_KEY", "a" * 32)
        monkeypatch.setenv("ENCRYPTION_KEY", "b" * 32)
        monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)

        from app.core.config import Settings

        s = Settings()
        assert "http://localhost:5173" in s.allowed_origins
        assert "http://localhost:3000" in s.allowed_origins
