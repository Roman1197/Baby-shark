"""Seed content: rich Weeks 0–4 and structured placeholders for Weeks 5–52.

Content principles: calm, no guilt, safety first. Tummy time only while the baby
is awake and supervised, and sleep always on the back. Milestone ranges are approximate.
Specialists should review and edit everything here in the admin portal before launch.
"""

from __future__ import annotations

SAFETY_AWAKE = "Only while your baby is awake and you're right there. For sleep, always place your baby on their back."

# key -> exercise. Keys are referenced by weeks below; titles must stay unique (seed upserts on title).
EXERCISES: dict[str, dict] = {
    "skin_to_skin": dict(
        title="Skin-to-skin cuddle",
        short_summary="Warm, calming closeness that helps your baby settle and feel safe.",
        instructions_json=[
            "Sit or recline comfortably, propped up with pillows.",
            "Place your baby, in just a nappy, upright on your bare chest.",
            "Cover their back with a light blanket.",
            "Breathe slowly and let them listen to your heartbeat.",
        ],
        what_to_watch_for="Relaxed hands, slower breathing, nuzzling. Their face should stay clear so they can breathe easily.",
        duration_minutes=5, domain="social", materials=["Light blanket"], is_free_preview=True,
        animation_key="cuddle",
    ),
    "face_time": dict(
        title="Gentle face time",
        short_summary="Your face is your baby's favourite thing to look at.",
        instructions_json=[
            "Hold your baby so your face is about 20–30 cm (8–12 in) from theirs.",
            "Make slow, simple expressions: a wide smile, raised eyebrows, an 'O' mouth.",
            "Pause between expressions to give them time to look.",
        ],
        what_to_watch_for="Brief moments of steady gaze. Looking away is their way of saying 'break please'.",
        duration_minutes=2, domain="sensory", materials=[], is_free_preview=True,
        animation_key="face",
    ),
    "narrate_day": dict(
        title="Narrate your day",
        short_summary="Talk softly through everyday care. Every word builds language.",
        instructions_json=[
            "During a nappy change or feed, describe what you're doing in a soft voice.",
            "Use simple words: 'Now the clean nappy. All done!'",
            "Leave little pauses, as if it's a conversation.",
        ],
        what_to_watch_for="Stillness while listening, small movements toward your voice.",
        duration_minutes=3, domain="language", materials=[], is_free_preview=True,
        animation_key="coo",
    ),
    "contrast_cards": dict(
        title="Black-and-white card gaze",
        short_summary="High-contrast shapes are easiest for newborn eyes to see.",
        instructions_json=[
            "Hold a black-and-white card 20–30 cm (8–12 in) from your baby's face.",
            "Keep it still for a few seconds while they look.",
            "Try a second pattern, then stop while they're still interested.",
        ],
        what_to_watch_for="Widened eyes or a pause in movement while they focus.",
        duration_minutes=3, domain="sensory", materials=["High-contrast cards (or draw bold shapes)"],
        animation_key="contrast",
    ),
    "chest_tummy": dict(
        title="Tummy-to-chest time",
        short_summary="The gentlest start to tummy time: on you.",
        instructions_json=[
            "Recline at about 45° with your back supported.",
            "Lay your baby tummy-down on your chest, head turned to one side.",
            "Talk or sing softly so they want to lift their head toward your voice.",
            "Stop after 1–2 minutes or sooner if they fuss.",
        ],
        what_to_watch_for=f"Small head lifts or turns. {SAFETY_AWAKE}",
        duration_minutes=2, domain="motor", materials=[], is_free_preview=True,
        animation_key="tummy",
    ),
    "rattle_listen": dict(
        title="Soft rattle listening",
        short_summary="Gentle sounds help your baby notice where sounds come from.",
        instructions_json=[
            "Shake a soft rattle quietly about 30 cm to one side of your baby's head.",
            "Wait a few seconds. Then try the other side.",
            "Keep it gentle. Newborns prefer soft sounds.",
        ],
        what_to_watch_for="Stilling, blinking or a slight turn toward the sound.",
        duration_minutes=2, domain="language", materials=["Soft rattle"],
        animation_key="sound",
    ),
    "floor_tummy": dict(
        title="Floor tummy time, short and sweet",
        short_summary="A minute or two at a time builds neck and shoulder strength.",
        instructions_json=[
            "Lay a blanket on a firm, flat floor.",
            "Place your baby on their tummy and lie down face-to-face with them.",
            "Aim for 1–2 minutes, a few times a day. Short sessions count.",
            "Roll them onto their back for a rest whenever they've had enough.",
        ],
        what_to_watch_for=f"Head lifts, pushing with forearms. {SAFETY_AWAKE}",
        duration_minutes=3, domain="motor", materials=["Blanket"],
        animation_key="tummy",
    ),
    "slow_tracking": dict(
        title="Slow tracking",
        short_summary="Following a moving face or toy strengthens eye coordination.",
        instructions_json=[
            "Hold your face or a contrast card where your baby can see it.",
            "Once they're looking, move it very slowly to one side.",
            "Bring it back to the middle, then try the other side.",
        ],
        what_to_watch_for="Eyes following for a short distance. Smooth tracking comes over the coming weeks.",
        duration_minutes=3, domain="sensory", materials=["Contrast card (optional)"],
        animation_key="tracking",
    ),
    "coo_conversation": dict(
        title="Coo conversation",
        short_summary="Take turns: their sound, your reply.",
        instructions_json=[
            "Hold your baby face-to-face when they're calm and alert.",
            "When they make any sound, wait a moment, then copy it back warmly.",
            "Pause again and give them time to 'answer'.",
        ],
        what_to_watch_for="Mouth movements, little sounds, wiggles of excitement.",
        duration_minutes=3, domain="language", materials=[],
        animation_key="coo",
    ),
    "bicycle_legs": dict(
        title="Gentle bicycle legs",
        short_summary="Soft leg movements for body awareness, and often tummy comfort.",
        instructions_json=[
            "Lay your baby on their back on a soft, flat surface.",
            "Hold their lower legs and move them slowly in a cycling motion.",
            "Do 5–6 slow rounds, then rest. Stop if they resist.",
        ],
        what_to_watch_for="Relaxed legs and curious looks. Never force a movement.",
        duration_minutes=2, domain="motor", materials=[],
        animation_key="legs",
    ),
    "mirror_moments": dict(
        title="Mirror moments",
        short_summary="Babies love looking at faces, including their own.",
        instructions_json=[
            "Hold your baby in front of a baby-safe mirror, or prop an unbreakable one beside them during tummy time.",
            "Point and say, 'Who's that? That's you!'",
            "Smile at them in the mirror.",
        ],
        what_to_watch_for="Long looks, wide eyes, and maybe a smile.",
        duration_minutes=3, domain="social", materials=["Unbreakable baby mirror"],
        animation_key="mirror",
    ),
    "care_song": dict(
        title="Sing-song care routine",
        short_summary="A simple song turns routine care into connection.",
        instructions_json=[
            "Pick one short song, or make one up, for nappy changes.",
            "Sing it slowly and the same way each time.",
            "Repetition helps your baby recognise the routine.",
        ],
        what_to_watch_for="Calming as the familiar song starts.",
        duration_minutes=3, domain="language", materials=[],
        animation_key="song",
    ),
    "face_to_face_tummy": dict(
        title="Tummy time, eye to eye",
        short_summary="Getting down to your baby's level makes tummy time more fun.",
        instructions_json=[
            "Place your baby on their tummy on a firm, flat surface.",
            "Lie on your tummy facing them, so your eyes are at their level.",
            "Smile, talk and make faces to encourage head lifts.",
            "2–3 minutes is plenty. Rest whenever they need to.",
        ],
        what_to_watch_for=f"Longer head lifts and looking up at you. {SAFETY_AWAKE}",
        duration_minutes=3, domain="motor", materials=["Blanket"],
        animation_key="tummy",
    ),
    "texture_palms": dict(
        title="Texture touch",
        short_summary="Different textures on palms and feet build body awareness.",
        instructions_json=[
            "Gather 2–3 safe textures: a soft cloth, a silky scarf, a wooden spoon.",
            "Gently stroke each one across your baby's palm or sole.",
            "Name each texture: 'soft', 'smooth'.",
        ],
        what_to_watch_for="Fingers curling, toes spreading, focused attention.",
        duration_minutes=3, domain="sensory", materials=["Soft cloth", "Silky scarf"],
        animation_key="touch",
    ),
    "smile_back": dict(
        title="Smile-back game",
        short_summary="Social smiles often appear around now. Give them lots to smile at.",
        instructions_json=[
            "When your baby is calm and alert, smile broadly and say their name.",
            "Wait. Give them a few seconds to respond.",
            "If they smile, celebrate warmly. If not, that's completely fine. Try again another time.",
        ],
        what_to_watch_for="Brightening eyes, mouth movements, a first social smile.",
        duration_minutes=3, domain="social", materials=[],
        animation_key="smile",
    ),
}

