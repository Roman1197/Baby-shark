"""Data models, stored in Firestore (app/fs.py). Collection names match the former SQL tables.

Each model is a keyword-only dataclass with an integer ``id`` (given on first commit). ``__unique__`` lists the
field groups that must be unique; app/fs.py enforces them with claim documents.
Relationship fields (``week.steps``, ``step.exercise`` ...) are not stored: app/services/content_cache.py fills them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from typing import Any, ClassVar

DOMAIN_VALUES = ("motor", "sensory", "language", "social")
STEP_TYPES = ("activity", "check_in", "milestone_focus")
MILESTONE_STATUSES = ("not_yet", "in_progress", "achieved")
SUBSCRIPTION_STATUSES = ("none", "trial", "active", "expired", "cancelled")


def _now() -> datetime:
    return datetime.now(timezone.utc)


model = dataclass(kw_only=True, eq=False)



@model
class User:
    __collection__: ClassVar[str] = "users"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('email',), ('google_sub',))

    id: int | None = None
    email: str | None = None
    password_hash: str | None = None
    role: str = "parent"
    created_at: datetime = field(default_factory=_now)
    # Google account id when the parent signs in with Google (app/services/google_auth.py). NULL: never did.
    google_sub: str | None = None
    # When the parent last signed in or the app renewed its token (about every 30 minutes of use): admin statistics.
    last_active_at: datetime | None = None
    # The app's language at that time (Accept-Language), for the admin statistics.
    locale: str | None = None
    # Refresh tokens issued before this time are refused (set by a password reset). NULL: none refused.
    sessions_valid_after: datetime | None = None


@model
class PasswordResetCode:
    """A one-time 6-digit code e-mailed for password recovery. Only an HMAC of the code is stored."""

    __collection__: ClassVar[str] = "password_reset_codes"

    id: int | None = None
    user_id: int | None = None
    code_hash: str | None = None
    expires_at: datetime | None = None
    attempts: int = 0
    created_at: datetime = field(default_factory=_now)


@model
class Baby:
    __collection__: ClassVar[str] = "babies"

    id: int | None = None
    user_id: int | None = None
    name: str | None = None
    birth_date: date | None = None
    is_premature: bool = False
    expected_due_date: date | None = None
    gestational_weeks_at_birth: int | None = None
    preferred_minutes: int = 10
    primary_goal: str | None = None
    current_challenge: str | None = None
    created_at: datetime = field(default_factory=_now)
    # When the push worker next needs to look at this baby (app/worker.py). None: never (curriculum done).
    push_due_at: datetime | None = field(default_factory=_now)


@model
class DevelopmentWeek:
    __collection__: ClassVar[str] = "development_weeks"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('week_number',),)

    id: int | None = None
    week_number: int | None = None
    title: str | None = None
    summary: str = ""
    parent_guidance: str = ""
    leap_or_stage_note: str = ""
    is_published: bool = False
    # {locale: {title, summary, parent_guidance, leap_or_stage_note}}; English lives in the fields above
    translations: dict[str, Any] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=_now)

    steps: list[WeekStep] = field(default_factory=list, init=False, repr=False)  # not stored
    week_exercises: list[WeekExercise] = field(default_factory=list, init=False, repr=False)  # not stored


@model
class Exercise:
    __collection__: ClassVar[str] = "exercises"

    id: int | None = None
    title: str | None = None
    short_summary: str = ""
    instructions_json: list[str] = field(default_factory=list)
    what_to_watch_for: str = ""
    duration_minutes: int = 3
    domain: str | None = None
    materials: list[str] = field(default_factory=list)
    media_url: str | None = None
    is_free_preview: bool = False
    animation_key: str | None = None
    translations: dict[str, Any] = field(default_factory=dict)


@model
class WeekStep:
    __collection__: ClassVar[str] = "week_steps"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('week_id', 'step_order'),)

    id: int | None = None
    week_id: int | None = None
    step_order: int | None = None
    title: str | None = None
    description: str = ""
    step_type: str | None = None
    exercise_id: int | None = None
    translations: dict[str, Any] = field(default_factory=dict)  # {locale: {title, description}}

    exercise: Exercise | None = field(default=None, init=False, repr=False)  # not stored


@model
class WeekExercise:
    """Exercises assigned to a week; these feed the Today plan."""

    __collection__: ClassVar[str] = "week_exercises"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('week_id', 'exercise_id'),)

    id: int | None = None
    week_id: int | None = None
    exercise_id: int | None = None
    sort_order: int = 0

    exercise: Exercise | None = field(default=None, init=False, repr=False)  # not stored


@model
class Milestone:
    __collection__: ClassVar[str] = "milestones"

    id: int | None = None
    title: str | None = None
    description: str = ""
    domain: str | None = None
    typical_week_start: int | None = None
    typical_week_end: int | None = None
    supportive_note: str = ""
    translations: dict[str, Any] = field(default_factory=dict)  # {locale: {title, description, supportive_note}}


@model
class BabyExerciseCompletion:
    __collection__: ClassVar[str] = "baby_exercise_completions"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('baby_id', 'exercise_id', 'week_number'),)

    id: int | None = None
    baby_id: int | None = None
    exercise_id: int | None = None
    week_number: int | None = None
    completed_at: datetime = field(default_factory=_now)


@model
class CareLog:
    """One daily-care entry for a baby: a feeding, diaper, sleep, play, mood or health note (app/domain/care.py)."""

    __collection__: ClassVar[str] = "care_logs"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('baby_id', 'client_id'),)

    id: int | None = None
    baby_id: int | None = None
    client_id: str | None = None
    kind: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    feeding_method: str | None = None
    breast_side: str | None = None
    amount_ml: int | None = None
    diaper: str | None = None
    mood: str | None = None
    note: str = ""
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)


@model
class BabyStepCompletion:
    __collection__: ClassVar[str] = "baby_step_completions"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('baby_id', 'step_id'),)

    id: int | None = None
    baby_id: int | None = None
    step_id: int | None = None
    completed_at: datetime = field(default_factory=_now)


@model
class BabyMilestoneStatus:
    __collection__: ClassVar[str] = "baby_milestone_statuses"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('baby_id', 'milestone_id'),)

    id: int | None = None
    baby_id: int | None = None
    milestone_id: int | None = None
    status: str = "not_yet"
    updated_at: datetime = field(default_factory=_now)


@model
class SubscriptionState:
    __collection__: ClassVar[str] = "subscription_states"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('user_id',),)

    id: int | None = None
    user_id: int | None = None
    provider: str = "revenuecat"
    product_id: str | None = None
    status: str = "none"
    expires_at: datetime | None = None
    updated_at: datetime = field(default_factory=_now)


@model
class DeviceToken:
    __collection__: ClassVar[str] = "device_tokens"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('token',),)

    id: int | None = None
    user_id: int | None = None
    platform: str | None = None  # ios | android
    token: str | None = None
    weekly_updates: bool = True
    daily_reminder: bool = True
    locale: str = "en"  # language for push notifications
    updated_at: datetime = field(default_factory=_now)


@model
class NotificationLog:
    """Makes sure each worker notification is sent once (for example 'baby 7 reached week 12')."""

    __collection__: ClassVar[str] = "notification_log"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('user_id', 'dedupe_key'),)

    id: int | None = None
    user_id: int | None = None
    dedupe_key: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    sent_at: datetime = field(default_factory=_now)


# ---------------------------------------------------------------- push notifications (FCM)
PUSH_PLATFORMS = ("android", "ios")
DELIVERY_STATUSES = ("pending", "sent", "failed", "skipped_quiet_hours", "skipped_disabled")


@model
class DevicePushToken:
    """One FCM registration token per app install. Deactivated (not deleted) when FCM rejects it."""

    __collection__: ClassVar[str] = "device_push_tokens"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('fcm_token',),)

    id: int | None = None
    user_id: int | None = None
    platform: str | None = None
    fcm_token: str | None = None
    device_id: str | None = None
    locale: str = "en"  # language of the notification text
    is_active: bool = True
    last_seen_at: datetime = field(default_factory=_now)
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)


@model
class NotificationPreference:
    """Per-parent push settings. A missing row means the defaults below."""

    __collection__: ClassVar[str] = "notification_preferences"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('user_id',),)

    id: int | None = None
    user_id: int | None = None
    weekly_stage_enabled: bool = True
    daily_exercises_enabled: bool = True
    quiet_hours_start: time = time(21, 30)
    quiet_hours_end: time = time(8, 30)
    timezone: str = "UTC"


@model
class NotificationDelivery:
    """One row per notification event (dedup_key is unique), so each event is delivered at most once."""

    __collection__: ClassVar[str] = "notification_deliveries"
    __unique__: ClassVar[tuple[tuple[str, ...], ...]] = (('dedup_key',),)

    id: int | None = None
    dedup_key: str | None = None
    event_type: str | None = None
    user_id: int | None = None
    baby_id: int | None = None
    payload_json: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    fcm_message_id: str | None = None
    error_code: str | None = None
    created_at: datetime = field(default_factory=_now)
    sent_at: datetime | None = None
    # A worker holds the row until then (Firestore has no row locks; see app/services/push_service.py).
    lease_until: datetime | None = None


@model
class AppSetting:
    """Runtime settings the admin changes (app/services/settings_service.py), e.g. ad_level. The document id is
    the key (``app_settings/ad_level``), not a number, so the service reads it directly."""

    __collection__: ClassVar[str] = "app_settings"

    key: str | None = None
    value: str | None = None
    updated_at: datetime = field(default_factory=_now)

