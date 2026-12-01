#!/usr/bin/env python3
"""Translation worksheets: one file per language and week, with the English text next to a field to fill in.

    python tools/i18n/worksheets.py make      # create missing worksheets (never overwrites a filled one)
    python tools/i18n/worksheets.py collect   # turn the filled worksheets into overlays, then validate

Worksheets live in content/curriculum/worksheets/<locale>/week_NN.json. In each file, every field has
"en" (the English, do not edit) and "translation" (fill this in). Lists keep their length: one translation
per English item, in the same order. Tummy-time exercises must keep the safety sentence shown in
"must_include_in_what_to_watch_for" word for word.

Translations already saved in content/curriculum/i18n are copied into the worksheets, so you can review
and correct them. `collect` only writes a week when every field is filled and the validator passes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from translate_curriculum import (  # noqa: E402
    EX_LISTS, EX_TEXT, LANGUAGES, WEEK_FIELDS, finalize, is_tummy, load_overlay, overlay_path, parts,
    safety, source_week, validate,
)

WORK = ROOT / "content" / "curriculum" / "worksheets"
SEED_WEEKS = range(0, 5)  # weeks 0-4 come from backend/app/seed_i18n, not from this work
DEFAULT_LOCALES = ["he", "ru", "es"]
HOW_TO = ("Fill every \"translation\" field. Keep list lengths and order. Keep numbers and durations. "
          "Keep the safety meaning exact. Then run: python tools/i18n/worksheets.py collect")


def sheet_path(locale: str, week: int) -> Path:
    return WORK / locale / f"week_{week:02d}.json"


def english_weeks() -> dict[int, dict]:
    out = {}
    for part in parts():
        for w in json.loads(part.read_text(encoding="utf-8"))["weeks"]:
            out[w["week_number"]] = source_week(w)
    return out


def pair(en, translation):
    return {"en": en, "translation": translation}


def build_sheet(locale: str, en: dict, saved: dict | None) -> dict:
    """A worksheet for one week. `saved` is an existing translation, copied in as a starting point."""
    saved = saved or {}
    by_id = {e["exercise_id"]: e for e in saved.get("exercises", [])}
    sheet = {
        "how_to": HOW_TO,
        "locale": locale,
        "language": LANGUAGES[locale],
        "week_number": en["week_number"],
        "week": {f: pair(en[f], saved.get(f, "")) for f in WEEK_FIELDS},
        "exercises": [],
    }
    for e in en["exercises"]:
        t = by_id.get(e["exercise_id"], {})
        item = {"exercise_id": e["exercise_id"]}
        for f in EX_TEXT:
            item[f] = pair(e[f], t.get(f, ""))
        for f in EX_LISTS:
            item[f] = pair(e[f], t.get(f, [""] * len(e[f])))
        if is_tummy(e):
            item["must_include_in_what_to_watch_for"] = safety(locale)
        sheet["exercises"].append(item)
    return sheet


def make(locales: list[str]) -> int:
    weeks = english_weeks()
    created = 0
    for locale in locales:
        for n, en in sorted(weeks.items()):
            if n in SEED_WEEKS or sheet_path(locale, n).exists():
                continue
            saved = None
            for part in parts():
                if any(w["week_number"] == n for w in json.loads(part.read_text(encoding="utf-8"))["weeks"]):
                    saved = next((t for t in load_overlay(locale, part)["weeks"] if t["week_number"] == n), None)
                    break
            path = sheet_path(locale, n)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(build_sheet(locale, en, saved), ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
            created += 1
    print(f"Created {created} worksheet(s) in {WORK.relative_to(ROOT)}.")
    return 0


def read_translation(sheet: dict, en: dict) -> tuple[dict, list[str]]:
    """The translated week from a filled worksheet, and the list of fields still empty."""
    missing: list[str] = []

    def take(value: str, where: str) -> str:
        if not str(value).strip():
            missing.append(where)
        return value

    tr = {"week_number": en["week_number"]}
    for f in WEEK_FIELDS:
        tr[f] = take(sheet["week"][f]["translation"], f)
    tr["exercises"] = []
    for e, item in zip(en["exercises"], sheet["exercises"]):
        if item["exercise_id"] != e["exercise_id"]:
            missing.append(f"exercise order ({item['exercise_id']})")
            continue
        t = {"exercise_id": e["exercise_id"]}
        for f in EX_TEXT:
            t[f] = take(item[f]["translation"], f"{e['exercise_id']}.{f}")
        for f in EX_LISTS:
            t[f] = item[f]["translation"]
            if any(not str(x).strip() for x in t[f]):
                missing.append(f"{e['exercise_id']}.{f}")
        tr["exercises"].append(t)
    return tr, missing


def collect(locales: list[str]) -> int:
    weeks = english_weeks()
    failed = 0
    for locale in locales:
        for n, en in sorted(weeks.items()):
            if n in SEED_WEEKS or not sheet_path(locale, n).exists():
                continue
            sheet = json.loads(sheet_path(locale, n).read_text(encoding="utf-8"))
            tr, missing = read_translation(sheet, en)
            if missing:
                failed += 1
                print(f"{locale} week {n}: not filled in: {', '.join(missing[:5])}"
                      + (" ..." if len(missing) > 5 else ""))
                continue
            tr = finalize(locale, en, tr)
            if errs := validate(locale, en, tr):
                failed += 1
                print("\n".join(errs))
                continue
            part = next(p for p in parts() if any(w["week_number"] == n for w in
                                                  json.loads(p.read_text(encoding="utf-8"))["weeks"]))
            ov = load_overlay(locale, part)
            ov["weeks"] = sorted([t for t in ov["weeks"] if t["week_number"] != n] + [tr],
                                 key=lambda t: t["week_number"])
            path = overlay_path(locale, part)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(ov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("All filled worksheets are written to the overlays and pass the validator."
          if not failed else f"{failed} worksheet(s) still need work.")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["make", "collect"])
    ap.add_argument("--locales", default=",".join(DEFAULT_LOCALES))
    a = ap.parse_args()
    locales = [l.strip() for l in a.locales.split(",") if l.strip()]
    if bad := [l for l in locales if l not in LANGUAGES]:
        sys.exit(f"Unknown locale(s): {bad}")
    return make(locales) if a.command == "make" else collect(locales)


if __name__ == "__main__":
    raise SystemExit(main())
