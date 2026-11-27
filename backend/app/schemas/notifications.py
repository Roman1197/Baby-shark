"""Push notification contracts: device registration, preferences and the admin test send."""

from __future__ import annotations

from datetime import datetime, time
from typing import Any, Literal

from pydantic import BaseModel, Field, field_serializer, field_validator, model_validator

from app.domain.notifications import ROUTE_WEEK_DETAIL, is_valid_timezone
from app.schemas.common import ApiModel, LocaleCode

PushPlatform = Literal["android", "ios"]
DeepLinkRoute = Literal["today", "roadmap", "week_detail"]
DeliveryStatus = Literal["pending", "sent", "failed", "skipped_quiet_hours", "skipped_disabled"]


class PushDeviceRegister(BaseModel):
    platform: PushPlatform
    fcm_token: str = Field(min_length=10, max_length=512)
    device_id: str | None = Field(default=None, max_length=128)  # stable per install; replaces older tokens
    locale: LocaleCode = "en"  # language of the notification text


class PushDeviceUnregister(BaseModel):
    fcm_token: str = Field(min_length=10, max_length=512)


class PushDeviceOut(ApiModel):
    id: int
    platform: PushPlatform
    device_id: str | None
    is_active: bool
    last_seen_at: datetime


def _hhmm(t: time) -> str:
    return t.strftime("%H:%M")


class NotificationPreferencesOut(ApiModel):
    weekly_stage_enabled: bool
    daily_exercises_enabled: bool
    quiet_hours_start: time  # "HH:MM", in `timezone`
    quiet_hours_end: time
    timezone: str  # IANA name, e.g. "Asia/Jerusalem"

    @field_serializer("quiet_hours_start", "quiet_hours_end")
    def _ser_time(self, t: time) -> str:
        return _hhmm(t)


class NotificationPreferencesUpdate(BaseModel):
    """Partial update; omitted fields keep their value. Set quiet start == end to turn quiet hours off."""

    weekly_stage_enabled: bool | None = None
    daily_exercises_enabled: bool | None = None
    quiet_hours_start: time | None = None  # accepts "HH:MM" or "HH:MM:SS"
    quiet_hours_end: time | None = None
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str | None) -> str | None:
        if v is not None and not is_valid_timezone(v):
            raise ValueError("unknown time zone (use an IANA name such as 'Europe/Berlin')")
        return v

    @field_validator("quiet_hours_start", "quiet_hours_end")
    @classmethod
    def _minutes(cls, v: time | None) -> time | None:
        return v.replace(second=0, microsecond=0, tzinfo=None) if v else v


class AdminTestSendRequest(BaseModel):
    """Send one notification right away, to test FCM setup and deep links on a real device."""

    user_id: int | None = None  # default: the admin making the call
    title: str = Field(default="Baby Shark test notification", min_length=1, max_length=120)
    body: str = Field(default="Tap to check the deep link opens the right screen.", min_length=1, max_length=400)
    route: DeepLinkRoute = "today"
    baby_id: int | None = None
    week_number: int | None = Field(default=None, ge=0, le=52)
    respect_preferences: bool = False  # True: apply the user's preferences and quiet hours like the worker

    @model_validator(mode="after")
    def _week_detail(self) -> "AdminTestSendRequest":
        if self.route == ROUTE_WEEK_DETAIL and (self.baby_id is None or self.week_number is None):
            raise ValueError("route week_detail needs baby_id and week_number")
        return self


class NotificationDeliveryOut(ApiModel):
    id: int
    dedup_key: str
    event_type: str
    user_id: int
    baby_id: int | None
    status: DeliveryStatus
    fcm_message_id: str | None
    error_code: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    sent_at: datetime | None


class AdminTestSendOut(BaseModel):
    delivery: NotificationDeliveryOut
    tokens_attempted: int
    tokens_deactivated: int
