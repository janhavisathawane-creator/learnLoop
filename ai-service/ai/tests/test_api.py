"""HTTP tests for main.py and /ai/topics, with a fake LLM."""

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

import main
from ai.router import provider_factory
from ai.tests.helpers import HAPPY_PDF_PAGES, HAPPY_RAW, FakeProvider, load_fixture, make_pdf


@pytest.fixture
def client():
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def use_fake(*answers) -> FakeProvider:
    fake = FakeProvider(*answers)
    main.app.dependency_overrides[provider_factory] = lambda: (lambda: fake)
    return fake


def upload(client, data: bytes, **form):
    return client.post("/ai/topics", files={"file": ("syllabus.pdf", data, "application/pdf")}, data=form)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "ai-service", "llmConfigured": False}


def test_topics_end_to_end_matches_the_contract(client):
    fake = use_fake(HAPPY_RAW)
    r = upload(client, make_pdf(HAPPY_PDF_PAGES), subjectName="Data Structures")
    assert r.status_code == 200
    assert r.json() == load_fixture("ai-topics.happy.response.json")
    system, prompt = fake.calls[0]
    assert "Unit 4: Binary Search" in prompt and "[page 2]" in prompt and "Data Structures" in prompt


def test_missing_file_is_missing_part(client):
    use_fake()
    r = client.post("/ai/topics", data={"subjectName": "DS"})
    assert r.status_code == 400
    assert r.json()["error"] == "MISSING_PART" and r.json()["details"] == ["file: Field required"]


def test_not_a_pdf(client):
    use_fake()
    r = upload(client, b"just some text")
    assert (r.status_code, r.json()["error"]) == (400, "INVALID_FILE")


def test_file_over_10_mb(client):
    use_fake()
    r = upload(client, b"%PDF" + b"0" * (10 * 1024 * 1024))
    assert (r.status_code, r.json()["error"]) == (413, "FILE_TOO_LARGE")


def test_scanned_pdf_matches_the_contract_error(client):
    use_fake()
    r = upload(client, make_pdf(["", "", ""]))
    assert r.status_code == 422
    assert r.json() == load_fixture("ai-topics.no-text.error.json")


def test_subject_name_too_long(client):
    use_fake()
    r = upload(client, make_pdf(["Arrays"]), subjectName="x" * 101)
    assert (r.status_code, r.json()["error"]) == (400, "VALIDATION_FAILED")


def test_bad_llm_answers_give_llm_bad_response(client):
    use_fake("nonsense", '{"topics": "no"}')
    r = upload(client, make_pdf(["Arrays"]))
    assert (r.status_code, r.json()["error"]) == (502, "LLM_BAD_RESPONSE")


def test_without_an_api_key_the_upload_is_still_checked_first(client):
    r = upload(client, b"not a pdf")            # real provider factory, no key configured
    assert r.json()["error"] == "INVALID_FILE"
    r = upload(client, make_pdf(["Arrays"]))
    assert (r.status_code, r.json()["error"]) == (502, "LLM_UNAVAILABLE")


def test_unknown_route_uses_the_shared_error_body(client):
    r = client.get("/nope")
    assert r.status_code == 404 and r.json() == {"error": "NOT_FOUND", "message": "Not Found", "details": []}


# ---------------------------------------------------------------- the handlers agreed with P1, on a stand-in /engine route

class Topic(BaseModel):
    mastery: float = Field(ge=0, le=1)


class Plan(BaseModel):
    topics: list[Topic]


def engine_like_app() -> TestClient:
    app = FastAPI()
    main.install_error_handlers(app)
    router = APIRouter(prefix="/engine")

    @router.post("/plan")
    def plan(body: Plan):
        return {"ok": True}

    @router.get("/boom")
    def boom():
        raise RuntimeError("secret notes text")

    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False)


def test_engine_validation_errors_are_invalid_input_with_field_paths():
    r = engine_like_app().post("/engine/plan", json={"topics": [{"mastery": 0.5}, {"mastery": 2}]})
    assert r.status_code == 400
    body = r.json()
    assert body["error"] == "INVALID_INPUT"
    assert body["details"] == ["topics[1].mastery: Input should be less than or equal to 1"]


def test_engine_malformed_json_is_invalid_input():
    r = engine_like_app().post("/engine/plan", content=b"{not json", headers={"content-type": "application/json"})
    assert (r.status_code, r.json()["error"]) == (400, "INVALID_INPUT")


def test_unexpected_errors_do_not_leak_details():
    r = engine_like_app().get("/engine/boom")
    assert r.status_code == 500
    assert r.json() == {"error": "INTERNAL_ERROR", "message": "Something went wrong.", "details": []}
