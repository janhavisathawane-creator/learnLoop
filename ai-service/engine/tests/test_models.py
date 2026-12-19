import unittest
from datetime import date, datetime

from engine.models import Plan, Prerequisite, Session, Topic


class TopicTests(unittest.TestCase):
    def test_accepts_weight_and_mastery_boundaries(self):
        unstudied = Topic(id=1, exam_weight=2.5, estimated_minutes=30, mastery=0)
        mastered = Topic(id=2, exam_weight=0, estimated_minutes=1, mastery=1)

        self.assertEqual(unstudied.exam_weight, 2.5)
        self.assertEqual(unstudied.mastery, 0)
        self.assertEqual(mastered.exam_weight, 0)
        self.assertEqual(mastered.mastery, 1)

    def test_rejects_invalid_ids_and_estimated_minutes(self):
        valid = dict(id=1, exam_weight=1, estimated_minutes=30, mastery=0.5)
        for field in ("id", "estimated_minutes"):
            for value in (0, -1, True, 1.5, "1", None):
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(ValueError, field):
                        Topic(**(valid | {field: value}))

    def test_rejects_invalid_exam_weights(self):
        for value in (-0.1, True, "1", None, float("nan"), float("inf"), 10**400):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "exam_weight"):
                    Topic(id=1, exam_weight=value, estimated_minutes=30, mastery=0.5)

    def test_rejects_invalid_mastery(self):
        for value in (-0.01, 1.01, True, "0.5", None, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "mastery"):
                    Topic(id=1, exam_weight=1, estimated_minutes=30, mastery=value)


class PrerequisiteTests(unittest.TestCase):
    def test_preserves_edge_direction(self):
        prerequisite = Prerequisite(topic_id=3, prerequisite_topic_id=2)

        self.assertEqual(prerequisite.topic_id, 3)
        self.assertEqual(prerequisite.prerequisite_topic_id, 2)

    def test_rejects_invalid_ids(self):
        for topic_id, prerequisite_topic_id in ((0, 1), (2, False)):
            with self.subTest(topic_id=topic_id, prerequisite_id=prerequisite_topic_id):
                with self.assertRaises(ValueError):
                    Prerequisite(topic_id, prerequisite_topic_id)


class SessionAndPlanTests(unittest.TestCase):
    def test_rejects_non_date_session_and_exam_dates(self):
        for value in ("2026-12-20", datetime(2026, 12, 20), None, 20261220):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "study_date"):
                    Session(1, value, 30)
                with self.assertRaisesRegex(ValueError, "exam_date"):
                    Plan(value)

    def test_plan_requires_an_immutable_tuple_of_sessions(self):
        exam_date = date(2026, 12, 23)
        session = Session(1, date(2026, 12, 20), 30)
        for sessions in ([session], ("invalid",)):
            with self.subTest(sessions=sessions):
                with self.assertRaisesRegex(ValueError, "sessions"):
                    Plan(exam_date, sessions)

    def test_plan_requires_a_tuple_of_positive_unscheduled_ids(self):
        exam_date = date(2026, 12, 23)
        for ids in ([1], (0,), (True,)):
            with self.subTest(ids=ids):
                with self.assertRaisesRegex(ValueError, "unscheduled_topic_ids"):
                    Plan(exam_date, unscheduled_topic_ids=ids)

    def test_plan_rejects_mutable_topic_and_warning_collections(self):
        for field in ("topics", "warnings"):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, field):
                    Plan(date(2026, 12, 23), **{field: []})

    def test_rejects_invalid_session_id_or_duration(self):
        for topic_id, duration in ((0, 30), (1, 0), (1, -1), (1, 1.5), (1, True)):
            with self.subTest(topic_id=topic_id, duration=duration):
                with self.assertRaises(ValueError):
                    Session(topic_id, date(2026, 12, 20), duration)

    def test_plan_preserves_session_order_and_accepts_an_empty_plan(self):
        exam_date = date(2026, 12, 23)
        earlier = Session(topic_id=2, study_date=date(2026, 12, 20), duration_minutes=45)
        later = Session(topic_id=1, study_date=date(2026, 12, 21), duration_minutes=30)
        plan = Plan(exam_date=exam_date, sessions=(earlier, later))

        self.assertEqual(plan.exam_date, exam_date)
        self.assertEqual(plan.sessions, (earlier, later))
        self.assertEqual(Plan(exam_date=exam_date).sessions, ())
