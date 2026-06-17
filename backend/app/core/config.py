"""
core/config.py — Typed application configuration using Pydantic v2 / pydantic-settings.

Loads from environment variables and/or a .env file at startup.
A missing required variable or invalid value raises ValidationError immediately,
preventing the application from starting with a broken configuration.
"""
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Required variables:
    - DATABASE_URL: PostgreSQL async DSN (asyncpg driver)
    - SECRET_KEY: JWT signing key, minimum 32 characters
    - ENCRYPTION_KEY: AES-256 key for PII, exactly 32 characters

    Optional variables (have defaults):
    - ACCESS_TOKEN_EXPIRE_MINUTES: JWT access token lifetime, default 15
    - APP_ENV: deployment environment, default "development"
    - LOG_LEVEL: logging level, default "INFO"
    - OTLP_ENDPOINT: OpenTelemetry exporter endpoint, default "" (disabled)
    - OTEL_SERVICE_NAME: service name for traces, default "activia-trace-api"
    - ALLOWED_ORIGINS: CORS allowed origins, comma-separated. Default: localhost dev ports.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
    )

    # --- Database ---
    database_url: str = Field(..., description="PostgreSQL async DSN (asyncpg)")
    database_url_test: str | None = Field(
        default=None, description="PostgreSQL test database DSN (used by pytest)"
    )

    # --- Security ---
    secret_key: str = Field(..., description="JWT signing key, min 32 characters")
    encryption_key: str = Field(
        ..., description="AES-256 key for PII encryption, exactly 32 characters"
    )
    access_token_expire_minutes: int = Field(
        default=15, description="JWT access token lifetime in minutes"
    )
    refresh_token_expire_days: int = Field(
        default=30, description="JWT refresh token lifetime in days"
    )
    mfa_token_expire_minutes: int = Field(
        default=5, description="JWT MFA token lifetime in minutes"
    )
    password_reset_expire_minutes: int = Field(
        default=30, description="Password reset token lifetime in minutes"
    )

    # --- Application ---
    app_env: str = Field(default="development", description="deployment environment")
    log_level: str = Field(default="INFO", description="logging level")

    # --- Comunicaciones ---
    n8n_webhook_url: str = Field(
        default="", description="URL del webhook N8N para despacho de emails (vacío = deshabilitado)"
    )
    worker_interval_seconds: int = Field(
        default=30, description="Intervalo en segundos entre ciclos del worker de comunicaciones"
    )

    # --- Reverse proxy / rate limiting ---
    trusted_proxy_ips: list[str] = Field(
        default=["127.0.0.1"],
        description=(
            "IPs of trusted reverse proxies. Requests from these IPs may set "
            "X-Forwarded-For and the rate limiter will use that header to identify "
            "the real client IP. Set via env var TRUSTED_PROXY_IPS (comma-separated). "
            "Default: 127.0.0.1 (Nginx on same host). "
            "In Docker Compose with Nginx on a virtual network, set the gateway IP "
            "e.g. TRUSTED_PROXY_IPS=172.18.0.1"
        ),
    )

    # --- CORS ---
    allowed_origins: list[str] = Field(
        default=["http://localhost:5173", "http://localhost:3000"],
        description=(
            "Orígenes CORS permitidos. En .env, separar por coma: "
            "ALLOWED_ORIGINS=https://app.dominio.com,https://admin.dominio.com"
        ),
    )

    # --- OpenTelemetry ---
    otlp_endpoint: str = Field(
        default="", description="OTLP exporter endpoint (empty = disabled)"
    )
    otel_service_name: str = Field(
        default="activia-trace-api", description="service name for OTel traces"
    )

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError(
                f"SECRET_KEY must be at least 32 characters long, got {len(v)}"
            )
        return v

    @field_validator("encryption_key")
    @classmethod
    def validate_encryption_key(cls, v: str) -> str:
        if len(v) != 32:
            raise ValueError(
                f"ENCRYPTION_KEY must be exactly 32 characters (AES-256), got {len(v)}"
            )
        return v

    @field_validator("trusted_proxy_ips", mode="before")
    @classmethod
    def parse_trusted_proxy_ips(cls, v: object) -> list[str]:
        """Accept comma-separated string or list from env."""
        if isinstance(v, str):
            return [ip.strip() for ip in v.split(",") if ip.strip()]
        return v  # already a list (JSON-parsed by pydantic-settings)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v: object) -> list[str]:
        """Accept comma-separated string or list from env."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v  # already a list (JSON-parsed by pydantic-settings)


@lru_cache(maxsize=None)
def get_settings() -> Settings:
    """Return a cached Settings instance.

    Cached globally so env vars are parsed once at startup.
    Use FastAPI's Depends(get_settings) for dependency injection.
    """
    return Settings()
