from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ApiModel, LocaleCode, PreferredMinutes, SubscriptionStatusValue

PrimaryGoal = Literal["daily_play", "fussiness_leaps", "milestones", "rhythm_sleep"]
CurrentChallenge = Literal["no_game_ideas", "fussy_quickly", "conflicting_advice", "limited_time"]


class BabyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    birth_date: date
    is_premature: bool = False
    expected_due_date: date | None = None
    gestational_weeks_at_birth: int | None = Field(default=None, ge=22, le=39)
    preferred_minutes: PreferredMinutes = 10
    primary_goal: PrimaryGoal | None = None
    current_challenge: CurrentChallenge | None = None


class BabyUpdate(BaseModel):
    """PATCH: only the fields that are sent change."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    birth_date: date | None = None
    is_premature: bool | None = None
    expected_due_date: date | None = None
    gestational_weeks_at_birth: int | None = Field(default=None, ge=22, le=39)
    preferred_minutes: PreferredMinutes | None = None
    primary_goal: PrimaryGoal | None = None
    current_challenge: CurrentChallenge | None = None


class AgeWeekDay(BaseModel):
    weeks: int
    days: int
    label: str


class BabyAge(BaseModel):
    chronological: AgeWeekDay
    adjusted: AgeWeekDay | None
    active_week: int
    day_in_week: int
    is_adjusted: bool
    curriculum_complete: bool
    adjusted_note: str | None


class BabyOut(ApiModel):
    id: int
    name: str
    birth_date: date
    is_premature: bool
    expected_due_date: date | None
    gestational_weeks_at_birth: int | None
    preferred_minutes: int
    primary_goal: str | None
    current_challenge: str | None
    created_at: datetime
    age: BabyAge


class SubscriptionOut(ApiModel):
    status: SubscriptionStatusValue
    product_id: str | None
    expires_at: datetime | None
    has_premium: bool
    # Pass this to the store SDK (RevenueCat appUserID) so purchases and webhooks reach this account.
    app_user_id: str | None = None


class DeviceRegister(BaseModel):
    platform: Literal["ios", "android"]
    token: str = Field(min_length=10, max_length=512)
    weekly_updates: bool = True
    daily_reminder: bool = True
    locale: LocaleCode = "en"  # language for push notifications
