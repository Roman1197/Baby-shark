"""Content translations (JSON per row) and device locale for localized push.

Revision ID: 0003_translations
Revises: 0002_exercise_animation_key
Create Date: 2026-11-27
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_translations"
down_revision = "0002_exercise_animation_key"
branch_labels = None
depends_on = None

TABLES = ("development_weeks", "exercises", "week_steps", "milestones")


def upgrade() -> None:
    for t in TABLES:
        op.add_column(t, sa.Column("translations", sa.JSON, nullable=False, server_default=sa.text("'{}'")))
    op.add_column("device_tokens", sa.Column("locale", sa.String(8), nullable=False, server_default="en"))


def downgrade() -> None:
    op.drop_column("device_tokens", "locale")
    for t in TABLES:
        op.drop_column(t, "translations")
