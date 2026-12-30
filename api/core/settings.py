"""Settings come from the environment, or from .env on this PC. There are no hidden defaults."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).parents[2] / ".env"
SOURCE = SettingsConfigDict(
    env_prefix="BRAINS_",
    env_file=ENV_FILE,
    extra="ignore",
    # Otherwise the message about a missing setting repeats the values of the others.
    hide_input_in_errors=True,
)


class Settings(BaseSettings):
    model_config = SOURCE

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
    """https://resend:the-key@api.resend.com/emails, or smtp://host:port on this PC."""
    mail_from: str
    address_header: Literal["none", "x-real-ip"]
    """The header in which the host itself writes the visitor's address: x-real-ip on Railway.
    None where nothing stands in front, as on this PC. X-Forwarded-For is not a choice, because a
    visitor can fill it in."""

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

    model_config = SOURCE

    migration_url: SecretStr
    owner_email: SecretStr = SecretStr("")


class PrivacySettings(BaseSettings):
    """For the worker only. The web-facing API must not even have this password."""

    model_config = SOURCE

    privacy_url: SecretStr
    """The same database as the brains_privacy role, which deletes what a person left behind."""


class SandboxSettings(BaseSettings):
    """For the worker only, which is the one that opens uploaded files."""

    model_config = SOURCE

    sandbox: Literal["docker", "modal"] = "docker"
    """Docker on this PC and in the checks. Modal where the worker is itself in a container."""
    sandbox_image: str = "brains-sandbox:dev"
    """Live, a full address that ends in @sha256:, so that it can never change by itself."""
    modal_token_id: SecretStr = SecretStr("")
    modal_token_secret: SecretStr = SecretStr("")


@lru_cache
def settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
