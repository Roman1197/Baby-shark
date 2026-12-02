"""Server-generated, parent-facing text in every supported locale.

This is the single source for these strings. The KMP demo backend gets a generated copy
(tools/mock/gen_mock_content.py), so don't duplicate them by hand anywhere else.
"""

from __future__ import annotations

from app.i18n import DEFAULT, plural

MESSAGES: dict[str, dict] = {
    "en": {
        "disclaimer": "These activities support everyday play and development. They don't replace advice from your pediatrician. "
                      "If something about your baby worries you, please check in with them.",
        "budget": {5: "3–5 min", 10: "5–10 min", 15: "10–15 min"},
        "weeks": {"one": "{n} week", "other": "{n} weeks"},
        "days": {"one": "{n} day", "other": "{n} days"},
        "joiner": ", ",
        "adjusted_before": "Your baby is {chrono} old and hasn't reached their due date yet. We'll start from Week 0 activities, using adjusted age.",
        "adjusted_after": "Born {chrono} ago. Activities follow adjusted age: {adjusted}.",
        "week_title": "Week {n}",
        "week_unavailable": "This week isn't available yet",
        "premium_required": "This activity is part of the full plan",
        "push_week_title": "{name} is starting Week {n}",
        "push_week_body": "{title}: a few gentle new activities are ready.",
        "push_trial_title": "Your free trial ends soon",
        "push_trial_body": "No pressure. You can keep the full plan or continue with the free activities.",
        "push_daily_title": "Today's activities for {name} are ready",
        "push_daily_body": "{n} gentle minutes of play, whenever it suits you both.",
        "reset_email_subject": "Your Baby Shark reset code",
        "reset_email_body": "Your Baby Shark password reset code is: {code}\n\nIt works for {minutes} minutes. If you did not ask for it, ignore this e-mail.",
    },
    "he": {
        "disclaimer": "הפעילויות האלה תומכות במשחק ובהתפתחות היומיומיים. הן אינן מחליפות ייעוץ של רופא/ת הילדים. "
                      "אם משהו בתינוק/ת מדאיג אתכם, פנו אליהם.",
        "budget": {5: "3–5 דק׳", 10: "5–10 דק׳", 15: "10–15 דק׳"},
        "weeks": {"one": "שבוע אחד", "two": "שבועיים", "other": "{n} שבועות"},
        "days": {"one": "יום אחד", "two": "יומיים", "other": "{n} ימים"},
        "joiner": " ו־",
        "adjusted_before": "התינוק/ת בן/בת {chrono} ועדיין לא הגיע/ה לתאריך הלידה המשוער. נתחיל מפעילויות שבוע 0 לפי הגיל המתוקן.",
        "adjusted_after": "נולד/ה לפני {chrono}. הפעילויות מותאמות לגיל המתוקן: {adjusted}.",
        "week_title": "שבוע {n}",
        "week_unavailable": "השבוע הזה עדיין לא זמין",
        "premium_required": "הפעילות הזו היא חלק מהתוכנית המלאה",
        "push_week_title": "{name} מתחיל/ה את שבוע {n}",
        "push_week_body": "{title}: מחכות לכם כמה פעילויות עדינות חדשות.",
        "push_trial_title": "תקופת הניסיון שלכם מסתיימת בקרוב",
        "push_trial_body": "בלי לחץ. אפשר להמשיך עם התוכנית המלאה או עם הפעילויות החינמיות.",
        "push_daily_title": "הפעילויות של היום עבור {name} מוכנות",
        "push_daily_body": "{n} דקות של משחק עדין, מתי שנוח לכם.",
        "reset_email_subject": "קוד האיפוס שלכם ב-Baby Shark",
        "reset_email_body": "קוד איפוס הסיסמה שלכם ב-Baby Shark: {code}\n\nהקוד תקף ל-{minutes} דקות. אם לא ביקשתם אותו, אפשר להתעלם מהמייל הזה.",
    },
    "ar": {
        "disclaimer": "تدعم هذه الأنشطة اللعب والنمو اليومي، لكنها لا تُغني عن استشارة طبيب الأطفال. "
                      "إذا كان هناك ما يقلقك بشأن طفلك، يُرجى مراجعة الطبيب.",
        "budget": {5: "3–5 دقائق", 10: "5–10 دقائق", 15: "10–15 دقيقة"},
        "weeks": {"zero": "{n} أسبوع", "one": "أسبوع واحد", "two": "أسبوعان", "few": "{n} أسابيع", "many": "{n} أسبوعًا", "other": "{n} أسبوع"},
        "days": {"zero": "{n} يوم", "one": "يوم واحد", "two": "يومان", "few": "{n} أيام", "many": "{n} يومًا", "other": "{n} يوم"},
        "joiner": " و",
        "adjusted_before": "عمر طفلك {chrono} ولم يصل بعد إلى موعد الولادة المتوقع. سنبدأ بأنشطة الأسبوع 0 وفق العمر المصحَّح.",
        "adjusted_after": "وُلد منذ {chrono}. تتبع الأنشطة العمر المصحَّح: {adjusted}.",
        "week_title": "الأسبوع {n}",
        "week_unavailable": "هذا الأسبوع غير متاح بعد",
        "premium_required": "هذا النشاط جزء من الخطة الكاملة",
        "push_week_title": "{name} يبدأ الأسبوع {n}",
        "push_week_body": "{title}: بعض الأنشطة اللطيفة الجديدة جاهزة.",
        "push_trial_title": "تنتهي فترتك التجريبية المجانية قريبًا",
        "push_trial_body": "لا داعي للعجلة. يمكنك متابعة الخطة الكاملة أو الاستمرار بالأنشطة المجانية.",
        "push_daily_title": "أنشطة اليوم لـ{name} جاهزة",
        "push_daily_body": "{n} دقائق من اللعب اللطيف، في الوقت الذي يناسبكما.",
        "reset_email_subject": "رمز إعادة التعيين في Baby Shark",
        "reset_email_body": "رمز إعادة تعيين كلمة المرور في Baby Shark هو: {code}\n\nيعمل الرمز لمدة {minutes} دقيقة. إذا لم تطلبه، تجاهل هذه الرسالة.",
    },
    "ru": {
        "disclaimer": "Эти занятия поддерживают повседневную игру и развитие, но не заменяют консультацию педиатра. "
                      "Если что-то в состоянии малыша вас беспокоит, обратитесь к врачу.",
        "budget": {5: "3–5 мин", 10: "5–10 мин", 15: "10–15 мин"},
        "weeks": {"one": "{n} неделя", "few": "{n} недели", "many": "{n} недель", "other": "{n} недели"},
        "days": {"one": "{n} день", "few": "{n} дня", "many": "{n} дней", "other": "{n} дня"},
        "joiner": " и ",
        "adjusted_before": "Малышу {chrono}, и он ещё не достиг предполагаемой даты родов. Начнём с занятий недели 0 по скорректированному возрасту.",
        "adjusted_after": "Родился {chrono} назад. Занятия подобраны по скорректированному возрасту: {adjusted}.",
        "week_title": "Неделя {n}",
        "week_unavailable": "Эта неделя пока недоступна",
        "premium_required": "Это занятие входит в полный план",
        "push_week_title": "{name}: начинается неделя {n}",
        "push_week_body": "{title}: вас ждут несколько новых мягких занятий.",
        "push_trial_title": "Пробный период скоро закончится",
        "push_trial_body": "Без спешки: можно продолжить с полным планом или с бесплатными занятиями.",
        "push_daily_title": "Занятия на сегодня для {name} готовы",
        "push_daily_body": "{n} минут спокойной игры — когда вам обоим удобно.",
        "reset_email_subject": "Код для сброса пароля Baby Shark",
        "reset_email_body": "Ваш код для сброса пароля Baby Shark: {code}\n\nОн действует {minutes} минут. Если вы его не запрашивали, просто проигнорируйте это письмо.",
    },
    "es": {
        "disclaimer": "Estas actividades apoyan el juego y el desarrollo diarios. No sustituyen el consejo de tu pediatra. "
                      "Si algo de tu bebé te preocupa, consúltalo con él o ella.",
        "budget": {5: "3–5 min", 10: "5–10 min", 15: "10–15 min"},
        "weeks": {"one": "{n} semana", "other": "{n} semanas"},
        "days": {"one": "{n} día", "other": "{n} días"},
        "joiner": " y ",
        "adjusted_before": "Tu bebé tiene {chrono} y aún no ha llegado a su fecha prevista de parto. Empezaremos con las actividades de la semana 0, según la edad corregida.",
        "adjusted_after": "Nació hace {chrono}. Las actividades siguen la edad corregida: {adjusted}.",
        "week_title": "Semana {n}",
        "week_unavailable": "Esta semana aún no está disponible",
        "premium_required": "Esta actividad forma parte del plan completo",
        "push_week_title": "{name} empieza la semana {n}",
        "push_week_body": "{title}: hay nuevas actividades suaves esperándote.",
        "push_trial_title": "Tu prueba gratuita termina pronto",
        "push_trial_body": "Sin presión: puedes mantener el plan completo o seguir con las actividades gratuitas.",
        "push_daily_title": "Las actividades de hoy para {name} están listas",
        "push_daily_body": "{n} minutos de juego tranquilo, cuando os venga bien.",
        "reset_email_subject": "Tu código para restablecer la contraseña de Baby Shark",
        "reset_email_body": "Tu código para restablecer la contraseña de Baby Shark es: {code}\n\nFunciona durante {minutes} minutos. Si no lo has pedido, ignora este correo.",
    },
    "de": {
        "disclaimer": "Diese Aktivitäten unterstützen das tägliche Spielen und die Entwicklung. Sie ersetzen nicht den Rat deiner Kinderärztin oder deines Kinderarztes. "
                      "Wenn dich etwas an deinem Baby beunruhigt, sprich bitte mit ihnen.",
        "budget": {5: "3–5 Min.", 10: "5–10 Min.", 15: "10–15 Min."},
        "weeks": {"one": "{n} Woche", "other": "{n} Wochen"},
        "days": {"one": "{n} Tag", "other": "{n} Tage"},
        "joiner": " und ",
        "adjusted_before": "Dein Baby ist {chrono} alt und hat den errechneten Geburtstermin noch nicht erreicht. Wir beginnen mit den Aktivitäten von Woche 0 nach korrigiertem Alter.",
        "adjusted_after": "Vor {chrono} geboren. Die Aktivitäten richten sich nach dem korrigierten Alter: {adjusted}.",
        "week_title": "Woche {n}",
        "week_unavailable": "Diese Woche ist noch nicht verfügbar",
        "premium_required": "Diese Aktivität ist Teil des vollständigen Plans",
        "push_week_title": "{name} beginnt Woche {n}",
        "push_week_body": "{title}: Ein paar neue, sanfte Aktivitäten warten auf euch.",
        "push_trial_title": "Deine kostenlose Testphase endet bald",
        "push_trial_body": "Kein Druck: Du kannst den vollständigen Plan behalten oder mit den kostenlosen Aktivitäten weitermachen.",
        "push_daily_title": "Die heutigen Aktivitäten für {name} sind bereit",
        "push_daily_body": "{n} Minuten sanftes Spielen, wann es euch passt.",
        "reset_email_subject": "Dein Baby-Shark-Code zum Zurücksetzen",
        "reset_email_body": "Dein Code zum Zurücksetzen des Baby-Shark-Passworts lautet: {code}\n\nEr gilt {minutes} Minuten. Wenn du ihn nicht angefordert hast, ignoriere diese E-Mail.",
    },
    "fr": {
        "disclaimer": "Ces activités accompagnent le jeu et le développement au quotidien. Elles ne remplacent pas l'avis de votre pédiatre. "
                      "Si quelque chose vous inquiète chez votre bébé, consultez-le.",
        "budget": {5: "3–5 min", 10: "5–10 min", 15: "10–15 min"},
        "weeks": {"one": "{n} semaine", "other": "{n} semaines"},
        "days": {"one": "{n} jour", "other": "{n} jours"},
        "joiner": " et ",
        "adjusted_before": "Votre bébé a {chrono} et n'a pas encore atteint sa date de terme prévue. Nous commencerons par les activités de la semaine 0, selon l'âge corrigé.",
        "adjusted_after": "Né il y a {chrono}. Les activités suivent l'âge corrigé : {adjusted}.",
        "week_title": "Semaine {n}",
        "week_unavailable": "Cette semaine n'est pas encore disponible",
        "premium_required": "Cette activité fait partie du programme complet",
        "push_week_title": "{name} commence la semaine {n}",
        "push_week_body": "{title} : quelques nouvelles activités douces vous attendent.",
        "push_trial_title": "Votre essai gratuit se termine bientôt",
        "push_trial_body": "Aucune pression : vous pouvez garder le programme complet ou continuer avec les activités gratuites.",
        "push_daily_title": "Les activités du jour pour {name} sont prêtes",
        "push_daily_body": "{n} minutes de jeu tout en douceur, quand ça vous convient.",
        "reset_email_subject": "Votre code de réinitialisation Baby Shark",
        "reset_email_body": "Votre code de réinitialisation du mot de passe Baby Shark est : {code}\n\nIl est valable {minutes} minutes. Si vous ne l'avez pas demandé, ignorez cet e-mail.",
    },
    "it": {
        "disclaimer": "Queste attività sostengono il gioco e lo sviluppo quotidiani. Non sostituiscono il parere del pediatra. "
                      "Se qualcosa del tuo bambino ti preoccupa, parlane con lui o lei.",
        "budget": {5: "3–5 min", 10: "5–10 min", 15: "10–15 min"},
        "weeks": {"one": "{n} settimana", "other": "{n} settimane"},
        "days": {"one": "{n} giorno", "other": "{n} giorni"},
        "joiner": " e ",
        "adjusted_before": "Il tuo bambino ha {chrono} e non ha ancora raggiunto la data presunta del parto. Inizieremo dalle attività della settimana 0, secondo l'età corretta.",
        "adjusted_after": "Nato {chrono} fa. Le attività seguono l'età corretta: {adjusted}.",
        "week_title": "Settimana {n}",
        "week_unavailable": "Questa settimana non è ancora disponibile",
        "premium_required": "Questa attività fa parte del piano completo",
        "push_week_title": "{name} inizia la settimana {n}",
        "push_week_body": "{title}: ti aspettano alcune nuove attività delicate.",
        "push_trial_title": "La tua prova gratuita sta per finire",
        "push_trial_body": "Nessuna fretta: puoi mantenere il piano completo o continuare con le attività gratuite.",
        "push_daily_title": "Le attività di oggi per {name} sono pronte",
        "push_daily_body": "{n} minuti di gioco delicato, quando va bene a entrambi.",
        "reset_email_subject": "Il tuo codice di reimpostazione Baby Shark",
        "reset_email_body": "Il tuo codice per reimpostare la password di Baby Shark è: {code}\n\nÈ valido per {minutes} minuti. Se non l'hai richiesto, ignora questa e-mail.",
    },
    "nl": {
        "disclaimer": "Deze activiteiten ondersteunen dagelijks spel en ontwikkeling. Ze vervangen het advies van je kinderarts of het consultatiebureau niet. "
                      "Maak je je zorgen over je baby, neem dan contact met hen op.",
        "budget": {5: "3–5 min", 10: "5–10 min", 15: "10–15 min"},
        "weeks": {"one": "{n} week", "other": "{n} weken"},
        "days": {"one": "{n} dag", "other": "{n} dagen"},
        "joiner": " en ",
        "adjusted_before": "Je baby is {chrono} oud en heeft de uitgerekende datum nog niet bereikt. We beginnen met de activiteiten van week 0, volgens de gecorrigeerde leeftijd.",
        "adjusted_after": "{chrono} geleden geboren. De activiteiten volgen de gecorrigeerde leeftijd: {adjusted}.",
        "week_title": "Week {n}",
        "week_unavailable": "Deze week is nog niet beschikbaar",
        "premium_required": "Deze activiteit hoort bij het volledige plan",
        "push_week_title": "{name} begint aan week {n}",
        "push_week_body": "{title}: er staan een paar nieuwe, rustige activiteiten klaar.",
        "push_trial_title": "Je gratis proefperiode loopt bijna af",
        "push_trial_body": "Geen haast: je kunt het volledige plan houden of doorgaan met de gratis activiteiten.",
        "push_daily_title": "De activiteiten van vandaag voor {name} staan klaar",
        "push_daily_body": "{n} minuten rustig spelen, wanneer het jullie uitkomt.",
        "reset_email_subject": "Je Baby Shark-resetcode",
        "reset_email_body": "Je code om je Baby Shark-wachtwoord te resetten is: {code}\n\nHij werkt {minutes} minuten. Heb je hem niet aangevraagd? Negeer dan deze e-mail.",
    },
}


def msg(locale: str, key: str, **kwargs) -> str:
    table = MESSAGES.get(locale) or MESSAGES[DEFAULT]
    template = table.get(key) or MESSAGES[DEFAULT][key]
    return template.format(**kwargs) if kwargs else template


def budget_label(locale: str, minutes: int) -> str:
    return (MESSAGES.get(locale) or MESSAGES[DEFAULT])["budget"][minutes]


def week_day_label(locale: str, weeks: int, days: int) -> str:
    """'6 weeks, 3 days' in the given locale, with correct plural forms."""
    t = MESSAGES.get(locale) or MESSAGES[DEFAULT]
    return plural(locale, weeks, t["weeks"]) + t["joiner"] + plural(locale, days, t["days"])
