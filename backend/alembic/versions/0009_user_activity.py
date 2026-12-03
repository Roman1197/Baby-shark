"""Admin statistics: when each parent last used the app, and in which language.

Revision ID: 0009_user_activity
Revises: 0008_care_logs
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op

revision = "0009_user_activity"
down_revision = "0008_care_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("locale", sa.String(8), nullable=True))
    op.create_index("ix_users_last_active_at", "users", ["last_active_at"])


def downgrade() -> None:
    op.drop_index("ix_users_last_active_at", table_name="users")
    op.drop_column("users", "locale")
    op.drop_column("users", "last_active_at")
