# Contract: `POST /engine/plan` (Python engine, called only by Spring Boot)

Status: **agreed with P1 (Samarth) in the review of PR #2.** The engine owner (P1) decides the plan rules below; rule 7 (ordering) is P1's wording, and the `NO_TIME` precedence rule under the reason codes is P3's answer to P1's question.
Conventions follow `docs/contracts/README.md`: camelCase, ISO dates, integer minutes, mastery 0 to 1.
Python tip: use Pydantic with `alias_generator=to_camel` and `populate_by_name=True`, so Python keeps snake_case.

The engine is **stateless and deterministic**: same request in, same response out. It never reads the clock and never
touches the database. Spring Boot sends `today`, and saves the sessions that come back.

## Request

```json
{
  "today": "2026-12-20",
  "examDate": "2026-12-25",
  "minutesPerDay": 120,
  "topics": [
    { "id": 1, "name": "Recursion", "examWeight": 15, "baseMinutes": 60, "mastery": 0.35, "prerequisiteIds": [] },
    { "id": 2, "name": "Trees",     "examWeight": 20, "baseMinutes": 90, "mastery": 0.30, "prerequisiteIds": [1] }
  ]
}
```

| Field | Type | Rules |
|---|---|---|
| `today` | date | First day that may get a session. Sent by Spring (never read from the clock) so plans are repeatable and the demo date can be controlled. |
| `examDate` | date | Must be after `today`. The exam day itself is **not** a study day. |
| `minutesPerDay` | int | 0 or more. 0 is allowed: every non-mastered topic is dropped with `NO_TIME` and a warning is returned; mastered topics stay `skipped` (see rule 9). Spring itself requires 15 to 600 for a student. |
| `topics[].id` | int | Unique. |
| `topics[].name` | string | Used only in reason text. |
| `topics[].examWeight` | int | 1 to 100. |
| `topics[].baseMinutes` | int | 1 or more. |
| `topics[].mastery` | number | 0 to 1 inclusive. |
| `topics[].prerequisiteIds` | int[] | Ids of topics that must be learned first. Must exist in `topics`, no self-reference, no cycles. |

## Response

```json
{
  "summary": { "today": "2026-12-20", "examDate": "2026-12-25", "daysUntilExam": 5,
               "minutesPerDay": 120, "minutesAvailable": 600, "minutesScheduled": 212 },
  "topics": [
    { "topicId": 2, "rank": 2, "priority": 2.8, "estimatedMinutes": 63, "outcome": "scheduled",
      "scheduledMinutes": 63, "reasonCode": "HIGHEST_PRIORITY",
      "reason": "Highest priority: exam weight 20, mastery 30%." }
  ],
  "sessions": [
    { "topicId": 2, "date": "2026-12-20", "order": 2, "minutes": 32, "type": "learn",
      "reasonCode": "HIGHEST_PRIORITY", "reason": "Highest priority: exam weight 20, mastery 30%." }
  ],
  "warnings": []
}
```

See `fixtures/engine-plan.happy.*.json` for the full verified example.

### `summary`
`daysUntilExam` = `examDate - today` in days. `minutesAvailable` = `minutesPerDay x daysUntilExam`.
`minutesScheduled` = sum of all session minutes (learn + revise).

### `topics[]`: one entry per input topic (this is what the UI uses to show "why is this topic first")
| Field | Meaning |
|---|---|
| `rank` | 1, 2, 3... in scheduling order. `null` if not scheduled. Scheduled topics come first in the array, in rank order. |
| `priority` | `examWeight x (1 - mastery) / daysUntilExam`, rounded to 3 decimals. |
| `estimatedMinutes` | `max(15, round(baseMinutes x (1 - mastery)))`. 0 when `outcome` is `skipped`. |
| `outcome` | `scheduled`, `dropped` (not enough time) or `skipped` (mastery already high). |
| `scheduledMinutes` | Total **learn** minutes placed (revisions not counted). |
| `reasonCode` / `reason` | Machine code + readable sentence. |

Topic `reasonCode` values and exactly when each one applies:

| Code | Applies when |
|---|---|
| `HIGHEST_PRIORITY` | The topic has the highest `priority` among all **scheduled** topics. |
| `PREREQUISITE_FIRST` | The topic is placed ahead of a scheduled topic with a **higher** priority, because that topic depends on it. |
| `PRIORITY_ORDER` | Any other scheduled topic. |
| `NO_TIME` | The topic was tried and did not fully fit. Also used for **every** non-skipped topic when `minutesPerDay` is 0. |
| `PREREQUISITE_DROPPED` | The topic was never tried because a prerequisite (directly or further up the chain) was dropped. |
| `ALREADY_MASTERED` | `outcome` is `skipped`. |

**Precedence:** `NO_TIME` wins over `PREREQUISITE_DROPPED` whenever there is no study capacity at all (`minutesPerDay` is 0).
The real cause is the empty budget, not a prerequisite chain. `PREREQUISITE_DROPPED` is only for a topic that was
blocked by a prerequisite which itself was dropped for lack of time.

