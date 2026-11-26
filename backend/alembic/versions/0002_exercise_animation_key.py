"""Add exercises.animation_key (optional looping illustration in the app).

Revision ID: 0002_exercise_animation_key
Revises: 0001_initial
Create Date: 2026-11-27
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_exercise_animation_key"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exercises", sa.Column("animation_key", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("exercises", "animation_key")
