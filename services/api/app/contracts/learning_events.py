from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LearningEventType(StrEnum):
    MISSION_STARTED = "mission_started"
    WORKSTATION_OPENED = "workstation_opened"
    SUBMISSION_COMPLETED = "submission_completed"
    SUBMISSION_FAILED = "submission_failed"
    CONCEPT_PRACTICE_COMPLETED = "concept_practice_completed"
    HINT_REQUESTED = "hint_requested"
    MISSION_CLOSED = "mission_closed"


class SubmissionOutcome(StrEnum):
    PASSED = "passed"
    FAILED_TEST = "failed_test"
    SYNTAX_ERROR = "syntax_error"
    RUNTIME_ERROR = "runtime_error"
    TIMEOUT = "timeout"


class LearningEventPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attempt_number: int | None = Field(default=None, ge=1, le=1_000)
    hint_tier: Literal[1, 2, 3] | None = None
    outcome: SubmissionOutcome | None = None
    elapsed_seconds_bucket: Literal["0-30", "31-120", "121-300", "301+"] | None = None
    independent_variation: bool | None = None


class LearningEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: LearningEventType
    occurred_at: datetime
    mission_id: str | None = None
    concept_key: str | None = None
    payload: LearningEventPayload = Field(default_factory=LearningEventPayload)
