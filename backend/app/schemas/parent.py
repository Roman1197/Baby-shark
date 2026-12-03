"""Response contracts for the parent 0–12 month flow (mobile app)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.baby import BabyAge
from app.schemas.common import AnimationKey, Domain, MilestoneStatusValue, StepType

# open: shown in full. ad: one rewarded ad opens it, each time. paid: the full plan only.
Unlock = Literal["open", "ad", "paid"]

MEDICAL_DISCLAIMER = (
    "These activities support everyday play and development. They don't replace advice from your "
    "pediatrician. If something about your baby worries you, please check in with them."
)


class ExerciseCard(BaseModel):
    id: int
    title: str
    short_summary: str
    duration_minutes: int
    domain: Domain
    is_free_preview: bool
    locked: bool
    completed: bool
    # Detail fields are null when locked.
    instructions: list[str] | None
    what_to_watch_for: str | None
    materials: list[str] | None
    media_url: str | None
    animation_key: AnimationKey | None = None  # not premium content, so it's sent even when locked
    # How a locked card opens: "ad" (watch an ad, then POST .../exercises/{id}/ad-unlock) or "paid" (full plan).
    unlock: Unlock = "open"


class TodayResponse(BaseModel):
    baby_id: int
    baby_name: str
    age: BabyAge
    week_number: int
    week_title: str | None
    leap_or_stage_note: str | None
    week_published: bool
    budget_label: str
    exercises: list[ExerciseCard]
    has_premium: bool
    medical_disclaimer: str = MEDICAL_DISCLAIMER
    # The current week isn't open to this parent: no activities are sent.
    week_locked: bool = False
    week_unlock: Unlock = "open"  # "ad": POST .../weeks/{n}/ad-unlock after an ad; "paid": full plan only
    week_unlock_ads: int = 0  # how many ads in a row open the week ("ad" only): 1 in weeks 11–25, 2 in weeks 26–52


class StepProgress(BaseModel):
    id: int
    step_order: int
    title: str
    description: str
    step_type: StepType
    exercise_id: int | None
    done: bool


class MilestoneItem(BaseModel):
    id: int
    title: str
    description: str
    domain: Domain
    typical_week_start: int
    typical_week_end: int
    supportive_note: str
    status: MilestoneStatusValue
    related_weeks: list[int]


class WeekSummary(BaseModel):
    week_number: int
    title: str
    status: Literal["past", "current", "upcoming"]
    is_published: bool
    steps_done: int
    steps_total: int
    exercises_done: int
    exercises_total: int
    locked: bool = False  # opening it shows only the title and summary
    unlock: Unlock = "open"
    unlock_ads: int = 0  # ads in a row that open it ("ad" only)


class RoadmapResponse(BaseModel):
    baby_id: int
    active_week: int
    weeks: list[WeekSummary]
    weeks_with_activity: int
    total_exercises_completed: int
    domain_breakdown: dict[str, int]
    milestones: list[MilestoneItem]


class WeekDetailResponse(BaseModel):
    week_number: int
    title: str
    summary: str
    parent_guidance: str
    leap_or_stage_note: str
    is_published: bool
    status: Literal["past", "current", "upcoming"]
    steps: list[StepProgress]
    exercises: list[ExerciseCard]
    milestones: list[MilestoneItem]
    steps_done: int
    steps_total: int
    exercises_done: int
    exercises_total: int
    medical_disclaimer: str = MEDICAL_DISCLAIMER
    # Not open to this parent: guidance, steps and activities are left out (empty), the totals still count them.
    locked: bool = False
    unlock: Unlock = "open"  # "ad": POST .../weeks/{n}/ad-unlock after an ad opens it; "paid": full plan only
    unlock_ads: int = 0  # ads in a row that open it ("ad" only): 1 in weeks 11–25, 2 in weeks 26–52


class CompletionOut(BaseModel):
    exercise_id: int
    week_number: int
    completed: bool
    completed_at: datetime | None


class StepCompletionOut(BaseModel):
    step_id: int
    done: bool


class MilestoneStatusUpdate(BaseModel):
    status: MilestoneStatusValue


class MilestoneStatusOut(BaseModel):
    milestone_id: int
    status: MilestoneStatusValue
    updated_at: datetime | None
