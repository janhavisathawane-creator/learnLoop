from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from fractions import Fraction

from .graph import PrerequisiteGraph
from .models import (
    Plan, PlanningError, PlanSummary, PlanWarning, Prerequisite, Session, Topic,
    TopicResult, validate_date,
)
from .priority import round_half_up

MIN_TOPIC_MINUTES = 15
MAX_SESSION_MINUTES = 45
MASTERY_THRESHOLD = 0.8
REVISION_MINUTES = 15
REVISION_OFFSETS = (1, 3)


def _place_blocks(
    minutes: int, earliest: int, days: int, budget: int, used: dict[int, int]
) -> list[tuple[int, int]] | None:
    max_block = min(MAX_SESSION_MINUTES, budget)
    count = (minutes + max_block - 1) // max_block
    size, extra = divmod(minutes, count)
    placements = []
    day = earliest
    used_today = used.get(day, 0)
    for index in range(count):
        block = size + (index < extra)
        while day < days and used_today + block > budget:
            day += 1
            used_today = used.get(day, 0)
        if day == days:
            return None
        placements.append((day, block))
        used_today += block
    return placements


def _scheduled_reasons(
    graph: PrerequisiteGraph, scheduled: list[int], priorities: dict[int, float],
    names: dict[int, str], percents: dict[int, int],
) -> dict[int, tuple[str, str]]:
    reasons = {}
    highest = max((priorities[topic_id] for topic_id in scheduled), default=0)
    # Max priority reachable through a chain of prerequisites that had to be learned.
    best_dependent: dict[int, tuple[float, int]] = {}
    for topic_id in reversed(scheduled):
        score = priorities[topic_id]
        dependent = best_dependent.get(topic_id)
        topic = graph.topics[topic_id]
        stats = f"exam weight {topic.exam_weight:g}, mastery {percents[topic_id]}%"
        if score == highest:
            reasons[topic_id] = ("HIGHEST_PRIORITY", f"Highest priority: {stats}.")
        elif dependent is not None and -dependent[0] > score:
            reasons[topic_id] = (
                "PREREQUISITE_FIRST", f"Scheduled before {names[dependent[1]]}, which depends on it.",
            )
        else:
            reasons[topic_id] = ("PRIORITY_ORDER", f"Scheduled by priority ({stats}).")

        best = min((-score, topic_id), dependent) if dependent is not None else (-score, topic_id)
        for prerequisite in graph.requires[topic_id]:
            best_dependent[prerequisite] = min(best, best_dependent.get(prerequisite, best))
    return reasons


