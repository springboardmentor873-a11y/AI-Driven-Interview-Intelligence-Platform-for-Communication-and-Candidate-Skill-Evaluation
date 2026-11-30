"""Milestone 2 - resume document parsing and interactive interview engine columns.

Revision ID: b49c71a82345
Revises: a38b55f01234
Create Date: 2026-11-25 20:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b49c71a82345"
down_revision: Union[str, None] = "a38b55f01234"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Interview Sessions Milestone 2 columns
    op.add_column(
        "interview_sessions",
        sa.Column("job_role", sa.String(length=100), server_default="Software Engineer", nullable=False),
    )
    op.add_column("interview_sessions", sa.Column("questions", sa.JSON(), nullable=True))
    op.add_column(
        "interview_sessions",
        sa.Column("current_question_index", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("interview_sessions", sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "interview_sessions",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # Resumes Milestone 2 columns
    op.add_column("resumes", sa.Column("storage_path", sa.String(length=512), nullable=True))
    op.add_column("resumes", sa.Column("raw_text", sa.Text(), nullable=True))
    op.add_column("resumes", sa.Column("parsed_data", sa.JSON(), nullable=True))
    op.add_column("resumes", sa.Column("analysis", sa.JSON(), nullable=True))
    op.add_column("resumes", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column(
        "resumes",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("resumes", "updated_at")
    op.drop_column("resumes", "error_message")
    op.drop_column("resumes", "analysis")
    op.drop_column("resumes", "parsed_data")
    op.drop_column("resumes", "raw_text")
    op.drop_column("resumes", "storage_path")

    op.drop_column("interview_sessions", "updated_at")
    op.drop_column("interview_sessions", "submitted_at")
    op.drop_column("interview_sessions", "current_question_index")
    op.drop_column("interview_sessions", "questions")
    op.drop_column("interview_sessions", "job_role")
