#!/usr/bin/env python3
"""Translate the 52-week curriculum (content/curriculum/part*.json) into the app's languages.

Writes one overlay per locale and part to content/curriculum/i18n/<locale>/<part>.json. An overlay
holds only the translatable fields, keyed by week number and exercise_id, so it maps directly onto the
`translations` columns the admin API accepts (PUT /admin/weeks|exercises/.../translations/{locale}).

Usage (needs ANTHROPIC_API_KEY; standard library only, no SDK):
    python tools/i18n/translate_curriculum.py                    # all locales, Message Batches API
    python tools/i18n/translate_curriculum.py --locales he,ru    # some locales
    python tools/i18n/translate_curriculum.py --sync --weeks 0-2 # one request at a time, for trying it out
    python tools/i18n/translate_curriculum.py --check            # validate existing overlays, no API

Every translated week is checked before it's written: the same weeks, exercises, list lengths and
non-empty fields as English, and the locale's tummy-time safety sentence (backend/app/seed_i18n) in
what_to_watch_for. Machine translation is a draft: a native speaker and a qualified specialist must
review it before parents see it.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CURRICULUM = ROOT / "content" / "curriculum"
OUT = CURRICULUM / "i18n"
sys.path.insert(0, str(ROOT / "backend"))

API = "https://api.anthropic.com/v1"
MODEL = os.environ.get("TRANSLATE_MODEL", "claude-sonnet-5-5")

LANGUAGES = {
    "he": "Hebrew", "ar": "Arabic (Modern Standard, warm and simple)", "ru": "Russian",
    "es": "Spanish (neutral, for Spain and Latin America)", "de": "German", "fr": "French",
    "it": "Italian", "nl": "Dutch",
}
# How the app addresses parents, matching the UI strings.
REGISTER = {
    "he": "address parents in plural (אתם) and use gender-neutral forms like התינוק/ת where natural",
    "ar": "address the parent directly and kindly; prefer gender-neutral phrasing for the baby",
    "ru": "use informal «ты»", "es": "use informal «tú»", "de": "use informal «du»",
    "fr": "use informal «tu»", "it": "use informal «tu»", "nl": "use informal «je»",
}
WEEK_FIELDS = ("week_title", "developmental_stage_summary", "why_this_week_matters")
EX_TEXT = ("title", "purpose_and_benefits", "why_important_this_week", "what_to_watch_for")
EX_LISTS = ("materials_needed", "step_by_step_instructions")


def parts() -> list[Path]:
    return sorted(CURRICULUM.glob("part*_weeks_*.json"))


def safety(locale: str) -> str:
    return importlib.import_module(f"app.seed_i18n.{locale}").SAFETY


def is_tummy(ex: dict) -> bool:
    return "tummy" in ex["title"].lower()


def source_week(w: dict) -> dict:
    """The translatable subset of one English week."""
    return {
        "week_number": w["week_number"],
        **{f: w[f] for f in WEEK_FIELDS},
        "exercises": [
            {"exercise_id": e["exercise_id"], **{f: e[f] for f in EX_TEXT + EX_LISTS}} for e in w["exercises"]
        ],
    }


def prompt(locale: str, week: dict) -> str:
    return f"""Translate this week of a baby-development app (infants 0–12 months) from English into {LANGUAGES[locale]}.

Rules:
- Return ONLY the JSON object, same keys and structure, same number of list items, same exercise_id values.
- Translate every string value except exercise_id and week_number.
- Tone: calm, warm, supportive, non-judgmental; {REGISTER[locale]}.
- Keep "Week N:" at the start of week_title in the target language's form of "Week N:".
- Keep numbers, durations and safety meaning exact. Never soften or drop a safety instruction.
- Use everyday words parents know; keep medical terms accurate (adjusted age, pediatrician, tummy time).

