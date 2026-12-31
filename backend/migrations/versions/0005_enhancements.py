"""enhancements: device_tokens table and notification_preferences.push_enabled

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa


revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("notification_preferences", schema=None) as batch_op:
        batch_op.add_column(sa.Column("push_enabled", sa.Boolean(), nullable=False, server_default=sa.true()))

    op.create_table(
        "device_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("token", sa.String(length=512), nullable=False, unique=True, index=True),
        sa.Column("platform", sa.String(length=32), nullable=False, server_default="web"),
        sa.Column("user_agent", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("device_tokens")
    with op.batch_alter_table("notification_preferences", schema=None) as batch_op:
        batch_op.drop_column("push_enabled")
