"""Daily care log: feedings, diapers, sleep, play, mood and health notes per baby (the Calendar tab).

Revision ID: 0008_care_logs
Revises: 0007_user_google_sub
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op

revision = "0008_care_logs"
down_revision = "0007_user_google_sub"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "care_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("baby_id", sa.Integer, sa.ForeignKey("babies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_id", sa.String(64), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("feeding_method", sa.String(16), nullable=True),
        sa.Column("breast_side", sa.String(8), nullable=True),
        sa.Column("amount_ml", sa.Integer, nullable=True),
        sa.Column("diaper", sa.String(8), nullable=True),
        sa.Column("mood", sa.String(8), nullable=True),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("kind IN ('feeding', 'diaper', 'sleep', 'play', 'mood', 'health')", name="ck_care_logs_kind"),
        sa.UniqueConstraint("baby_id", "client_id", name="uq_care_logs_client"),
    )
    op.create_index("ix_care_logs_baby_started", "care_logs", ["baby_id", "started_at"])


def downgrade() -> None:
    op.drop_index("ix_care_logs_baby_started", table_name="care_logs")
    op.drop_table("care_logs")
