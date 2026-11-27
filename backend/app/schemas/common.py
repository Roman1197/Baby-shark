from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Domain = Literal["motor", "sensory", "language", "social"]
StepType = Literal["activity", "check_in", "milestone_focus"]
MilestoneStatusValue = Literal["not_yet", "in_progress", "achieved"]
SubscriptionStatusValue = Literal["none", "trial", "active", "expired", "cancelled"]
WeekNumber = Annotated[int, Field(ge=0, le=52)]
PreferredMinutes = Literal[5, 10, 15]
LocaleCode = Literal["en", "he", "ar", "ru", "es", "de", "fr", "it", "nl"]
# Looping illustration shown for an exercise in the app (kmp-app ui/animation/ExerciseAnimations.kt).
# Additive: clients fall back to a domain-based animation for unknown or missing keys.
AnimationKey = Literal[
    "cuddle", "face", "coo", "contrast", "tummy", "sound", "tracking", "legs", "mirror", "song", "touch", "smile"
]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorBody(BaseModel):
    detail: str
