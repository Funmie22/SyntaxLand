from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import UUIDAuditBase


class LearnerProfile(UUIDAuditBase):
    __tablename__ = "learner_profiles"
    __table_args__ = (
        CheckConstraint(
            "account_status IN ('guest', 'registered', 'legacy_unlinked')",
            name="ck_learner_profile_account_status",
        ),
    )

    external_subject: Mapped[str | None] = mapped_column(String(255), unique=True)
    display_name: Mapped[str] = mapped_column(String(100), default="Nova")
    avatar_id: Mapped[str] = mapped_column(String(50), default="Maya")
    zyfo_personality_id: Mapped[str] = mapped_column(
        String(50),
        default="The Hype Friend",
    )
    account_status: Mapped[str] = mapped_column(String(30), default="guest")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class OIDCIdentity(UUIDAuditBase):
    __tablename__ = "oidc_identities"
    __table_args__ = (
        UniqueConstraint("issuer", "subject", name="uq_oidc_identity_issuer_subject"),
        Index("ix_oidc_identities_learner_id", "learner_id"),
    )

    learner_id: Mapped[UUID] = mapped_column(
        ForeignKey("learner_profiles.id", ondelete="CASCADE"),
    )
    issuer: Mapped[str] = mapped_column(String(512))
    subject: Mapped[str] = mapped_column(String(255))


class GuestSession(UUIDAuditBase):
    __tablename__ = "guest_sessions"
    __table_args__ = (Index("ix_guest_sessions_learner_id", "learner_id"),)

    learner_id: Mapped[UUID] = mapped_column(
        ForeignKey("learner_profiles.id", ondelete="CASCADE"),
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MissionCompletion(UUIDAuditBase):
    __tablename__ = "mission_completions"
    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "mission_id",
            "mission_version",
            name="uq_mission_completion",
        ),
    )

    learner_id: Mapped[UUID] = mapped_column(ForeignKey("learner_profiles.id", ondelete="CASCADE"))
    mission_id: Mapped[str] = mapped_column(String(100))
    mission_version: Mapped[int] = mapped_column(Integer)
    evidence_submission_id: Mapped[UUID | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class XpTransaction(UUIDAuditBase):
    __tablename__ = "xp_transactions"
    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "reason",
            "source_id",
            name="uq_xp_source",
        ),
    )

    learner_id: Mapped[UUID] = mapped_column(ForeignKey("learner_profiles.id", ondelete="CASCADE"))
    amount: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(100))
    source_id: Mapped[UUID] = mapped_column()


class VerifiedMastery(UUIDAuditBase):
    __tablename__ = "verified_masteries"
    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "skill_key",
            "evidence_id",
            name="uq_verified_mastery_evidence",
        ),
    )

    learner_id: Mapped[UUID] = mapped_column(ForeignKey("learner_profiles.id", ondelete="CASCADE"))
    skill_key: Mapped[str] = mapped_column(String(100))
    stage: Mapped[str] = mapped_column(String(30))
    evidence_id: Mapped[UUID] = mapped_column()


class LearningEvent(UUIDAuditBase):
    __tablename__ = "learning_events"
    __table_args__ = (Index("ix_learning_events_learner_occurred", "learner_id", "occurred_at"),)

    learner_id: Mapped[UUID] = mapped_column(ForeignKey("learner_profiles.id", ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(50))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    mission_id: Mapped[str | None] = mapped_column(String(100))
    concept_key: Mapped[str | None] = mapped_column(String(100))
    payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
