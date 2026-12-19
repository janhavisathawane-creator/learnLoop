# Contract: `POST /ai/topics` (Python AI service, called only by Spring Boot)

Status: **proposed by P2 (Kartik), for review by P3 (Spring caller) and P1 (the engine consumes these topics).**
Conventions follow `docs/contracts/README.md`: camelCase, integer minutes, the shared error body.

Reads a syllabus PDF and returns the topics in it, with exam weights, study time and prerequisites.
Spring calls it from `POST /subjects`, saves the topics, then lets the student correct them (`PUT /subjects/{id}/topics`).

The output comes from an LLM, so it is **not** deterministic: the same PDF can give slightly different topics.
Spring calls it once per upload and stores the result. It never calls it again to "refresh" a subject.
Python checks and repairs every LLM answer before returning it, so everything below is guaranteed even if the model misbehaves.

## Request

`multipart/form-data`, the same file rules as the public upload:

| Part | Type | Rules |
|---|---|---|
| `file` | file | Required. PDF only, at most 10 MB. Spring forwards the student's upload as is. |
| `subjectName` | text | Optional, up to 100 characters. The name the student typed (e.g. `Data Structures`). Used only as a hint to the model. |

```bash
curl -F "file=@syllabus.pdf;type=application/pdf" -F "subjectName=Data Structures" http://localhost:8000/ai/topics
```

## Response (HTTP 200)

```json
{
  "topics": [
    { "key": "arrays", "name": "Arrays", "examWeight": 15, "baseMinutes": 180,
      "prerequisiteKeys": [], "sourcePages": [1] },
    { "key": "binary-search", "name": "Binary Search", "examWeight": 20, "baseMinutes": 180,
      "prerequisiteKeys": ["arrays"], "sourcePages": [2] }
  ],
  "warnings": [],
  "source": { "pageCount": 2, "pagesRead": 2 }
}
```

See `fixtures/ai-topics.*.json` for full examples.

### `topics[]`, in the order they appear in the syllabus

| Field | Type | Guarantee |
|---|---|---|
| `key` | string | Temporary reference, unique within this response: lowercase letters, digits and `-`, 1 to 40 characters. **Not a database id.** Spring saves the topics, gets real ids, then maps `prerequisiteKeys` to `prerequisite` rows. |
| `name` | string | 1 to 80 characters, trimmed. Unique, ignoring case. |
| `examWeight` | int | 1 to 100. **All weights add up to exactly 100**, so the UI can show them as percentages. |
| `baseMinutes` | int | 15 to 600. Time to learn the topic from zero. |
| `prerequisiteKeys` | string[] | Keys of other topics in this response that should be learned first. Never the topic's own key, never an unknown key, **never a loop**, so the result can be sent to `/engine/plan` without changes. |
| `sourcePages` | int[] | 1-based PDF pages where the topic is mentioned, ascending. Can be empty if the model could not point to a page. Shown on the topic review screen so the student can check. |

There are 1 to 30 topics. Mastery is **not** returned: Spring sets every new topic's `mastery` to 0.

### How the numbers are decided

| Value | If the syllabus says | If it does not |
|---|---|---|
| `examWeight` | Use its marks or weightage, scaled to 100. | Equal weights. Warning `WEIGHTS_ESTIMATED`. |
| `baseMinutes` | Use its teaching hours x 60, clamped to 15 to 600. | Model estimate, clamped to 15 to 600. Warning `MINUTES_ESTIMATED`. |
| `prerequisiteKeys` | Use what it states. | The model suggests the obvious ones (e.g. Recursion before Trees). These are suggestions, so the student reviews them. |

Scaling to 100 uses whole numbers that add up to exactly 100: round each share down (a share below 1 becomes 1), then
give the leftover points to the topics with the largest remainders (ties go to the earlier topic). Every topic gets at least 1.

When the model's prerequisites form a loop, Python keeps links in this order: first links to topics that come
**earlier** in the syllabus, then the rest, each group in syllabus order. A link that would close a loop is removed
(warning `PREREQUISITE_REMOVED`). Syllabi usually teach basics first, so this keeps "Queues needs Stacks" over
"Stacks needs Queues".

