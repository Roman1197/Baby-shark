#!/usr/bin/env python3
"""Assemble and validate the 52-week curriculum JSON (one file per part).

    python content/curriculum/build.py            # build every part that has source modules
    python content/curriculum/build.py --check    # validate and verify committed JSON is up to date (CI)
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PARTS = {
    1: {"weeks": range(0, 13), "modules": ["weeks_00_04", "weeks_05_08", "weeks_09_12"]},
    2: {"weeks": range(13, 26), "modules": ["weeks_13_16", "weeks_17_20", "weeks_21_25"]},
    3: {"weeks": range(26, 39), "modules": ["weeks_26_29", "weeks_30_34", "weeks_35_38"]},
    4: {"weeks": range(39, 53), "modules": ["weeks_39_42", "weeks_43_47", "weeks_48_52"]},
}

DOMAINS = {"motor", "sensory_vision", "language_hearing", "social_emotional"}
ANIMATION_KEYS = {"cuddle", "face", "coo", "contrast", "tummy", "sound", "tracking", "legs", "mirror", "song", "touch", "smile"}
KEYFRAME_TIMES = ["0–3s", "3–7s", "7–12s", "12–15s"]

METADATA = {
    "curriculum": "Baby Shark first-year development path",
    "schema_version": "1.0",
    "age_scope": "Infants, Week 0 to Week 52 after birth",
    "safety_reminder": (
        "These activities are educational play guidance for healthy infants. They do not replace advice from your "
        "pediatrician or another qualified health professional. Always supervise your baby, follow their cues and stop when "
        "they're tired or upset. Do tummy time only while your baby is awake and watched, and always put your baby to sleep "
        "on their back. If you have any concerns about your baby's development, health or movement, contact your pediatrician."
    ),
    "premature_note": (
        "For babies born before 37 weeks, use adjusted (corrected) age to choose the week. The app calculates this automatically."
    ),
    "domain_mapping": {
        "motor": "motor",
        "sensory_vision": "sensory (vision, touch and other senses)",
        "language_hearing": "language",
        "social_emotional": "social",
    },
    "fields_note": (
        "app_animation_key is an extra field. It maps each exercise to the app's built-in looping animation "
        "(exercises.animation_key), so content can ship before custom Lottie or Rive animations exist."
    ),
}


def validate(weeks: list[dict], expected: range) -> list[str]:
    errs: list[str] = []
    nums = [w["week_number"] for w in weeks]
    if nums != list(expected):
        errs.append(f"weeks must be exactly {list(expected)}, got {nums}")
    ids: set[str] = set()
    for w in weeks:
        n = w["week_number"]
        for k in ("week_title", "developmental_stage_summary", "why_this_week_matters"):
            if not w.get(k, "").strip():
                errs.append(f"week {n}: empty {k}")
        if not w["week_title"].startswith(f"Week {n}:"):
            errs.append(f"week {n}: title must start with 'Week {n}:'")
        exs = w["exercises"]
        if not 2 <= len(exs) <= 3:
            errs.append(f"week {n}: needs 2–3 exercises, has {len(exs)}")
        for i, e in enumerate(exs, start=1):
            eid = e["exercise_id"]
            where = f"week {n} / {eid}"
            if not re.fullmatch(rf"w{n:02d}_[a-z0-9_]+", eid):
                errs.append(f"{where}: id must look like w{n:02d}_slug")
            if eid in ids:
                errs.append(f"{where}: duplicate id")
            ids.add(eid)
            if e["step_order"] != i:
                errs.append(f"{where}: step_order {e['step_order']} should be {i}")
            if e["domain"] not in DOMAINS:
                errs.append(f"{where}: bad domain {e['domain']}")
            if not 2 <= e["duration_minutes"] <= 10:
                errs.append(f"{where}: duration must be 2–10")
            if not e["materials_needed"]:
                errs.append(f"{where}: materials_needed empty")
            if not 3 <= len(e["step_by_step_instructions"]) <= 5:
                errs.append(f"{where}: needs 3–5 steps")
            for k in ("title", "purpose_and_benefits", "why_important_this_week", "what_to_watch_for"):
                if len(e.get(k, "").strip()) < (5 if k == "title" else 60):
                    errs.append(f"{where}: {k} missing or too short")
            if f"Week {n}" not in e["why_important_this_week"]:
                errs.append(f"{where}: why_important_this_week must reference 'Week {n}'")
            spec = e["animation_spec"]
            if [kf["time"] for kf in spec["keyframe_sequence"]] != KEYFRAME_TIMES:
                errs.append(f"{where}: keyframes must be {KEYFRAME_TIMES}")
            if len(spec["visual_cues_and_overlays"]) < 2:
                errs.append(f"{where}: needs at least 2 overlays")
            if len(spec["scene_setup"]) < 60 or "seamless loop" not in spec["style_and_loop_rules"]:
                errs.append(f"{where}: incomplete scene_setup or loop rules")
            if e["app_animation_key"] not in ANIMATION_KEYS:
                errs.append(f"{where}: bad app_animation_key")
            if "tummy" in e["title"].lower() and "awake" not in e["what_to_watch_for"].lower():
                errs.append(f"{where}: tummy-time exercise must carry the awake/supervised safety note")
    return errs


def build_part(part: int) -> tuple[Path, str, list[str]]:
    cfg = PARTS[part]
    weeks: list[dict] = []
    for m in cfg["modules"]:
        weeks.extend(importlib.import_module(m).WEEKS)
    weeks.sort(key=lambda w: w["week_number"])
    errs = validate(weeks, cfg["weeks"])
    r = cfg["weeks"]
    doc = {"metadata": {**METADATA, "part": part, "weeks_covered": f"{r.start}–{r.stop - 1}"}, "weeks": weeks}
    path = HERE / f"part{part}_weeks_{r.start:02d}-{r.stop - 1:02d}.json"
    return path, json.dumps(doc, ensure_ascii=False, indent=2) + "\n", errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--part", type=int, choices=sorted(PARTS))
    args = ap.parse_args()
    parts = [args.part] if args.part else [p for p in PARTS if all((HERE / f"{m}.py").exists() for m in PARTS[p]["modules"])]
    ok = True
    for p in parts:
        path, text, errs = build_part(p)
        if errs:
            ok = False
            print(f"Part {p}: {len(errs)} problem(s)", file=sys.stderr)
            for e in errs:
                print(f"  - {e}", file=sys.stderr)
            continue
        if args.check:
            if not path.exists() or path.read_text() != text:
                ok = False
                print(f"{path.name} is stale. Run content/curriculum/build.py", file=sys.stderr)
            else:
                print(f"Part {p} OK ({path.name})")
        else:
            path.write_text(text)
            data = json.loads(text)
            n_ex = sum(len(w["exercises"]) for w in data["weeks"])
            print(f"Wrote {path.name}: {len(data['weeks'])} weeks, {n_ex} exercises")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
