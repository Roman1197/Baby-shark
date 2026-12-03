#!/usr/bin/env python3
"""Generate the KMP demo-mode content from the backend seed (single source of content).

    python tools/mock/gen_mock_content.py          # writes kmp-app/.../data/mock/MockContent.kt
    python tools/mock/gen_mock_content.py --check  # exit 1 if the Kotlin file is stale (CI)

Ids are assigned the same way a fresh `python seed.py` would: exercises 1..N in
declaration order, then steps in week order, then milestones 1..N.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.i18n.messages import MESSAGES  # noqa: E402
from app.seed_content import EXERCISES, MILESTONES, STAGE_BANDS, WEEKS, placeholder_title  # noqa: E402
from app.seed_i18n import (  # noqa: E402
    exercise_translations,
    milestone_translations,
    placeholder_step_translations,
    placeholder_week_translations,
    step_translations,
    week_translations,
)

OUT = ROOT / "kmp-app/shared/src/commonMain/kotlin/com/babyshark/app/data/mock/MockContent.kt"
OUT_MESSAGES = ROOT / "kmp-app/shared/src/commonMain/kotlin/com/babyshark/app/i18n/GeneratedMessages.kt"


def stage_index(n: int):
    return next((i for i, (lo, hi, _) in enumerate(STAGE_BANDS) if lo <= n <= hi), None)


def kmap(entries: dict[str, str]) -> str:
    """Kotlin mapOf("he" to X(...), ...)."""
    return "mapOf(" + ", ".join(f'{kstr(k)} to {v}' for k, v in entries.items()) + ")"
MAX_WEEK = 52


def kstr(s: str) -> str:
    return json.dumps(s, ensure_ascii=False).replace("$", "\\$")


def klist(items: list[str]) -> str:
    return "listOf(" + ", ".join(kstr(i) for i in items) + ")"


def exT(key: str) -> str:
    return kmap({loc: f"ExT({kstr(t['title'])}, {kstr(t['short_summary'])}, {klist(t['instructions_json'])}, "
                      f"{kstr(t['what_to_watch_for'])}, {klist(t['materials'])})"
                 for loc, t in exercise_translations(key).items()})


def textT(tr: dict) -> str:
    return kmap({loc: f"TextT({kstr(t['title'])}, {kstr(t.get('description', ''))})" for loc, t in tr.items()})


def weekT(tr: dict) -> str:
    return kmap({loc: f"WeekT({kstr(t['title'])}, {kstr(t.get('summary', ''))}, {kstr(t.get('parent_guidance', ''))}, "
                      f"{kstr(t.get('leap_or_stage_note', ''))})" for loc, t in tr.items()})


def msT(index: int) -> str:
    return kmap({loc: f"MsT({kstr(t['title'])}, {kstr(t['description'])}, {kstr(t['supportive_note'])})"
                 for loc, t in milestone_translations(index).items()})


# The curriculum's domain names -> the app's Domain values (same map as app.services.curriculum_import).
CURRICULUM_DOMAINS = {"motor": "motor", "sensory_vision": "sensory", "language_hearing": "language",
                      "social_emotional": "social"}


def curriculum_weeks() -> dict[int, dict]:
    """The 53 curriculum weeks from backend/curriculum_data, the same files the server imports."""
    weeks: dict[int, dict] = {}
    for path in sorted((ROOT / "backend" / "curriculum_data").glob("part*.json")):
        for w in json.loads(path.read_text(encoding="utf-8"))["weeks"]:
            weeks[w["week_number"]] = w
    return weeks


def curriculum_exT(by_locale: dict[str, dict]) -> str:
    return kmap({loc: f"ExT({kstr(x['title'])}, {kstr(x['short_summary'])}, {klist(x['instructions'])}, "
                      f"{kstr(x['watch_for'])}, {klist(x['materials'])})" for loc, x in by_locale.items()})


def curriculum_translations() -> dict[str, dict[int, dict]]:
    """{locale: {week_number: translated week}} from backend/curriculum_data/i18n (what the server applies)."""
    out: dict[str, dict[int, dict]] = {}
    root = ROOT / "backend" / "curriculum_data" / "i18n"
    for locale_dir in sorted(p for p in root.glob("*") if p.is_dir()):
        weeks: dict[int, dict] = {}
        for path in sorted(locale_dir.glob("part*.json")):
            for w in json.loads(path.read_text(encoding="utf-8"))["weeks"]:
                weeks[w["week_number"]] = w
        out[locale_dir.name] = weeks
    return out


def curriculum_exercise(ex: dict) -> dict:
    """Mirrors curriculum_import.exercise_fields, so the demo shows what the server shows."""
    purpose = ex.get("purpose_and_benefits", "").strip()
    return dict(
        title=ex["title"],
        short_summary=purpose if len(purpose) <= 300 else purpose[:299].rstrip() + "…",
        instructions=list(ex["step_by_step_instructions"]),
        watch_for=ex["what_to_watch_for"],
        minutes=ex["duration_minutes"],
        domain=CURRICULUM_DOMAINS[ex["domain"]],
        materials=list(ex.get("materials_needed", [])),
        animation=ex.get("app_animation_key"),
    )


def generate() -> str:
    ex_ids = {key: i for i, key in enumerate(EXERCISES, start=1)}
    curriculum = curriculum_weeks()
    # Curriculum exercises get ids after the seed's, one per title; the last week that uses a title wins,
    # as it does when the server imports the files.
    ex_title_ids = {e["title"]: ex_ids[key] for key, e in EXERCISES.items()}
    extra_ex: dict[str, dict] = {}
    for n in range(MAX_WEEK + 1):
        if n in WEEKS or n not in curriculum:
            continue
        for item in curriculum[n]["exercises"]:
            fields = curriculum_exercise(item)
            if fields["title"] not in ex_title_ids:
                ex_title_ids[fields["title"]] = len(EXERCISES) + len(extra_ex) + 1
            extra_ex[fields["title"]] = fields
    # Translations as the server applies them: the first week that uses an exercise sets its text per language.
    translations = curriculum_translations()
    ex_tr: dict[str, dict[str, dict]] = {}
    for locale, by_week in translations.items():
        for n, tw in sorted(by_week.items()):
            if n in WEEKS or n not in curriculum:
                continue
            for en_item, item in zip(curriculum[n]["exercises"], tw["exercises"]):
                ex_tr.setdefault(en_item["title"], {}).setdefault(locale, curriculum_exercise(
                    {**en_item, **item}))
    lines = [
        "// GENERATED by tools/mock/gen_mock_content.py from backend/app/seed_content.py. Don't edit by hand.",
        "package com.babyshark.app.data.mock",
        "",
        "import com.babyshark.app.data.dto.Domain",
        "import com.babyshark.app.data.dto.StepType",
        "",
        "internal object MockContent {",
        "    data class Ex(val id: Long, val title: String, val summary: String, val instructions: List<String>,",
        "                  val watchFor: String, val minutes: Int, val domain: Domain, val materials: List<String>, val free: Boolean,",
        "                  val animation: String?, val i18n: Map<String, ExT> = emptyMap())",
        "    data class ExT(val title: String, val summary: String, val instructions: List<String>, val watchFor: String, val materials: List<String>)",
        "    data class TextT(val title: String, val body: String)",
        "    data class Step(val id: Long, val order: Int, val type: StepType, val title: String, val description: String, val exerciseId: Long?,",
        "                    val i18n: Map<String, TextT> = emptyMap())",
        "    data class Week(val number: Int, val title: String, val summary: String, val guidance: String, val stageNote: String,",
        "                    val published: Boolean, val exerciseIds: List<Long>, val steps: List<Step>,",
        "                    val i18n: Map<String, WeekT> = emptyMap())",
        "    data class WeekT(val title: String, val summary: String, val guidance: String, val stageNote: String)",
        "    data class Ms(val id: Long, val title: String, val description: String, val domain: Domain,",
        "                  val start: Int, val end: Int, val note: String, val i18n: Map<String, MsT> = emptyMap())",
        "    data class MsT(val title: String, val description: String, val note: String)",
        "",
    ]
    ex_items: list[str] = []
    for key, e in EXERCISES.items():
        ex_items.append(
            f"        Ex({ex_ids[key]}, {kstr(e['title'])}, {kstr(e['short_summary'])}, {klist(e['instructions_json'])},\n"
            f"           {kstr(e['what_to_watch_for'])}, {e['duration_minutes']}, Domain.{e['domain'].upper()}, "
            f"{klist(e['materials'])}, {'true' if e.get('is_free_preview') else 'false'}, "
            f"{kstr(e['animation_key']) if e.get('animation_key') else 'null'},\n"
            f"           {exT(key)}),"
        )
    seed_titles = {e["title"] for e in EXERCISES.values()}
    for title, f in extra_ex.items():
        if title in seed_titles:
            continue
        ex_items.append(
            f"        Ex({ex_title_ids[title]}, {kstr(f['title'])}, {kstr(f['short_summary'])}, {klist(f['instructions'])},\n"
            f"           {kstr(f['watch_for'])}, {f['minutes']}, Domain.{f['domain'].upper()}, "
            f"{klist(f['materials'])}, false, {kstr(f['animation']) if f['animation'] else 'null'},\n"
            f"           {curriculum_exT(ex_tr.get(title, {}))}),"
        )
    week_items: list[str] = []

    step_id = 1
    for n in range(0, MAX_WEEK + 1):
        if n in WEEKS:
            w = WEEKS[n]
            steps = []
            for order, (stype, title, desc, ex_key) in enumerate(w["steps"], start=1):
                ex = str(ex_ids[ex_key]) if ex_key else "null"
                steps.append(f"Step({step_id}, {order}, StepType.{stype.upper()}, {kstr(title)}, {kstr(desc)}, {ex}, "
                             f"{textT(step_translations(n, order - 1))})")
                step_id += 1
            ex_list = ", ".join(str(ex_ids[k]) for k in w["exercises"])
            week_items.append(
                f"        Week({n}, {kstr(w['title'])}, {kstr(w['summary'])}, {kstr(w['parent_guidance'])},\n"
                f"             {kstr(w['leap_or_stage_note'])}, true, listOf({ex_list}),\n"
                f"             listOf({', '.join(steps)}),\n"
                f"             {weekT(week_translations(n))}),"
            )
        elif n in curriculum:
            w = curriculum[n]
            steps, ids = [], []
            week_tr = {loc: by_week[n] for loc, by_week in translations.items() if n in by_week}
            for order, item in enumerate(w["exercises"], start=1):
                f = curriculum_exercise(item)
                ex_id = ex_title_ids[f["title"]]
                ids.append(str(ex_id))
                step_tr = {loc: {"title": tw["exercises"][order - 1]["title"],
                                 "description": curriculum_exercise({**item, **tw["exercises"][order - 1]})["short_summary"]}
                           for loc, tw in week_tr.items() if order <= len(tw["exercises"])}
                steps.append(f"Step({step_id}, {order}, StepType.ACTIVITY, {kstr(f['title'])}, "
                             f"{kstr(f['short_summary'])}, {ex_id}, {textT(step_tr)})")
                step_id += 1
            steps.append(f"Step({step_id}, {len(ids) + 1}, StepType.CHECK_IN, \"Weekly check-in\", "
                         f"\"How did this week feel? Note one thing your baby enjoyed.\", null, "
                         f"{textT(placeholder_step_translations())})")
            step_id += 1
            wt = {loc: {"title": tw["week_title"], "summary": tw["developmental_stage_summary"],
                        "parent_guidance": tw["why_this_week_matters"]} for loc, tw in week_tr.items()}
            week_items.append(
                f"        Week({n}, {kstr(w['week_title'])}, {kstr(w['developmental_stage_summary'])}, "
                f"{kstr(w['why_this_week_matters'])},\n"
                f"             \"\", true, listOf({', '.join(ids)}),\n"
                f"             listOf({', '.join(steps)}),\n"
                f"             {weekT(wt)}),"
            )
        else:
            step = (f"Step({step_id}, 1, StepType.CHECK_IN, \"Weekly check-in\", "
                    f"\"How did this week feel? Note one thing your baby enjoyed.\", null, "
                    f"{textT(placeholder_step_translations())})")
            step_id += 1
            week_items.append(
                f"        Week({n}, {kstr(placeholder_title(n))}, \"Content for this week is being prepared by our specialists.\", "
                f"\"\", \"\", false, emptyList(), listOf({step}), {weekT(placeholder_week_translations(n, stage_index(n)))}),"
            )
    ms_items: list[str] = []
    for i, m in enumerate(MILESTONES, start=1):
        ms_items.append(
            f"        Ms({i}, {kstr(m['title'])}, {kstr(m['description'])}, Domain.{m['domain'].upper()}, "
            f"{m['typical_week_start']}, {m['typical_week_end']}, {kstr(m['supportive_note'])}, "
            f"{msT(i - 1)}),"
        )
    lines += chunked("exercises", "Ex", ex_items)
    lines += chunked("weeks", "Week", week_items)
    lines += chunked("milestones", "Ms", ms_items)
    lines += ["}", ""]
    return "\n".join(lines)


# The JVM caps one method at 64 KB of bytecode, so each list is built by several small functions
# instead of one big initializer.
CHUNK = 6


def chunked(name: str, type_name: str, items: list[str]) -> list[str]:
    parts = [items[i:i + CHUNK] for i in range(0, len(items), CHUNK)] or [[]]
    out = [f"    val {name}: List<{type_name}> = " + " + ".join(f"{name}{i}()" for i in range(len(parts))), ""]
    for i, part in enumerate(parts):
        out += [f"    private fun {name}{i}(): List<{type_name}> = listOf(", *part, "    )", ""]
    return out


def plural_forms(forms: dict[str, str]) -> str:
    args = ", ".join(f"{k} = {kstr(v)}" for k, v in forms.items())
    return f"PluralForms({args})"


def generate_messages() -> str:
    lines = [
        "// GENERATED by tools/mock/gen_mock_content.py from backend/app/i18n/messages.py. Don't edit by hand.",
        "package com.babyshark.app.i18n",
        "",
        "/** Server-side text in every language, shared by the UI (age labels) and the demo backend. */",
        "data class ServerMessage(",
        "    val disclaimer: String, val budget: Map<Int, String>, val weeks: PluralForms, val days: PluralForms,",
        "    val joiner: String, val adjustedBefore: String, val adjustedAfter: String, val weekTitle: String,",
        "    val weekUnavailable: String, val premiumRequired: String,",
        ")",
        "",
        "object GeneratedMessages {",
        "    val all: Map<String, ServerMessage> = mapOf(",
    ]
    for loc, m in MESSAGES.items():
        budget = ", ".join(f"{k} to {kstr(v)}" for k, v in m["budget"].items())
        lines.append(
            f"        {kstr(loc)} to ServerMessage(\n"
            f"            disclaimer = {kstr(m['disclaimer'])},\n"
            f"            budget = mapOf({budget}),\n"
            f"            weeks = {plural_forms(m['weeks'])},\n"
            f"            days = {plural_forms(m['days'])},\n"
            f"            joiner = {kstr(m['joiner'])},\n"
            f"            adjustedBefore = {kstr(m['adjusted_before'])},\n"
            f"            adjustedAfter = {kstr(m['adjusted_after'])},\n"
            f"            weekTitle = {kstr(m['week_title'])},\n"
            f"            weekUnavailable = {kstr(m['week_unavailable'])},\n"
            f"            premiumRequired = {kstr(m['premium_required'])},\n"
            f"        ),"
        )
    lines += [
        "    )",
        "",
        "    fun forLanguage(code: String): ServerMessage = all[code] ?: all.getValue(\"en\")",
        "}",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    outputs = {OUT: generate(), OUT_MESSAGES: generate_messages()}
    if args.check:
        stale = [p for p, c in outputs.items() if not p.exists() or p.read_text() != c]
        for p in stale:
            print(f"{p.relative_to(ROOT)} is stale. Run python tools/mock/gen_mock_content.py", file=sys.stderr)
        if stale:
            return 1
        print("Generated Kotlin (mock content + messages) is in sync with the backend.")
        return 0
    for p, c in outputs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(c)
        print(f"Wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
