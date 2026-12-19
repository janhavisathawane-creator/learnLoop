"""LearnLoop Python service: AI (P2) and scheduling engine (P1).

Run from ai-service/:   uvicorn main:app --reload --port 8000
Only Spring Boot calls this service. Every error uses the shared body
{"error": "...", "message": "...", "details": [...]} (docs/contracts/README.md).
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ai.config import llm_settings
from ai.errors import AIError
from ai.router import router as ai_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("main")


# ---------------------------------------------------------------- shared error handlers

def _body(code: str, message: str, details: list[str] | None = None) -> dict:
    return {"error": code, "message": message, "details": details or []}


def on_ai_error(request: Request, exc: AIError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.to_body())


def on_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Replaces FastAPI's default 422. Agreed with P1: malformed requests and Pydantic
    validation errors are handled here for every route; engine planning errors are
    returned by the engine router itself."""
    errors = exc.errors()
    details = [f"{_field_path(e.get('loc', ()))}: {e.get('msg', 'invalid')}" for e in errors]
    path = request.url.path

    if path.startswith("/engine"):
        code, message = "INVALID_INPUT", "Some fields are invalid."
    elif any(e.get("type") == "json_invalid" for e in errors):
        code, message = "MALFORMED_JSON", "The request body is not valid JSON."
    elif "multipart/form-data" in request.headers.get("content-type", "") or path == "/ai/topics":
        missing = [e for e in errors if e.get("type") == "missing"]
        code, message = (("MISSING_PART", "A required part of the upload is missing.") if missing
                         else ("VALIDATION_FAILED", "Some fields are invalid."))
    else:
        code, message = "VALIDATION_FAILED", "Some fields are invalid."
    return JSONResponse(status_code=400, content=_body(code, message, details))


def on_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
    return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)))


def on_unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.error("unexpected %s on %s", type(exc).__name__, request.url.path)
    return JSONResponse(status_code=500, content=_body("INTERNAL_ERROR", "Something went wrong."))


def install_error_handlers(target: FastAPI) -> None:
    """Attach the shared error handlers. Also used by tests to build small test apps."""
    target.add_exception_handler(AIError, on_ai_error)
    target.add_exception_handler(RequestValidationError, on_validation_error)
    target.add_exception_handler(StarletteHTTPException, on_http_error)
    target.add_exception_handler(Exception, on_unexpected)


def _field_path(loc) -> str:
    """('body', 'topics', 0, 'mastery') -> 'topics[0].mastery'"""
    parts = list(loc)
    if parts and parts[0] in ("body", "query", "path", "header", "form"):
        parts = parts[1:]
    out = ""
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out or "request"


# ---------------------------------------------------------------- the app

app = FastAPI(title="LearnLoop AI service", version="0.1.0")
install_error_handlers(app)

app.include_router(ai_router)
# Engine router (P1, LL-03). Mounted by P2 once LL-03 is merged:
# from engine.router import router as engine_router
# app.include_router(engine_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ai-service", "llmConfigured": bool(llm_settings().api_key)}