JSON:
{json.dumps(week, ensure_ascii=False, indent=1)}"""


def request_params(locale: str, week: dict) -> dict:
    return {"model": MODEL, "max_tokens": 16000, "messages": [{"role": "user", "content": prompt(locale, week)}]}


# ---------------------------------------------------------------------------------------- validation

def validate(locale: str, en: dict, tr: dict) -> list[str]:
    errs: list[str] = []
    where = f"{locale} week {en['week_number']}"
    if tr.get("week_number") != en["week_number"]:
        return [f"{where}: week_number mismatch"]
    for f in WEEK_FIELDS:
        if not str(tr.get(f, "")).strip():
            errs.append(f"{where}: empty {f}")
    tex = tr.get("exercises", [])
    if [e.get("exercise_id") for e in tex] != [e["exercise_id"] for e in en["exercises"]]:
        return errs + [f"{where}: exercise ids/order differ"]
    for e, t in zip(en["exercises"], tex):
        w = f"{where} {e['exercise_id']}"
        for f in EX_TEXT:
            if not str(t.get(f, "")).strip():
                errs.append(f"{w}: empty {f}")
        for f in EX_LISTS:
            if not isinstance(t.get(f), list) or len(t[f]) != len(e[f]) or not all(str(x).strip() for x in t[f]):
                errs.append(f"{w}: {f} must have {len(e[f])} non-empty items")
        if t.get("title") == e["title"]:
            errs.append(f"{w}: title looks untranslated")
        if is_tummy(e) and safety(locale) not in t.get("what_to_watch_for", ""):
            errs.append(f"{w}: missing the tummy-time safety sentence")
    return errs


def finalize(locale: str, en: dict, tr: dict) -> dict:
    """Deterministic fixes before validation: the exact safety sentence on tummy-time exercises."""
    for e, t in zip(en["exercises"], tr.get("exercises", [])):
        if is_tummy(e) and safety(locale) not in t.get("what_to_watch_for", ""):
            t["what_to_watch_for"] = (t.get("what_to_watch_for", "").rstrip() + " " + safety(locale)).strip()
    return tr


def parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


# ---------------------------------------------------------------------------------------- API

def call(method: str, path: str, body: dict | None = None, raw_url: str | None = None) -> bytes:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("Set ANTHROPIC_API_KEY (or run with --check).")
    req = urllib.request.Request(
        raw_url or f"{API}{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 529) and attempt < 4:
                time.sleep(2 ** attempt * 5)
                continue
            sys.exit(f"API error {e.code}: {e.read().decode()[:500]}")
    raise RuntimeError("unreachable")


def text_of(message: dict) -> str:
    return "".join(b.get("text", "") for b in message.get("content", []) if b.get("type") == "text")


def run_sync(jobs: dict[str, tuple[str, dict]]) -> dict[str, str]:
    out = {}
    for cid, (loc, week) in jobs.items():
        print(f"  {cid}…", flush=True)
        out[cid] = text_of(json.loads(call("POST", "/messages", request_params(loc, week))))
    return out


def run_batch(jobs: dict[str, tuple[str, dict]]) -> dict[str, str]:
    reqs = [{"custom_id": cid, "params": request_params(loc, w)} for cid, (loc, w) in jobs.items()]
    batch = json.loads(call("POST", "/messages/batches", {"requests": reqs}))
    print(f"Batch {batch['id']}: {len(reqs)} requests. Waiting (batches usually finish within an hour)…")
    while batch["processing_status"] != "ended":
        time.sleep(60)
        batch = json.loads(call("GET", f"/messages/batches/{batch['id']}"))
        print(f"  {batch['request_counts']}", flush=True)
    out = {}
    for line in call("GET", "", raw_url=batch["results_url"]).decode().splitlines():
        r = json.loads(line)
        if r["result"]["type"] == "succeeded":
            out[r["custom_id"]] = text_of(r["result"]["message"])
        else:
            print(f"  {r['custom_id']}: {r['result']['type']}")
    return out


# ---------------------------------------------------------------------------------------- main

def week_range(spec: str | None) -> set[int] | None:
    if not spec:
        return None
    a, _, b = spec.partition("-")
    return set(range(int(a), int(b or a) + 1))


def overlay_path(locale: str, part: Path) -> Path:
    return OUT / locale / part.name


def load_overlay(locale: str, part: Path) -> dict:
    p = overlay_path(locale, part)
    return json.loads(p.read_text()) if p.exists() else {"locale": locale, "source": part.name, "weeks": []}


def check(locales: list[str]) -> int:
    errs, found = [], 0
    for part in parts():
        en_weeks = {w["week_number"]: source_week(w) for w in json.loads(part.read_text())["weeks"]}
        for loc in locales:
            for tr in load_overlay(loc, part)["weeks"]:
                found += 1
                en = en_weeks.get(tr.get("week_number"))
                errs += validate(loc, en, tr) if en else [f"{loc}: unknown week {tr.get('week_number')}"]
    print("\n".join(errs) or f"{found} translated weeks OK.")
    return 1 if errs else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--locales", default=",".join(LANGUAGES))
    ap.add_argument("--weeks", help="e.g. 0-12 (default: all)")
    ap.add_argument("--sync", action="store_true", help="one request at a time instead of a batch")
    ap.add_argument("--force", action="store_true", help="re-translate weeks that already have an overlay")
    ap.add_argument("--check", action="store_true", help="only validate existing overlays")
    a = ap.parse_args()
    locales = [l.strip() for l in a.locales.split(",") if l.strip()]
    if bad := [l for l in locales if l not in LANGUAGES]:
        sys.exit(f"Unknown locale(s): {bad}. Choose from {list(LANGUAGES)}.")
    if a.check:
        return check(locales)

    wanted = week_range(a.weeks)
    sources: dict[str, dict] = {}
    jobs: dict[str, tuple[str, dict]] = {}
    for part in parts():
        for w in json.loads(part.read_text())["weeks"]:
            if wanted is not None and w["week_number"] not in wanted:
                continue
            for loc in locales:
                done = {t["week_number"] for t in load_overlay(loc, part)["weeks"]}
                if w["week_number"] in done and not a.force:
                    continue
                cid = f"{loc}-w{w['week_number']:02d}"
                sources[cid] = {"part": part, "week": source_week(w)}
                jobs[cid] = (loc, sources[cid]["week"])
    if not jobs:
        print("Nothing to translate (use --force to redo).")
        return 0

    print(f"Translating {len(jobs)} week(s) with {MODEL}.")
    results = run_sync(jobs) if a.sync else run_batch(jobs)

    failed, written = [], 0
    for cid, text in sorted(results.items()):
        loc, src = jobs[cid][0], sources[cid]
        try:
            tr = finalize(loc, src["week"], parse_json(text))
        except (ValueError, json.JSONDecodeError) as e:
            failed.append(f"{cid}: not valid JSON ({e})")
            continue
        if errs := validate(loc, src["week"], tr):
            failed += errs
            continue
        ov = load_overlay(loc, src["part"])
        ov["weeks"] = sorted([t for t in ov["weeks"] if t["week_number"] != tr["week_number"]] + [tr],
                             key=lambda t: t["week_number"])
        path = overlay_path(loc, src["part"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(ov, ensure_ascii=False, indent=2) + "\n")
        written += 1
    missing = sorted(set(jobs) - set(results))
    print(f"Wrote {written} week(s).")
    if failed or missing:
        print("Not written (re-run to retry):\n  " + "\n  ".join(failed + [f"{m}: no result" for m in missing]))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
