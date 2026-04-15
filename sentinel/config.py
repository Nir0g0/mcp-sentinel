from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SENTINEL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    upstream_url: str = "http://localhost:8080/mcp"
    database_url: str = "sqlite+aiosqlite:///./sentinel.db"

    auth_enabled: bool = True
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_audience: str = "mcp-sentinel"
    jwt_issuer: str = "local-dev"

    policy_file: str = ""

    detector_enabled: bool = True

    log_level: str = "INFO"

    request_timeout_seconds: float = Field(default=30.0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
