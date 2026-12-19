# LearnLoop 2.0 API contract (v0, proposed on Day 1)

Owner: P3 (backend). P1, P2 and P4 must review the parts they depend on before this is merged.
To change anything here: open a contract PR first and tell the other owners. Never silently break a mock.

## Shared rules

| Topic | Rule |
|---|---|
| JSON field names | camelCase (`examDate`). Database columns stay snake_case. |
| IDs | Numbers (`long`), stable. |
| Dates | ISO `yyyy-MM-dd`; timestamps are ISO-8601 UTC (`2026-12-20T10:30:00Z`). |
| Time | Integer minutes. |
| Mastery | 0 to 1 in the data. Percentages only in the UI. |
| Demo student/subject | Sent explicitly: `studentId` on `POST /subjects`, `subjectId` on plan/progress/explain calls. Default `1` for GET calls during the demo. |
| Uploads | `multipart/form-data`, part name `file` (PDF only, max 10 MB). `POST /subjects` also takes `name`, `examDate`, `studentId`. |
| Quiz answers | Options are indexed 0 to 3. `GET /quiz/next` never returns the answer. `POST /quiz/answer` takes `questionId` + `selectedIndex` and returns `correctIndex` after grading. |
| Plan versions | `planVersion` goes up by 1 on every plan rebuild. Used to detect stale or duplicate writes. |
| Session status | `done` or `missed` (stored status also has `planned`). |
| Demo reset | `POST /demo/reset` (restores the seeded demo student only). |
| Mock responses | During Day 1 every mock response has the header `X-Mock-Data: true`. |

## Error body (every error, every endpoint)

```json
{ "error": "VALIDATION_FAILED", "message": "Some fields are invalid.", "details": ["minutesPerDay: must be greater than or equal to 15"] }
```

Codes used so far: `VALIDATION_FAILED`, `MALFORMED_JSON`, `MISSING_PARAMETER`, `MISSING_PART`, `INVALID_PARAMETER`,
`INVALID_FILE`, `FILE_TOO_LARGE`, `NOT_FOUND`, `SESSION_NOT_FOUND`, `QUESTION_NOT_FOUND`, `NO_QUESTION_AVAILABLE`,
`PYTHON_SERVICE_UNAVAILABLE` (HTTP 502), `ENGINE_ERROR` (HTTP 502), `AI_ERROR` (HTTP 502, proposed in `ai-topics.md`),
`NO_TEXT_IN_PDF` and `NO_TOPICS_FOUND` (HTTP 422, passed through from `/ai/topics`), `INTERNAL_ERROR` (HTTP 500).

The 502 codes mean different things:

| `error` | Meaning |
|---|---|
| `PYTHON_SERVICE_UNAVAILABLE` | Spring got **no answer** from the Python service: connection refused, DNS failure or timeout. |
| `ENGINE_ERROR` | Python **answered**, but with a non-2xx status or a body Spring cannot read or that breaks the contract. The engine's own error code is added to `details`, e.g. `"engine error: CYCLIC_PREREQUISITES"`. |
| `AI_ERROR` | Same as `ENGINE_ERROR`, for an `/ai/*` call. The AI service's code is added to `details`, e.g. `"ai error: LLM_TIMEOUT"`. Errors the student can fix (bad or unreadable PDF) are passed through instead; see `ai-topics.md`. |

`details` is always a list of strings. The Python-side error codes and their `details` formats are in `engine-plan.md` and `ai-topics.md`.

## Public endpoints (Spring Boot)

| Endpoint | Python call behind it (Day 2+) |
|---|---|
| `POST /students` | none |
| `POST /subjects` | `POST /ai/topics` |
| `PUT /subjects/{id}/topics` | none (validates prerequisites, rejects cycles) |
| `POST /subjects/{id}/materials` | `POST /ai/materials` |
| `POST /plan/generate` | `POST /engine/plan` |
| `GET /plan` | none |
| `POST /sessions/{id}/status` | `POST /engine/replan` when `missed` |
| `POST /explain` | `POST /ai/explain` |
| `GET /quiz/next?topicId=` | `POST /engine/difficulty` + `POST /ai/questions` |
| `POST /quiz/answer` | `POST /engine/mastery`, then `POST /engine/replan` if triggered |
| `GET /progress` | `POST /engine/gaps` |
| `POST /demo/reset` | none |

## Example responses

Run the backend and save the real mock responses as fixtures, for example:

```bash
curl http://localhost:8080/plan > docs/contracts/fixtures/plan.json
```

The shapes of requests and responses are defined by the files in this folder: this README, `engine-plan.md`, `ai-topics.md` and `fixtures/`.
The Spring Boot DTO classes are added later in LL-04 (`backend/`) and must match these files. If they ever differ, the files in this folder win.
