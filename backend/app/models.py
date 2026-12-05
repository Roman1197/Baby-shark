"""SQLAlchemy 2.0 ORM models. Table names match the product spec.

Tables added beyond the spec (all additive): ``week_exercises`` (assigns library
exercises to a week), ``baby_step_completions`` (check-in or milestone-focus
steps), ``device_tokens`` and ``notification_log`` (push delivery and idempotency).
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

DOMAIN_VALUES = ("motor", "sensory", "language", "social")
STEP_TYPES = ("activity", "check_in", "milestone_focus")
MILESTONE_STATUSES = ("not_yet", "in_progress", "achieved")
SUBSCRIPTION_STATUSES = ("none", "trial", "active", "expired", "cancelled")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('parent', 'admin')", name="ck_users_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="parent")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Google account id when the parent signs in with Google (app/services/google_auth.py). NULL: never did.
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    # When the parent last signed in or the app renewed its token (about every 30 minutes of use): admin statistics.
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    # The app's language at that time (Accept-Language), for the admin statistics.
    locale: Mapped[str | None] = mapped_column(String(8), nullable=True)
    # Refresh tokens issued before this time are refused (set by a password reset). NULL: none refused.
    sessions_valid_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    babies: Mapped[list[Baby]] = relationship(back_populates="user", cascade="all, delete-orphan")


class PasswordResetCode(Base):
    """A one-time 6-digit code e-mailed for password recovery. Only an HMAC of the code is stored."""

    __tablename__ = "password_reset_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Baby(Base):
    __tablename__ = "babies"
    __table_args__ = (CheckConstraint("preferred_minutes IN (5, 10, 15)", name="ck_babies_minutes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    birth_date: Mapped[date] = mapped_column(Date)
    is_premature: Mapped[bool] = mapped_column(Boolean, default=False)
    expected_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    gestational_weeks_at_birth: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preferred_minutes: Mapped[int] = mapped_column(Integer, default=10)
    primary_goal: Mapped[str | None] = mapped_column(String(40), nullable=True)
    current_challenge: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="babies")


class DevelopmentWeek(Base):
    __tablename__ = "development_weeks"
    __table_args__ = (CheckConstraint("week_number BETWEEN 0 AND 52", name="ck_weeks_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    week_number: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(Text, default="")
    parent_guidance: Mapped[str] = mapped_column(Text, default="")
    leap_or_stage_note: Mapped[str] = mapped_column(Text, default="")
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    # {locale: {title, summary, parent_guidance, leap_or_stage_note}}; English lives in the columns above
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    steps: Mapped[list[WeekStep]] = relationship(
        back_populates="week", cascade="all, delete-orphan", order_by="WeekStep.step_order"
    )
    week_exercises: Mapped[list[WeekExercise]] = relationship(
        back_populates="week", cascade="all, delete-orphan", order_by="WeekExercise.sort_order"
    )


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint(_in("domain", DOMAIN_VALUES), name="ck_exercises_domain"),
        CheckConstraint("duration_minutes BETWEEN 1 AND 15", name="ck_exercises_duration"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    short_summary: Mapped[str] = mapped_column(String(300), default="")
    instructions_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    what_to_watch_for: Mapped[str] = mapped_column(Text, default="")
    duration_minutes: Mapped[int] = mapped_column(Integer, default=3)
    domain: Mapped[str] = mapped_column(String(16))
    materials: Mapped[list[str]] = mapped_column(JSON, default=list)
    media_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_free_preview: Mapped[bool] = mapped_column(Boolean, default=False)
    animation_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # {locale: {title, short_summary, instructions_json, what_to_watch_for, materials}}
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class WeekStep(Base):
    __tablename__ = "week_steps"
    __table_args__ = (
        UniqueConstraint("week_id", "step_order", name="uq_week_steps_order"),
        CheckConstraint(_in("step_type", STEP_TYPES), name="ck_week_steps_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    week_id: Mapped[int] = mapped_column(ForeignKey("development_weeks.id", ondelete="CASCADE"), index=True)
    step_order: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    step_type: Mapped[str] = mapped_column(String(20))
    exercise_id: Mapped[int | None] = mapped_column(ForeignKey("exercises.id", ondelete="SET NULL"), nullable=True)
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # {locale: {title, description}}

    week: Mapped[DevelopmentWeek] = relationship(back_populates="steps")
    exercise: Mapped[Exercise | None] = relationship()


class WeekExercise(Base):
    """Exercises assigned to a week; these feed the Today plan."""

    __tablename__ = "week_exercises"
    __table_args__ = (UniqueConstraint("week_id", "exercise_id", name="uq_week_exercises"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    week_id: Mapped[int] = mapped_column(ForeignKey("development_weeks.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    week: Mapped[DevelopmentWeek] = relationship(back_populates="week_exercises")
    exercise: Mapped[Exercise] = relationship()


class Milestone(Base):
    __tablename__ = "milestones"
    __table_args__ = (
        CheckConstraint(_in("domain", DOMAIN_VALUES), name="ck_milestones_domain"),
        CheckConstraint(
            "typical_week_start BETWEEN 0 AND 52 AND typical_week_end BETWEEN 0 AND 52 "
            "AND typical_week_start <= typical_week_end",
            name="ck_milestones_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    domain: Mapped[str] = mapped_column(String(16))
    typical_week_start: Mapped[int] = mapped_column(Integer)
    typical_week_end: Mapped[int] = mapped_column(Integer)
    supportive_note: Mapped[str] = mapped_column(Text, default="")
    translations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # {locale: {title, description, supportive_note}}


class BabyExerciseCompletion(Base):
    __tablename__ = "baby_exercise_completions"
    __table_args__ = (UniqueConstraint("baby_id", "exercise_id", "week_number", name="uq_baby_ex_week"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    week_number: Mapped[int] = mapped_column(Integer)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CareLog(Base):
    """One daily-care entry for a baby: a feeding, diaper, sleep, play, mood or health note (app/domain/care.py)."""

    __tablename__ = "care_logs"
    __table_args__ = (
        CheckConstraint("kind IN ('feeding', 'diaper', 'sleep', 'play', 'mood', 'health')", name="ck_care_logs_kind"),
        UniqueConstraint("baby_id", "client_id", name="uq_care_logs_client"),  # an offline save replayed twice
        Index("ix_care_logs_baby_started", "baby_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"))
    client_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    feeding_method: Mapped[str | None] = mapped_column(String(16), nullable=True)
    breast_side: Mapped[str | None] = mapped_column(String(8), nullable=True)
    amount_ml: Mapped[int | None] = mapped_column(Integer, nullable=True)
    diaper: Mapped[str | None] = mapped_column(String(8), nullable=True)
    mood: Mapped[str | None] = mapped_column(String(8), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class BabyStepCompletion(Base):
    __tablename__ = "baby_step_completions"
    __table_args__ = (UniqueConstraint("baby_id", "step_id", name="uq_baby_step"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"), index=True)
    step_id: Mapped[int] = mapped_column(ForeignKey("week_steps.id", ondelete="CASCADE"))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BabyMilestoneStatus(Base):
    __tablename__ = "baby_milestone_statuses"
    __table_args__ = (
        UniqueConstraint("baby_id", "milestone_id", name="uq_baby_milestone"),
        CheckConstraint(_in("status", MILESTONE_STATUSES), name="ck_baby_milestone_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"), index=True)
    milestone_id: Mapped[int] = mapped_column(ForeignKey("milestones.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(16), default="not_yet")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SubscriptionState(Base):
    __tablename__ = "subscription_states"
    __table_args__ = (CheckConstraint(_in("status", SUBSCRIPTION_STATUSES), name="ck_subscription_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    provider: Mapped[str] = mapped_column(String(32), default="revenuecat")
    product_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="none")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DeviceToken(Base):
    __tablename__ = "device_tokens"
    __table_args__ = (UniqueConstraint("token", name="uq_device_token"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(10))  # ios | android
    token: Mapped[str] = mapped_column(String(512))
    weekly_updates: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_reminder: Mapped[bool] = mapped_column(Boolean, default=True)
    locale: Mapped[str] = mapped_column(String(8), default="en")  # language for push notifications
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class NotificationLog(Base):
    """Makes sure each worker notification is sent once (for example 'baby 7 reached week 12')."""

    __tablename__ = "notification_log"
    __table_args__ = (UniqueConstraint("user_id", "dedupe_key", name="uq_notification_dedupe"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    dedupe_key: Mapped[str] = mapped_column(String(120))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- push notifications (FCM)
PUSH_PLATFORMS = ("android", "ios")
DELIVERY_STATUSES = ("pending", "sent", "failed", "skipped_quiet_hours", "skipped_disabled")


class DevicePushToken(Base):
    """One FCM registration token per app install. Deactivated (not deleted) when FCM rejects it."""

    __tablename__ = "device_push_tokens"
    __table_args__ = (
        UniqueConstraint("fcm_token", name="uq_device_push_token"),
        CheckConstraint("platform IN ('android','ios')", name="ck_push_platform"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(10))
    fcm_token: Mapped[str] = mapped_column(String(512))
    device_id: Mapped[str | None] = mapped_column(String(128))
    locale: Mapped[str] = mapped_column(String(8), default="en")  # language of the notification text
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class NotificationPreference(Base):
    """Per-parent push settings. A missing row means the defaults below."""

    __tablename__ = "notification_preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    weekly_stage_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_exercises_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    quiet_hours_start: Mapped[time] = mapped_column(Time, default=time(21, 30))
    quiet_hours_end: Mapped[time] = mapped_column(Time, default=time(8, 30))
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")


class NotificationDelivery(Base):
    """One row per notification event (dedup_key is unique), so each event is delivered at most once."""

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("dedup_key", name="uq_notification_delivery_dedup"),
        CheckConstraint(
            "status IN ('pending','sent','failed','skipped_quiet_hours','skipped_disabled')",
            name="ck_delivery_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(160))
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    baby_id: Mapped[int | None] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"))
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    fcm_message_id: Mapped[str | None] = mapped_column(String(255))
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppSetting(Base):
    """Runtime settings the admin changes (app/services/settings_service.py), e.g. ad_level."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(256))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
