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

    # Password recovery e-mail (SMTP, e.g. Gmail app password, SES, Resend, Brevo). Empty host = codes are
    # not e-mailed: in dev they are logged, in production the recovery step fails until SMTP is set.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "Baby Shark <no-reply@yalla-v.com>"
    # How long a recovery code works, and how many wrong tries one code allows.
    password_reset_minutes: int = 15
    # Sign in with Google: comma-separated OAuth client ids the app's ID tokens are issued for (the Web client id).
    # Empty = POST /auth/google answers 503.
    google_client_ids: str = ""
    password_reset_max_attempts: int = 5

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
    # On Google Cloud (Cloud Run) in the Firebase project itself: use the runtime service account, no key file.
    firebase_use_adc: bool = False

    # RevenueCat REST API secret key (server only; never ship it in the app) and the entitlement that
    # unlocks the full plan. Without the key, POST /me/subscription/sync just returns the stored state.
    revenuecat_secret_key: str | None = None
    revenuecat_entitlement: str = "premium"

    # Seed admin (dev only)
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = "admin12345"

    # ---- capacity (see docs/SCALING.md). Each API process has its own pool, so the total number of
    # Postgres connections is processes × (pool_size + max_overflow) plus the worker's.
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout_seconds: int = 10
    db_pool_pre_ping: bool = False
    # Behind a transaction pooler (Supabase Supavisor port 6543, PgBouncer): no prepared-statement cache and
    # a unique name per statement, because consecutive statements may run on different server connections.
    db_transaction_pooler: bool = False
    # TLS to the database (required by Supabase and most hosted Postgres).
    db_ssl: bool = False
    # Migrations need a session connection: Supabase's session pooler (port 5432) or a direct URL.
    # Empty means use database_url.
    migration_database_url: str = ""
    # Shared curriculum content (weeks, steps, exercises, milestones) is kept in memory for this long.
    # Admin edits clear it at once in the process that made them; other processes pick it up within this time.
    content_cache_seconds: int = 60
    # Login and register attempts per client IP per minute, per API process.
    auth_rate_limit_per_minute: int = 20
    # Push deliveries the worker runs at the same time.
    worker_concurrency: int = 32
    # Error reporting (sentry.io or self-hosted Sentry). Empty = off. No personal data is sent (app/observability.py).
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 0.0  # performance tracing; 0.05 = 5% of requests
    # Swagger UI and /openapi.json. Default: on in dev, off in prod.
    expose_docs: bool | None = None

    @property
    def is_prod(self) -> bool:
        return self.env.lower() in ("prod", "production")

    def production_problems(self) -> list[str]:
        """Settings that must not reach production with their development defaults."""
        problems = []
        if self.jwt_secret in ("change-me-in-production", "replace-with-a-long-random-string") or len(self.jwt_secret) < 32:
            problems.append("BS_JWT_SECRET must be a random value of at least 32 characters")
        if self.revenuecat_webhook_secret in ("change-me", "replace-me") or self.revenuecat_webhook_secret.startswith("CHANGE_ME"):
            problems.append("BS_REVENUECAT_WEBHOOK_SECRET is still a placeholder")
        if self.seed_admin_password in ("admin12345",) or self.seed_admin_password.startswith("CHANGE_ME"):
            problems.append("BS_SEED_ADMIN_PASSWORD is still a placeholder")
        if "CHANGE_ME" in self.database_url:
            problems.append("BS_DATABASE_URL / POSTGRES_PASSWORD is still a placeholder")
        if any("localhost" in o for o in self.cors_origins):
            problems.append("BS_CORS_ORIGINS still allows localhost")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
