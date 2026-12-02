"""The 52-week curriculum files: shape, database limits and the import rules. The database test needs
PostgreSQL (BS_TEST_DATABASE_URL), like the other API tests."""

import asyncio
import os

import pytest

from app.domain.age import MAX_WEEK

TEST_DB = os.environ.get("BS_TEST_DATABASE_URL")


def _importer():
    # Imported inside the tests: app.db builds its engine on import, and the database tests must set the URL first.
    from app.services import curriculum_import

    return curriculum_import


def load_curriculum():
    return _importer().load_curriculum()


def exercise_fields(ex):
    return _importer().exercise_fields(ex)


def week_fields(w):
    return _importer().week_fields(w)


def test_curriculum_has_weeks_0_to_52_with_2_or_3_exercises_each():
    weeks = load_curriculum()
    assert [w["week_number"] for w in weeks] == list(range(MAX_WEEK + 1))
    for w in weeks:
        assert 2 <= len(w["exercises"]) <= 3, w["week_number"]


def test_every_field_fits_the_database_columns():
    for w in load_curriculum():
        assert len(week_fields(w)["title"]) <= 160, w["week_number"]
        for ex in w["exercises"]:
            f = exercise_fields(ex)
            assert len(f["title"]) <= 160, f["title"]
            assert len(f["short_summary"]) <= 300, f["title"]
            assert f["animation_key"] is None or len(f["animation_key"]) <= 32
            assert f["domain"] in ("motor", "sensory", "language", "social")
            assert 1 <= f["duration_minutes"] <= 15


def test_domain_names_are_mapped_to_the_database_values():
    DOMAIN_MAP = _importer().DOMAIN_MAP
    assert DOMAIN_MAP == {"motor": "motor", "sensory_vision": "sensory",
                          "language_hearing": "language", "social_emotional": "social"}


def test_seed_owned_weeks_are_not_in_the_files_to_import():
    from app.seed_content import WEEKS

    assert set(range(5)) <= set(WEEKS)  # the seed owns weeks 0..4
    assert all(w["week_number"] in WEEKS or w["week_number"] >= 5 for w in load_curriculum())


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_import_fills_placeholders_once_and_keeps_admin_edits():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    from sqlalchemy import select

    from app.db import Base, SessionLocal, engine
    from app.models import DevelopmentWeek
    from app.services.curriculum_import import import_curriculum
    from seed import seed_content

    async def scenario():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as s:
            await seed_content(s)
            await s.commit()
        async with SessionLocal() as s:
            first = await import_curriculum(s, publish=True)
            await s.commit()
        async with SessionLocal() as s:
            week = await s.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == 6))
            week.title = "Week 6: Edited by an admin"
            await s.commit()
        async with SessionLocal() as s:
            second = await import_curriculum(s, publish=True)
            await s.commit()
        async with SessionLocal() as s:
            week6 = await s.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == 6))
            week5 = await s.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == 5))
            published = week5.is_published
        await engine.dispose()
        return first, second, week6.title, published

    first, second, edited_title, published = asyncio.new_event_loop().run_until_complete(scenario())
    assert first["imported"] == 48  # weeks 5..52
    assert first["seed_owned"] == 5  # weeks 0..4
    assert second["imported"] == 0  # nothing is imported twice
    assert edited_title == "Week 6: Edited by an admin"  # admin edits survive a re-import
    assert published


@pytest.mark.skipif(not TEST_DB, reason="BS_TEST_DATABASE_URL not set")
def test_translations_fill_missing_languages_and_keep_admin_text():
    os.environ["BS_DATABASE_URL"] = TEST_DB  # type: ignore[assignment]
    from sqlalchemy import select

    from app.db import Base, SessionLocal, engine
    from app.models import DevelopmentWeek, WeekStep
    from app.services.curriculum_import import apply_translations, import_curriculum
    from seed import seed_content

    async def scenario():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as s:
            await seed_content(s)
            await import_curriculum(s, publish=True)
            await s.commit()
        async with SessionLocal() as s:
            week7 = await s.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == 7))
            week7.translations = {"ru": {"title": "Правка администратора"}}
            await s.commit()
        async with SessionLocal() as s:
            await apply_translations(s)
            await s.commit()
        async with SessionLocal() as s:
            week5 = await s.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == 5))
            week7 = await s.scalar(select(DevelopmentWeek).where(DevelopmentWeek.week_number == 7))
            check_in = await s.scalar(select(WeekStep).where(WeekStep.week_id == week5.id,
                                                            WeekStep.step_type == "check_in"))
            result = week5.translations, week7.translations, check_in.translations
        await engine.dispose()
        return result

    week5, week7, check_in = asyncio.new_event_loop().run_until_complete(scenario())
    assert week5["ru"]["title"]  # added from curriculum_data/i18n/ru
    assert week7["ru"] == {"title": "Правка администратора"}  # an admin's text is never replaced
    assert {"he", "ru", "es"} <= set(check_in)  # the check-in step speaks every language