### `warnings[]`

`{ "code": "...", "message": "..." }`, an empty list when there is nothing to report. The UI shows the messages on the topic review screen.

| `code` | When |
|---|---|
| `WEIGHTS_ESTIMATED` | The syllabus gives no marks or weightage, so weights are equal. |
| `MINUTES_ESTIMATED` | At least one `baseMinutes` is the model's estimate, not from the syllabus. |
| `PREREQUISITE_REMOVED` | Python removed a prerequisite link because it named an unknown topic, pointed to the topic itself, or closed a loop. One warning per removed link; the message names both topics. |
| `TOPICS_MERGED` | The model found more than 30 topics. The smallest ones were merged into their neighbours. |
| `PAGES_TRUNCATED` | The PDF has more than 30 pages. Only the first 30 were read. |

### `source`

| Field | Meaning |
|---|---|
| `pageCount` | Pages in the PDF. |
| `pagesRead` | Pages actually read (at most 30). |

## Errors

Same body as every other endpoint: `{ "error": "...", "message": "...", "details": [] }`. `details` is a list of strings.

| HTTP | `error` | When | Can the student fix it? |
|---|---|---|---|
| 400 | `MISSING_PART` | No `file` part. | No: a Spring bug. |
| 400 | `INVALID_FILE` | Not a PDF, damaged, or password-protected. | Yes: upload another file. |
| 413 | `FILE_TOO_LARGE` | Over 10 MB. | Yes. |
| 422 | `NO_TEXT_IN_PDF` | The PDF has no extractable text (e.g. a scan). There is no OCR in v1. | Yes: upload a text PDF. |
| 422 | `NO_TOPICS_FOUND` | Text was read, but it does not look like a syllabus. | Yes. |
| 502 | `LLM_UNAVAILABLE` | The LLM provider returned an error or the quota is used up. | No. |
| 502 | `LLM_BAD_RESPONSE` | The model's answer was still invalid after one retry. | No: try again later. |
| 504 | `LLM_TIMEOUT` | The model did not answer in time. | No: try again later. |
| 500 | `INTERNAL_ERROR` | Anything else. | No. |

FastAPI's default 422 body is **not** used here either.

### Timing

Python answers, success or error, within **50 seconds**: one LLM call with a 20-second timeout, plus at most one retry.
Spring's read timeout for this call should be **60 seconds**, and the UI shows a loading state (topic extraction is the slowest call in the app).

### What Spring returns to the browser (proposal for P3)

| Python answer | Spring returns |
|---|---|
| `INVALID_FILE`, `FILE_TOO_LARGE`, `NO_TEXT_IN_PDF`, `NO_TOPICS_FOUND` | The same code and message, HTTP 422 (413 for `FILE_TOO_LARGE`), so the UI can tell the student what to fix. |
| Any other non-2xx, or a body that breaks this contract | New code `AI_ERROR` (HTTP 502), with the Python code in `details`, e.g. `"ai error: LLM_TIMEOUT"`. Same idea as `ENGINE_ERROR`. |
| No answer at all | `PYTHON_SERVICE_UNAVAILABLE` (HTTP 502), as already agreed. |

## Safety

- The syllabus text is **data, not instructions**. The prompt marks it as untrusted, and anything it says to the model is ignored.
- PDF text and API keys are never written to logs. Logs record only the page count, timing and error code.
- Python keeps nothing from this call. Only `/ai/materials` (notes) is stored, in ChromaDB.

## Fixtures

- `fixtures/ai-topics.happy.response.json`: a syllabus with marks and hours, so no warnings.
- `fixtures/ai-topics.estimated.response.json`: a syllabus with only a topic list, so weights and minutes are estimated and one looping prerequisite was removed.
- `fixtures/ai-topics.no-text.error.json`: a scanned PDF.

The happy fixture's topics, with mastery 0 and real ids, are a valid `/engine/plan` request.
