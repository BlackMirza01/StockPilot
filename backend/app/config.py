from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDERS = ("change-me", "changeme", "dev-secret", "replace-me")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="STOCKPILOT_", env_file=".env", extra="ignore")

    secret_key: str = Field(min_length=32)
    database_url: str = "sqlite:///./stockpilot.db"
    token_expire_minutes: int = 1440
    cors_origins: str = "http://localhost:5201,http://127.0.0.1:5201"
    # Shared password for the demo users; a random one is generated when empty
    demo_password: str = ""
    login_max_failures: int = 5
    login_window_seconds: int = 900

    @field_validator("secret_key")
    @classmethod
    def _no_placeholder(cls, value: str) -> str:
        if any(p in value.lower() for p in _PLACEHOLDERS):
            raise ValueError("secret_key must not be a placeholder value")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