# week_number -> content. Steps reference exercises by key ("ex"); None means no linked exercise.
WEEKS: dict[int, dict] = {
    0: dict(
        title="Welcome to the world",
        summary="The first days are about closeness, rest and getting to know each other.",
        parent_guidance="There's nothing you need to 'teach' yet. Holding, talking and feeding are already rich experiences. Rest when you can.",
        leap_or_stage_note="Newborn stage: your baby sees best at about 20–30 cm, the distance to your face during a feed.",
        exercises=["skin_to_skin", "face_time", "narrate_day"],
        steps=[
            ("activity", "Skin-to-skin", "A few calm minutes of skin-to-skin contact.", "skin_to_skin"),
            ("activity", "Face time", "Let your baby study your face.", "face_time"),
            ("check_in", "How are you doing?", "Notice how you're feeling. Asking for help is a strength.", None),
        ],
    ),
    1: dict(
        title="Finding a gentle rhythm",
        summary="Short awake windows are perfect for tiny moments of play.",
        parent_guidance="Awake time is short right now, often less than an hour. One small activity per awake window is plenty.",
        leap_or_stage_note="Your baby is starting to notice strong contrasts and familiar voices.",
        exercises=["contrast_cards", "chest_tummy", "rattle_listen", "narrate_day"],
        steps=[
            ("activity", "Contrast gazing", "Show a black-and-white card.", "contrast_cards"),
            ("activity", "Tummy-to-chest", "The gentlest tummy time.", "chest_tummy"),
            ("activity", "Listening game", "Soft sounds from each side.", "rattle_listen"),
            ("check_in", "Notice awake windows", "Watch for yawns and looking away. These are signs they're ready to rest.", None),
        ],
    ),
    2: dict(
        title="Little lifts, big strength",
        summary="Short tummy-time moments help build neck and shoulder strength.",
        parent_guidance="Fussing during tummy time is normal. A minute counts. Several short sessions work better than one long one.",
        leap_or_stage_note="Your baby may be more alert, and a little fussier in the evenings. Both are common around now.",
        exercises=["floor_tummy", "slow_tracking", "coo_conversation", "chest_tummy"],
        steps=[
            ("activity", "Floor tummy time", "1–2 minutes on a firm, flat surface.", "floor_tummy"),
            ("activity", "Slow tracking", "Follow a face or card side to side.", "slow_tracking"),
            ("activity", "Coo conversation", "Take turns making sounds.", "coo_conversation"),
            ("milestone_focus", "Head lifts", "Notice brief head lifts during tummy time.", None),
        ],
    ),
    3: dict(
        title="Body awareness",
        summary="Gentle movement and touch help your baby discover their own body.",
        parent_guidance="Follow your baby's cues. Relaxed limbs and curious eyes mean 'more', and turning away means 'pause'.",
        leap_or_stage_note="Movements may look jerky. That's a normal part of the nervous system developing.",
        exercises=["bicycle_legs", "mirror_moments", "care_song", "floor_tummy"],
        steps=[
            ("activity", "Bicycle legs", "Slow, gentle cycling movements.", "bicycle_legs"),
            ("activity", "Mirror moments", "Look at faces together.", "mirror_moments"),
            ("activity", "Care routine song", "Same song, every nappy change.", "care_song"),
            ("check_in", "One-line journal", "Write down one thing your baby did this week that made you smile.", None),
        ],
    ),
    4: dict(
        title="Hello, smiles",
        summary="Many babies begin social smiling over the next few weeks.",
        parent_guidance="Every baby has their own timing for first smiles. Keep offering warm faces and voices; there's no rush.",
        leap_or_stage_note="Your baby is becoming more interested in faces and may start 'talking' back with coos.",
        exercises=["face_to_face_tummy", "texture_palms", "smile_back", "coo_conversation"],
        steps=[
            ("activity", "Eye-to-eye tummy time", "Get down to your baby's level.", "face_to_face_tummy"),
            ("activity", "Texture touch", "Explore soft and smooth textures.", "texture_palms"),
            ("activity", "Smile-back game", "Smile, wait, celebrate.", "smile_back"),
            ("milestone_focus", "First social smile", "Watch for a smile in response to you.", None),
        ],
    ),
}

