from pydantic_settings import BaseSettings
from pydantic import model_validator
from functools import lru_cache

PRODUCTION_ENVS = {"production", "prod"}


class Settings(BaseSettings):
    PROJECT_NAME: str = "CyberIntelX"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    # Environment: development | test | production
    ENV: str = "development"

    # Required — no hardcoded defaults (fail-closed, see validator below).
    DATABASE_URL: str = ""
    DATABASE_URL_SYNC: str = ""

    # disable | prefer | require  (require is enforced when ENV=production)
    DB_SSL: str = "prefer"

    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = ""  # REQUIRED — set via .env or environment variable
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ALGORITHM: str = "HS256"

    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_BASE_MINUTES: int = 5  # backoff: 5, 15, 60 (capped)
    LOGIN_LOCKOUT_MAX_MINUTES: int = 60
    MFA_TOKEN_EXPIRE_MINUTES: int = 5

    ADMIN_EMAIL: str = "admin@cyberintelx.local"
    ADMIN_PASSWORD: str = ""  # optional — if set, admin user is seeded on startup

    VT_API_KEY: str = ""
    MISP_URL: str = ""
    MISP_KEY: str = ""
    OPENCTI_URL: str = ""
    OPENCTI_TOKEN: str = ""
    SHODAN_API_KEY: str = ""

    UPLOAD_DIR: str = "uploads"
    EVIDENCE_DIR: str = "storage/evidence"
    REPORT_DIR: str = "storage/reports"
    MAX_UPLOAD_SIZE_MB: int = 50

    # Antivirus pipeline (ClamAV clamd). AV is fail-open: if disabled or
    # unreachable, uploads pass with av_status=PENDING_SCAN; the magic-byte
    # allowlist check is always-on regardless of AV availability.
    AV_ENABLED: bool = False
    AV_HOST: str = "127.0.0.1"
    AV_PORT: int = 3310
    AV_TIMEOUT_SECONDS: float = 5.0

    MAX_ENRICHMENTS_PER_DAY: int = 10

    PUBLIC_RATE_LIMIT: str = "10/minute"
    OFFICER_RATE_LIMIT: str = "120/minute"
    AUTH_RATE_LIMIT: str = "5/minute"
    ADMIN_RATE_LIMIT: str = "60/minute"
    RATE_LIMIT_STORAGE: str = ""  # empty = in-process memory; set redis://... for shared/Redis store

    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8080"]

    MIGRATION_MODE: bool = False  # dashboard toggle: True = JWT/API mode, False = legacy SQLite

    @property
    def is_production(self) -> bool:
        return self.ENV.strip().lower() in PRODUCTION_ENVS

    def redacted_summary(self) -> dict:
        """Name → set/unset only; never exposes values (ST-CONFIG-03)."""
        return {
            name: ("set" if getattr(self, name) not in (None, "", [], {}) else "unset")
            for name in self.model_fields
        }

    @model_validator(mode="after")
    def _validate_required_settings(self):
        if not self.SECRET_KEY:
            raise ValueError(
                "SECRET_KEY must be set in the environment or .env file"
            )
        if not self.DATABASE_URL:
            raise ValueError(
                "DATABASE_URL must be set in the environment or .env file "
                "(no hardcoded defaults are allowed)"
            )
        if not self.DATABASE_URL_SYNC:
            raise ValueError(
                "DATABASE_URL_SYNC must be set in the environment or .env file "
                "(used by Alembic migrations)"
            )
        if self.DB_SSL.strip().lower() not in {"disable", "prefer", "require"}:
            raise ValueError("DB_SSL must be one of: disable, prefer, require")
        if self.is_production:
            if not self.ADMIN_PASSWORD:
                raise ValueError("ADMIN_PASSWORD must be set in production")
            if self.DB_SSL.strip().lower() != "require":
                raise ValueError("DB_SSL must be 'require' when ENV=production")
        return self

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
