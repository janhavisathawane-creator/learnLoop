from dataclasses import dataclass
from datetime import date, datetime
from sys import float_info
from typing import Literal


class PlanningError(ValueError):
    def __init__(self, code: str, message: str, details: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.code = code
        self.details = details


def _require_positive_int(value: int, field: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field} must be a positive integer")


def validate_date(value: date, field: str) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ValueError(f"{field} must be a calendar date")


@dataclass(frozen=True)
class Topic:
    id: int
    exam_weight: float
    estimated_minutes: int
    mastery: float
    name: str = ""

    def __post_init__(self) -> None:
        _require_positive_int(self.id, "id")
        _require_positive_int(self.estimated_minutes, "estimated_minutes")
        if not isinstance(self.name, str):
            raise ValueError("name must be a string")
        if (
            isinstance(self.exam_weight, bool)
            or not isinstance(self.exam_weight, (int, float))
            or not 0 <= self.exam_weight <= float_info.max
        ):
            raise ValueError("exam_weight must be a finite non-negative number")
        if (
            isinstance(self.mastery, bool)
            or not isinstance(self.mastery, (int, float))
            or not 0 <= self.mastery <= 1
        ):
            raise ValueError("mastery must be between 0 and 1")


@dataclass(frozen=True)
class Prerequisite:
    topic_id: int
    prerequisite_topic_id: int

    def __post_init__(self) -> None:
        _require_positive_int(self.topic_id, "topic_id")
        _require_positive_int(self.prerequisite_topic_id, "prerequisite_topic_id")


@dataclass(frozen=True)
class Session:
    topic_id: int
    study_date: date
    duration_minutes: int
    order: int = 1
    kind: Literal["learn", "revise"] = "learn"
    reason_code: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        _require_positive_int(self.topic_id, "topic_id")
        validate_date(self.study_date, "study_date")
        _require_positive_int(self.duration_minutes, "duration_minutes")
        _require_positive_int(self.order, "order")


@dataclass(frozen=True)
class TopicResult:
    topic_id: int
    rank: int | None
    priority: float
    estimated_minutes: int
    outcome: Literal["scheduled", "dropped", "skipped"]
    scheduled_minutes: int
    reason_code: str
    reason: str


@dataclass(frozen=True)
class PlanSummary:
    today: date
    days_until_exam: int
    minutes_per_day: int
    minutes_available: int
    minutes_scheduled: int


@dataclass(frozen=True)
class PlanWarning:
    code: str
    message: str


@dataclass(frozen=True)
class Plan:
    exam_date: date
    sessions: tuple[Session, ...] = ()
    unscheduled_topic_ids: tuple[int, ...] = ()
    summary: PlanSummary | None = None
    topics: tuple[TopicResult, ...] = ()
    warnings: tuple[PlanWarning, ...] = ()

    def __post_init__(self) -> None:
        validate_date(self.exam_date, "exam_date")
        if not isinstance(self.sessions, tuple) or any(
            not isinstance(session, Session) for session in self.sessions
        ):
            raise ValueError("sessions must be a tuple of Session values")
        if not isinstance(self.unscheduled_topic_ids, tuple):
            raise ValueError("unscheduled_topic_ids must be a tuple")
        for topic_id in self.unscheduled_topic_ids:
            _require_positive_int(topic_id, "unscheduled_topic_ids")
        if not isinstance(self.topics, tuple) or any(
            not isinstance(topic, TopicResult) for topic in self.topics
        ):
            raise ValueError("topics must be a tuple of TopicResult values")
        if not isinstance(self.warnings, tuple) or any(
            not isinstance(warning, PlanWarning) for warning in self.warnings
        ):
            raise ValueError("warnings must be a tuple of PlanWarning values")
