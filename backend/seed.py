"""Idempotent seed. Safe to run repeatedly.

    python seed.py            # content + dev admin + demo parent
    python seed.py --no-demo  # content + admin only
    python seed.py --publish-curriculum  # also publish weeks imported from curriculum_data

* Weeks 0–4: published, with step-by-step paths, assigned exercises and milestones.
* Weeks 5–52: draft placeholders (stage title + one check-in step) so the whole
  roadmap can be navigated in the admin portal and shows as 'coming soon' in the app.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date, timedelta

from sqlalchemy import delete, select

from app.config import get_settings
from app.db import SessionLocal
from app.domain.age import MAX_WEEK
from app.models import Baby, DevelopmentWeek, Exercise, Milestone, User, WeekExercise, WeekStep
from app.security import hash_password
from app.services import content_cache
from app.seed_content import EXERCISES, MILESTONES, STAGE_BANDS, WEEKS, placeholder_title
from app.services.curriculum_import import apply_translations, import_curriculum
from app.seed_i18n import (
    exercise_translations,
    milestone_translations,
    placeholder_step_translations,
    placeholder_week_translations,
    step_translations,
    week_translations,
)


def _stage_index(n: int) -> int | None:
    return next((i for i, (lo, hi, _) in enumerate(STAGE_BANDS) if lo <= n <= hi), None)


async def _upsert_exercises(session) -> dict[str, int]:
    ids: dict[str, int] = {}
    for key, data in EXERCISES.items():
        ex = await session.scalar(select(Exercise).where(Exercise.title == data["title"]))
        if ex is None:
            ex = Exercise(**data)
            session.add(ex)
        else:
            for k, v in data.items():
                setattr(ex, k, v)
        ex.translations = exercise_translations(key)
        await session.flush()
        ids[key] = ex.id
    return ids


async def _upsert_week(session, n: int, data: dict, published: bool) -> DevelopmentWeek:
    week = await session.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == n))
    if week is None:
        week = DevelopmentWeek(week_number=n)
        session.add(week)
    for k in ("title", "summary", "parent_guidance", "leap_or_stage_note"):
        setattr(week, k, data[k])
    week.is_published = published
    await session.flush()
    return week


async def seed_content(session) -> None:
    ex_ids = await _upsert_exercises(session)

    for n in range(0, MAX_WEEK + 1):
        if n in WEEKS:
            data = WEEKS[n]
            week = await _upsert_week(session, n, data, published=True)
            week.translations = week_translations(n)
            # Seeded weeks own their steps and assignments, so rebuild them.
            await session.execute(delete(WeekStep).where(WeekStep.week_id == week.id))
            await session.execute(delete(WeekExercise).where(WeekExercise.week_id == week.id))
            await session.flush()
            for order, (stype, title, desc, ex_key) in enumerate(data["steps"], start=1):
                session.add(WeekStep(week_id=week.id, step_order=order, title=title, description=desc,
                                     step_type=stype, exercise_id=ex_ids[ex_key] if ex_key else None,
                                     translations=step_translations(n, order - 1)))
            for order, ex_key in enumerate(data["exercises"]):
                session.add(WeekExercise(week_id=week.id, exercise_id=ex_ids[ex_key], sort_order=order))
        else:
            existing = await session.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == n))
            if existing is not None:
                if not existing.translations:  # fill translations only; never overwrite an admin's edits
                    existing.translations = placeholder_week_translations(n, _stage_index(n))
                continue
            week = await _upsert_week(session, n, dict(
                title=placeholder_title(n),
                summary="Content for this week is being prepared by our specialists.",
                parent_guidance="",
                leap_or_stage_note="",
            ), published=False)
            week.translations = placeholder_week_translations(n, _stage_index(n))
            session.add(WeekStep(week_id=week.id, step_order=1, title="Weekly check-in",
                                 description="How did this week feel? Note one thing your baby enjoyed.",
                                 step_type="check_in", translations=placeholder_step_translations()))

    for i, m in enumerate(MILESTONES):
        row = await session.scalar(select(Milestone).where(Milestone.title == m["title"]))
        if row is None:
            row = Milestone(**m)
            session.add(row)
        else:
            for k, v in m.items():
                setattr(row, k, v)
        row.translations = milestone_translations(i)
    content_cache.invalidate()  # same-process readers (tests) must not keep the old snapshot


async def seed_users(session, demo: bool) -> None:
    s = get_settings()
    admin = await session.scalar(select(User).where(User.email == s.seed_admin_email))
    if admin is None:
        session.add(User(email=s.seed_admin_email, password_hash=hash_password(s.seed_admin_password), role="admin"))

    if demo:
        email = "parent@example.com"
        parent = await session.scalar(select(User).where(User.email == email))
        if parent is None:
            parent = User(email=email, password_hash=hash_password("parent12345"), role="parent")
            session.add(parent)
            await session.flush()
            # Born 17 days ago, so the baby is in Week 2 and sees seeded content immediately.
            session.add(Baby(user_id=parent.id, name="Noa", birth_date=date.today() - timedelta(days=17),
                             preferred_minutes=10, primary_goal="daily_play"))


async def main(demo: bool, publish_curriculum: bool = False, translate_curriculum: bool = False) -> None:
    async with SessionLocal() as session:
        await seed_content(session)
        counts = await import_curriculum(session, publish=publish_curriculum)
        tr_counts = await apply_translations(session) if translate_curriculum else None
        await seed_users(session, demo)
        await session.commit()
    print(f"Seeded weeks 0–{MAX_WEEK} ({len(WEEKS)} rich), {len(EXERCISES)} exercises, {len(MILESTONES)} milestones.")
    print(f"Curriculum: {counts['imported']} weeks imported (published: {publish_curriculum}), "
          f"{counts['kept']} kept as they are, {counts['seed_owned']} owned by the seed.")
    if tr_counts is not None:
        print(f"Curriculum translations: {tr_counts['weeks']} week-language sets added.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--no-demo", action="store_true")
    p.add_argument("--publish-curriculum", action="store_true",
                   help="publish the placeholder weeks imported from curriculum_data (only weeks not yet imported)")
    p.add_argument("--translate-curriculum", action="store_true",
                   help="add the translations in curriculum_data/i18n to imported weeks (languages already set are kept)")
    args = p.parse_args()
    asyncio.run(main(demo=not args.no_demo, publish_curriculum=args.publish_curriculum,
                     translate_curriculum=args.translate_curriculum))
