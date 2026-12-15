"""milestone4: candidate_goals, notification_preferences, rubric_version, assigned_by_id, indexes

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("interviews", schema=None) as batch_op:
        batch_op.add_column(sa.Column("assigned_by_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key("fk_interviews_assigned_by", "users", ["assigned_by_id"], ["id"], ondelete="SET NULL")

    with op.batch_alter_table("evaluations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("rubric_version", sa.String(length=20), nullable=False, server_default="1.0"))

    op.create_table(
        "candidate_goals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("target_category", sa.String(length=40), nullable=False),
        sa.Column("target_score", sa.Float(), nullable=False),
        sa.Column("target_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_candidate_goals_user_id", "candidate_goals", ["user_id"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("email_reminders", sa.Boolean(), nullable=False),
        sa.Column("email_reports", sa.Boolean(), nullable=False),
        sa.Column("email_assignments", sa.Boolean(), nullable=False),
        sa.Column("practice_reminders", sa.Boolean(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_notification_preferences_user_id", "notification_preferences", ["user_id"])

    op.create_index("ix_interviews_user_status_completed", "interviews", ["user_id", "status", "completed_at"])
    op.create_index("ix_interviews_shared_status", "interviews", ["shared_with_recruiters", "status"])
    op.create_index("ix_notifications_user_read_created", "notifications", ["user_id", "read", "created_at"])
    op.create_index("ix_audit_logs_created", "audit_logs", ["created_at"])


def downgrade():
    op.drop_index("ix_audit_logs_created", table_name="audit_logs")
    op.drop_index("ix_notifications_user_read_created", table_name="notifications")
    op.drop_index("ix_interviews_shared_status", table_name="interviews")
    op.drop_index("ix_interviews_user_status_completed", table_name="interviews")
    op.drop_index("ix_notification_preferences_user_id", table_name="notification_preferences")
    op.drop_table("notification_preferences")
    op.drop_index("ix_candidate_goals_user_id", table_name="candidate_goals")
    op.drop_table("candidate_goals")
    with op.batch_alter_table("evaluations", schema=None) as batch_op:
        batch_op.drop_column("rubric_version")
    with op.batch_alter_table("interviews", schema=None) as batch_op:
        batch_op.drop_constraint("fk_interviews_assigned_by", type_="foreignkey")
        batch_op.drop_column("assigned_by_id")
