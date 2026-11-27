from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="BS_", extra="ignore")

    env: str = "dev"
    database_url: str = "postgresql+asyncpg://babyshark:babyshark@localhost:5432/babyshark"

    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 30

    cors_origins: list[str] = ["http://localhost:3000"]

    # S3-compatible media storage (AWS S3, Cloudflare R2 or MinIO)
    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_region: str = "auto"
    s3_bucket: str = "babyshark-media"
    s3_access_key_id: str = "minioadmin"
    s3_secret_access_key: str = "minioadmin"
    media_public_base_url: str = "http://localhost:9000/babyshark-media"
    upload_url_ttl_seconds: int = 900

    # RevenueCat webhook shared secret (Authorization header value)
    revenuecat_webhook_secret: str = "change-me"

    # Firebase Cloud Messaging (HTTP v1). Either the service-account JSON itself, or a path to it.
    # Without them, push notifications are logged instead of sent.
    firebase_credentials_json: str | None = Field(
        None, validation_alias=AliasChoices("FIREBASE_CREDENTIALS_JSON", "BS_FIREBASE_CREDENTIALS_JSON")
    )
    firebase_credentials_path: str | None = Field(
        None, validation_alias=AliasChoices("FIREBASE_CREDENTIALS_PATH", "BS_FIREBASE_CREDENTIALS_PATH")
    )

    # RevenueCat REST API secret key (server only; never ship it in the app) and the entitlement that
    # unlocks the full plan. Without the key, POST /me/subscription/sync just returns the stored state.
    revenuecat_secret_key: str | None = None
    revenuecat_entitlement: str = "premium"

    # Seed admin (dev only)
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = "admin12345"


@lru_cache
def get_settings() -> Settings:
    return Settings()
