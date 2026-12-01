"""Validated application configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _use_psycopg_driver(url: str) -> str:
    """Let operators paste Supabase's standard PostgreSQL URL format."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


class Settings(BaseSettings):
    """Configuration parsed once at the application boundary."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "demo", "test", "production"] = "development"
    database_url: str = "sqlite:///./tutormatch.db"
    migration_database_url: str = ""
    database_serverless: bool = False
    demo_auth_enabled: bool = False
    payment_provider: Literal["demo", "stripe"] = "demo"
    lesson_payment_provider: Literal["demo", "stripe"] = "demo"
    demo_webhook_secret: str = "demo-webhook-secret-change-me"  # noqa: S105
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_success_url: str = "http://localhost:3000/?payment=success"
    stripe_cancel_url: str = "http://localhost:3000/?payment=cancelled"
    assessment_enabled: bool = False
    api_allowed_origins: str = "http://localhost:3000"
    supabase_jwt_issuer: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwks_url: str = ""
    download_signing_secret: str = "demo-only-download-secret-change-me"  # noqa: S105 - rejected in production
    artifact_directory: str = "output/private"
    storage_backend: Literal["local", "supabase"] = "local"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "private-artifacts"
    request_id_header: str = Field(default="X-Request-ID")

    @model_validator(mode="after")
    def reject_unsafe_production(self) -> "Settings":
        """Normalize Postgres driver URLs and reject unsafe production settings."""
        self.database_url = _use_psycopg_driver(self.database_url)
        if self.migration_database_url:
            self.migration_database_url = _use_psycopg_driver(self.migration_database_url)
        if self.app_env == "production" and (
            self.demo_auth_enabled
            or self.payment_provider == "demo"
            or self.lesson_payment_provider == "demo"
        ):
            raise ValueError("Production refuses demo authentication and payment providers")
        if self.app_env == "production" and not (
            self.supabase_jwt_issuer and self.supabase_jwks_url
        ):
            raise ValueError("Production requires Supabase JWT issuer and JWKS URL")
        if self.app_env == "production" and self.download_signing_secret.startswith("demo-only"):
            raise ValueError("Production requires a private download signing secret")
        if self.storage_backend == "supabase" and not (
            self.supabase_url and self.supabase_service_role_key
        ):
            raise ValueError("Supabase storage requires its URL and service-role key")
        if self.lesson_payment_provider == "stripe" and not (
            self.stripe_secret_key.startswith("sk_test_")
            and self.stripe_webhook_secret.startswith("whsec_")
        ):
            raise ValueError("Stripe lesson payments require test-mode API and webhook secrets")
        if self.app_env == "production" and self.storage_backend != "supabase":
            raise ValueError("Production requires private Supabase storage")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        """Return explicit configured CORS origins."""
        return [origin.strip() for origin in self.api_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the process configuration singleton."""
    return Settings()
