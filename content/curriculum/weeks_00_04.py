from _helpers import ex, week

WEEKS = [
    # ------------------------------------------------------------------ WEEK 0
    week(
        0,
        "Week 0: Gentle Arrival & Skin-to-Skin Bonding",
        "In the first days after birth your baby's nervous system is adjusting to air, light, gravity and hunger cycles all at once. "
        "Vision is blurry beyond about 20–30 cm, but newborns already prefer face-like patterns and recognise their parent's voice "
        "and smell from the womb. Sleep, feeding and closeness take up almost all of their energy, and that is exactly right.",
        "This week isn't about 'training' anything. It's about regulation: helping your baby's heart rate, breathing, temperature "
        "and stress hormones settle through closeness. A regulated baby can later spend precious awake minutes looking, "
        "listening and moving, which is where every later milestone begins. Calm, warm contact now builds the secure base "
        "that makes exploration possible later.",
        [
            ex(
                "w00_skin_to_skin_settle", 1, "Skin-to-Skin Settle", "social_emotional", 10,
                ["None (parent's bare chest)", "Light blanket", "Pillows to recline"],
                [
                    "Recline at about 45° with pillows behind your back, so you can relax completely without slumping.",
                    "Place your baby, in just a nappy, upright on your bare chest, tummy to your tummy, with their head turned to one side and nose and mouth clearly visible.",
                    "Cover their back with a light blanket and rest one hand across their back and one under their bottom.",
                    "Breathe slowly and let them hear your heartbeat. There's nothing to do except be together.",
                    "If you feel sleepy, move your baby to their own safe sleep space on their back before you nod off.",
                ],
                "Chest-to-chest contact stabilises your baby's heart rate, breathing and temperature (thermoregulation through your skin) "
                "and lowers stress hormones in both of you. It activates the calming parasympathetic nervous system, supports "
                "feeding cues and milk let-down, and lays the first foundations of secure attachment: the felt sense that the "
                "world responds to their needs.",
                "In Week 0 your baby has just left a warm, rhythmic, sound-filled environment. Skin-to-skin recreates those familiar "
                "signals (heartbeat, warmth, your voice and smell) at the moment their nervous system is least able to self-regulate, "
                "which makes it the most powerful settling tool of the newborn period.",
                "Good signs: relaxed fists opening, slower and even breathing, nuzzling or rooting, drifting into calm sleep. "
                "Safety: keep the airway clear (face visible, chin not tucked onto chest), check skin colour stays pink, and never do "
                "skin-to-skin when you are very drowsy, on a sofa you might fall asleep on, or after alcohol or sedating medication.",
                "Soft side view at a 30-degree angle of a parent reclining on cream pillows on a sofa; newborn in a nappy lying "
                "upright on the parent's chest under a pale peach blanket; warm window light from the left.",
                [
                    ("0–3s", "Parent settles back against the pillows; hands slide gently into place, one across baby's back, one under the bottom."),
                    ("3–7s", "Baby's head turns softly to one side; a dotted outline briefly highlights the clear nose and mouth."),
                    ("7–12s", "Both chests rise and fall slowly in sync; baby's curled fingers gradually open on the parent's skin."),
                    ("12–15s", "A small heart pulses softly above them twice, then fades, returning to the starting pose."),
                ],
                [
                    "Gentle circular 'heartbeat' pulse at the chest, about 60 beats per minute",
                    "Label 'Face visible, airway clear' with a dotted outline around the baby's nose and mouth",
                    "Small '≈45°' recline angle arc beside the parent's back",
                ],
                "Breathing motion is the loop driver: one full breath cycle is about 5 seconds, repeated three times.",
                "cuddle",
            ),
            ex(
                "w00_face_gaze_20cm", 2, "Face Gazing at Feeding Distance", "sensory_vision", 3,
                ["None (your face)"],
                [
                    "Choose a calm, alert moment: eyes open, body relaxed, after a feed rather than when hungry.",
                    "Hold your baby in the crook of your arm so your face is about 20–30 cm (8–12 in) from theirs, the distance of a breastfeed or bottle feed.",
                    "Stay still and let them find your eyes. Then make slow, simple expressions: a wide smile, raised eyebrows, a soft 'O' mouth.",
                    "Pause for several seconds between expressions; newborns need time to process.",
                    "Stop when they look away, yawn or hiccup. These are signs they've had enough.",
                ],
                "Faces are the richest visual stimulus a newborn can see: strong contrast at the hairline, eyes and mouth. Gazing trains "
                "early focusing (accommodation), brief visual fixation and attention, and begins the face-processing networks of the "
                "brain that later support recognising people and reading emotions. It also releases bonding hormones for parent and baby.",
                "In Week 0 your baby's sharpest focus is almost exactly the distance between your face and theirs during a feed, and they "
                "already prefer face-like patterns over anything else. Practising at this distance matches what their visual system "
                "can actually use right now, before focusing range and contrast sensitivity improve over the coming weeks.",
                "Good signs: brief steady gaze, stilling of the body, widening eyes, small mouth movements. Enough: turning away, "
                "closing eyes, frowning, sneezing, hiccups or fussing. Respect the break and try again at another awake moment.",
                "Close side view of a parent seated in a rocking chair cradling a newborn in the crook of the left arm; faces in "
                "profile facing each other; plain cream background with a soft vignette.",
                [
                    ("0–3s", "Baby's eyes open and drift, then settle on the parent's eyes."),
                    ("3–7s", "Parent slowly smiles wide; baby's body becomes still and focused."),
                    ("7–12s", "Parent raises eyebrows and forms a gentle 'O' mouth; baby's mouth makes a tiny matching movement."),
                    ("12–15s", "Baby softly looks away; parent pauses with a relaxed face, returning to the neutral start."),
                ],
                [
                    "Dashed distance line between the faces labelled '20–30 cm'",
                    "Soft glow on the parent's eyes and mouth, the high-contrast features baby fixes on",
                    "Small 'pause' icon during the look-away beat, cueing parents to wait",
                ],
                "Expression changes are slow (at least 1.5 seconds each); the loop resets on the neutral face.",
                "face",
            ),
            ex(
                "w00_soft_voice_hello", 3, "Soft Voice Hello", "language_hearing", 3,
                ["None (your voice)"],
                [
                    "During a nappy change or while holding your baby, speak softly in a slightly higher, sing-song voice (often called 'parentese').",
                    "Say their name and describe what you're doing: 'Hello, Noa. Here's your clean nappy.'",
                    "Leave a 3–5 second pause after each phrase, as if waiting for an answer.",
                    "Keep the room calm. Turn off the TV so your voice is the main sound.",
                ],
                "Newborns already recognise their parent's voice from the womb. Slow, melodic speech helps the auditory cortex separate "
                "speech from background noise, tunes the brain to the rhythm (prosody) of your language, and starts the "
                "turn-taking pattern that underlies conversation. Familiar voices also lower stress responses.",
                "In Week 0 hearing is already well developed while vision is still limited, so your voice is one of the clearest "
                "connections your baby has with you. Early exposure to a familiar voice in calm surroundings strengthens language "
                "pathways long before the first coos appear around Weeks 6–8.",
                "Good signs: stilling, eyes widening, turning slightly toward your voice, calmer breathing. Too much: startling, "
                "arching, crying. Lower your volume, slow down, or simply hold them quietly.",
                "Top-down 45-degree view of a changing mat with a newborn in a white onesie; parent leaning over with a gentle smile; "
                "soft cream and sage tones.",
                [
                    ("0–3s", "Parent leans in and says 'Hello' (shown as a soft speech-wave icon); baby's arms relax."),
                    ("3–7s", "Pause: three small dots pulse above the parent; baby's eyes widen and turn toward the voice."),
                    ("7–12s", "Parent speaks a second short phrase while fastening the nappy; slow sound waves ripple outward."),
                    ("12–15s", "Another pause; baby makes a tiny mouth movement, and the frame returns to the start."),
                ],
                [
                    "Rounded speech-wave arcs in peach for the parent's voice",
                    "Pulsing 'pause… 3–5 s' dots during the waiting beats",
                    "Small badge: 'Soft, slow, sing-song'",
                ],
                "Sound waves expand slowly and fade completely before the loop restarts.",
                "coo",
            ),
        ],
    ),
    # ------------------------------------------------------------------ WEEK 1
    week(
        1,
        "Week 1: Finding a Rhythm & Chest-to-Chest Tummy Time",
        "Your baby is starting to show short, predictable cycles of feeding, sleep and quiet alertness, usually just a few minutes "
        "of alert time at once. Primitive reflexes (rooting, grasp, startle) are strong, and neck muscles are weak but already "
        "working whenever your baby lifts or turns their head.",
        "Short, gentle bursts of activity during quiet-alert windows teach your baby's body that awake time can be calm and "
        "enjoyable. Starting tummy time on your chest now, when it's most comfortable, builds tolerance for the floor tummy time "
        "that strengthens the neck, shoulders and back muscles needed for head control in Weeks 8–12.",
        [
            ex(
                "w01_chest_tummy_time", 1, "Chest-to-Chest Tummy Time", "motor", 3,
                ["None (parent's chest)", "Pillows to recline"],
                [
                    "Recline at about 45° on a bed or sofa, well supported by pillows.",
                    "Lay your baby tummy-down on your chest, head turned to one side, arms tucked under their shoulders.",
                    "Talk or sing softly so they want to lift or turn their head toward your face.",
                    "Gently switch the side their head faces halfway through.",
                    "Stop after 1–3 minutes, or sooner if they fuss, and return them to your arms.",
                ],
                "Even tiny head lifts against gravity strengthen the neck extensors and upper back, while weight-bearing on the forearms "
                "starts shoulder stability. Changing head direction balances neck muscles and helps prevent a flat spot on the back of "
                "the head (positional plagiocephaly). Movement against gravity also feeds the vestibular (balance) system.",
                "In Week 1 your baby spends most of their time on their back for safe sleep, so they need deliberate awake time on their "
                "tummy. Your chest is the gentlest possible surface: warm, reclined so gravity is lighter, and close to your face, "
                "which motivates a lift before your baby is ready for the floor.",
                "Good signs: brief head lifts or turns, pushing with forearms, curious looking. Stop if their face becomes pressed into "
                "your chest, they become very red or upset, or they fall asleep. Sleep is always on the back in their own cot. Tummy time "
                "is for awake, supervised moments only.",
                "Side view at eye level of a parent reclined at 45° on a sofa with a newborn lying tummy-down on the parent's chest; "
                "the parent's hand rests on the baby's back; soft honey and cream palette.",
                [
                    ("0–3s", "Baby lies with cheek on the parent's chest, arms tucked under the shoulders."),
                    ("3–7s", "Parent's speech bubble appears; baby slowly lifts the head 1–2 cm and turns toward the parent's face."),
                    ("7–12s", "Head lowers gently and turns to the other side; parent's hand stays steady on the back."),
                    ("12–15s", "Baby rests calmly, returning to the starting pose."),
                ],
                [
                    "Soft glow on the back of baby's neck and shoulders, showing the muscles working",
                    "Curved dashed arrow showing the small upward head lift",
                    "Badge: 'Awake & supervised only'",
                ],
                "The head lift is small and slow (about 2 seconds up, 2 seconds down), never a sudden jerk.",
                "tummy",
            ),
            ex(
                "w01_contrast_card_gaze", 2, "Black-and-White Card Gaze", "sensory_vision", 3,
                ["High-contrast black-and-white card (or bold shapes drawn with a black marker on white paper)"],
                [
                    "Lay your baby on their back on a play mat, or hold them in your lap, when they're calm and alert.",
                    "Hold one high-contrast card still, 20–30 cm from their face, slightly to the side of centre where newborns often look first.",
                    "Wait patiently for them to find it; it can take several seconds.",
                    "After they've looked for a while, swap to a different simple pattern (stripes, bullseye, checkerboard).",
                    "Stop after 2–3 patterns or as soon as they look away.",
                ],
                "Newborn retinas and visual pathways respond best to strong light–dark edges. High-contrast patterns give the developing "
                "visual cortex clear signals to fixate on, building visual attention span, contrast sensitivity and the early "
                "coordination of both eyes on one target.",
                "In Week 1 colour vision and fine detail are still very limited, so bold black-and-white shapes are among the few things "
                "your baby can see clearly. Offering them now gives the visual system meaningful practice during a period of rapid "
                "growth, ahead of smoother eye tracking in Weeks 2–6.",
                "Good signs: a sustained stare, widened eyes, body stillness, pausing mid-suck. Signs of overload: looking away, "
                "blinking, frowning, fussing. Shorter is better. Stop while they're still interested.",
                "Top-down view of a newborn on their back on a cream play mat; parent's hand enters from the right holding a "
                "black-and-white striped card; minimal background.",
                [
                    ("0–3s", "Parent's hand brings the striped card into view and holds it still, slightly right of centre."),
                    ("3–7s", "Baby's eyes shift and lock on the card; a soft focus ring appears around the pupils."),
                    ("7–12s", "Card gently cross-fades to a bullseye pattern; baby keeps looking."),
                    ("12–15s", "Baby looks away; the hand withdraws the card and the frame resets."),
                ],
                [
                    "Distance indicator '20–30 cm' from the eyes to the card",
                    "Focus-ring animation around the baby's eyes when fixation happens",
                    "Note: 'Hold still, wait, swap patterns slowly'",
                ],
                "Pattern swaps are slow cross-fades (1 second); no flashing between black and white.",
                "contrast",
            ),
            ex(
                "w01_heartbeat_hum", 3, "Heartbeat Hum", "language_hearing", 3,
                ["None (your voice)"],
                [
                    "Hold your baby upright against your chest, their ear near your breastbone.",
                    "Hum a simple, low tune slowly. Your chest vibrates and your baby can feel it as well as hear it.",
                    "Sway gently from side to side in time with the hum.",
                    "End by softly saying their name, then pause and listen.",
                ],
                "Humming combines sound, vibration and rhythmic movement, linking hearing with touch and balance. This multisensory input "
                "calms the nervous system and helps the brain begin to recognise musical patterns and the rhythms of speech, the "
                "building blocks of later listening and language.",
                "In Week 1 your baby still prefers sounds and sensations that resemble the womb: low frequencies, rhythmic movement and "
                "your heartbeat. Humming bridges that familiar world and the new one, and it's a calming tool you'll use during "
                "the fussier evenings that often begin around Weeks 2–6.",
                "Good signs: relaxing body, slower breathing, nestling in, eyes softening. If they startle or cry, lower the volume and "
                "slow the sway.",
                "Front three-quarter view of a parent standing and holding a newborn upright against the chest, baby's cheek resting "
                "on the breastbone; soft rose and cream palette.",
                [
                    ("0–3s", "Parent begins humming; small concentric vibration rings appear on the chest."),
                    ("3–7s", "Parent sways gently left; baby's shoulders relax."),
                    ("7–12s", "Parent sways gently right; musical-note shapes drift softly upward and fade."),
                    ("12–15s", "Parent says the baby's name; a small pause icon appears, then the frame returns to the start."),
                ],
                [
                    "Concentric vibration rings at the chest, pulsing slowly",
                    "Side-to-side sway arrow showing a small arc",
                    "Floating pastel music notes",
                ],
                "Sway cycle about 3 seconds per side; notes fade fully before the loop restarts.",
                "song",
            ),
        ],
    ),
    # ------------------------------------------------------------------ WEEK 2
    week(
        2,
        "Week 2: High Contrast & Slow Visual Tracking",
        "Your baby's alert periods are lengthening slightly, and many babies become a bit fussier in the late afternoon or "
        "evening, which is normal. Their eyes can now briefly follow a slow-moving face or bold shape for a short distance, and "
        "neck strength is improving with every lift.",
        "Brief slow tracking practice this week gives the eye muscles and brain circuits a chance to work together before smooth "
        "tracking and binocular coordination mature around Weeks 6–8. Continuing short tummy-time sessions keeps building the "
        "neck strength needed for steady head lifts.",
        [
            ex(
                "w02_slow_horizontal_tracking", 1, "Slow Horizontal Tracking", "sensory_vision", 3,
                ["High-contrast card or your face"],
                [
                    "Lay your baby on their back or hold them semi-reclined facing you when they're calm and alert.",
                    "Hold the card (or your face) 20–30 cm away in the centre until they focus on it.",
                    "Move it very slowly, about 2–3 seconds, a short way toward one side, then pause.",
                    "Bring it back to the centre slowly, pause, then repeat toward the other side.",
                    "Do 3–4 slow passes, then stop.",
                ],
                "Following a slow-moving target trains the eye muscles and the brain's smooth-pursuit circuits, and links what the eyes "
                "see with head movement. This early tracking is the foundation of later skills like following people across a room, "
                "reaching accurately, and eventually reading.",
                "In Week 2 newborn vision is limited to about 20–30 cm and favours high-contrast edges. Slow, short horizontal movements "
                "match what the eyes can follow now, before both eyes learn to converge and track together smoothly in Weeks 6–8.",
                "Good signs: eyes following for a short distance, even in jumps; brief head turning. It's normal for tracking to be jerky "
                "or to stop partway. Stop if they look away, yawn or fuss.",
                "Front view of a newborn on their back on a cream mat; parent's hand holds a black-and-white bullseye card above; "
                "baby's eyes are large and clear.",
                [
                    ("0–3s", "Card held at centre; baby's eyes settle on it."),
                    ("3–7s", "Card slides slowly left along a short arc; baby's eyes follow in small steps."),
                    ("7–12s", "Card pauses, then glides back to centre and on to the right; eyes follow and the head turns slightly."),
                    ("12–15s", "Card returns to centre and rests; the frame resets."),
                ],
                [
                    "Dashed arc arrow showing the slow left-centre-right path",
                    "Distance label '20–30 cm'",
                    "Speed hint: '2–3 seconds per side'",
                ],
                "Movement speed is constant and slow; the loop ends exactly at the centre position.",
                "tracking",
            ),
            ex(
                "w02_reclined_chest_lift", 2, "Reclined Chest Lift Practice", "motor", 3,
                ["None (parent's chest)", "Pillows"],
                [
                    "Recline at about 45° with your baby tummy-down on your chest.",
                    "Place your hands lightly on their back and bottom to keep them stable.",
                    "Call their name softly and smile when they look up.",
                    "Over the session, recline a little further back to make lifting slightly harder.",
                    "End after 2–3 minutes, or sooner if they tire.",
                ],
                "Adjusting the recline angle gradually increases the effect of gravity, progressively loading the neck and upper back "
                "muscles in small, safe steps. This builds strength and endurance for head control and shoulder stability.",
                "In Week 2 your baby is a little stronger than last week but still finds the floor hard. Fine-tuning your recline lets "
                "you offer just the right challenge: enough to build strength, not so much that tummy time becomes stressful.",
                "Good signs: head lifts lasting a second or two, looking at your face, pushing with forearms. Enough: face-planting, "
                "crying, very red face. Awake and supervised only; sleep is always on the back.",
                "Side view of a parent on a sofa gradually leaning further back; baby on the chest; a small angle indicator beside "
                "the parent.",
                [
                    ("0–3s", "Parent reclines at 45°; baby rests on the chest."),
                    ("3–7s", "Parent calls the baby's name; baby lifts the head and looks up."),
                    ("7–12s", "Parent reclines slightly further (angle shifts to about 35°); baby lifts again, a little more effortfully."),
                    ("12–15s", "Baby rests the head down; parent returns to 45° and the frame resets."),
                ],
                [
                    "Angle gauge animating from 45° to 35°",
                    "Glow on the neck and upper back muscles during lifts",
                    "Badge: 'Awake & supervised only'",
                ],
                "Recline changes are slow (3 seconds); the head lift is gentle with easing in and out.",
                "tummy",
            ),
            ex(
                "w02_coo_pause_turns", 3, "Pause-and-Respond Turns", "language_hearing", 3,
                ["None"],
                [
                    "Hold your baby face-to-face during a calm, alert moment.",
                    "When they make any sound (a grunt, sigh or squeak), wait a moment.",
                    "Gently copy the sound back with a warm, surprised face.",
                    "Pause again for 5 seconds, giving them time to 'answer'.",
                ],
                "Responding to your baby's sounds teaches the earliest rule of conversation: I make a sound and something happens. This "
                "serve-and-return interaction strengthens the brain's language and social circuits, encourages your baby to vocalise "
                "more, and builds attention to the human voice.",
                "In Week 2 your baby's sounds are mostly reflexive, but they're already noticing that their sounds get a response. "
                "Starting turn-taking now prepares the brain for deliberate cooing around Weeks 6–8, when back-and-forth 'conversations' "
                "really take off.",
                "Good signs: your baby watches your mouth, quiets after your response, or makes another sound. If they turn away, give "
                "them a rest. This is meant to feel unhurried.",
                "Close-up front view of a parent's face and a newborn's face, held facing each other; soft peach background.",
                [
                    ("0–3s", "Baby makes a small sound, shown as a tiny speech bubble."),
                    ("3–7s", "Parent pauses (pause dots), then copies the sound with a delighted expression."),
                    ("7–12s", "Longer pause; baby watches the parent's mouth."),
                    ("12–15s", "Baby makes another small sound; the frame resets."),
                ],
                [
                    "Alternating speech bubbles: small for baby, peach for parent",
                    "Pause indicator '…5 s'",
                    "Label 'Serve & return'",
                ],
                "Bubbles fade in and out gently; the loop restarts on baby's first sound.",
                "coo",
            ),
        ],
    ),
    # ------------------------------------------------------------------ WEEK 3
    week(
        3,
        "Week 3: Body Awareness & Comfort Movement",
        "Movements still look jerky and the startle reflex is strong, but your baby is beginning to notice their own limbs and the "
        "feel of different touches. Wind and tummy discomfort are common now, and many babies have a predictable fussy period.",
        "Gentle, rhythmic limb movements and varied touch help your baby's brain build a map of their own body (proprioception). "
        "That map supports controlled kicking, reaching and rolling later on. Calm movement routines also give you tools for "
        "comfort during common fussy periods.",
        [
            ex(
                "w03_bicycle_legs_comfort", 1, "Gentle Bicycle Legs", "motor", 3,
                ["Soft blanket or play mat"],
                [
                    "Lay your baby on their back on a soft, flat surface, at least 30 minutes after a feed.",
                    "Hold their lower legs gently just above the ankles.",
                    "Move the legs slowly in a cycling motion, bringing knees toward the tummy one at a time.",
                    "Do 5–6 slow rounds, then rest with knees gently bent toward the tummy for a few seconds.",
                    "Stop immediately if they resist, stiffen or cry.",
                ],
                "Slow alternating leg movements stimulate the hip and knee joints and the muscles around them, giving the brain "
                "proprioceptive feedback about where the legs are. Gentle knee-to-tummy pressure may also help some babies pass wind, "
                "and the reciprocal (alternating) pattern is the same one used later for crawling and walking.",
                "In Week 3 many babies are uncomfortable with wind, and their legs are still mostly tucked in the curled newborn "
                "position. Gentle passive movement now supports comfort and body awareness, and introduces the alternating leg pattern "
                "before your baby starts kicking more deliberately in Weeks 6–10.",
                "Good signs: relaxed legs, interested looks, passing wind, calmer tummy. Never force a movement. If you notice that one "
                "leg seems stiff, clicks or moves very differently from the other, mention it to your pediatrician.",
                "Top-down 45-degree view of a newborn on their back on a sage play mat; parent's hands hold the lower legs; baby wears "
                "a short-sleeved onesie so the legs are visible.",
                [
                    ("0–3s", "Parent's hands gently hold just above the ankles; baby lies relaxed."),
                    ("3–7s", "Right knee bends slowly toward the tummy as the left leg straightens."),
                    ("7–12s", "Legs alternate smoothly through two slow cycling rounds."),
                    ("12–15s", "Both knees rest gently bent toward the tummy, then legs relax back to the start."),
                ],
                [
                    "Circular dashed arrows around each knee showing the cycling path",
                    "Soft glow on the hips and tummy",
                    "Tip: 'Slow and gentle. Stop if baby resists'",
                ],
                "Each cycle takes about 3 seconds; the legs end in the same relaxed position they began in.",
                "legs",
            ),
            ex(
                "w03_hand_unfolding_touch", 2, "Hand-Unfolding Texture Touch", "sensory_vision", 3,
                ["Soft muslin cloth", "Silky scarf"],
                [
                    "Hold your baby in your lap, semi-reclined, during a calm moment.",
                    "Gently stroke the back of their hand. This often helps a tight fist relax and open.",
                    "Slowly brush the soft cloth across their open palm, then the silky scarf, naming each one: 'soft', 'smooth'.",
                    "Let their fingers curl around the fabric if they want to.",
                    "Repeat with the other hand, then stop.",
                ],
                "Different textures on the palm stimulate the many touch receptors in the hands and help integrate the strong palmar "
                "grasp reflex. Encouraging the hand to open supports the transition toward voluntary opening and grasping, and "
                "tactile input contributes to body awareness. (In this curriculum the sensory_vision domain covers all the senses, "
                "including touch.)",
                "In Week 3 hands are usually kept in tight fists because of the grasp reflex. Gentle touch that invites the hands to "
                "open prepares for the open-hand exploration and batting at toys that develop around Weeks 9–12.",
                "Good signs: fingers uncurling, gripping the fabric, focused stillness. Too much: pulling the hand away, fussing. Keep "
                "fabrics clean and out of reach afterwards, and never leave loose cloth near a sleeping baby.",
                "Close-up of a baby's hand in the parent's palm; a pastel muslin cloth brushes across the open palm; warm cream background.",
                [
                    ("0–3s", "The baby's tight fist rests in the parent's hand; the parent's thumb strokes the back of the hand."),
                    ("3–7s", "Fingers slowly uncurl, revealing the palm."),
                    ("7–12s", "Muslin brushes across the palm; tiny ripple rings appear; fingers curl around the cloth."),
                    ("12–15s", "Fingers release; the hand relaxes and the frame returns to the start."),
                ],
                [
                    "Ripple rings at the point of touch",
                    "Labels 'soft' and 'smooth' appear beside each fabric",
                    "Gentle highlight on the palm",
                ],
                "Fabric movement is slow and silky; the hand returns to a relaxed fist at the loop point.",
                "touch",
            ),
            ex(
                "w03_name_song_routine", 3, "Name-Song Routine", "language_hearing", 3,
                ["None"],
                [
                    "Choose one short, simple song and put your baby's name in it.",
                    "Sing it slowly at the same moment each day, such as during the nappy change or before a bath.",
                    "Keep the melody and words the same every time.",
                    "Smile and make eye contact on your baby's name.",
                ],
                "Repetition of the same melody and words helps the brain detect patterns, an essential skill for learning language. "
                "Hearing their name in a predictable, warm context builds early recognition, and a familiar routine song helps your "
                "baby anticipate what comes next, which supports emotional regulation.",
                "In Week 3 your baby is starting to recognise repeated experiences. A consistent song creates a dependable cue at a time "
                "when routines are still forming, and it lays groundwork for responding to their name around 24–36 weeks.",
                "Good signs: calming at the start of the familiar song, focused attention, small movements of excitement. If they're "
                "upset, the song can still soothe. Keep it slow.",
                "Top-down view of a baby on a changing mat; parent leaning over singing; pastel music notes float between them.",
                [
                    ("0–3s", "Parent begins singing; the first notes float up."),
                    ("3–7s", "Baby's name appears in a soft banner; the parent smiles and makes eye contact."),
                    ("7–12s", "Notes keep drifting in a slow wave; baby's arms relax."),
                    ("12–15s", "The song ends with a gentle touch to baby's tummy; the frame resets."),
                ],
                [
                    "Floating pastel music notes",
                    "Banner showing '[Baby's name]' on the name beat",
                    "Small repeat icon: 'Same song, same time'",
                ],
                "Notes rise and fade at a steady pace; the loop resets on the first note.",
                "song",
            ),
        ],
    ),
    # ------------------------------------------------------------------ WEEK 4
    week(
        4,
        "Week 4: First Floor Tummy Time & Early Smiles",
        "Around one month, many babies become more alert to faces and voices, and the first true social smiles may appear in the "
        "coming weeks. Head lifts during tummy time get a little longer, and eyes can follow a moving object both side to side and "
        "a little up and down.",
        "Moving short tummy-time sessions to the floor now begins proper strength training for the neck and shoulders. Responding "
        "warmly to every early expression helps social smiling develop. Together these build the head control and social "
        "engagement that define Weeks 5–8.",
        [
            ex(
                "w04_floor_tummy_minutes", 1, "First Floor Tummy Minutes", "motor", 4,
                ["Firm play mat or blanket on the floor"],
                [
                    "Lay a blanket on a firm, flat floor away from pets and edges.",
                    "Place your baby on their tummy with forearms under the shoulders and elbows slightly in front.",
                    "Lie down on your tummy facing them, eyes at their level, and talk or sing.",
                    "Aim for 1–2 minutes, a few times a day. Several short sessions count.",
                    "Roll them gently onto their back for a rest whenever they've had enough.",
                ],
                "On a flat surface your baby works against full gravity. Lifting the head strengthens the neck extensors, shoulders "
                "and upper back, and bearing weight on the forearms starts shoulder stability for later pushing up, rolling and "
                "crawling. Looking around from this position also links head control with vision.",
                "In Week 4 your baby has built tolerance on your chest and is ready for short floor sessions. Starting now, while "
                "sessions are short and you're down at their level, builds the strength needed for steady head control around Weeks "
                "8–12 and reduces flat spots from time spent on their back.",
                "Good signs: head lifts, turning to the side, pushing through the forearms, looking at you. Fussing is common; try "
                "shorter sessions rather than skipping. Awake and supervised only. Never on a sofa or bed edge.",
                "Floor-level side view of a baby on a cream mat on their tummy with forearms tucked under; parent lies facing the baby "
                "on the opposite side; soft honey light.",
                [
                    ("0–3s", "Baby lies on the tummy with cheek resting on the mat; parent smiles at eye level."),
                    ("3–7s", "Baby pushes slightly on the forearms and lifts the head to about 30°, looking at the parent."),
                    ("7–12s", "Baby holds the lift briefly, turns the head to one side, then lowers slowly."),
                    ("12–15s", "Baby rests; parent offers an encouraging smile; the frame resets."),
                ],
                [
                    "Angle arc showing the head lift (about 30°)",
                    "Glow on the neck, shoulders and upper back",
                    "Timer chip '1–2 min, a few times a day'",
                ],
                "The lift takes 2 seconds and the lower 2 seconds, with soft easing; no bouncing.",
                "tummy",
            ),
            ex(
                "w04_smile_invitation", 2, "Smile Invitation", "social_emotional", 3,
                ["None"],
                [
                    "Wait for a moment when your baby is fed, rested and alert.",
                    "Hold them face-to-face about 20–30 cm away and say their name warmly.",
                    "Smile broadly and keep your face still and bright for a few seconds. Give them time.",
                    "If they smile or brighten, celebrate with a bigger smile and a happy voice.",
                    "If they don't, that's completely fine. Try again at another awake moment.",
                ],
                "Social smiling is your baby's first intentional social signal. Responding to it with delight strengthens the brain "
                "circuits for social reward, emotional connection and communication, and teaches your baby that their expressions "
                "affect the people they love.",
                "In Week 4 many babies are on the verge of their first social smiles, typically between 5 and 10 weeks. Offering lots of "
                "warm, patient face time now gives these smiles the best chance to appear and be reinforced.",
                "Good signs: eyes brightening, mouth movements, wriggling, a first smile. There's a wide normal range for when smiling "
                "begins, so if you have concerns at your baby's check-up, ask your pediatrician.",
                "Close front view of a parent and baby face-to-face; the parent's broad smile is mirrored by the baby's brightening "
                "eyes; peach background.",
                [
                    ("0–3s", "Parent says the baby's name with a warm smile."),
                    ("3–7s", "Pause; the baby's eyes brighten and the mouth begins to curve."),
                    ("7–12s", "Baby breaks into a small smile; the parent's smile grows and small sparkles appear."),
                    ("12–15s", "Both faces relax to a calm look; the frame resets."),
                ],
                [
                    "Sparkle stars when the baby smiles",
                    "Pause dots during the waiting beat",
                    "Note: 'Wait a few seconds. Smiles take time'",
                ],
                "Smile transitions are slow and natural (about 1.5 seconds); sparkles fade fully before the loop.",
                "smile",
            ),
            ex(
                "w04_vertical_tracking", 3, "Up-and-Down Tracking", "sensory_vision", 3,
                ["Small bright or high-contrast toy"],
                [
                    "Lay your baby on their back or hold them semi-reclined.",
                    "Hold the toy 25–30 cm from their face at the centre until they focus on it.",
                    "Move it slowly upward a short distance, pause, then slowly down past the centre.",
                    "Add one slow side-to-side pass at the end.",
                    "Stop after 3–4 movements or when they look away.",
                ],
                "Vertical tracking uses different eye muscles than horizontal tracking. Practising both directions builds balanced eye "
                "control and helps coordinate eye and head movements, which later support reaching and looking around during tummy time.",
                "In Week 4 your baby can follow a target a little further and more smoothly than in Week 2. Adding vertical movement now "
                "rounds out eye-muscle practice ahead of the wide 180° tracking that becomes possible around Weeks 6–8.",
                "Good signs: eyes following up and down, small head movements, sustained interest. Stop if they become fussy or look "
                "away. Brief practice is enough.",
                "Front view of a baby on their back on a cream mat; parent's hand moves a rose-coloured rattle above the face.",
                [
                    ("0–3s", "Toy held at centre; baby's eyes fix on it."),
                    ("3–7s", "Toy rises slowly; baby's eyes and chin tilt slightly upward."),
                    ("7–12s", "Toy glides down past centre; eyes follow downward."),
                    ("12–15s", "Toy returns to centre, makes one slow side pass, and stops; the frame resets."),
                ],
                [
                    "Vertical dashed arrow showing the up-down path",
                    "Distance label '25–30 cm'",
                    "Eye-direction indicator following the toy",
                ],
                "Toy speed stays constant and gentle; the loop resets at centre.",
                "tracking",
            ),
        ],
    ),
]
