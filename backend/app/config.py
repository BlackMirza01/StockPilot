from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="STOCKPILOT_", env_file=".env", extra="ignore")

    secret_key: str = "dev-secret-change-me-in-prod-32b+"
    database_url: str = "sqlite:///./stockpilot.db"
    token_expire_minutes: int = 1440
    cors_origins: str = "http://localhost:5201,http://127.0.0.1:5201"


@lru_cache
def get_settings() -> Settings:
    return Settings()
