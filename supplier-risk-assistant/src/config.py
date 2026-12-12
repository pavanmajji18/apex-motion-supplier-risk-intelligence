"""Environment configuration, validation, and logging setup for Supplier Risk Assistant."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_PATH = PACKAGE_ROOT / ".env"
DEFAULT_EURI_BASE_URL = "https://api.euron.one/api/v1/euri"
DEFAULT_EURI_MODEL = "gpt-6.1-sol"
DEFAULT_LANGSMITH_PROJECT = "apex-motion-supplier-risk-assistant"
DEFAULT_LANGSMITH_ENDPOINT = "https://api.smith.langchain.com"

_PLACEHOLDER_PREFIXES = ("YOUR_", "REPLACE_", "CHANGE_ME")


class ConfigError(ValueError):
    """Raised when required environment variables are missing or invalid."""


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from environment / .env."""

    euri_api_key: str
    euri_base_url: str
    euri_model: str
    langchain_tracing_v2: bool
    langsmith_api_key: str
    langsmith_project: str
    langsmith_endpoint: str
    sqlite_db_path: Path
    log_level: str = "INFO"


def _is_placeholder(value: str) -> bool:
    """Return True when a secret/config value looks like an unedited template."""
    cleaned = value.strip()
    if not cleaned:
        return True
    upper = cleaned.upper()
    return any(upper.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def _parse_bool(value: str | None, default: bool = True) -> bool:
    """Parse standard boolean environment strings safely."""
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure root logging cleanly without duplicating handlers."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=numeric_level,
            format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    else:
        root_logger.setLevel(numeric_level)

    # Reduce third-party HTTP noise while keeping application logs crisp.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    return logging.getLogger("supplier_risk_assistant")


def configure_langsmith_env(settings: Settings) -> None:
    """Synchronize LangSmith / LangChain tracing variables into os.environ."""
    tracing_flag = "true" if settings.langchain_tracing_v2 else "false"
    os.environ["LANGCHAIN_TRACING_V2"] = tracing_flag
    os.environ["LANGSMITH_TRACING"] = tracing_flag
    os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
    try:
        from langsmith import utils as langsmith_utils

        langsmith_utils.get_env_var.cache_clear()
        langsmith_utils.get_tracer_project.cache_clear()
    except Exception:
        pass


def load_settings(
    env_path: str | Path | None = DEFAULT_ENV_PATH,
    *,
    require_api_keys: bool = True,
    require_langsmith: bool = True,
    override_env: bool = True,
) -> Settings:
    """Load `.env`, validate required settings, configure logging and LangSmith."""
    if env_path is not None:
        resolved_env = Path(env_path)
        if resolved_env.exists():
            load_dotenv(dotenv_path=resolved_env, override=override_env)

    log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"
    configure_logging(log_level)
    logger = logging.getLogger(__name__)

    euri_api_key = os.getenv("EURI_API_KEY", "").strip()
    euri_base_url = os.getenv("EURI_BASE_URL", DEFAULT_EURI_BASE_URL).strip() or DEFAULT_EURI_BASE_URL
    euri_model = os.getenv("EURI_MODEL", DEFAULT_EURI_MODEL).strip() or DEFAULT_EURI_MODEL

    tracing_raw = os.getenv("LANGCHAIN_TRACING_V2") or os.getenv("LANGSMITH_TRACING")
    langchain_tracing_v2 = _parse_bool(tracing_raw, default=True)
    langsmith_api_key = (
        os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY") or ""
    ).strip()
    langsmith_project = (
        os.getenv("LANGSMITH_PROJECT")
        or os.getenv("LANGCHAIN_PROJECT")
        or DEFAULT_LANGSMITH_PROJECT
    ).strip()
    langsmith_endpoint = (
        os.getenv("LANGSMITH_ENDPOINT") or DEFAULT_LANGSMITH_ENDPOINT
    ).strip()

    db_raw = os.getenv("SQLITE_DB_PATH", "agent_memory.db").strip() or "agent_memory.db"
    sqlite_db_path = Path(db_raw)
    if not sqlite_db_path.is_absolute():
        sqlite_db_path = PACKAGE_ROOT / sqlite_db_path

    if require_api_keys and _is_placeholder(euri_api_key):
        raise ConfigError(
            "EURI_API_KEY is missing or still set to a placeholder. "
            "Copy .env.example to .env and provide a valid EURI_API_KEY."
        )

    if not euri_base_url.startswith(("https://", "http://")):
        raise ConfigError(
            f"EURI_BASE_URL must start with https:// or http:// (got {euri_base_url!r})."
        )

    if _is_placeholder(euri_model):
        raise ConfigError("EURI_MODEL must be set to a valid tool-calling model ID.")

    if require_api_keys and require_langsmith and langchain_tracing_v2:
        if _is_placeholder(langsmith_api_key):
            raise ConfigError(
                "LANGSMITH_API_KEY is required when LANGCHAIN_TRACING_V2=true. "
                "Set LANGSMITH_API_KEY in .env or disable tracing explicitly."
            )
        if _is_placeholder(langsmith_project):
            raise ConfigError("LANGSMITH_PROJECT must be set to a non-empty project name.")

    settings = Settings(
        euri_api_key=euri_api_key,
        euri_base_url=euri_base_url,
        euri_model=euri_model,
        langchain_tracing_v2=langchain_tracing_v2,
        langsmith_api_key=langsmith_api_key,
        langsmith_project=langsmith_project,
        langsmith_endpoint=langsmith_endpoint,
        sqlite_db_path=sqlite_db_path,
        log_level=log_level,
    )
    configure_langsmith_env(settings)
    logger.info(
        "Configuration loaded (model=%s, base_url=%s, langsmith_tracing=%s, project=%s)",
        settings.euri_model,
        settings.euri_base_url,
        settings.langchain_tracing_v2,
        settings.langsmith_project,
    )
    return settings
