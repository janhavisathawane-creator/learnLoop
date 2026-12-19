import unittest
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from random import Random

from engine.models import Prerequisite, Topic
from engine.scheduler import build_plan


class SchedulingInvariantTests(unittest.TestCase):
    def test_seeded_dags_respect_scheduling_invariants(self):
        rng = Random(503)
        start = date(2026, 12, 19)
        for case in range(500):
            ids = list(range(1, rng.randrange(1, 13)))
            rng.shuffle(ids)
            topics = [
                Topic(i, rng.randrange(1, 101), rng.randrange(1, 130),
                      rng.choice((0, 0.15, 0.5, 0.79, 0.8, 0.9, 1)))
                for i in ids
            ]
            edges = [
                Prerequisite(topic_id, prerequisite)
                for index, topic_id in enumerate(ids)
                for prerequisite in ids[:index] if rng.randrange(5) == 0
            ]
            rng.shuffle(topics)
            rng.shuffle(edges)
            exam = start + timedelta(days=rng.randrange(1, 8))
            budget = rng.choice((0, 10, 15, 30, 45, 70, 120))
            with self.subTest(case=case, budget=budget, exam=exam):
                plan = build_plan(topics, edges, start_date=start, exam_date=exam, minutes_per_day=budget)
                self.assertEqual(plan, build_plan(
                    reversed(topics), reversed(edges), start_date=start,
                    exam_date=exam, minutes_per_day=budget,
                ))
                daily_minutes = Counter()
                daily_order = Counter()
                learns = defaultdict(list)
                revisions = defaultdict(list)
                for session in plan.sessions:
                    self.assertLessEqual(start, session.study_date)
                    self.assertLess(session.study_date, exam)
                    self.assertGreater(session.duration_minutes, 0)
                    self.assertLessEqual(session.duration_minutes, min(45, budget))
                    daily_minutes[session.study_date] += session.duration_minutes
                    daily_order[session.study_date] += 1
                    self.assertEqual(session.order, daily_order[session.study_date])
                    if session.kind == "learn":
                        learns[session.topic_id].append(session)
                    else:
                        revisions[session.topic_id].append(session)

                self.assertTrue(all(minutes <= budget for minutes in daily_minutes.values()))
                self.assertEqual(plan.summary.minutes_scheduled, sum(daily_minutes.values()))
                self.assertEqual(plan.summary.minutes_available, (exam - start).days * budget)
                self.assertEqual([s.study_date for s in plan.sessions],
                                 sorted(s.study_date for s in plan.sessions))
                rows = {row.topic_id: row for row in plan.topics}
                self.assertEqual(set(rows), set(ids))
                self.assertEqual(set(revisions) - set(learns), set())
                self.assertEqual([row.rank for row in plan.topics if row.rank is not None],
                                 list(range(1, len(learns) + 1)))
                self.assertEqual(set(plan.unscheduled_topic_ids),
                                 {i for i, row in rows.items() if row.outcome == "dropped"})
                satisfied = {i for i, row in rows.items() if row.outcome == "skipped"}
                requirements = {i: set() for i in ids}
                for edge in edges:
                    requirements[edge.topic_id].add(edge.prerequisite_topic_id)
                for row in plan.topics[:len(learns)]:
                    ready = [i for i in learns.keys() - satisfied if requirements[i] <= satisfied]
                    self.assertEqual(row.topic_id, min(ready, key=lambda i: (-rows[i].priority, i)))
                    satisfied.add(row.topic_id)

                for topic in topics:
                    row = rows[topic.id]
                    if topic.mastery >= 0.8:
                        self.assertEqual((row.outcome, row.estimated_minutes, row.rank),
                                         ("skipped", 0, None))
                    elif row.outcome == "dropped":
                        self.assertIsNone(row.rank)
                        if budget == 0:
                            self.assertEqual(row.reason_code, "NO_TIME")
                    else:
                        self.assertEqual(row.outcome, "scheduled")
                    blocks = learns.get(topic.id, [])
                    self.assertEqual(sum(s.duration_minutes for s in blocks), row.scheduled_minutes)
                    if row.outcome != "scheduled":
                        self.assertEqual(blocks, [])
                        continue
                    expected = Decimal(topic.estimated_minutes) * (1 - Decimal(str(topic.mastery)))
                    expected = max(15, int(expected.quantize(Decimal(1), rounding=ROUND_HALF_UP)))
                    self.assertEqual(row.scheduled_minutes, expected)
                    durations = [s.duration_minutes for s in blocks]
                    self.assertLessEqual(max(durations) - min(durations), 1)
                    self.assertTrue(all(s.reason_code == row.reason_code for s in blocks))
                    offsets = set()
                    for revision in revisions.get(topic.id, []):
                        offset = (revision.study_date - blocks[-1].study_date).days
                        self.assertIn(offset, (1, 3))
                        self.assertNotIn(offset, offsets)
                        self.assertEqual(revision.reason_code, f"REVISION_DAY_{offset}")
                        self.assertEqual(revision.duration_minutes, 15)
                        offsets.add(offset)
                    for offset in (1, 3):
                        target = blocks[-1].study_date + timedelta(days=offset)
                        if target < exam and offset not in offsets:
                            self.assertLess(budget - daily_minutes[target], 15)

                for edge in edges:
                    if rows[edge.topic_id].outcome != "scheduled":
                        continue
                    prerequisite = rows[edge.prerequisite_topic_id]
                    if prerequisite.outcome != "skipped":
                        self.assertEqual(prerequisite.outcome, "scheduled")
                        before = learns[edge.prerequisite_topic_id][-1]
                        after = learns[edge.topic_id][0]
                        self.assertLess((before.study_date, before.order), (after.study_date, after.order))
