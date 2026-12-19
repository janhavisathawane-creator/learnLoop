import unittest

from engine.graph import order_topics
from engine.models import PlanningError, Prerequisite, Topic


class TopicOrderingTests(unittest.TestCase):
    def test_selects_highest_priority_among_available_topics(self):
        mastered = Topic(id=1, exam_weight=10, estimated_minutes=30, mastery=1)
        higher_priority = Topic(id=3, exam_weight=2, estimated_minutes=30, mastery=0)
        lower_priority = Topic(id=2, exam_weight=1, estimated_minutes=30, mastery=0)

        ordered = order_topics([mastered, lower_priority, higher_priority], [], 3)

        self.assertEqual(ordered, [higher_priority, lower_priority, mastered])

    def test_waits_for_all_prerequisites_then_reconsiders_priority(self):
        first = Topic(id=1, exam_weight=3, estimated_minutes=30, mastery=0)
        second = Topic(id=2, exam_weight=2, estimated_minutes=30, mastery=0)
        dependent = Topic(id=3, exam_weight=10, estimated_minutes=30, mastery=0)
        independent = Topic(id=4, exam_weight=1, estimated_minutes=30, mastery=0)
        prerequisites = [Prerequisite(3, 1), Prerequisite(3, 2)]

        ordered = order_topics([dependent, independent, second, first], prerequisites, 1)

        self.assertEqual(ordered, [first, second, dependent, independent])

    def test_breaks_ties_by_ascending_id_regardless_of_input_order(self):
        topics = [Topic(i, 1, 30, 0) for i in (3, 1, 4, 2)]
        prerequisites = [Prerequisite(1, 2), Prerequisite(3, 2)]

        for topic_order, edge_order in (
            (iter(topics), iter(prerequisites)),
            (reversed(topics), reversed(prerequisites)),
        ):
            with self.subTest(topic_order=topic_order):
                ordered = order_topics(topic_order, edge_order, 1)
                self.assertEqual([topic.id for topic in ordered], [2, 1, 3, 4])

    def test_counts_duplicate_edges_once(self):
        first = Topic(1, 1, 30, 0)
        dependent = Topic(2, 2, 30, 0)
        edge = Prerequisite(2, 1)

        self.assertEqual(order_topics([dependent, first], [edge, edge], 1), [first, dependent])

    def test_rounded_priority_ties_use_the_lower_id(self):
        lower_id = Topic(1, 1, 30, 0.5)
        higher_raw_priority = Topic(2, 1, 30, 0.499)
        self.assertEqual(order_topics([higher_raw_priority, lower_id], [], 5), [
            lower_id, higher_raw_priority,
        ])

    def test_rejects_duplicate_topic_ids(self):
        topics = [Topic(1, 1, 30, 0), Topic(1, 2, 30, 0)]

        with self.assertRaisesRegex(ValueError, "duplicate topic ID: 1"):
            order_topics(topics, [], 1)

    def test_rejects_unknown_topic_ids_on_either_end_of_an_edge(self):
        topics = [Topic(1, 1, 30, 0)]
        cases = [
            (Prerequisite(2, 1), "unknown dependent topic ID: 2"),
            (Prerequisite(1, 2), "unknown prerequisite topic ID: 2"),
        ]
        for edge, message in cases:
            with self.subTest(edge=edge):
                with self.assertRaisesRegex(ValueError, message):
                    order_topics(topics, [edge], 1)

    def test_rejects_cycles_even_if_other_topics_can_be_ordered(self):
        topics = [Topic(i, 1, 30, 0) for i in (1, 2, 3)]
        prerequisites = [Prerequisite(1, 2), Prerequisite(2, 1)]

        with self.assertRaisesRegex(ValueError, "circular prerequisite dependencies"):
            order_topics(topics, prerequisites, 1)

    def test_reports_overlapping_self_and_disjoint_cycles_deterministically(self):
        topics = [Topic(i, 1, 30, 0) for i in range(1, 8)]
        edges = [
            Prerequisite(1, 3), Prerequisite(3, 2), Prerequisite(2, 1),
            Prerequisite(1, 2), Prerequisite(4, 4), Prerequisite(5, 6),
            Prerequisite(6, 5), Prerequisite(7, 6),
        ]
        expected = ("cycle: 1 -> 2 -> 1", "cycle: 1 -> 3 -> 2 -> 1",
                    "cycle: 4 -> 4", "cycle: 5 -> 6 -> 5")
        for topic_order, edge_order in ((topics, edges), (reversed(topics), reversed(edges))):
            with self.assertRaises(PlanningError) as error:
                order_topics(topic_order, edge_order, 1)
            self.assertEqual(error.exception.code, "CYCLIC_PREREQUISITES")
            self.assertEqual(error.exception.details, expected)

    def test_unknown_reference_details_are_strings_in_stable_order(self):
        topics = [Topic(1, 1, 30, 0), Topic(2, 1, 30, 0)]
        edges = [Prerequisite(2, 8), Prerequisite(1, 9)]
        with self.assertRaises(PlanningError) as error:
            order_topics(topics, edges, 1)
        self.assertEqual(error.exception.code, "UNKNOWN_PREREQUISITE")
        self.assertEqual(error.exception.details, (
            "topic 1 requires unknown topic 9", "topic 2 requires unknown topic 8",
        ))

    def test_returns_empty_order_for_empty_graph(self):
        self.assertEqual(order_topics([], [], 1), [])

    def test_rejects_invalid_deadline_for_empty_graph(self):
        for value in (0, -1, True, 1.5, "3", None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "days_until_exam"):
                    order_topics([], [], value)

    def test_rejects_invalid_deadline_using_the_priority_function(self):
        with self.assertRaisesRegex(ValueError, "days_until_exam"):
            order_topics([Topic(1, 1, 30, 0)], [], 0)
