"""Small helpers so each exercise is written once, in full, and serialized to the spec'd JSON shape."""

STYLE_BASE = (
    "Warm flat-vector illustration with soft 2.5D shading; calming pastel palette (cream #FFF4E8, peach #F4A98A, "
    "honey #F2CF8C, rose #E8A0A8, sage #A9C4A2, cocoa line-work #6B4E45); ease-in-out curves on every movement; "
    "no sudden flashes, strobing, fast cuts or jarring motion; the final frame matches the first for a seamless loop."
)


def ex(
    exercise_id: str,
    step_order: int,
    title: str,
    domain: str,
    duration_minutes: int,
    materials_needed: list[str],
    steps: list[str],
    purpose: str,
    why_week: str,
    watch_for: str,
    scene_setup: str,
    keyframes: list[tuple[str, str]],
    overlays: list[str],
    loop_note: str,
    app_animation_key: str,
) -> dict:
    return {
        "exercise_id": exercise_id,
        "step_order": step_order,
        "title": title,
        "domain": domain,
        "duration_minutes": duration_minutes,
        "materials_needed": materials_needed,
        "step_by_step_instructions": steps,
        "purpose_and_benefits": purpose,
        "why_important_this_week": why_week,
        "what_to_watch_for": watch_for,
        "animation_spec": {
            "scene_setup": scene_setup,
            "keyframe_sequence": [{"time": t, "action": a} for t, a in keyframes],
            "visual_cues_and_overlays": overlays,
            "style_and_loop_rules": f"{STYLE_BASE} {loop_note}",
        },
        "app_animation_key": app_animation_key,
    }


def week(n: int, title: str, summary: str, why: str, exercises: list[dict]) -> dict:
    return {
        "week_number": n,
        "week_title": title,
        "developmental_stage_summary": summary,
        "why_this_week_matters": why,
        "exercises": exercises,
    }
