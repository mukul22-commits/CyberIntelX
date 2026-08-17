from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    PROJECT_NAME: str = "CyberIntelX"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+asyncpg://cyberintelx:cyberintelx@localhost:5432/cyberintelx"
    DATABASE_URL_SYNC: str = "postgresql://cyberintelx:cyberintelx@localhost:5432/cyberintelx"

    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = "CHANGE-ME-IN-PRODUCTION"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ALGORITHM: str = "HS256"

    VT_API_KEY: str = ""
    MISP_URL: str = ""
    MISP_KEY: str = ""
    OPENCTI_URL: str = ""
    OPENCTI_TOKEN: str = ""
    SHODAN_API_KEY: str = ""

    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 50

    PUBLIC_RATE_LIMIT: str = "30/minute"
    OFFICER_RATE_LIMIT: str = "120/minute"

    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8080"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
