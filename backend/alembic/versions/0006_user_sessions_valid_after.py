"""Password reset signs out other devices: refresh tokens issued before this time are refused.

Revision ID: 0006_user_sessions_valid_after
Revises: 0005_password_reset_codes
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_user_sessions_valid_after"
down_revision = "0005_password_reset_codes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("sessions_valid_after", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "sessions_valid_after")
