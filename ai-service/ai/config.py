"""Settings, read from environment variables (or ai-service/.env, which is never committed)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

MAX_PDF_BYTES = 10 * 1024 * 1024   # contract: PDF only, max 10 MB
MAX_PAGES = 30                     # contract: only the first 30 pages are read
MAX_TOPICS = 30
MIN_MINUTES, MAX_MINUTES = 15, 600


@dataclass(frozen=True)
class LLMSettings:
    provider: str
    api_key: str
    model: str
    timeout_seconds: float


def llm_settings() -> LLMSettings:
    return LLMSettings(
        provider=os.getenv("LLM_PROVIDER", "gemini").strip().lower(),
        api_key=os.getenv("LLM_API_KEY", "").strip(),
        model=os.getenv("LLM_MODEL", "gemini-2.5-flash").strip(),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "20")),
    )
