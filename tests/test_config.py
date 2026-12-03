"""Configuration validation tests."""

import pytest

from app.config import load_settings


def test_load_settings_normalizes_postgres_url(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@host/db")
    monkeypatch.delenv("VERCEL", raising=False)

    settings = load_settings()

    assert settings.database_url == "postgresql+psycopg://user:pass@host/db"


def test_load_settings_rejects_sqlite_on_vercel(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./typerise.db")
    monkeypatch.setenv("VERCEL", "1")

    with pytest.raises(RuntimeError, match="persistent PostgreSQL"):
        load_settings()
