"""Initial schema for the 0–12 month (Weeks 0–52) app.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def _now() -> sa.TextClause:
    return sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False, server_default="parent"),
        sa.Column("created_at", TS, nullable=False, server_default=_now()),
        sa.CheckConstraint("role IN ('parent', 'admin')", name="ck_users_role"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "babies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("birth_date", sa.Date, nullable=False),
        sa.Column("is_premature", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("expected_due_date", sa.Date),
        sa.Column("gestational_weeks_at_birth", sa.Integer),
        sa.Column("preferred_minutes", sa.Integer, nullable=False, server_default="10"),
        sa.Column("primary_goal", sa.String(40)),
        sa.Column("current_challenge", sa.String(40)),
        sa.Column("created_at", TS, nullable=False, server_default=_now()),
        sa.CheckConstraint("preferred_minutes IN (5, 10, 15)", name="ck_babies_minutes"),
    )
    op.create_index("ix_babies_user_id", "babies", ["user_id"])

    op.create_table(
        "development_weeks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("week_number", sa.Integer, nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column("parent_guidance", sa.Text, nullable=False, server_default=""),
        sa.Column("leap_or_stage_note", sa.Text, nullable=False, server_default=""),
        sa.Column("is_published", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("updated_at", TS, nullable=False, server_default=_now()),
        sa.CheckConstraint("week_number BETWEEN 0 AND 52", name="ck_weeks_range"),
    )
    op.create_index("ix_development_weeks_week_number", "development_weeks", ["week_number"], unique=True)

    op.create_table(
        "exercises",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("short_summary", sa.String(300), nullable=False, server_default=""),
        sa.Column("instructions_json", sa.JSON, nullable=False),
        sa.Column("what_to_watch_for", sa.Text, nullable=False, server_default=""),
        sa.Column("duration_minutes", sa.Integer, nullable=False, server_default="3"),
        sa.Column("domain", sa.String(16), nullable=False),
        sa.Column("materials", sa.JSON, nullable=False),
        sa.Column("media_url", sa.String(500)),
        sa.Column("is_free_preview", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.CheckConstraint("domain IN ('motor', 'sensory', 'language', 'social')", name="ck_exercises_domain"),
        sa.CheckConstraint("duration_minutes BETWEEN 1 AND 15", name="ck_exercises_duration"),
    )

    op.create_table(
        "week_steps",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("week_id", sa.Integer, sa.ForeignKey("development_weeks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_order", sa.Integer, nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("step_type", sa.String(20), nullable=False),
        sa.Column("exercise_id", sa.Integer, sa.ForeignKey("exercises.id", ondelete="SET NULL")),
        sa.UniqueConstraint("week_id", "step_order", name="uq_week_steps_order"),
        sa.CheckConstraint("step_type IN ('activity', 'check_in', 'milestone_focus')", name="ck_week_steps_type"),
    )
    op.create_index("ix_week_steps_week_id", "week_steps", ["week_id"])

    op.create_table(
        "week_exercises",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("week_id", sa.Integer, sa.ForeignKey("development_weeks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exercise_id", sa.Integer, sa.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
        sa.UniqueConstraint("week_id", "exercise_id", name="uq_week_exercises"),
    )
    op.create_index("ix_week_exercises_week_id", "week_exercises", ["week_id"])

    op.create_table(
        "milestones",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("domain", sa.String(16), nullable=False),
        sa.Column("typical_week_start", sa.Integer, nullable=False),
        sa.Column("typical_week_end", sa.Integer, nullable=False),
        sa.Column("supportive_note", sa.Text, nullable=False, server_default=""),
        sa.CheckConstraint("domain IN ('motor', 'sensory', 'language', 'social')", name="ck_milestones_domain"),
        sa.CheckConstraint(
            "typical_week_start BETWEEN 0 AND 52 AND typical_week_end BETWEEN 0 AND 52 "
            "AND typical_week_start <= typical_week_end",
            name="ck_milestones_range",
        ),
    )

    op.create_table(
        "baby_exercise_completions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("baby_id", sa.Integer, sa.ForeignKey("babies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exercise_id", sa.Integer, sa.ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False),
        sa.Column("week_number", sa.Integer, nullable=False),
        sa.Column("completed_at", TS, nullable=False, server_default=_now()),
        sa.UniqueConstraint("baby_id", "exercise_id", "week_number", name="uq_baby_ex_week"),
    )
    op.create_index("ix_baby_exercise_completions_baby_id", "baby_exercise_completions", ["baby_id"])

    op.create_table(
        "baby_step_completions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("baby_id", sa.Integer, sa.ForeignKey("babies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_id", sa.Integer, sa.ForeignKey("week_steps.id", ondelete="CASCADE"), nullable=False),
        sa.Column("completed_at", TS, nullable=False, server_default=_now()),
        sa.UniqueConstraint("baby_id", "step_id", name="uq_baby_step"),
    )
    op.create_index("ix_baby_step_completions_baby_id", "baby_step_completions", ["baby_id"])

    op.create_table(
        "baby_milestone_statuses",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("baby_id", sa.Integer, sa.ForeignKey("babies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("milestone_id", sa.Integer, sa.ForeignKey("milestones.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="not_yet"),
        sa.Column("updated_at", TS, nullable=False, server_default=_now()),
        sa.UniqueConstraint("baby_id", "milestone_id", name="uq_baby_milestone"),
        sa.CheckConstraint("status IN ('not_yet', 'in_progress', 'achieved')", name="ck_baby_milestone_status"),
    )
    op.create_index("ix_baby_milestone_statuses_baby_id", "baby_milestone_statuses", ["baby_id"])

    op.create_table(
        "subscription_states",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("provider", sa.String(32), nullable=False, server_default="revenuecat"),
        sa.Column("product_id", sa.String(120)),
        sa.Column("status", sa.String(16), nullable=False, server_default="none"),
        sa.Column("expires_at", TS),
        sa.Column("updated_at", TS, nullable=False, server_default=_now()),
        sa.CheckConstraint(
            "status IN ('none', 'trial', 'active', 'expired', 'cancelled')", name="ck_subscription_status"
        ),
    )

    op.create_table(
        "device_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform", sa.String(10), nullable=False),
        sa.Column("token", sa.String(512), nullable=False),
        sa.Column("weekly_updates", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("daily_reminder", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("updated_at", TS, nullable=False, server_default=_now()),
        sa.UniqueConstraint("token", name="uq_device_token"),
    )
    op.create_index("ix_device_tokens_user_id", "device_tokens", ["user_id"])

    op.create_table(
        "notification_log",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dedupe_key", sa.String(120), nullable=False),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("sent_at", TS, nullable=False, server_default=_now()),
        sa.UniqueConstraint("user_id", "dedupe_key", name="uq_notification_dedupe"),
    )


def downgrade() -> None:
    for table in (
        "notification_log",
        "device_tokens",
        "subscription_states",
        "baby_milestone_statuses",
        "baby_step_completions",
        "baby_exercise_completions",
        "milestones",
        "week_exercises",
        "week_steps",
        "exercises",
        "development_weeks",
        "babies",
        "users",
    ):
        op.drop_table(table)
