from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "dev-insecure-change-me"
COOKIE_NAME = "teledev_session"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="TELEDEV_", extra="ignore")

    app_name: str = "Tele Dev"
    env: str = "dev"  # dev | test | prod
    database_url: str = "sqlite:///./teledev.db"
    secret_key: str = INSECURE_DEFAULT_SECRET
    access_token_minutes: int = 60 * 24 * 7
    # Public address of the web app, e.g. https://teledev.example.com (used for CSRF origin checks).
    public_url: str = "http://localhost:3000"
    # Extra allowed browser origins. Comma-separated or JSON list. Prod normally needs none (same origin).
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    cookie_secure: bool | None = None  # None => secure in prod, not in dev/test

    # Files
    upload_dir: str = "./uploads"
    max_resume_bytes: int = 5 * 1024 * 1024

    # Reputation / abuse controls
    rep_min_voter_age_hours: int = 24
    rate_limit_enabled: bool = True

    # Ingestion worker
    sync_interval_minutes: int = 15

    # Telegram (all optional; secrets come from the environment only)
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_session_path: str = "./secrets/telethon"
    telegram_bot_token: str | None = None  # Bot API + Telegram Login verification
    telegram_bot_username: str | None = None  # shown on the optional "Sign in with Telegram" button

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json
                return json.loads(v)
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("telegram_api_id", "telegram_api_hash", "telegram_bot_token", "telegram_bot_username", mode="before")
    @classmethod
    def _empty_is_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @property
    def secure_cookies(self) -> bool:
        return self.env == "prod" if self.cookie_secure is None else self.cookie_secure

    @property
    def allowed_origins(self) -> set[str]:
        return {o.rstrip("/") for o in [self.public_url, *self.cors_origins] if o}

    def assert_safe_for_env(self) -> None:
        if self.env != "prod":
            return
        problems = []
        if self.secret_key == INSECURE_DEFAULT_SECRET or len(self.secret_key) < 32:
            problems.append("TELEDEV_SECRET_KEY must be set to a random string of at least 32 characters")
        if self.database_url.startswith("sqlite"):
            problems.append("TELEDEV_DATABASE_URL must point to PostgreSQL in production")
        if not self.public_url.startswith("https://"):
            problems.append("TELEDEV_PUBLIC_URL must be the https:// address of your site")
        if problems:
            raise RuntimeError("Refusing to start in production: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
