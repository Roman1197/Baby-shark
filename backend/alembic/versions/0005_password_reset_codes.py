"""Password recovery: one-time e-mail codes (hashed) per account.

Revision ID: 0005_password_reset_codes
Revises: 0004_push_notifications
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_password_reset_codes"
down_revision = "0004_push_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "password_reset_codes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("password_reset_codes")
