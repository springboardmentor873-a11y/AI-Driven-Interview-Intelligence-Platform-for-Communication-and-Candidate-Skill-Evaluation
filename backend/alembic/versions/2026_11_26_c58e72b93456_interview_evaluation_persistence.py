"""Milestone 2 - interview evaluation persistence.

Revision ID: c51d82e93456
Revises: b49c71a82345
Create Date: 2026-11-26 19:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "c58e72b93456"
down_revision = "b49c71a82345"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("interview_sessions", sa.Column("evaluation", sa.JSON(), nullable=True))
    op.add_column(
        "interview_sessions",
        sa.Column("evaluation_status", sa.String(length=30), server_default="pending", nullable=False),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("interview_sessions", "evaluated_at")
    op.drop_column("interview_sessions", "evaluation_status")
    op.drop_column("interview_sessions", "evaluation")
