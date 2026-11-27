"""Translations of the seed content (app/seed_content.py) into every supported non-English locale.

Each locale module defines the same structures, in the same order as the English seed:
  SAFETY      – the tummy-time safety sentence (appended to what_to_watch_for, as in English)
  SUPPORTIVE  – milestone supportive note
  EXERCISES   – {key: (title, short_summary, [steps…], what_to_watch_for, [materials…])}
  WEEKS       – {n: (title, summary, parent_guidance, stage_note, [(step_title, step_description), …])}
  MILESTONES  – [(title, description), …] in English order
  STAGES      – 7 stage-band titles in English order
  PLACEHOLDER – (title_template with {n} and {stage}, summary, checkin_title, checkin_description)

tests/test_seed_i18n.py checks that every locale is complete and structurally matches English.
"""

from __future__ import annotations

import importlib
from types import ModuleType

from app.i18n import DEFAULT, SUPPORTED

TUMMY_KEYS = {"chest_tummy", "floor_tummy", "face_to_face_tummy"}  # English appends SAFETY_AWAKE to these

LOCALES: dict[str, ModuleType] = {
    code: importlib.import_module(f"app.seed_i18n.{code}") for code in SUPPORTED if code != DEFAULT
}


def exercise_translations(key: str) -> dict[str, dict]:
    out = {}
    for loc, m in LOCALES.items():
        title, summary, steps, watch, materials = m.EXERCISES[key]
        if key in TUMMY_KEYS:
            watch = f"{watch} {m.SAFETY}"
        out[loc] = {"title": title, "short_summary": summary, "instructions_json": steps,
                    "what_to_watch_for": watch, "materials": materials}
    return out


def week_translations(n: int) -> dict[str, dict]:
    out = {}
    for loc, m in LOCALES.items():
        title, summary, guidance, note, _ = m.WEEKS[n]
        out[loc] = {"title": title, "summary": summary, "parent_guidance": guidance, "leap_or_stage_note": note}
    return out


def step_translations(n: int, index: int) -> dict[str, dict]:
    return {loc: dict(zip(("title", "description"), m.WEEKS[n][4][index])) for loc, m in LOCALES.items()}


def milestone_translations(index: int) -> dict[str, dict]:
    out = {}
    for loc, m in LOCALES.items():
        title, desc = m.MILESTONES[index]
        out[loc] = {"title": title, "description": desc, "supportive_note": m.SUPPORTIVE}
    return out


def placeholder_week_translations(n: int, stage_index: int | None) -> dict[str, dict]:
    out = {}
    for loc, m in LOCALES.items():
        template, summary, _, _ = m.PLACEHOLDER
        title = template.format(n=n, stage=m.STAGES[stage_index]) if stage_index is not None else f"{n}"
        out[loc] = {"title": title, "summary": summary}
    return out


def placeholder_step_translations() -> dict[str, dict]:
    return {loc: {"title": m.PLACEHOLDER[2], "description": m.PLACEHOLDER[3]} for loc, m in LOCALES.items()}
