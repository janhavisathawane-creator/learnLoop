import unittest
from datetime import date, datetime, timedelta

from engine.models import PlanningError, Prerequisite, Topic
from engine.scheduler import build_plan

START = date(2026, 12, 19)
NEXT_DAY = START + timedelta(days=1)
EXAM = START + timedelta(days=2)


def session_slots(plan):
    return [(s.topic_id, s.study_date, s.duration_minutes) for s in plan.sessions]


class SchedulerTests(unittest.TestCase):
    def test_splits_sessions_by_daily_budget_and_session_cap(self):
        prerequisite = Topic(1, 1, 60, 0)
        dependent = Topic(2, 5, 40, 0.5)

        plan = build_plan(
            [dependent, prerequisite],
            [Prerequisite(2, 1)],
            start_date=START,
            exam_date=EXAM,
            minutes_per_day=50,
        )

        self.assertEqual(
            session_slots(plan),
            [(1, START, 30), (1, NEXT_DAY, 30), (2, NEXT_DAY, 20)],
        )

    def test_applies_mastery_rounding_and_minimum_topic_duration(self):
        topics = [
            Topic(1, 3, 100, 0.7),
            Topic(2, 2, 31, 0.5),
            Topic(3, 1, 60, 1),
        ]

        plan = build_plan(topics, [], start_date=START, exam_date=NEXT_DAY, minutes_per_day=61)

        self.assertEqual(
            session_slots(plan),
            [(2, START, 16), (1, START, 30)],
        )
        self.assertEqual(plan.unscheduled_topic_ids, ())

    def test_allows_short_sessions_to_complete_minimum_topic_minutes_across_days(self):
        plan = build_plan(
            [Topic(1, 1, 5, 0)], [], start_date=START, exam_date=EXAM, minutes_per_day=10,
        )

        self.assertEqual(session_slots(plan), [(1, START, 8), (1, NEXT_DAY, 7)])
        self.assertEqual(plan.unscheduled_topic_ids, ())

    def test_skips_oversized_topic_and_blocked_dependents_but_schedules_independent_topic(self):
        topics = [
            Topic(4, 1, 15, 0), Topic(3, 10, 15, 0),
            Topic(2, 10, 15, 0), Topic(1, 4, 31, 0),
        ]
        edges = (Prerequisite(2, 1), Prerequisite(3, 2), Prerequisite(3, 4))

        plan = build_plan(
            iter(topics), iter(edges), start_date=START, exam_date=NEXT_DAY, minutes_per_day=30,
        )

        self.assertEqual(session_slots(plan), [(4, START, 15)])
        self.assertEqual(plan.unscheduled_topic_ids, (1, 2, 3))
        self.assertEqual(
            [row.reason_code for row in plan.topics],
            ["HIGHEST_PRIORITY", "NO_TIME", "PREREQUISITE_DROPPED", "PREREQUISITE_DROPPED"],
        )

    def test_budget_excludes_exam_day_and_ties_favor_lower_ids(self):
        topics = [Topic(3, 1, 15, 0), Topic(2, 2, 15, 0), Topic(1, 1, 15, 0)]
        for items in (topics, reversed(topics)):
            plan = build_plan(
                items, [], start_date=START, exam_date=NEXT_DAY, minutes_per_day=30,
            )
            self.assertEqual(session_slots(plan), [(2, START, 15), (1, START, 15)])
            self.assertEqual(plan.unscheduled_topic_ids, (3,))

    def test_handles_empty_topics_and_windows_without_capacity(self):
        topic = Topic(1, 1, 15, 0)
        cases = [
            ([], EXAM, 30, ()),
            ([topic], EXAM, 0, (1,)),
        ]
        for topics, exam_date, budget, unscheduled in cases:
            with self.subTest(exam_date=exam_date, budget=budget):
                plan = build_plan(
                    topics, [], start_date=START, exam_date=exam_date, minutes_per_day=budget,
                )
                self.assertEqual(plan.exam_date, exam_date)
                self.assertEqual(plan.sessions, ())
                self.assertEqual(plan.unscheduled_topic_ids, unscheduled)
                self.assertEqual(plan.summary.minutes_scheduled, 0)

    def test_rejects_invalid_dates_and_budget(self):
        cases = [
            (EXAM, START, 30, "start_date"),
            (datetime(2026, 12, 19), EXAM, 30, "start_date"),
            (START, "2026-12-21", 30, "exam_date"),
            (START, EXAM, -1, "minutes_per_day"),
            (START, EXAM, True, "minutes_per_day"),
            (START, EXAM, 15.5, "minutes_per_day"),
        ]
        for start_date, exam_date, budget, field in cases:
            with self.subTest(start_date=start_date, exam_date=exam_date, budget=budget):
                with self.assertRaisesRegex(ValueError, field):
                    build_plan(
                        [], [], start_date=start_date, exam_date=exam_date, minutes_per_day=budget,
                    )

    def test_checks_full_graph_even_with_mastered_topics_and_zero_budget(self):
        topics = [Topic(1, 1, 15, 0), Topic(2, 1, 15, 0.8)]
        edges = [Prerequisite(1, 2), Prerequisite(2, 1)]

        with self.assertRaisesRegex(ValueError, "circular prerequisite"):
            build_plan(topics, edges, start_date=START, exam_date=EXAM, minutes_per_day=0)

    def test_skips_estimates_that_exceed_float_range(self):
        topic = Topic(1, 1, 10**400, 0.5)

        plan = build_plan(
            [topic], [], start_date=START, exam_date=NEXT_DAY, minutes_per_day=60,
        )

        self.assertEqual(plan.sessions, ())
        self.assertEqual(plan.unscheduled_topic_ids, (1,))

    def test_same_day_and_past_exam_have_dedicated_error_code(self):
        for exam in (START, START - timedelta(days=1)):
            with self.subTest(exam=exam):
                with self.assertRaises(PlanningError) as error:
                    build_plan([], [], start_date=START, exam_date=exam, minutes_per_day=0)
                self.assertEqual(error.exception.code, "EXAM_DATE_NOT_AFTER_TODAY")
                self.assertEqual(error.exception.details, ())

    def test_half_up_duration_boundary(self):
        topics = [Topic(i, 1, 50, mastery) for i, mastery in
                  enumerate((0.5902, 0.59, 0.5898), start=1)]
        plan = build_plan(topics, [], start_date=START, exam_date=NEXT_DAY, minutes_per_day=75)
        self.assertEqual(
            {row.topic_id: row.estimated_minutes for row in plan.topics}, {1: 20, 2: 21, 3: 21},
        )

    def test_mastery_at_threshold_satisfies_dependents_even_if_its_prerequisite_drops(self):
        topics = [Topic(1, 10, 31, 0), Topic(2, 1, 60, 0.8), Topic(3, 8, 80, 0.799999)]
        edges = [Prerequisite(2, 1), Prerequisite(3, 2)]
        plan = build_plan(topics, edges, start_date=START, exam_date=NEXT_DAY, minutes_per_day=30)

        self.assertEqual(session_slots(plan), [(3, START, 16)])
        self.assertEqual(
            [(row.topic_id, row.outcome, row.reason_code) for row in plan.topics],
            [(3, "scheduled", "HIGHEST_PRIORITY"), (1, "dropped", "NO_TIME"),
             (2, "skipped", "ALREADY_MASTERED")],
        )

    def test_rounded_tie_uses_lower_id_for_daily_slot_and_rank(self):
        topics = [Topic(2, 1, 30, 0.499), Topic(1, 1, 30, 0.5)]
        exam = START + timedelta(days=5)
        plan = build_plan(topics, [], start_date=START, exam_date=exam, minutes_per_day=30)
        self.assertEqual([(row.topic_id, row.rank, row.priority) for row in plan.topics],
                         [(1, 1, 0.1), (2, 2, 0.1)])
        self.assertEqual([s.topic_id for s in plan.sessions if s.kind == "learn"], [1, 2])

    def test_fragmented_capacity_rolls_back_tentative_blocks_and_blocks_dependents(self):
        topics = [Topic(1, 10, 55, 0), Topic(2, 9, 80, 0),
                  Topic(3, 1, 60, 0), Topic(4, 10, 15, 0)]
        plan = build_plan(topics, [Prerequisite(4, 2)], start_date=START,
                          exam_date=EXAM, minutes_per_day=70)

        self.assertEqual(session_slots(plan), [
            (1, START, 28), (1, START, 27), (3, NEXT_DAY, 30), (3, NEXT_DAY, 30),
        ])
        self.assertEqual([(row.topic_id, row.reason_code) for row in plan.topics[-2:]],
                         [(2, "NO_TIME"), (4, "PREREQUISITE_DROPPED")])

    def test_revisions_use_spare_capacity_after_last_learn_and_exclude_exam_day(self):
        exam = START + timedelta(days=4)
        topics = [Topic(1, 1, 60, 0), Topic(2, 5, 35, 0)]
        plan = build_plan(topics, [Prerequisite(2, 1)], start_date=START, exam_date=exam,
                          minutes_per_day=35)

        revisions = [(s.topic_id, s.study_date, s.reason_code)
                     for s in plan.sessions if s.kind == "revise"]
        self.assertEqual(revisions, [(2, START + timedelta(days=3), "REVISION_DAY_1")])
        self.assertEqual(plan.summary.minutes_scheduled, 110)
