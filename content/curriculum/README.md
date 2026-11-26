# 52-week curriculum

Week-by-week content for Weeks 0–52, generated as JSON for the seed script and admin import.

| File | Weeks | Status |
|---|---|---|
| `part1_weeks_00-12.json` | 0–12 | ✓ 39 exercises |
| `part2_weeks_13-25.json` | 13–25 | ✓ 39 exercises |
| Parts 3–4 | 26–52 | To do |

**Edit the Python sources, not the JSON:**
- `weeks_*.py`: one module per block of weeks, each exercise written with `ex()` from `_helpers.py`.
- `python content/curriculum/build.py` regenerates the JSON. `--check` validates it and fails if the JSON is stale; CI runs the check.

**What the validator enforces:**
- Contiguous week numbers, and titles that start with "Week N:".
- 2–3 exercises per week, with step_order 1..n and ids shaped like `wNN_slug`.
- Domain is one of motor, sensory_vision, language_hearing or social_emotional.
- Duration is 2–10 minutes, with 3–5 instruction steps.
- `why_important_this_week` names its week.
- Animation keyframes are 0–3s, 3–7s, 7–12s and 12–15s, and the loop rules require a seamless loop.
- Every tummy-time exercise includes the "awake and supervised" safety note.

`app_animation_key` maps each exercise to the app's built-in animations (`exercises.animation_key`).

> Content was drafted with an AI model to the brief in the request. Before it reaches parents, a pediatric physical therapist or another qualified specialist must review it, especially the milestone timing and the safety notes.
