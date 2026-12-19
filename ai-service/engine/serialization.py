from .models import Plan


def plan_to_payload(plan: Plan) -> dict:
    """Serialize a built plan to the shared engine response shape."""
    summary = plan.summary
    if summary is None:
        raise ValueError("plan has no scheduling summary")
    return {
        "summary": {
            "today": summary.today.isoformat(),
            "examDate": plan.exam_date.isoformat(),
            "daysUntilExam": summary.days_until_exam,
            "minutesPerDay": summary.minutes_per_day,
            "minutesAvailable": summary.minutes_available,
            "minutesScheduled": summary.minutes_scheduled,
        },
        "topics": [
            {
                "topicId": row.topic_id,
                "rank": row.rank,
                "priority": row.priority,
                "estimatedMinutes": row.estimated_minutes,
                "outcome": row.outcome,
                "scheduledMinutes": row.scheduled_minutes,
                "reasonCode": row.reason_code,
                "reason": row.reason,
            }
            for row in plan.topics
        ],
        "sessions": [
            {
                "topicId": session.topic_id,
                "date": session.study_date.isoformat(),
                "order": session.order,
                "minutes": session.duration_minutes,
                "type": session.kind,
                "reasonCode": session.reason_code,
                "reason": session.reason,
            }
            for session in plan.sessions
        ],
        "warnings": [
            {"code": warning.code, "message": warning.message} for warning in plan.warnings
        ],
    }
