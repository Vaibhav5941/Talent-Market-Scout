"""Application settings loaded from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash-lite",
    "openai": "gpt-5.4-nano",
    "anthropic": "claude-haiku-5-5",
}


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Runtime configuration. Secrets are excluded from ``repr``."""

    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    min_postings: int = 15
    max_retries: int = 2
    results_per_page: int = 50
    max_pages: int = 3
    max_tool_calls: int = 6
    batch_threshold: int = 200
    batch_size: int = 100
    max_clarification_rounds: int = 2
    request_timeout: float = 20.0
    output_dir: Path = BASE_DIR / "output"

    def __repr__(self) -> str:  # never leak keys into logs or tracebacks
        return (f"Settings(provider={self.llm_provider!r}, model={self.llm_model!r}, "
                f"adzuna={self.has_adzuna}, llm={self.has_llm})")

    @property
    def has_adzuna(self) -> bool:
        return bool(self.adzuna_app_id and self.adzuna_app_key)

    @property
    def has_llm(self) -> bool:
        return bool(self.llm_api_key and self.llm_provider in DEFAULT_MODELS)


def load_settings(env_file: Path | None = None) -> Settings:
    """Read ``.env`` (if present) and the process environment."""
    load_dotenv(env_file or BASE_DIR / ".env")
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    return Settings(
        adzuna_app_id=os.getenv("ADZUNA_APP_ID", "").strip(),
        adzuna_app_key=os.getenv("ADZUNA_APP_KEY", "").strip(),
        llm_provider=provider,
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "").strip() or DEFAULT_MODELS.get(provider, ""),
        min_postings=_int_env("MIN_POSTINGS", 15),
        results_per_page=min(_int_env("RESULTS_PER_PAGE", 50), 50),
        max_pages=_int_env("MAX_PAGES", 3),
    )
