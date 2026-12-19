# ai-service

Python service for LearnLoop: AI (P2, `ai/`) and the scheduling engine (P1, `engine/`).
Only Spring Boot calls it. Python 3.12.

## Run

```bash
cd ai-service
python -m venv .venv
.venv/Scripts/activate            # Windows. macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # then put your LLM key in .env (never commit it)
uvicorn main:app --reload --port 8000
```

- Health: `GET http://localhost:8000/health`
- API docs: `http://localhost:8000/docs`

## Test

```bash
cd ai-service
python -m pytest
```

Tests never call a real LLM: they use a fake provider, so they run offline and without a key.

## Layout

| Path | Owner | What |
|---|---|---|
| `main.py` | P2 | Creates the app, shared error handlers, mounts the `ai` and `engine` routers |
| `ai/` | P2 | `router.py` (`/ai/*`), `llm.py` (the only LLM caller), `pdf.py`, `topics.py`, `tests/` |
| `engine/` | P1 | `router.py` (`/engine/*`) and the scheduling engine |

Rules agreed by P1 and P2: `ai` and `engine` never import each other; request validation errors are
handled once in `main.py` (`INVALID_INPUT` for `/engine/*`); engine planning errors are returned by the engine router.
Contracts: `docs/contracts/`.

## Endpoints so far

| Endpoint | Contract |
|---|---|
| `GET /health` | `{"status": "ok", "service": "ai-service", "llmConfigured": true}` |
| `POST /ai/topics` | `docs/contracts/ai-topics.md` |
