"""Add issuer-scoped identities and revocable guest sessions.

Revision ID: 20261211_0002
Revises: 20261211_0001
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261211_0002"
down_revision: str | None = "20261211_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "learner_profiles",
        sa.Column(
            "account_status",
            sa.String(length=30),
            server_default="guest",
            nullable=False,
        ),
    )
    op.add_column(
        "learner_profiles",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE learner_profiles SET "
        "account_status = CASE "
        "WHEN external_subject IS NULL THEN 'guest' "
        "ELSE 'legacy_unlinked' END, "
        "avatar_id = COALESCE(avatar_id, 'Maya'), "
        "zyfo_personality_id = COALESCE(zyfo_personality_id, 'The Hype Friend'), "
        "updated_at = created_at"
    )
    op.alter_column("learner_profiles", "updated_at", nullable=False)
    op.alter_column(
        "learner_profiles",
        "avatar_id",
        existing_type=sa.String(length=50),
        nullable=False,
    )
    op.alter_column(
        "learner_profiles",
        "zyfo_personality_id",
        existing_type=sa.String(length=50),
        nullable=False,
    )
    op.alter_column("learner_profiles", "account_status", server_default=None)
    op.create_check_constraint(
        "ck_learner_profile_account_status",
        "learner_profiles",
        "account_status IN ('guest', 'registered', 'legacy_unlinked')",
    )

    op.create_table(
        "oidc_identities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("issuer", sa.String(length=512), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(["learner_id"], ["learner_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "issuer",
            "subject",
            name="uq_oidc_identity_issuer_subject",
        ),
    )
    op.create_index(
        "ix_oidc_identities_learner_id",
        "oidc_identities",
        ["learner_id"],
    )

    op.create_table(
        "guest_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["learner_id"], ["learner_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        "ix_guest_sessions_learner_id",
        "guest_sessions",
        ["learner_id"],
    )


def downgrade() -> None:
    has_learner_data = (
        op.get_bind().execute(sa.text("SELECT EXISTS (SELECT 1 FROM learner_profiles)")).scalar()
    )
    if has_learner_data:
        raise RuntimeError(
            "Refusing to downgrade learner identity while learner profiles exist; "
            "the migration adds identity metadata that cannot be losslessly restored."
        )

    op.drop_index("ix_guest_sessions_learner_id", table_name="guest_sessions")
    op.drop_table("guest_sessions")
    op.drop_index("ix_oidc_identities_learner_id", table_name="oidc_identities")
    op.drop_table("oidc_identities")
    op.drop_constraint(
        "ck_learner_profile_account_status",
        "learner_profiles",
        type_="check",
    )
    op.drop_column("learner_profiles", "updated_at")
    op.drop_column("learner_profiles", "account_status")
    op.alter_column(
        "learner_profiles",
        "avatar_id",
        existing_type=sa.String(length=50),
        nullable=True,
    )
    op.alter_column(
        "learner_profiles",
        "zyfo_personality_id",
        existing_type=sa.String(length=50),
        nullable=True,
    )
