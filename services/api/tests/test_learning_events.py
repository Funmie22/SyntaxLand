from datetime import UTC, datetime

from app.contracts.learning_events import (
    LearningEventCreate,
    LearningEventType,
    SubmissionOutcome,
)


def test_learning_event_contract_accepts_privacy_safe_fields() -> None:
    event = LearningEventCreate(
        event_type=LearningEventType.SUBMISSION_COMPLETED,
        occurred_at=datetime.now(UTC),
        mission_id="first-spell",
        concept_key="python.print",
        payload={
            "attempt_number": 2,
            "outcome": SubmissionOutcome.PASSED,
            "elapsed_seconds_bucket": "31-120",
            "independent_variation": False,
        },
    )

    assert event.payload.attempt_number == 2
    assert event.payload.outcome == SubmissionOutcome.PASSED
