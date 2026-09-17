"""Typed application configuration with safe read-only defaults."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings for local and test execution."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    orkg_read_only: bool = True
    orkg_base_url: str = "https://orkg.org"
    orkg_api_token: str | None = Field(default=None, repr=False)
    orkg_timeout_seconds: float = Field(default=10.0, gt=0)
    orkg_max_retries: int = Field(default=2, ge=0, le=10)
    orkg_rate_limit_per_second: float = Field(default=2.0, gt=0)
    database_url: str = Field(
        default="postgresql+asyncpg://orkg:orkg@localhost:5432/orkg_agentic",
        repr=False,
    )
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = Field(default=None, repr=False)
    otel_exporter_otlp_endpoint: str | None = None
