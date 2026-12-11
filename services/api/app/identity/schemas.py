from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AvatarId = Literal["Maya", "Amara", "Chloe", "Leo", "Kai", "Julian", "Malik"]
PersonalityId = Literal[
    "The Hype Friend",
    "The Strict Taskmaster",
    "The Cozy Companion",
    "The Flatterer",
]
AccountStatus = Literal["guest", "registered", "legacy_unlinked"]


class LearnerProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    learner_id: UUID
    display_name: str
    avatar: AvatarId
    zyfo_personality: PersonalityId
    account_status: AccountStatus
    created_at: datetime
    updated_at: datetime


class LearnerProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    avatar: AvatarId | None = None
    zyfo_personality: PersonalityId | None = None

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized or any(ord(char) < 32 for char in normalized):
            raise ValueError("Display name must contain printable characters.")
        return normalized

    @model_validator(mode="after")
    def require_at_least_one_update(self) -> "LearnerProfileUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one profile preference is required.")
        return self


class LearnerIdentityRead(BaseModel):
    learner_id: UUID
    identity_type: Literal["guest", "registered"]
    profile: LearnerProfileRead


class GuestSessionCreated(LearnerIdentityRead):
    identity_type: Literal["guest"] = "guest"


class AccountLinkResult(BaseModel):
    identity_type: Literal["registered"] = "registered"
    linked: bool
    profile: LearnerProfileRead
