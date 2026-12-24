"""Milestone 4 - analytics indexes and genuine pending recruiter request columns.

Revision ID: e7b1c4f25678
Revises: d6a9f3e14567
Create Date: 2026-12-23 18:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7b1c4f25678"
down_revision: str | None = "d6a9f3e14567"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "recruiter_approval_requested",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("recruiter_requested_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_users_recruiter_approval_requested",
        "users",
        ["recruiter_approval_requested"],
        unique=False,
    )

    op.create_index(
        "ix_interview_sessions_user_status_created",
        "interview_sessions",
        ["user_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_status_eval_score",
        "interview_sessions",
        ["status", "evaluation_status", "score"],
        unique=False,
    )
    op.create_index(
        "ix_interview_sessions_category_difficulty",
        "interview_sessions",
        ["category", "difficulty"],
        unique=False,
    )
    op.create_index(
        "ix_resumes_user_status_created",
        "resumes",
        ["user_id", "status", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_resumes_user_status_created", table_name="resumes")
    op.drop_index("ix_interview_sessions_category_difficulty", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_status_eval_score", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_user_status_created", table_name="interview_sessions")
    op.drop_index("ix_users_recruiter_approval_requested", table_name="users")
    op.drop_column("users", "recruiter_requested_at")
    op.drop_column("users", "recruiter_approval_requested")
