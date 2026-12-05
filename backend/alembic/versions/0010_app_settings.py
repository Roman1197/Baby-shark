"""Runtime settings the admin changes (ad level).

Revision ID: 0010_app_settings
Revises: 0009_user_activity
Create Date: 2026-12-05
"""

import sqlalchemy as sa
from alembic import op

revision = "0010_app_settings"
down_revision = "0009_user_activity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.String(256), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