# Stage bands for placeholder titles (weeks 5–52)
STAGE_BANDS: list[tuple[int, int, str]] = [
    (5, 8, "Smiles and coos"),
    (9, 13, "Discovering hands"),
    (14, 19, "Reaching and rolling"),
    (20, 26, "Sitting with support"),
    (27, 34, "Exploring and babbling"),
    (35, 43, "On the move"),
    (44, 52, "Toward first steps and words"),
]


def placeholder_title(week: int) -> str:
    for lo, hi, title in STAGE_BANDS:
        if lo <= week <= hi:
            return f"Week {week}: {title}"
    return f"Week {week}"


SUPPORTIVE = "Every baby has their own timing. If anything worries you, your pediatrician is the best person to ask."

MILESTONES: list[dict] = [
    dict(title="Focuses on faces up close", domain="sensory", typical_week_start=0, typical_week_end=6,
         description="Looks at a face 20–30 cm away for a few seconds."),
    dict(title="Reacts to sounds", domain="language", typical_week_start=0, typical_week_end=8,
         description="Startles, stills or blinks at a new sound."),
    dict(title="Lifts head briefly on tummy", domain="motor", typical_week_start=2, typical_week_end=10,
         description="Raises head for a moment during tummy time."),
    dict(title="First social smile", domain="social", typical_week_start=5, typical_week_end=10,
         description="Smiles in response to your face or voice."),
    dict(title="Follows moving things with eyes", domain="sensory", typical_week_start=6, typical_week_end=12,
         description="Tracks a face or toy moving slowly side to side."),
    dict(title="Coos and makes vowel sounds", domain="language", typical_week_start=6, typical_week_end=14,
         description="Makes soft 'ooh' and 'aah' sounds."),
    dict(title="Brings hands to mouth", domain="motor", typical_week_start=10, typical_week_end=18,
         description="Explores hands by bringing them to the mouth."),
    dict(title="Holds head steady when upright", domain="motor", typical_week_start=12, typical_week_end=18,
         description="Holds head steady without support when held upright."),
    dict(title="Reaches for and grasps a toy", domain="motor", typical_week_start=14, typical_week_end=24,
         description="Reaches toward a toy and holds it."),
    dict(title="Laughs", domain="social", typical_week_start=14, typical_week_end=22,
         description="Laughs out loud during play."),
    dict(title="Rolls from tummy to back", domain="motor", typical_week_start=16, typical_week_end=28,
         description="Rolls over from tummy onto back."),
    dict(title="Responds to own name", domain="language", typical_week_start=24, typical_week_end=36,
         description="Turns or looks when you say their name."),
    dict(title="Sits without support", domain="motor", typical_week_start=24, typical_week_end=40,
         description="Sits steadily on the floor without help."),
    dict(title="Babbles repeated sounds", domain="language", typical_week_start=24, typical_week_end=40,
         description="Strings sounds together, like 'ba-ba-ba'."),
    dict(title="Shows awareness of strangers", domain="social", typical_week_start=26, typical_week_end=40,
         description="May be shy or clingy with unfamiliar people."),
    dict(title="Picks up small things with thumb and finger", domain="motor", typical_week_start=36, typical_week_end=52,
         description="Uses a 'pincer grasp' to pick up small pieces of food."),
    dict(title="Pulls up to stand", domain="motor", typical_week_start=36, typical_week_end=52,
         description="Pulls up to standing while holding furniture."),
    dict(title="Waves bye-bye", domain="social", typical_week_start=36, typical_week_end=52,
         description="Waves or copies simple gestures."),
]
for _m in MILESTONES:
    _m.setdefault("supportive_note", SUPPORTIVE)
