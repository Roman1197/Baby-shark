"""Admin portal contracts. Mirror any change in admin-web/src/lib/types.ts."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import AnimationKey, ApiModel, Domain, LocaleCode, StepType, WeekNumber


# ---------- Weeks ----------
class AdminWeekListItem(ApiModel):
    week_number: int
    title: str
    is_published: bool
    steps_count: int
    exercises_count: int
    updated_at: datetime | None


class AdminStepOut(ApiModel):
    id: int
    step_order: int
    title: str
    description: str
    step_type: StepType
    exercise_id: int | None
    translations: dict[str, dict] = Field(default_factory=dict)


class AdminWeekExerciseOut(BaseModel):
    exercise_id: int
    sort_order: int
    title: str
    domain: Domain
    duration_minutes: int
    is_free_preview: bool


class AdminWeekDetail(BaseModel):
    week_number: int
    title: str
    summary: str
    parent_guidance: str
    leap_or_stage_note: str
    status: str  # draft | published
    updated_at: datetime | None
    steps: list[AdminStepOut]
    exercises: list[AdminWeekExerciseOut]
    milestone_ids_in_range: list[int]
    translations: dict[str, dict] = Field(default_factory=dict)


class AdminWeekUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    summary: str = ""
    parent_guidance: str = ""
    leap_or_stage_note: str = ""
    status: str = Field(pattern="^(draft|published)$")


class AdminStepIn(BaseModel):
    id: int | None = None  # keep the id when editing, so parents' completions survive
    title: str = Field(min_length=1, max_length=160)
    description: str = ""
    step_type: StepType
    exercise_id: int | None = None

    @model_validator(mode="after")
    def _exercise_only_for_activity(self) -> "AdminStepIn":
        if self.exercise_id is not None and self.step_type != "activity":
            raise ValueError("exercise_id can only be linked to an 'activity' step")
        return self


class AdminStepsReplace(BaseModel):
    """Full ordered list. The array order becomes step_order (1-based)."""

    steps: list[AdminStepIn] = Field(max_length=30)


class AdminWeekExercisesReplace(BaseModel):
    exercise_ids: list[int] = Field(max_length=30)


# ---------- Exercises ----------
class ExerciseBase(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    short_summary: str = Field(default="", max_length=300)
    instructions_json: list[str] = Field(default_factory=list)
    what_to_watch_for: str = ""
    duration_minutes: int = Field(ge=1, le=15)
    domain: Domain
    materials: list[str] = Field(default_factory=list)
    media_url: str | None = None
    is_free_preview: bool = False
    animation_key: AnimationKey | None = None


class ExerciseCreate(ExerciseBase):
    pass


class ExerciseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    short_summary: str | None = Field(default=None, max_length=300)
    instructions_json: list[str] | None = None
    what_to_watch_for: str | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=15)
    domain: Domain | None = None
    materials: list[str] | None = None
    media_url: str | None = None
    is_free_preview: bool | None = None
    animation_key: AnimationKey | None = None


class ExerciseOut(ExerciseBase, ApiModel):
    id: int
    translations: dict[str, dict] = Field(default_factory=dict)


# ---------- Milestones ----------
class MilestoneBase(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = ""
    domain: Domain
    typical_week_start: WeekNumber
    typical_week_end: WeekNumber
    supportive_note: str = ""

    @model_validator(mode="after")
    def _range(self) -> "MilestoneBase":
        if self.typical_week_start > self.typical_week_end:
            raise ValueError("typical_week_start must be <= typical_week_end")
        return self


class MilestoneCreate(MilestoneBase):
    pass


class MilestoneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    domain: Domain | None = None
    typical_week_start: WeekNumber | None = None
    typical_week_end: WeekNumber | None = None
    supportive_note: str | None = None


class MilestoneOut(MilestoneBase, ApiModel):
    id: int
    translations: dict[str, dict] = Field(default_factory=dict)


# ---------- Translations (English stays in the main fields; other locales here) ----------
class ExerciseTranslation(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    short_summary: str | None = Field(default=None, max_length=300)
    instructions_json: list[str] | None = None
    what_to_watch_for: str | None = None
    materials: list[str] | None = None


class StepTranslation(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    description: str | None = None


class WeekTranslation(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    summary: str | None = None
    parent_guidance: str | None = None
    leap_or_stage_note: str | None = None
    steps: dict[int, StepTranslation] = Field(default_factory=dict, description="Keyed by step id")


class MilestoneTranslation(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    description: str | None = None
    supportive_note: str | None = None


TranslatableLocale = LocaleCode


# ---------- Media & metrics ----------
class UploadUrlRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    content_type: str = Field(pattern=r"^(video/(mp4|quicktime|webm)|image/(png|jpeg|webp|gif))$")


class UploadUrlResponse(BaseModel):
    upload_url: str
    public_url: str
    key: str
    expires_in: int


class WeekBucket(BaseModel):
    label: str  # e.g. "Weeks 0–4"
    count: int


class DayCount(BaseModel):
    date: date
    count: int


class LabelCount(BaseModel):
    label: str
    count: int


class AdSettings(BaseModel):
    """normal: today's rules. strict: every activity needs an ad, including the first one in weeks 0–10.
    Applies to all parents within a minute, without an app update."""

    ad_level: Literal["normal", "strict"]


class AdminMetrics(BaseModel):
    registered_parents: int
    babies_total: int
    infants_by_week_bucket: list[WeekBucket]
    published_weeks: int
    total_weeks: int
    completed_exercises: int
    # Added for the statistics dashboard (all additive).
    signups_by_day: list[DayCount] = []  # the last 30 days (UTC), oldest first, empty days included
    active_parents_7d: int = 0  # opened the app (sign-in or token renewal) in the last 7 days
    active_parents_30d: int = 0
    premium_parents: int = 0  # premium right now: trial, paid, or given by an admin
    subscriptions_by_status: list[LabelCount] = []  # trial, active, cancelled, expired
    admin_grants: int = 0  # premium given by an admin, still running
    google_parents: int = 0  # signed in with Google at least once
    password_parents: int = 0  # have a password
    languages: list[LabelCount] = []  # app language at the last sign-in
    care_logs_total: int = 0
    care_logs_7d: int = 0
    care_logs_by_kind: list[LabelCount] = []
    completed_exercises_7d: int = 0
    premature_babies: int = 0


class AdminParentListItem(BaseModel):
    id: int
    email: str
    created_at: datetime
    last_active_at: datetime | None
    locale: str | None
    babies: int
    subscription_status: str  # none | trial | active | cancelled | expired
    has_premium: bool
    google: bool


class AdminParentPage(BaseModel):
    total: int
    items: list[AdminParentListItem]


class AdminParentBaby(BaseModel):
    id: int
    name: str
    birth_date: date
    is_premature: bool
    active_week: int | None
    exercises_done: int
    care_logs: int


class AdminParentDetail(BaseModel):
    id: int
    email: str
    role: str
    created_at: datetime
    last_active_at: datetime | None
    locale: str | None
    google: bool
    has_password: bool
    devices: int
    babies: list[AdminParentBaby]
    subscription_status: str
    subscription_provider: str | None  # revenuecat (a store purchase) or admin (given here)
    product_id: str | None
    expires_at: datetime | None
    has_premium: bool


class AdminPremiumGrant(BaseModel):
    days: int = Field(ge=1, le=3650)
