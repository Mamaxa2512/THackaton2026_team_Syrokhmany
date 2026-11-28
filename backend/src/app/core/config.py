from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings. Every value comes from the environment."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    app_url: str = "http://localhost:5173"
    log_level: str = "INFO"

    database_url: str
    test_database_url: str | None = None
    session_secret: str

    session_ttl_days: int = 30
    login_code_ttl_minutes: int = 10
    login_code_max_attempts: int = 5
    organizer_invitation_ttl_hours: int = Field(default=72, ge=1, le=720)

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "noreply@example.com"

    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@example.com"

    @property
    def cookie_secure(self) -> bool:
        return self.app_env != "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
