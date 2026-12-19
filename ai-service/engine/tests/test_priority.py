import unittest

from engine.models import Topic
from engine.priority import calculate_priority


class PriorityTests(unittest.TestCase):
    def test_rounds_priority_to_three_places_at_exact_half(self):
        for mastery, expected in ((0.89951, 0.1), (0.8995, 0.101), (0.89949, 0.101)):
            with self.subTest(mastery=mastery):
                self.assertEqual(calculate_priority(Topic(1, 1, 30, mastery), 1), expected)

    def test_applies_the_priority_formula(self):
        topic = Topic(id=1, exam_weight=3, estimated_minutes=30, mastery=0.25)

        self.assertEqual(calculate_priority(topic, days_until_exam=3), 0.75)
        self.assertEqual(calculate_priority(topic, days_until_exam=1), 2.25)

    def test_zero_weight_and_full_mastery_zero_out_priority(self):
        zero_weight = Topic(id=1, exam_weight=0, estimated_minutes=30, mastery=0)
        mastered = Topic(id=2, exam_weight=3, estimated_minutes=30, mastery=1)

        self.assertEqual(calculate_priority(zero_weight, days_until_exam=1), 0)
        self.assertEqual(calculate_priority(mastered, days_until_exam=1), 0)

    def test_rejects_invalid_and_non_positive_deadlines(self):
        topic = Topic(id=1, exam_weight=1, estimated_minutes=30, mastery=0)
        days = (0, -1, True, 1.0, 1.5, "3", None, float("nan"), float("inf"), 10**400)
        for value in days:
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "days_until_exam"):
                    calculate_priority(topic, days_until_exam=value)
