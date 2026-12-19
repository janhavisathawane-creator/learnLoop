from collections.abc import Iterable
from heapq import heapify, heappop, heappush

from .models import PlanningError, Prerequisite, Topic
from .priority import calculate_priority, validate_days_until_exam


class PrerequisiteGraph:
    def __init__(self, topics: Iterable[Topic], prerequisites: Iterable[Prerequisite]) -> None:
        self.topics: dict[int, Topic] = {}
        for index, topic in enumerate(topics):
            if topic.id in self.topics:
                raise PlanningError(
                    "INVALID_INPUT", f"duplicate topic ID: {topic.id}",
                    (f"topics[{index}].id: duplicate id {topic.id}",),
                )
            self.topics[topic.id] = topic

        self.requires: dict[int, set[int]] = {topic_id: set() for topic_id in self.topics}
        self.dependents: dict[int, set[int]] = {topic_id: set() for topic_id in self.topics}
        unknown: set[tuple[int, int]] = set()
        for edge in prerequisites:
            if edge.topic_id not in self.topics:
                raise PlanningError(
                    "INVALID_INPUT", f"unknown dependent topic ID: {edge.topic_id}",
                )
            if edge.prerequisite_topic_id not in self.topics:
                unknown.add((edge.topic_id, edge.prerequisite_topic_id))
                continue
            self.requires[edge.topic_id].add(edge.prerequisite_topic_id)
            self.dependents[edge.prerequisite_topic_id].add(edge.topic_id)
        if unknown:
            raise PlanningError(
                "UNKNOWN_PREREQUISITE",
                f"unknown prerequisite topic ID: {min(unknown)[1]}",
                tuple(f"topic {topic_id} requires unknown topic {p}" for topic_id, p in sorted(unknown)),
            )

    def priorities(self, days_until_exam: int) -> dict[int, float]:
        validate_days_until_exam(days_until_exam)
        return {
            topic_id: calculate_priority(topic, days_until_exam)
            for topic_id, topic in self.topics.items()
        }

    def ordered_ids(
        self, priorities: dict[int, float], *, satisfied: frozenset[int] = frozenset()
    ) -> list[int]:
        remaining = {
            topic_id: len(requirements - satisfied)
            for topic_id, requirements in self.requires.items()
            if topic_id not in satisfied
        }
        ready = [
            (-priorities[topic_id], topic_id)
            for topic_id, count in remaining.items()
            if count == 0
        ]
        heapify(ready)

        ordered: list[int] = []
        while ready:
            _, topic_id = heappop(ready)
            ordered.append(topic_id)
            for dependent_id in self.dependents[topic_id] - satisfied:
                remaining[dependent_id] -= 1
                if remaining[dependent_id] == 0:
                    heappush(ready, (-priorities[dependent_id], dependent_id))

        if len(ordered) != len(remaining):
            unresolved = {topic_id for topic_id, count in remaining.items() if count}
            raise PlanningError(
                "CYCLIC_PREREQUISITES",
                "circular prerequisite dependencies",
                tuple(self._cycle_details(unresolved)),
            )
        return ordered

    def _cycle_details(self, unresolved: set[int]) -> Iterable[str]:
        for start in sorted(unresolved):
            # Only follow nodes that can get back to this cycle's smallest ID.
            returnable = {start}
            pending = [start]
            while pending:
                for node in self.dependents[pending.pop()] & unresolved:
                    if node >= start and node not in returnable:
                        returnable.add(node)
                        pending.append(node)

            path = [start]
            in_path = {start}
            frames = [iter(sorted(self.requires[start] & returnable))]
            while frames:
                node = next(frames[-1], None)
                if node is None:
                    frames.pop()
                    in_path.remove(path.pop())
                elif node == start:
                    yield "cycle: " + " -> ".join(map(str, (*path, start)))
                elif node not in in_path:
                    path.append(node)
                    in_path.add(node)
                    frames.append(iter(sorted(self.requires[node] & returnable)))


def order_topics(
    topics: Iterable[Topic],
    prerequisites: Iterable[Prerequisite],
    days_until_exam: int,
) -> list[Topic]:
    """Order topics by prerequisite, then by priority and ascending ID among ready topics."""
    graph = PrerequisiteGraph(topics, prerequisites)
    return [graph.topics[topic_id] for topic_id in graph.ordered_ids(graph.priorities(days_until_exam))]
