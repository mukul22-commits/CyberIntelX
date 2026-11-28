import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def _base_env(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-local-tests-which-is-long-enough-for-production")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/db")
    monkeypatch.setenv("DATABASE_URL_SYNC", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DB_SSL", "disable")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.setenv("CORS_ORIGINS", '["https://app.example.com","https://admin.example.com"]')


def test_settings_fail_without_database_url(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(ValidationError, match="DATABASE_URL must be set"):
        Settings(_env_file=None)


def test_settings_fail_without_sync_url(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.delenv("DATABASE_URL_SYNC")
    with pytest.raises(ValidationError, match="DATABASE_URL_SYNC must be set"):
        Settings(_env_file=None)


def test_settings_fail_without_secret_key(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.delenv("SECRET_KEY")
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None)


def test_no_hardcoded_database_credentials(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.delenv("DATABASE_URL_SYNC")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_production_requires_admin_password(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("DB_SSL", "require")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    with pytest.raises(ValidationError, match="ADMIN_PASSWORD"):
        Settings(_env_file=None)


def test_production_requires_db_ssl_require(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!Secure1")
    monkeypatch.setenv("DB_SSL", "prefer")
    with pytest.raises(ValidationError, match="DB_SSL"):
        Settings(_env_file=None)


def test_production_rejects_dev_secret_key(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!Secure1")
    monkeypatch.setenv("DB_SSL", "require")
    # 64+ chars but contains dev placeholder pattern
    monkeypatch.setenv("SECRET_KEY", "dev-secret-key-change-in-production-2026-this-is-long-enough-for-production-use")
    with pytest.raises(ValidationError, match="development placeholder"):
        Settings(_env_file=None)


def test_production_rejects_short_secret_key(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!Secure1")
    monkeypatch.setenv("DB_SSL", "require")
    monkeypatch.setenv("SECRET_KEY", "short")
    with pytest.raises(ValidationError, match="at least 64 characters"):
        Settings(_env_file=None)


def test_production_rejects_weak_admin_password(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "weak")
    monkeypatch.setenv("DB_SSL", "require")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_production_rejects_admin_password_no_uppercase(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "adminpass123!secure1")
    monkeypatch.setenv("DB_SSL", "require")
    with pytest.raises(ValidationError, match="uppercase"):
        Settings(_env_file=None)


def test_production_rejects_admin_password_no_lowercase(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "ADMINPASS123!SECURE1")
    monkeypatch.setenv("DB_SSL", "require")
    with pytest.raises(ValidationError, match="lowercase"):
        Settings(_env_file=None)


def test_production_rejects_admin_password_no_digit(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass!Secure")
    monkeypatch.setenv("DB_SSL", "require")
    with pytest.raises(ValidationError, match="digit"):
        Settings(_env_file=None)


def test_production_rejects_admin_password_no_special(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123Secure1")
    monkeypatch.setenv("DB_SSL", "require")
    with pytest.raises(ValidationError, match="special character"):
        Settings(_env_file=None)


def test_production_rejects_cors_localhost(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!Secure1")
    monkeypatch.setenv("DB_SSL", "require")
    monkeypatch.setenv("CORS_ORIGINS", '["http://localhost:3000"]')
    with pytest.raises(ValidationError, match="localhost"):
        Settings(_env_file=None)


def test_production_rejects_cors_wildcard(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!Secure1")
    monkeypatch.setenv("DB_SSL", "require")
    monkeypatch.setenv("CORS_ORIGINS", '["*"]')
    with pytest.raises(ValidationError, match="wildcards"):
        Settings(_env_file=None)


def test_production_settings_construct_when_complete(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!Secure1")
    monkeypatch.setenv("DB_SSL", "require")
    monkeypatch.setenv("CORS_ORIGINS", '["https://app.example.com","https://admin.example.com"]')
    settings = Settings(_env_file=None)
    assert settings.is_production is True