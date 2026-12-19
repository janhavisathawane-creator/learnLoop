# Scheduling example

Run this from `ai-service/`. The exam must follow the start date, and exam day
is excluded. The engine places each balanced block on the earliest eligible
study day and reserves a topic's time only if every block fits. Revisions use
spare capacity after learn blocks are placed, in topic rank order.

```bash
python3 -B - <<'PY'
from datetime import date

from engine.models import Prerequisite, Topic
from engine.scheduler import build_plan

plan = build_plan(
    topics=[
        Topic(id=1, exam_weight=1, estimated_minutes=60, mastery=0),
        Topic(id=2, exam_weight=5, estimated_minutes=70, mastery=0.5),
        Topic(id=3, exam_weight=1, estimated_minutes=15, mastery=1),
    ],
    prerequisites=[Prerequisite(topic_id=2, prerequisite_topic_id=1)],
    start_date=date(2026, 12, 19),
    exam_date=date(2026, 12, 21),
    minutes_per_day=50,
)

for session in plan.sessions:
    print(session.study_date, session.topic_id, session.duration_minutes)
for topic in plan.topics:
    print(topic.topic_id, topic.outcome, topic.reason_code)
PY
```

```text
2026-12-19 1 30
2026-12-20 1 30
1 scheduled HIGHEST_PRIORITY
2 dropped NO_TIME
3 skipped ALREADY_MASTERED
```

Use `engine.serialization.plan_to_payload(plan)` for the shared response shape.
Run the full suite from `ai-service/` with Python 3.12.

```bash
python3.12 -B -m unittest discover -s engine/tests -v
```

Before LL-01 merges, fetch its contract branch and set
`LEARNLOOP_CONTRACT_REF=origin/p3/ll-01-contracts-ci` for that command. The
fixture tests require all four canonical files from the checkout or the
explicit Git ref.

`engine.router` exposes the empty `/engine` router for later service integration.
