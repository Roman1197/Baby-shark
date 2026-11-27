"""Push notifications: FCM device tokens, per-parent preferences and the delivery log.

Existing device_tokens rows are copied into device_push_tokens (the old table stays for older app versions).

Revision ID: 0004_push_notifications
Revises: 0003_translations
Create Date: 2026-11-27
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_push_notifications"
down_revision = "0003_translations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "device_push_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("platform", sa.String(10), nullable=False),
        sa.Column("fcm_token", sa.String(512), nullable=False),
        sa.Column("device_id", sa.String(128)),
        sa.Column("locale", sa.String(8), nullable=False, server_default="en"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("fcm_token", name="uq_device_push_token"),
        sa.CheckConstraint("platform IN ('android','ios')", name="ck_push_platform"),
    )
    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("weekly_stage_enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("daily_exercises_enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("quiet_hours_start", sa.Time, nullable=False, server_default="21:30"),
        sa.Column("quiet_hours_end", sa.Time, nullable=False, server_default="08:30"),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
    )
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dedup_key", sa.String(160), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False, index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("baby_id", sa.Integer, sa.ForeignKey("babies.id", ondelete="CASCADE")),
        sa.Column("payload_json", sa.JSON, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("fcm_message_id", sa.String(255)),
        sa.Column("error_code", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("dedup_key", name="uq_notification_delivery_dedup"),
        sa.CheckConstraint(
            "status IN ('pending','sent','failed','skipped_quiet_hours','skipped_disabled')",
            name="ck_delivery_status",
        ),
    )
    # Carry over tokens registered through PUT /me/devices.
    op.execute(
        """
        INSERT INTO device_push_tokens (user_id, platform, fcm_token, locale, is_active)
        SELECT user_id, platform, token, locale, true FROM device_tokens
        WHERE platform IN ('android','ios')
        ON CONFLICT (fcm_token) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_table("notification_deliveries")
    op.drop_table("notification_preferences")
    op.drop_table("device_push_tokens")