### `sessions[]`: the plan. Spring adds `id` and `status: "planned"` when it saves them.
| Field | Meaning |
|---|---|
| `topicId` | Topic this session belongs to. |
| `date` | A study day: `today <= date < examDate`. |
| `order` | 1, 2, 3... position inside that day. Sessions are sorted by `date`, then `order`. |
| `minutes` | Integer, 1 to 45. |
| `type` | `learn` or `revise`. (`quiz` is not produced by `/engine/plan` in v1.) |
| `reasonCode` | Topic code for `learn`; `REVISION_DAY_1` or `REVISION_DAY_3` for `revise`. |
| `reason` | Readable sentence. |

### `warnings[]`
`{ "code": "NO_STUDY_TIME", "message": "..." }`. Empty list when there is nothing to warn about.

## Guarantees the engine must keep (tests should check these)
1. The minutes on any date never exceed `minutesPerDay`.
2. No session is longer than 45 minutes.
3. Every session date is on or after `today` and before `examDate`.
4. All `learn` sessions of a prerequisite come before the first `learn` session of the topic that needs it.
5. A topic is either fully scheduled or dropped. It is never half-scheduled.
6. Same request gives the same response.

## Plan rules (confirmed by P1)
1. **Study days** are `today` up to the day before `examDate`. Exam tomorrow gives exactly one study day.
2. **Rounding:** `estimatedMinutes` rounds half up to a whole minute, minimum 15.
3. **Skipped topics:** `mastery >= 0.8` means no study time (`skipped`). The equality case is included. A skipped prerequisite counts as satisfied.
4. **Block size:** `maxBlock = min(45, minutesPerDay)`. A topic's time is split into `ceil(estimated / maxBlock)` blocks of nearly equal size (63 minutes becomes 32 + 31). A block is never split across days.
5. **Dropping:** a topic that cannot be fully placed is dropped (`NO_TIME`). Topics that depend on a dropped topic are dropped too (`PREREQUISITE_DROPPED`).
6. **Revisions:** 15 minutes, +1 and +3 days after the **last** learn block of a topic. Only on a study day that still has spare capacity.
7. **Order:** repeatedly pick the highest-`priority` topic among the **available** ones (a topic is available when all its prerequisites are already placed or skipped). Ties go to the lower topic `id`. Priorities are compared as the 3-decimal values shown in the response, so anyone can reproduce the order from the response alone.
8. `daysUntilExam` is never 0 in the priority formula, because the exam date must be after `today`.
9. **Zero budget:** when `minutesPerDay` is 0, every **non-mastered** topic is dropped with `NO_TIME`. Topics with mastery at or above the threshold stay `skipped` (`ALREADY_MASTERED`) and are never dropped.

## Errors

### What Python returns (engine to Spring)
Same body as every other endpoint: `{ "error": "...", "message": "...", "details": [] }`. HTTP 400 for bad input.
`details` is a list of strings, one string per problem, in the formats below.

| `error` | When | `details` format |
|---|---|---|
| `INVALID_INPUT` | A field is out of range, a topic id is duplicated, or the JSON shape is wrong. | `"<field path>: <message>"`, e.g. `"topics[0].mastery: must be between 0 and 1"` or `"topics[2].id: duplicate id 5"` |
| `EXAM_DATE_NOT_AFTER_TODAY` | `examDate <= today`. | empty list |
| `UNKNOWN_PREREQUISITE` | A `prerequisiteIds` entry is not a topic id. | `"topic 2 requires unknown topic 9"`, one string per bad reference |
| `CYCLIC_PREREQUISITES` | Prerequisites form a loop. A topic that lists itself counts as a loop. | `"cycle: 1 -> 2 -> 3 -> 1"`, one string per cycle |

**Cycle format.** Topic ids are separated by ` -> `. Writing `a -> b` means topic `a` lists `b` in its `prerequisiteIds`
(a requires b). Each string starts at the smallest id in that cycle and ends by repeating it, so the loop is visibly closed.
A self-reference is a cycle of length one: `"cycle: 4 -> 4"`. If there are several cycles, send one string per cycle,
ordered by their smallest topic id.

FastAPI's default 422 body is **not** used. Override the validation handler so every error uses the body above.

### What Spring returns to the browser when the engine call fails
Both are HTTP 502 and use the same error body. They differ in what went wrong:

| `error` | When |
|---|---|
| `PYTHON_SERVICE_UNAVAILABLE` | Spring got **no answer** from Python: connection refused, DNS failure or timeout. |
| `ENGINE_ERROR` | Python **answered**, but with a non-2xx status, or a body Spring cannot read or that breaks this contract. Spring logs the engine's own error code and adds it to `details`, e.g. `"engine error: CYCLIC_PREREQUISITES"`. |

Spring checks the input (cycles, exam date, ranges) before it calls Python. So an engine 400 that reaches Spring means a
bug or a contract mismatch, not a user mistake. That is why it is reported as `ENGINE_ERROR`.

## Fixtures
- `fixtures/engine-plan.happy.request.json` / `.response.json`: normal case, with one skipped topic.
- `fixtures/engine-plan.no-time.request.json` / `.response.json`: `minutesPerDay` is 0, so nothing is scheduled. The three non-mastered topics are dropped with `NO_TIME`; mastered Arrays stays `skipped`.

Still to add: `/engine/replan` (Day 3, same shapes plus the current sessions and a trigger), and `/engine/mastery`,
`/engine/difficulty`, `/engine/gaps`.
