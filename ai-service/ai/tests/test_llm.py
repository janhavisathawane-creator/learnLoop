import json

import httpx
import pytest
from pydantic import BaseModel

from ai.config import LLMSettings
from ai.errors import AIError
from ai.llm import GeminiProvider, ProviderError, ProviderTimeout, complete_json, get_provider
from ai.tests.helpers import FakeProvider


class Answer(BaseModel):
    value: int


def test_valid_json_is_returned_as_a_checked_object():
    assert complete_json(FakeProvider('{"value": 3}'), "sys", "prompt", Answer).value == 3


def test_code_fences_are_tolerated():
    assert complete_json(FakeProvider('```json\n{"value": 4}\n```'), "s", "p", Answer).value == 4


def test_a_bad_answer_is_retried_once():
    fake = FakeProvider("not json", '{"value": 5}')
    assert complete_json(fake, "s", "p", Answer).value == 5
    assert len(fake.calls) == 2


@pytest.mark.parametrize("bad", ["not json", '{"value": "many"}', '{"other": 1}', ""])
def test_two_bad_answers_give_llm_bad_response(bad):
    fake = FakeProvider(bad, bad)
    with pytest.raises(AIError) as err:
        complete_json(fake, "s", "p", Answer)
    assert (err.value.status, err.value.code) == (502, "LLM_BAD_RESPONSE")
    assert len(fake.calls) == 2


def test_timeouts_are_retried_once_then_reported():
    with pytest.raises(AIError) as err:
        complete_json(FakeProvider(ProviderTimeout(), ProviderTimeout()), "s", "p", Answer)
    assert (err.value.status, err.value.code) == (504, "LLM_TIMEOUT")
    assert complete_json(FakeProvider(ProviderTimeout(), '{"value": 1}'), "s", "p", Answer).value == 1


def test_a_non_retryable_provider_error_is_not_retried():
    fake = FakeProvider(ProviderError("provider status 401", retryable=False), '{"value": 1}')
    with pytest.raises(AIError) as err:
        complete_json(fake, "s", "p", Answer)
    assert (err.value.status, err.value.code) == (502, "LLM_UNAVAILABLE")
    assert len(fake.calls) == 1


def test_missing_api_key_is_llm_unavailable():
    with pytest.raises(AIError) as err:
        get_provider()
    assert err.value.code == "LLM_UNAVAILABLE"


# ---------------------------------------------------------------- Gemini adapter, with a mocked network

SETTINGS = LLMSettings(provider="gemini", api_key="test-key", model="test-model", timeout_seconds=5)


def gemini(handler) -> GeminiProvider:
    return GeminiProvider(SETTINGS, client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_gemini_request_shape_and_answer():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers["x-goog-api-key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"value": 9}'}]}}]})

    assert gemini(handler).generate("system text", "user text") == '{"value": 9}'
    assert seen["url"].endswith("/models/test-model:generateContent")
    assert seen["key"] == "test-key"
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "system text"
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"


@pytest.mark.parametrize("status, retryable", [(500, True), (503, True), (429, True), (400, False), (401, False)])
def test_gemini_error_status(status, retryable):
    with pytest.raises(ProviderError) as err:
        gemini(lambda r: httpx.Response(status, json={})).generate("s", "p")
    assert err.value.retryable is retryable


def test_gemini_timeout():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(ProviderTimeout):
        gemini(handler).generate("s", "p")


def test_gemini_blocked_answer_counts_as_bad_response():
    assert gemini(lambda r: httpx.Response(200, json={"candidates": []})).generate("s", "p") == ""
