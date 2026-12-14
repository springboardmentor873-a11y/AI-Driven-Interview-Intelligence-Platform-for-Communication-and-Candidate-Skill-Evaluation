"""Milestone 3 - speech and vision monitoring columns on interview_sessions.

Revision ID: d6a9f3e14567
Revises: c58e72b93456
Create Date: 2026-12-14 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d6a9f3e14567"
down_revision: str | None = "c58e72b93456"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interview_sessions",
        sa.Column(
            "monitoring_consent",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("consent_granted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("consent_revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "interview_sessions",
        sa.Column(
            "monitoring_status",
            sa.String(length=30),
            server_default="not_started",
            nullable=False,
        ),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("speech_metrics", sa.JSON(), nullable=True),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("vision_metrics", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("interview_sessions", "vision_metrics")
    op.drop_column("interview_sessions", "speech_metrics")
    op.drop_column("interview_sessions", "monitoring_status")
    op.drop_column("interview_sessions", "consent_revoked_at")
    op.drop_column("interview_sessions", "consent_granted_at")
    op.drop_column("interview_sessions", "monitoring_consent")
