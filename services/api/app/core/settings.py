from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SyntaxLand API"
    app_env: str = "development"
    log_level: str = "INFO"
    auth0_issuer: str | None = None
    auth0_audience: str | None = None
    web_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    guest_session_ttl_days: int = Field(default=30, ge=1, le=365)
    database_url: str = Field(
        default="postgresql+asyncpg://syntaxland:syntaxland@localhost:5432/syntaxland",
    )
    test_database_url: str = Field(
        default="postgresql+asyncpg://syntaxland_test:syntaxland_test@localhost:5432/syntaxland_test",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
