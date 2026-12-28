"""Settings come from the environment, or from .env on this PC. There are no hidden defaults."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BRAINS_", env_file=ENV_FILE, extra="ignore")

    environment: Literal["local", "production"]
    web_address: str
    """Where people open BRAINS, such as http://localhost:3000. Also the only allowed origin."""
    database_url: SecretStr
    """Must use the brains_app role."""
    view_url: SecretStr
    """The same database as the brains_viewer role, which can look at a project but not write."""
    redis_url: SecretStr
    encryption_key: SecretStr
    """32 random bytes in base64."""
    schedule_secret: SecretStr
    mail_url: SecretStr
    """smtp://host:port, or smtps://user:password@host:port."""
    mail_from: str
    trusted_proxies: int
    """How many of our servers add the caller's address to X-Forwarded-For. Next.js does not, so
    never count it. Too low, and everyone shares one address. Too high, and it can be forged."""

    files_url: str
    """The file store: Cloudflare R2, or its stand-in on this PC."""
    files_public_url: str
    """Where browsers reach the file store. Empty if it is the same address."""
    files_bucket: str
    files_key: SecretStr
    files_secret: SecretStr

    @property
    def secure(self) -> bool:
        return self.environment == "production"


class OwnerSettings(BaseSettings):
    """Used only by migrations and the owner command, never by the running app."""

    model_config = SettingsConfigDict(env_prefix="BRAINS_", env_file=ENV_FILE, extra="ignore")

    migration_url: SecretStr
    owner_email: SecretStr = SecretStr("")


class PrivacySettings(BaseSettings):
    """For the worker only. The web-facing API must not even have this password."""

    model_config = SettingsConfigDict(env_prefix="BRAINS_", env_file=ENV_FILE, extra="ignore")

    privacy_url: SecretStr
    """The same database as the brains_privacy role, which deletes what a person left behind."""


@lru_cache
def settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
