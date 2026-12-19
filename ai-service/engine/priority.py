from fractions import Fraction
from sys import float_info

from .models import Topic


def validate_days_until_exam(days_until_exam: int) -> None:
    if (
        isinstance(days_until_exam, bool)
        or not isinstance(days_until_exam, int)
        or not 0 < days_until_exam <= float_info.max
    ):
        raise ValueError("days_until_exam must be a positive integer within float range")


def calculate_priority(topic: Topic, days_until_exam: int) -> float:
    validate_days_until_exam(days_until_exam)
    weight = Fraction(str(topic.exam_weight))
    unmastered = 1 - Fraction(str(topic.mastery))
    thousandths = round_half_up(weight * unmastered * 1000 / days_until_exam)
    return thousandths / 1000


def round_half_up(value: Fraction) -> int:
    return int(value + Fraction(1, 2))
