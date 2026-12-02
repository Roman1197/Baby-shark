"""Imports the 52-week curriculum (backend/curriculum_data/part*.json) into the database.

Rules:
* Weeks the seed owns (0–4, app.seed_content.WEEKS) are never touched.
* A week is imported only while it is still a placeholder (no exercises yet). Once imported or edited in the
  admin portal, it is left alone, so a redeploy never overwrites admin work.
* Exercises are matched by title, which is unique across the curriculum.
* Imported weeks lose their placeholder translations, so every language falls back to the English text until
  apply_translations adds curriculum_data/i18n. The weekly check-in step keeps its translations.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DevelopmentWeek, Exercise, WeekExercise, WeekStep
from app.seed_content import WEEKS, placeholder_title
from app.seed_i18n import placeholder_step_translations
from app.services import content_cache

DATA_DIR = Path(__file__).resolve().parents[2] / "curriculum_data"

# The curriculum's domain names -> the database's domain values (models.DOMAIN_VALUES).
DOMAIN_MAP = {
    "motor": "motor",
    "sensory_vision": "sensory",
    "language_hearing": "language",
    "social_emotional": "social",
}


def load_curriculum(data_dir: Path = DATA_DIR) -> list[dict[str, Any]]:
    weeks: list[dict[str, Any]] = []
    for path in sorted(data_dir.glob("part*.json")):
        weeks.extend(json.loads(path.read_text(encoding="utf-8"))["weeks"])
    numbers = [w["week_number"] for w in weeks]
    if numbers != list(range(len(numbers))):
        raise ValueError("curriculum weeks must be numbered 0..n without gaps")
    return weeks


def week_fields(week: dict[str, Any]) -> dict[str, str]:
    return dict(
        title=week["week_title"],
        summary=week["developmental_stage_summary"],
        parent_guidance=week["why_this_week_matters"],
        leap_or_stage_note="",
    )


def exercise_fields(ex: dict[str, Any]) -> dict[str, Any]:
    purpose = ex.get("purpose_and_benefits", "").strip()
    summary = purpose if len(purpose) <= 300 else purpose[:299].rstrip() + "…"
    return dict(
        title=ex["title"],
        short_summary=summary,
        instructions_json=list(ex["step_by_step_instructions"]),
        what_to_watch_for=ex["what_to_watch_for"],
        duration_minutes=ex["duration_minutes"],
        domain=DOMAIN_MAP[ex["domain"]],
        materials=list(ex.get("materials_needed", [])),
        animation_key=ex.get("app_animation_key"),
    )


async def import_curriculum(session: AsyncSession, *, publish: bool = False,
                            weeks: list[dict[str, Any]] | None = None) -> dict[str, int]:
    """Fill placeholder weeks from the curriculum files. Returns how many weeks were imported, kept or skipped."""
    weeks = load_curriculum() if weeks is None else weeks
    counts = {"imported": 0, "kept": 0, "seed_owned": 0}
    exercises = {e.title: e for e in (await session.scalars(select(Exercise))).all()}

    for data in weeks:
        n = data["week_number"]
        if n in WEEKS:
            counts["seed_owned"] += 1
            continue
        week = await session.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == n))
        if week is None:
            week = DevelopmentWeek(week_number=n)
            session.add(week)
            await session.flush()
        else:
            has_exercises = await session.scalar(
                select(func.count()).select_from(WeekExercise).where(WeekExercise.week_id == week.id))
            if has_exercises or week.title != placeholder_title(n):
                counts["kept"] += 1
                continue

        for key, value in week_fields(data).items():
            setattr(week, key, value)
        week.translations = {}
        week.is_published = publish
        await session.execute(delete(WeekStep).where(WeekStep.week_id == week.id))
        await session.execute(delete(WeekExercise).where(WeekExercise.week_id == week.id))
        await session.flush()

        for order, item in enumerate(data["exercises"], start=1):
            fields = exercise_fields(item)
            ex = exercises.get(fields["title"])
            if ex is None:
                ex = Exercise(**fields)
                session.add(ex)
                await session.flush()
                exercises[fields["title"]] = ex
            else:
                for key, value in fields.items():
                    setattr(ex, key, value)
            session.add(WeekExercise(week_id=week.id, exercise_id=ex.id, sort_order=order - 1))
            session.add(WeekStep(week_id=week.id, step_order=order, title=ex.title,
                                 description=fields["short_summary"], step_type="activity", exercise_id=ex.id))
        session.add(WeekStep(week_id=week.id, step_order=len(data["exercises"]) + 1, title="Weekly check-in",
                             description="How did this week feel? Note one thing your baby enjoyed.",
                             step_type="check_in", translations=placeholder_step_translations()))
        counts["imported"] += 1

    await session.flush()
    content_cache.invalidate()
    return counts


I18N_DIR = DATA_DIR / "i18n"


def trim_summary(purpose: str) -> str:
    """The exercise summary the importer stores (same rule as exercise_fields)."""
    purpose = purpose.strip()
    return purpose if len(purpose) <= 300 else purpose[:299].rstrip() + "…"


def load_translations(i18n_dir: Path = I18N_DIR) -> dict[str, dict[int, dict[str, Any]]]:
    """{locale: {week_number: translated week}}, read from curriculum_data/i18n/<locale>/part*.json."""
    out: dict[str, dict[int, dict[str, Any]]] = {}
    if not i18n_dir.is_dir():
        return out
    for locale_dir in sorted(p for p in i18n_dir.iterdir() if p.is_dir()):
        weeks: dict[int, dict[str, Any]] = {}
        for path in sorted(locale_dir.glob("part*.json")):
            for w in json.loads(path.read_text(encoding="utf-8"))["weeks"]:
                weeks[w["week_number"]] = w
        out[locale_dir.name] = weeks
    return out


async def apply_translations(session: AsyncSession, *,
                            translations: dict[str, dict[int, dict[str, Any]]] | None = None) -> dict[str, int]:
    """Add translated text to imported weeks, their exercises and steps.

    A language that is already stored for a week, exercise or step is left alone, so admin edits win.
    Weeks that are not imported yet are skipped; run the import first.
    """
    translations = load_translations() if translations is None else translations
    english = {w["week_number"]: w for w in load_curriculum()}
    exercises = {e.title: e for e in (await session.scalars(select(Exercise))).all()}
    counts = {"weeks": 0}

    for locale, by_week in translations.items():
        for n, tr in sorted(by_week.items()):
            if n in WEEKS or n not in english:
                continue
            week = await session.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == n))
            if week is None:
                continue
            has_exercises = await session.scalar(
                select(func.count()).select_from(WeekExercise).where(WeekExercise.week_id == week.id))
            if not has_exercises:
                continue

            if locale not in (week.translations or {}):
                week.translations = {**(week.translations or {}), locale: dict(
                    title=tr["week_title"], summary=tr["developmental_stage_summary"],
                    parent_guidance=tr["why_this_week_matters"], leap_or_stage_note="")}
            for en_item, t in zip(english[n]["exercises"], tr["exercises"]):
                ex = exercises.get(en_item["title"])
                if ex is not None and locale not in (ex.translations or {}):
                    ex.translations = {**(ex.translations or {}), locale: dict(
                        title=t["title"], short_summary=trim_summary(t["purpose_and_benefits"]),
                        instructions_json=list(t["step_by_step_instructions"]),
                        what_to_watch_for=t["what_to_watch_for"], materials=list(t["materials_needed"]))}
            steps = (await session.scalars(select(WeekStep).where(WeekStep.week_id == week.id))).all()
            for step in steps:
                if step.step_type == "activity" and 1 <= step.step_order <= len(tr["exercises"]):
                    t = tr["exercises"][step.step_order - 1]
                    if locale not in (step.translations or {}):
                        step.translations = {**(step.translations or {}), locale: dict(
                            title=t["title"], description=trim_summary(t["purpose_and_benefits"]))}
            counts["weeks"] += 1

    # The weekly check-in step has the same text every week, already translated for every language.
    # Weeks imported before it was set at import time get it here.
    check_in = placeholder_step_translations()
    imported = select(WeekExercise.week_id).distinct()
    for step in (await session.scalars(
        select(WeekStep).join(DevelopmentWeek, DevelopmentWeek.id == WeekStep.week_id).where(
            WeekStep.step_type == "check_in", WeekStep.week_id.in_(imported),
            DevelopmentWeek.week_number.not_in(list(WEEKS)))
    )).all():
        current = step.translations or {}
        missing = {loc: text for loc, text in check_in.items() if loc not in current}
        if missing:
            step.translations = {**current, **missing}

    await session.flush()
    content_cache.invalidate()
    return counts
