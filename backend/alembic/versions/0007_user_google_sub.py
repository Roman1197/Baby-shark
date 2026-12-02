"""Sign in with Google: the Google account id linked to each user.

Revision ID: 0007_user_google_sub
Revises: 0006_user_sessions_valid_after
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_user_google_sub"
down_revision = "0006_user_sessions_valid_after"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("google_sub", sa.String(255), nullable=True))
    op.create_unique_constraint("uq_users_google_sub", "users", ["google_sub"])


def downgrade() -> None:
    op.drop_constraint("uq_users_google_sub", "users", type_="unique")
    op.drop_column("users", "google_sub")
