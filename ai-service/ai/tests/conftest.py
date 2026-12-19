import pytest


@pytest.fixture(autouse=True)
def no_real_llm_key(monkeypatch):
    """Tests never see a real key, even if the developer has an .env file."""
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "")
