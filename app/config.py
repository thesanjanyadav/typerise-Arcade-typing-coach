"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings sourced from environment variables."""

    secret_key: str
    database_url: str
    admin_email: str
    admin_password: str
    admin_name: str
    pro_price_inr: int
    pro_duration_days: int
    cookie_secure: bool


def load_settings() -> Settings:
    """Load and validate application settings from environment variables."""
    secret_key = os.getenv("SECRET_KEY", "").strip()
    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY environment variable is required. "
            "Copy .env.example to .env and set SECRET_KEY."
        )

    database_url = os.getenv("DATABASE_URL", "sqlite:///./typerise.db").strip()
    if database_url.startswith(("postgres://", "postgresql://")):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

    if os.getenv("VERCEL") == "1" and database_url.startswith("sqlite"):
        raise RuntimeError(
            "DATABASE_URL must point to a persistent PostgreSQL database on Vercel. "
            "SQLite files are not persistent in serverless deployments."
        )

    return Settings(
        secret_key=secret_key,
        database_url=database_url,
        admin_email=os.getenv("ADMIN_EMAIL", "").strip(),
        admin_password=os.getenv("ADMIN_PASSWORD", ""),
        admin_name=os.getenv("ADMIN_NAME", "TypeRise Admin").strip() or "TypeRise Admin",
        pro_price_inr=int(os.getenv("PRO_PRICE_INR", "100")),
        pro_duration_days=int(os.getenv("PRO_DURATION_DAYS", "30")),
        cookie_secure=os.getenv("COOKIE_SECURE", "false").strip().lower() == "true",
    )


settings = load_settings()
