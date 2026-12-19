"""The only place that talks to an LLM provider.

    complete_json(provider, system, prompt, Schema) -> Schema instance

returns a checked Pydantic object or raises AIError (LLM_TIMEOUT, LLM_UNAVAILABLE,
LLM_BAD_RESPONSE). It tries at most twice: one call plus one retry.

To switch provider, add a class with `generate(system, prompt) -> str` and pick it in
get_provider(). Nothing else in the service changes. Tests pass a fake provider.
"""

import json
import logging
import time
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .config import LLMSettings, llm_settings
from .errors import AIError

log = logging.getLogger("ai.llm")
T = TypeVar("T", bound=BaseModel)


class ProviderTimeout(Exception):
    pass


class ProviderError(Exception):
    """The provider answered with an error. `retryable` is True for 429 and 5xx."""

    def __init__(self, message: str, retryable: bool):
        super().__init__(message)
        self.retryable = retryable


class LLMProvider(Protocol):
    def generate(self, system: str, prompt: str) -> str:
        """Return the model's raw text answer (expected to be JSON).
        Raise ProviderTimeout or ProviderError."""
        ...


class GeminiProvider:
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, settings: LLMSettings, client: httpx.Client | None = None):
        self.settings = settings
        self.client = client or httpx.Client(timeout=settings.timeout_seconds)

    def generate(self, system: str, prompt: str) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        try:
            r = self.client.post(self.URL.format(model=self.settings.model), json=body,
                                 headers={"x-goog-api-key": self.settings.api_key})
        except httpx.TimeoutException:
            raise ProviderTimeout()
        except httpx.HTTPError as e:
            raise ProviderError(f"network error: {type(e).__name__}", retryable=True)
        if r.status_code != 200:
            raise ProviderError(f"provider status {r.status_code}",
                                retryable=r.status_code == 429 or r.status_code >= 500)
        try:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError):
            return ""   # e.g. a blocked answer: treated as a bad response, so it is retried once


def get_provider() -> LLMProvider:
    """FastAPI dependency. Tests replace it with app.dependency_overrides."""
    settings = llm_settings()
    if settings.provider != "gemini":
        raise AIError(502, "LLM_UNAVAILABLE", f"Unknown LLM_PROVIDER '{settings.provider}'.")
    if not settings.api_key:
        raise AIError(502, "LLM_UNAVAILABLE", "The AI service has no LLM API key configured.")
    return GeminiProvider(settings)


def complete_json(provider: LLMProvider, system: str, prompt: str, schema: type[T],
                  retries: int = 1) -> T:
    last = None
    for attempt in range(retries + 1):
        started = time.monotonic()
        try:
            raw = provider.generate(system, prompt)
            result = schema.model_validate_json(_strip_fences(raw))
            log.info("llm ok attempt=%d ms=%d", attempt + 1, _ms(started))
            return result
        except ProviderTimeout:
            last = AIError(504, "LLM_TIMEOUT", "The AI model did not answer in time. Please try again.")
        except ProviderError as e:
            last = AIError(502, "LLM_UNAVAILABLE", "The AI model is unavailable right now.", [str(e)])
            if not e.retryable:
                log.warning("llm failed code=%s attempt=%d", last.code, attempt + 1)
                raise last
        except (ValidationError, json.JSONDecodeError) as e:
            count = e.error_count() if isinstance(e, ValidationError) else 1
            last = AIError(502, "LLM_BAD_RESPONSE", "The AI model gave an invalid answer. Please try again.",
                           [f"invalid fields: {count}"])
        # Only the error code is logged, never the prompt or the answer (they contain the student's documents).
        log.warning("llm failed code=%s attempt=%d ms=%d", last.code, attempt + 1, _ms(started))
    raise last


def _strip_fences(raw: str) -> str:
    """Some models wrap JSON in ```json fences even when asked not to."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
