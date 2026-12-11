from datetime import UTC, datetime
from uuid import uuid4

from app.db.models import MissionCompletion, VerifiedMastery, XpTransaction


def test_progress_records_are_separate_types() -> None:
    learner_id = uuid4()
    source_id = uuid4()

    completion = MissionCompletion(
        learner_id=learner_id,
        mission_id="first-spell",
        mission_version=1,
        evidence_submission_id=source_id,
        completed_at=datetime.now(UTC),
    )
    xp = XpTransaction(
        learner_id=learner_id,
        amount=50,
        reason="mission_completion",
        source_id=source_id,
    )
    mastery = VerifiedMastery(
        learner_id=learner_id,
        skill_key="python.print",
        stage="introduced",
        evidence_id=source_id,
    )

    assert completion.completed_at is not None
    assert xp.amount == 50
    assert mastery.stage == "introduced"