def build_plan(
    topics: Iterable[Topic],
    prerequisites: Iterable[Prerequisite],
    *,
    start_date: date,
    exam_date: date,
    minutes_per_day: int,
) -> Plan:
    """Build a study plan for the days from start_date up to the day before the exam."""
    validate_date(start_date, "start_date")
    validate_date(exam_date, "exam_date")
    days = (exam_date - start_date).days
    if days <= 0:
        raise PlanningError("EXAM_DATE_NOT_AFTER_TODAY", "exam_date must be after start_date")
    if (
        isinstance(minutes_per_day, bool)
        or not isinstance(minutes_per_day, int)
        or minutes_per_day < 0
    ):
        raise PlanningError(
            "INVALID_INPUT", "minutes_per_day must be a non-negative integer",
            ("minutesPerDay: must be a non-negative integer",),
        )

    graph = PrerequisiteGraph(topics, prerequisites)
    priorities = graph.priorities(days)
    ordered = graph.ordered_ids(priorities)
    mastered = frozenset(topic.id for topic in graph.topics.values() if topic.mastery >= MASTERY_THRESHOLD)
    if mastered:
        # Validate all edges before removing the requirements that are already satisfied.
        ordered = graph.ordered_ids(priorities, satisfied=mastered)

    names = {topic.id: topic.name or f"Topic {topic.id}" for topic in graph.topics.values()}
    mastery = {topic.id: Fraction(str(topic.mastery)) for topic in graph.topics.values()}
    percents = {topic_id: round_half_up(value * 100) for topic_id, value in mastery.items()}
    estimates = {
        topic.id: 0 if topic.id in mastered else max(
            MIN_TOPIC_MINUTES, round_half_up(topic.estimated_minutes * (1 - mastery[topic.id])),
        )
        for topic in graph.topics.values()
    }

    capacity = days * minutes_per_day
    used: dict[int, int] = {}
    placed: dict[int, list[tuple[int, int]]] = {}
    dropped: dict[int, int] = {}
    remaining_capacity = capacity
    for topic_id in ordered:
        if minutes_per_day == 0:
            dropped[topic_id] = topic_id
            continue
        requirements = graph.requires[topic_id] - mastered
        causes = [dropped[prerequisite] for prerequisite in requirements if prerequisite in dropped]
        if causes:
            dropped[topic_id] = min(causes)
            continue
        minutes = estimates[topic_id]
        earliest = max((placed[prerequisite][-1][0] for prerequisite in requirements), default=0)
        placement = (
            _place_blocks(minutes, earliest, days, minutes_per_day, used)
            if minutes <= remaining_capacity else None
        )
        if placement is None:
            dropped[topic_id] = topic_id
            continue
        placed[topic_id] = placement
        remaining_capacity -= minutes
        for day, duration in placement:
            used[day] = used.get(day, 0) + duration

    results = []
    sessions_by_day: dict[int, list[Session]] = defaultdict(list)
    reasons = _scheduled_reasons(graph, list(placed), priorities, names, percents)
    for rank, (topic_id, placement) in enumerate(placed.items(), start=1):
        code, reason = reasons[topic_id]
        results.append(TopicResult(
            topic_id, rank, priorities[topic_id], estimates[topic_id], "scheduled",
            estimates[topic_id], code, reason,
        ))
        for day, duration in placement:
            daily = sessions_by_day[day]
            daily.append(Session(
                topic_id, start_date + timedelta(days=day), duration, len(daily) + 1,
                "learn", code, reason,
            ))

    for topic_id, root in dropped.items():
        if topic_id == root:
            code = "NO_TIME"
            reason = f"Not enough study time before the exam for {names[topic_id]}."
        else:
            code = "PREREQUISITE_DROPPED"
            reason = f"Not scheduled because its prerequisite {names[root]} did not fit before the exam."
        results.append(TopicResult(
            topic_id, None, priorities[topic_id], estimates[topic_id], "dropped", 0, code, reason,
        ))

    for topic_id in sorted(mastered):
        results.append(TopicResult(
            topic_id, None, priorities[topic_id], 0, "skipped", 0, "ALREADY_MASTERED",
            f"{names[topic_id]} mastery is already {percents[topic_id]}%, so no study time is needed.",
        ))

    # Place revisions in rank order after all learn blocks have reserved their capacity.
    for topic_id, placement in placed.items():
        for offset in REVISION_OFFSETS:
            day = placement[-1][0] + offset
            if day < days and used.get(day, 0) + REVISION_MINUTES <= minutes_per_day:
                used[day] = used.get(day, 0) + REVISION_MINUTES
                daily = sessions_by_day[day]
                interval = "1 day" if offset == 1 else "3 days"
                daily.append(Session(
                    topic_id, start_date + timedelta(days=day), REVISION_MINUTES, len(daily) + 1,
                    "revise", f"REVISION_DAY_{offset}",
                    f"Revision {interval} after learning {names[topic_id]}.",
                ))

    warnings = ()
    if minutes_per_day == 0:
        warnings = (PlanWarning("NO_STUDY_TIME", "minutesPerDay is 0, so nothing could be scheduled."),)
    return Plan(
        exam_date,
        tuple(session for day in sorted(sessions_by_day) for session in sessions_by_day[day]),
        tuple(dropped),
        PlanSummary(start_date, days, minutes_per_day, capacity, sum(used.values())),
        tuple(results),
        warnings,
    )
