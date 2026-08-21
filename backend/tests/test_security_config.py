import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def _base_env(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-local-tests")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/db")
    monkeypatch.setenv("DATABASE_URL_SYNC", "postgresql://user:pass@localhost/db")
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DB_SSL", "disable")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)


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
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!")
    monkeypatch.setenv("DB_SSL", "prefer")
    with pytest.raises(ValidationError, match="DB_SSL"):
        Settings(_env_file=None)


def test_production_settings_construct_when_complete(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!")
    monkeypatch.setenv("DB_SSL", "require")
    settings = Settings(_env_file=None)
    assert settings.is_production is True