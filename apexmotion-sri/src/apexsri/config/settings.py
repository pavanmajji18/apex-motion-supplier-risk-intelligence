"""Environment-driven settings using Pydantic Settings (no hardcoded secrets)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    euri_api_key: str = Field(default="", alias="EURI_API_KEY")
    euri_base_url: str = Field(
        default="https://api.euron.one/api/v1/euri",
        alias="EURI_BASE_URL",
    )
    euri_model: str = Field(default="gpt-6.1-sol", alias="EURI_MODEL")

    langchain_tracing_v2: bool = Field(default=False, alias="LANGCHAIN_TRACING_V2")
    langsmith_api_key: str = Field(default="", alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(
        default="apexmotion-sri-sr-2026-091",
        alias="LANGSMITH_PROJECT",
    )
    langsmith_endpoint: str = Field(
        default="https://api.smith.langchain.com",
        alias="LANGSMITH_ENDPOINT",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    sri_db_path: str = Field(default="data/sri.db", alias="SRI_DB_PATH")
    agent_checkpoint_db_path: str = Field(
        default="data/agent_checkpoints.db",
        alias="AGENT_CHECKPOINT_DB_PATH",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    api_base_url: str = Field(default="http://127.0.0.1:8000", alias="API_BASE_URL")

    @property
    def resolved_sri_db_path(self) -> Path:
        path = Path(self.sri_db_path)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def resolved_checkpoint_db_path(self) -> Path:
        path = Path(self.agent_checkpoint_db_path)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def seed_file_path(self) -> Path:
        return PROJECT_ROOT / "data" / "seed_sr_2026_091.json"

    @property
    def documents_dir(self) -> Path:
        return PROJECT_ROOT / "data" / "documents"

    def has_valid_euri_key(self) -> bool:
        cleaned = self.euri_api_key.strip()
        return bool(cleaned) and not cleaned.lower().startswith(("your_", "replace_", "change_"))


def configure_langsmith(settings: Settings) -> None:
    """Propagate LangSmith env settings only when a real key is configured."""
    if settings.langchain_tracing_v2 and settings.langsmith_api_key and not settings.langsmith_api_key.lower().startswith("your_"):
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
        os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
        os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    else:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        os.environ["LANGSMITH_TRACING"] = "false"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    settings = Settings()
    configure_langsmith(settings)
    return settings
