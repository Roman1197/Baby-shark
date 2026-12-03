package com.babyshark.app.data.mock

import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.Plan
import com.babyshark.app.billing.PurchaseResult
import com.babyshark.app.data.api.ApiException
import com.babyshark.app.domain.PasswordPolicy
import com.babyshark.app.data.api.ApiService
import com.babyshark.app.data.api.AppJson
import com.babyshark.app.data.dto.*
import com.babyshark.app.data.local.createDataStore
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.first
import com.babyshark.app.domain.AgeCalculator
import com.babyshark.app.i18n.GeneratedMessages
import com.babyshark.app.i18n.I18n
import kotlinx.coroutines.delay
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.datetime.Clock
import kotlinx.datetime.DateTimeUnit
import kotlinx.datetime.plus
import kotlinx.datetime.toLocalDateTime
import kotlin.time.Duration.Companion.minutes
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.Instant
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.minus
import kotlinx.datetime.todayIn
import kotlinx.serialization.Serializable

/**
 * DEMO MODE ONLY: an on-device stand-in for the FastAPI backend, so the app can be tried with no server.
 *
 * - Content is generated from the backend seed (MockContent.kt).
 * - The rules below are a *test double* of backend/app/domain/{plan,access,progress}.py, kept deliberately
 *   simple. The backend remains the source of truth; don't add product logic here.
 * - State (accounts, babies, completions, trial) is persisted on the device via [MockStore].
 * - Text is localized like the API: the current app language (the Accept-Language the real client sends),
 *   falling back to English per field.
 */
/** The code demo mode accepts for password recovery (no e-mail is sent in demo mode). */
const val DEMO_RESET_CODE = "123456"

class MockApiService(private val store: MockStore, private val latencyMs: Long = 250) : ApiService {

    @Serializable
    data class MockBaby(
        val id: Long, val userEmail: String, val name: String, val birthDate: String,
        val isPremature: Boolean = false, val dueDate: String? = null, val gestationalWeeks: Int? = null,
        val minutes: Int = 10, val goal: String? = null, val challenge: String? = null,
    )

    @Serializable
    data class State(
        val users: Map<String, String> = emptyMap(), // email -> password
        val currentEmail: String? = null,
        val babies: List<MockBaby> = emptyList(),
        val nextBabyId: Long = 1,
        val exerciseDone: Set<String> = emptySet(), // "baby:exercise:week"
        val stepDone: Set<String> = emptySet(), // "baby:step"
        val milestones: Map<String, MilestoneStatus> = emptyMap(), // "baby:milestone"
        val premiumUntilMs: Long? = null,
        val everPurchased: Boolean = false,
        val notificationPrefs: Map<String, NotificationPreferences> = emptyMap(), // email -> prefs
        val pushTokens: Map<String, String> = emptyMap(), // active FCM token -> email
        val exerciseDoneAt: Map<String, Long> = emptyMap(), // "baby:exercise:week" -> when it was ticked (calendar)
        val careLogs: List<MockCareLog> = emptyList(),
        val nextCareId: Long = 1,
    )

    @Serializable
    data class MockCareLog(val babyId: Long, val clientId: String? = null, val log: CareLogOut)

    private val mutex = Mutex()
    private var state: State? = null // loaded lazily on first call

    private suspend fun load(): State {
        val loaded = store.load()?.let { runCatching { AppJson.decodeFromString(State.serializer(), it) }.getOrNull() }
        return loaded ?: seeded()
    }

    /** Fresh install: a demo parent whose baby is 17 days old (Week 2, which has full seed content). */
    private fun seeded(): State {
        val birth = today().minus(DatePeriod(days = 17))
        return State(
            users = mapOf(DEMO_EMAIL to DEMO_PASSWORD),
            babies = listOf(MockBaby(1, DEMO_EMAIL, "Noa", birth.toString(), goal = "daily_play")),
            nextBabyId = 2,
        )
    }

    private suspend fun <T> tx(write: Boolean = false, block: (State) -> Pair<State, T>): T {
        delay(latencyMs)
        return mutex.withLock {
            val current = state ?: load().also { state = it }
            val (next, result) = block(current)
            if (write || next !== current) {
                state = next
                store.save(AppJson.encodeToString(State.serializer(), next))
            }
            result
        }
    }

    // ------------------------------------------------------------------ localization
    private val lang: String get() = I18n.code
    private val msg get() = GeneratedMessages.forLanguage(lang)
    private fun weekDayLabel(w: Int, d: Int) = I18n.strings.weekDay(w, d)
    private fun <T> Map<String, T>.forLang(): T? = this[lang]
    private fun pick(t: String?, en: String) = t?.takeIf { it.isNotBlank() } ?: en
    private fun <E> pickList(t: List<E>?, en: List<E>) = t?.takeIf { it.isNotEmpty() } ?: en

    private fun MockContent.Week.title() = pick(i18n.forLang()?.title, title)
    private fun MockContent.Week.summary() = pick(i18n.forLang()?.summary, summary)
    private fun MockContent.Week.guidance() = pick(i18n.forLang()?.guidance, guidance)
    private fun MockContent.Week.stageNote() = pick(i18n.forLang()?.stageNote, stageNote)

    private fun today(): LocalDate = Clock.System.todayIn(TimeZone.currentSystemDefault())
    private fun now(): Long = Clock.System.now().toEpochMilliseconds()
    private fun token(email: String) = TokenPair("mock-access:$email", "mock-refresh:$email", "parent")

    private fun State.me(): String = currentEmail ?: throw ApiException.Unauthorized()
    private fun State.baby(id: Long): MockBaby =
        babies.firstOrNull { it.id == id && it.userEmail == me() } ?: throw ApiException.Http(404, "Baby not found")
    private fun State.premium(): Boolean = (premiumUntilMs ?: 0) > now()

    // ------------------------------------------------------------------ auth
    override suspend fun register(email: String, password: String): TokenPair = tx(write = true) { s ->
        val e = email.trim().lowercase()
        if (!PasswordPolicy.acceptable(password, e)) throw ApiException.WeakPassword()
        if (e in s.users) throw ApiException.EmailTaken()
        s.copy(users = s.users + (e to password), currentEmail = e) to token(e)
    }

    override suspend fun login(email: String, password: String): TokenPair = tx(write = true) { s ->
        val e = email.trim().lowercase()
        if (s.users[e] != password) throw ApiException.WrongCredentials()
        s.copy(currentEmail = e) to token(e)
    }

    // Demo: Google already checked the person; the e-mail is read from the token without a server check.
    override suspend fun googleSignIn(idToken: String): TokenPair = tx(write = true) { s ->
        val e = googleEmail(idToken) ?: throw ApiException.Http(401, "Google sign-in failed")
        val users = if (e in s.users) s.users else s.users + (e to "\u0000google") // no password signs in to it
        s.copy(users = users, currentEmail = e) to token(e)
    }

    @OptIn(kotlin.io.encoding.ExperimentalEncodingApi::class)
    private fun googleEmail(idToken: String): String? = runCatching {
        val payload = idToken.split(".")[1]
        val json = kotlin.io.encoding.Base64.UrlSafe.withPadding(kotlin.io.encoding.Base64.PaddingOption.ABSENT_OPTIONAL)
            .decode(payload).decodeToString()
        AppJson.parseToJsonElement(json).jsonObject["email"]?.jsonPrimitive?.content?.trim()?.lowercase()
    }.getOrNull()?.takeIf { '@' in it }

    override suspend fun deleteAccount() = tx(write = true) { s ->
        val email = s.me()
        val gone = s.babies.filter { it.userEmail == email }.map { it.id }.toSet()
        val mine = { key: String -> key.substringBefore(":").toLongOrNull() in gone }
        s.copy(
            users = s.users - email, currentEmail = null, babies = s.babies.filterNot { it.id in gone },
            exerciseDone = s.exerciseDone.filterNot(mine).toSet(), stepDone = s.stepDone.filterNot(mine).toSet(),
            milestones = s.milestones.filterKeys { !mine(it) }, exerciseDoneAt = s.exerciseDoneAt.filterKeys { !mine(it) },
            careLogs = s.careLogs.filterNot { it.babyId in gone }, notificationPrefs = s.notificationPrefs - email,
            pushTokens = s.pushTokens.filterValues { it != email },
        ) to Unit
    }

    override suspend fun forgotPassword(email: String) = tx { s -> s to Unit }

    override suspend fun resetPassword(email: String, code: String, newPassword: String) = tx(write = true) { s ->
        val e = email.trim().lowercase()
        // Demo mode sends no e-mail; any account accepts the demo code.
        if (s.users[e] == null || code != DEMO_RESET_CODE) throw ApiException.InvalidCode()
        if (!PasswordPolicy.acceptable(newPassword, e)) throw ApiException.WeakPassword()
        s.copy(users = s.users + (e to newPassword)) to Unit
    }

    // ------------------------------------------------------------------ profile
    override suspend fun babies(): List<Baby> = tx { s -> s to s.babies.filter { it.userEmail == s.me() }.map { it.toDto() } }

    override suspend fun createBaby(body: BabyCreate): Baby = tx(write = true) { s ->
        val b = MockBaby(
            id = s.nextBabyId, userEmail = s.me(), name = body.name.trim(), birthDate = body.birthDate,
            isPremature = body.isPremature, dueDate = body.expectedDueDate.takeIf { body.isPremature },
            minutes = body.preferredMinutes, goal = body.primaryGoal, challenge = body.currentChallenge,
        )
        validate(b)
        s.copy(babies = s.babies + b, nextBabyId = s.nextBabyId + 1) to b.toDto()
    }

    override suspend fun updateBaby(id: Long, body: BabyUpdate): Baby = tx(write = true) { s ->
        val old = s.baby(id)
        val premature = body.isPremature ?: old.isPremature
        val b = old.copy(
            name = body.name ?: old.name,
            birthDate = body.birthDate ?: old.birthDate,
            isPremature = premature,
            dueDate = if (premature) body.expectedDueDate ?: old.dueDate else null,
            gestationalWeeks = if (premature) old.gestationalWeeks else null,
            minutes = body.preferredMinutes ?: old.minutes,
        )
        validate(b)
        s.copy(babies = s.babies.map { if (it.id == id) b else it }) to b.toDto()
    }

    override suspend fun subscription(): Subscription = tx { s ->
        s.me()
        val p = s.premium()
        s to Subscription(
            status = if (p) "trial" else if (s.everPurchased) "expired" else "none",
            expiresAt = s.premiumUntilMs?.let { Instant.fromEpochMilliseconds(it).toString() },
            hasPremium = p,
            appUserId = "demo",
        )
    }

    override suspend fun syncSubscription(): Subscription = subscription()

    override suspend fun registerDevice(body: DeviceRegister) = tx { s -> s to Unit }

    // Push: the demo has no server to send notifications, but it keeps the same state and validation.
    override suspend fun registerPushDevice(body: PushDeviceRegister): PushDeviceOut = tx { s ->
        val email = s.me()
        if (body.platform !in setOf("android", "ios")) throw ApiException.Http(422, "platform must be android or ios")
        s.copy(pushTokens = s.pushTokens + (body.fcmToken to email)) to PushDeviceOut(
            id = (body.fcmToken.hashCode().toLong() and 0x7fffffff), platform = body.platform, deviceId = body.deviceId,
            isActive = true, lastSeenAt = Clock.System.now().toString(),
        )
    }

    override suspend fun unregisterPushDevice(body: PushDeviceUnregister) = tx { s ->
        val email = s.me()
        val owned = s.pushTokens[body.fcmToken] == email
        (if (owned) s.copy(pushTokens = s.pushTokens - body.fcmToken) else s) to Unit
    }

    override suspend fun notificationPreferences(): NotificationPreferences = tx { s ->
        s to (s.notificationPrefs[s.me()] ?: NotificationPreferences())
    }

    override suspend fun updateNotificationPreferences(body: NotificationPreferencesUpdate): NotificationPreferences = tx { s ->
        val email = s.me()
        val hhmm = Regex("^([01]\\d|2[0-3]):[0-5]\\d(:[0-5]\\d)?$")
        listOfNotNull(body.quietHoursStart, body.quietHoursEnd).forEach {
            if (!hhmm.matches(it)) throw ApiException.Http(422, "time must be HH:MM")
        }
        val cur = s.notificationPrefs[email] ?: NotificationPreferences()
        val next = cur.copy(
            weeklyStageEnabled = body.weeklyStageEnabled ?: cur.weeklyStageEnabled,
            dailyExercisesEnabled = body.dailyExercisesEnabled ?: cur.dailyExercisesEnabled,
            quietHoursStart = body.quietHoursStart?.take(5) ?: cur.quietHoursStart,
            quietHoursEnd = body.quietHoursEnd?.take(5) ?: cur.quietHoursEnd,
            timezone = body.timezone ?: cur.timezone,
        )
        s.copy(notificationPrefs = s.notificationPrefs + (email to next)) to next
    }

    // ------------------------------------------------------------------ parent flow
    override suspend fun todayJson(babyId: Long): String = tx { s ->
        val b = s.baby(babyId)
        val age = ageOf(b)
        val week = MockContent.weeks[age.activeWeek]
        val premium = s.premium()
        val budget = when (b.minutes) { 5 -> 5; 15 -> 15; else -> 10 }
        val wAccess = weekAccess(week.number, premium)
        val locked = week.published && wAccess != Unlock.OPEN
        val access = accessOf(week, premium)
        val cards = if (!week.published || locked) emptyList() else
            pickDaily(weekExercises(week), budget, age.dayInWeek).map { card(it, s, b.id, week.number, access.getValue(it.id)) }
        s to AppJson.encodeToString(TodayResponse.serializer(), TodayResponse(
            babyId = b.id, babyName = b.name, age = age.toDto(), weekNumber = week.number,
            weekTitle = week.title().takeIf { week.published }, leapOrStageNote = week.stageNote().takeIf { week.published && !locked && it.isNotBlank() },
            weekPublished = week.published, budgetLabel = msg.budget.getValue(budget), exercises = cards,
            hasPremium = premium, medicalDisclaimer = msg.disclaimer, weekLocked = locked,
            weekUnlock = if (locked) wAccess else Unlock.OPEN, weekUnlockAds = if (locked) weekAds(week.number, premium) else 0,
        ))
    }

    override suspend fun roadmapJson(babyId: Long): String = tx { s ->
        val b = s.baby(babyId)
        val active = ageOf(b).activeWeek
        val premium = s.premium()
        val weeks = MockContent.weeks.map { w ->
            val status = statusOf(w.number, active)
            if (!w.published) WeekSummary(w.number, msg.weekTitle.replace("{n}", "${w.number}"), status, false, 0, 0, 0, 0)
            else {
                val ex = weekExercises(w)
                WeekSummary(
                    weekNumber = w.number, title = w.title(), status = status, isPublished = true,
                    stepsDone = w.steps.count { stepDone(it, s, b.id, w.number) }, stepsTotal = w.steps.size,
                    exercisesDone = ex.count { exDone(s, b.id, it.id, w.number) }, exercisesTotal = ex.size,
                    locked = weekAccess(w.number, premium) != Unlock.OPEN, unlock = weekAccess(w.number, premium),
                    unlockAds = weekAds(w.number, premium),
                )
            }
        }
        val done = s.exerciseDone.mapNotNull { k -> k.split(":").takeIf { it[0] == "${b.id}" } }
        val byId = MockContent.exercises.associateBy { it.id }
        val breakdown = Domain.entries.associate { d ->
            d.name.lowercase() to done.count { byId[it[1].toLong()]?.domain == d }
        }
        s to AppJson.encodeToString(RoadmapResponse.serializer(), RoadmapResponse(
            babyId = b.id, activeWeek = active, weeks = weeks,
            weeksWithActivity = done.map { it[2] }.toSet().size, totalExercisesCompleted = done.size,
            domainBreakdown = breakdown, milestones = MockContent.milestones.map { milestone(it, s, b.id) },
        ))
    }

    override suspend fun weekJson(babyId: Long, week: Int): String = tx { s ->
        s to AppJson.encodeToString(WeekDetailResponse.serializer(), weekResponse(s, babyId, week, openedByAd = false))
    }

    // ------------------------------------------------------------------ calendar and care log
    // Mirror of backend/app/domain/care.py and services/care_service.py (days in the phone's time zone).
    override suspend fun calendarJson(babyId: Long, start: String, end: String): String = tx { s ->
        val b = s.baby(babyId)
        val from = LocalDate.parse(start)
        val to = LocalDate.parse(end)
        val count = to.toEpochDays() - from.toEpochDays() + 1
        if (count < 1 || count > 62) throw ApiException.Http(422, "a calendar range can cover 1 to 62 days")
        val tz = TimeZone.currentSystemDefault()
        fun dayOf(iso: String) = Instant.parse(iso).toLocalDateTime(tz).date
        val byId = MockContent.exercises.associateBy { it.id }
        val done = s.exerciseDoneAt.mapNotNull { (key, at) ->
            val (bid, ex, wk) = key.split(":")
            val e = byId[ex.toLong()] ?: return@mapNotNull null
            if (bid != "${b.id}") return@mapNotNull null
            val t = e.i18n.forLang()
            CalendarExercise(e.id, wk.toInt(), pick(t?.title, e.title), e.domain, e.minutes, Instant.fromEpochMilliseconds(at).toString())
        }
        val logs = s.careLogs.filter { it.babyId == b.id }.map { it.log }
        val days = (0 until count).map { i ->
            val d = from.plus(i, DateTimeUnit.DAY)
            val care = logs.filter { dayOf(it.startedAt) == d }.sortedBy { Instant.parse(it.startedAt) }
            val ex = done.filter { dayOf(it.completedAt) == d }.sortedBy { Instant.parse(it.completedAt) }
            CalendarDay(
                date = d.toString(), exercises = ex, care = care,
                feedings = care.count { it.kind == CareKind.FEEDING }, diapers = care.count { it.kind == CareKind.DIAPER },
                sleepMinutes = care.filter { it.kind == CareKind.SLEEP && it.endedAt != null }.sumOf {
                    ((Instant.parse(it.endedAt!!) - Instant.parse(it.startedAt)).inWholeMinutes).toInt()
                },
                activities = ex.size,
            )
        }
        s to AppJson.encodeToString(CalendarResponse.serializer(), CalendarResponse(b.id, start, end, tz.id, days))
    }

    /** The checks of backend/app/domain/care.py, and the entry with the fields its kind doesn't use cleared. */
    private fun checkedCare(b: MockBaby, id: Long, c: CareLogCreate): CareLogOut {
        fun bad(why: String): Nothing = throw ApiException.Http(422, why)
        val start = runCatching { Instant.parse(c.startedAt) }.getOrElse { bad("started_at is not a time") }
        val end = c.endedAt?.takeIf { c.kind.hasEnd }?.let { runCatching { Instant.parse(it) }.getOrElse { bad("ended_at is not a time") } }
        val soon = Clock.System.now() + 10.minutes
        if (start > soon || (end != null && end > soon)) bad("times can't be in the future")
        if (start.toLocalDateTime(TimeZone.UTC).date < LocalDate.parse(b.birthDate).minus(1, DateTimeUnit.DAY)) bad("before the baby was born")
        if (end != null && (end < start || end - start > (if (c.kind == CareKind.SLEEP) 16 * 60 else 3 * 60).minutes)) bad("length is not possible")
        val note = c.note.trim()
        if (note.length > CareOptions.MAX_NOTE) bad("note too long")
        val feeding = c.kind == CareKind.FEEDING
        if (feeding && c.feedingMethod !in CareOptions.feedingMethods) bad("feeding_method is required")
        if (c.kind == CareKind.DIAPER && c.diaper !in CareOptions.diaperTypes) bad("diaper is required")
        if (c.kind == CareKind.MOOD && c.mood !in CareOptions.moods) bad("mood is required")
        if (c.kind == CareKind.HEALTH && note.isEmpty()) bad("a health entry needs a note")
        val breast = feeding && c.feedingMethod == "breast"
        val amount = c.amountMl.takeIf { feeding && !breast }
        if (amount != null && amount !in 1..CareOptions.MAX_AMOUNT_ML) bad("amount_ml out of range")
        return CareLogOut(
            id = id, kind = c.kind, startedAt = start.toString(), endedAt = end?.toString(),
            feedingMethod = c.feedingMethod.takeIf { feeding }, breastSide = c.breastSide.takeIf { breast },
            amountMl = amount, diaper = c.diaper.takeIf { c.kind == CareKind.DIAPER }, mood = c.mood.takeIf { c.kind == CareKind.MOOD },
            note = note, updatedAt = Clock.System.now().toString(),
        )
    }

    override suspend fun createCareLog(babyId: Long, body: CareLogCreate): CareLogOut = tx(write = true) { s ->
        val b = s.baby(babyId)
        s.careLogs.firstOrNull { it.babyId == b.id && body.clientId != null && it.clientId == body.clientId }
            ?.let { return@tx s to it.log }
        val log = checkedCare(b, s.nextCareId, body)
        s.copy(careLogs = s.careLogs + MockCareLog(b.id, body.clientId, log), nextCareId = s.nextCareId + 1) to log
    }

    override suspend fun updateCareLog(babyId: Long, logId: Long, body: CareLogUpdate): CareLogOut = tx(write = true) { s ->
        val b = s.baby(babyId)
        val old = s.careLogs.firstOrNull { it.babyId == b.id && it.log.id == logId } ?: throw ApiException.Http(404, "Care entry not found")
        val log = checkedCare(b, logId, CareLogCreate(body.kind, body.startedAt, body.endedAt, body.feedingMethod, body.breastSide,
            body.amountMl, body.diaper, body.mood, body.note))
        s.copy(careLogs = s.careLogs.map { if (it === old) it.copy(log = log) else it }) to log
    }

    override suspend fun deleteCareLog(babyId: Long, logId: Long) = tx(write = true) { s ->
        val b = s.baby(babyId)
        if (s.careLogs.none { it.babyId == b.id && it.log.id == logId }) throw ApiException.Http(404, "Care entry not found")
        s.copy(careLogs = s.careLogs.filterNot { it.babyId == b.id && it.log.id == logId }) to Unit
    }

    override suspend fun weekOpenedByAd(babyId: Long, week: Int): WeekDetailResponse = tx { s ->
        if (weekAccess(week, s.premium()) == Unlock.PAID) throw ApiException.PaymentRequired(msg.premiumRequired)
        s to weekResponse(s, babyId, week, openedByAd = true)
    }

    override suspend fun exerciseOpenedByAd(babyId: Long, exerciseId: Long, week: Int): ExerciseCard = tx { s ->
        val b = s.baby(babyId)
        val w = MockContent.weeks.getOrNull(week)?.takeIf { it.published } ?: throw ApiException.Http(404, msg.weekUnavailable)
        val ex = weekExercises(w).firstOrNull { it.id == exerciseId } ?: throw ApiException.Http(404, "Exercise not found")
        if (accessOf(w, s.premium()).getValue(exerciseId) == Unlock.PAID) throw ApiException.PaymentRequired(msg.premiumRequired)
        s to card(ex, s, b.id, week, Unlock.OPEN)
    }

    private fun weekResponse(s: State, babyId: Long, week: Int, openedByAd: Boolean): WeekDetailResponse {
        val b = s.baby(babyId)
        val w = MockContent.weeks.getOrNull(week)?.takeIf { it.published } ?: throw ApiException.Http(404, msg.weekUnavailable)
        val premium = s.premium()
        val wAccess = weekAccess(week, premium)
        val access = accessOf(w, premium, openedByAd = openedByAd && wAccess == Unlock.AD)
        val steps = w.steps.map {
            val t = it.i18n.forLang()
            val hidden = it.exerciseId != null && access[it.exerciseId] != Unlock.OPEN
            StepProgress(it.id, it.order, pick(t?.title, it.title), if (hidden) "" else pick(t?.body, it.description), it.type,
                it.exerciseId, stepDone(it, s, b.id, week))
        }
        val cards = weekExercises(w).map { card(it, s, b.id, week, access.getValue(it.id)) }
        // Like the server: a week that isn't open shows only its title and summary.
        val locked = wAccess == Unlock.PAID || (wAccess == Unlock.AD && !openedByAd)
        return WeekDetailResponse(
            weekNumber = week, title = w.title(), summary = w.summary(), parentGuidance = if (locked) "" else w.guidance(),
            leapOrStageNote = if (locked) "" else w.stageNote(), isPublished = true, status = statusOf(week, ageOf(b).activeWeek),
            steps = if (locked) emptyList() else steps, exercises = if (locked) emptyList() else cards,
            locked = locked, unlock = if (locked) wAccess else Unlock.OPEN, unlockAds = if (locked) weekAds(week, premium) else 0,
            milestones = MockContent.milestones.filter { week in it.start..it.end }.map { milestone(it, s, b.id) },
            stepsDone = steps.count { it.done }, stepsTotal = steps.size,
            exercisesDone = cards.count { it.completed }, exercisesTotal = cards.size, medicalDisclaimer = msg.disclaimer,
        )
    }

    override suspend fun setExerciseDone(babyId: Long, exerciseId: Long, week: Int?, done: Boolean): CompletionOut =
        tx(write = true) { s ->
            val b = s.baby(babyId)
            val ex = MockContent.exercises.firstOrNull { it.id == exerciseId } ?: throw ApiException.Http(404, "Exercise not found")
            val wk = week ?: ageOf(b).activeWeek
            if (done) requireTickAllowed(wk, exerciseId, s.premium())
            val key = "${b.id}:$exerciseId:$wk"
            // Like the server: unticking an exercise also clears its own ticks on linked activity steps that week.
            val linkedSteps = if (done) emptySet() else MockContent.weeks.getOrNull(wk)?.steps.orEmpty()
                .filter { it.type == StepType.ACTIVITY && it.exerciseId == exerciseId }.map { "${b.id}:${it.id}" }.toSet()
            val doneAt = if (!done) s.exerciseDoneAt - key else if (key in s.exerciseDone) s.exerciseDoneAt else s.exerciseDoneAt + (key to now())
            s.copy(exerciseDone = if (done) s.exerciseDone + key else s.exerciseDone - key, stepDone = s.stepDone - linkedSteps,
                exerciseDoneAt = doneAt) to CompletionOut(exerciseId, wk, done)
        }

    override suspend fun setStepDone(babyId: Long, stepId: Long, done: Boolean): StepCompletionOut = tx(write = true) { s ->
        val b = s.baby(babyId)
        val step = MockContent.weeks.flatMap { it.steps }.firstOrNull { it.id == stepId } ?: throw ApiException.Http(404, "Step not found")
        val stepWeek = MockContent.weeks.first { w -> w.steps.any { it.id == stepId } }.number
        if (done) requireTickAllowed(stepWeek, step.exerciseId?.takeIf { step.type == StepType.ACTIVITY }, s.premium())
        val key = "${b.id}:$stepId"
        s.copy(stepDone = if (done) s.stepDone + key else s.stepDone - key) to StepCompletionOut(stepId, done)
    }

    override suspend fun setMilestone(babyId: Long, milestoneId: Long, status: MilestoneStatus): MilestoneStatusOut =
        tx(write = true) { s ->
            val b = s.baby(babyId)
            if (MockContent.milestones.none { it.id == milestoneId }) throw ApiException.Http(404, "Milestone not found")
            s.copy(milestones = s.milestones + ("${b.id}:$milestoneId" to status)) to MilestoneStatusOut(milestoneId, status)
        }

    // ------------------------------------------------------------------ demo billing hooks
    internal suspend fun startTrial(days: Int) = tx(write = true) { s ->
        s.copy(premiumUntilMs = now() + days * 86_400_000L, everPurchased = true) to Unit
    }

    internal suspend fun restore(): Boolean = tx(write = true) { s ->
        if (s.everPurchased && !s.premium()) s.copy(premiumUntilMs = now() + 7 * 86_400_000L) to true
        else s to s.everPurchased
    }

    // ------------------------------------------------------------------ helpers
    private fun ageResult(b: MockBaby) = AgeCalculator.compute(
        LocalDate.parse(b.birthDate), today(), b.isPremature, b.dueDate?.let(LocalDate::parse), b.gestationalWeeks,
    )

    private fun validate(b: MockBaby) {
        val r = runCatching { ageResult(b) }.getOrElse { throw ApiException.Http(422, "Invalid date") }
        if (r is AgeCalculator.Result.Invalid) throw ApiException.Http(422, I18n.strings.ageProblem(r.reason))
    }

    private fun ageOf(b: MockBaby): AgeCalculator.InfantAge =
        (ageResult(b) as? AgeCalculator.Result.Ok)?.age ?: throw ApiException.Http(422, "Baby profile has invalid dates")

    private fun AgeCalculator.InfantAge.toDto() = BabyAge(
        chronological = AgeWeekDay(chronological.weeks, chronological.days, weekDayLabel(chronological.weeks, chronological.days)),
        adjusted = adjusted?.let { AgeWeekDay(it.weeks, it.days, weekDayLabel(it.weeks, it.days)) },
        activeWeek = activeWeek, dayInWeek = dayInWeek, isAdjusted = adjusted != null,
        curriculumComplete = curriculumComplete,
        adjustedNote = adjusted?.let { adj ->
            val chrono = weekDayLabel(chronological.weeks, chronological.days)
            if (beforeDueDate) msg.adjustedBefore.replace("{chrono}", chrono)
            else msg.adjustedAfter.replace("{chrono}", chrono).replace("{adjusted}", weekDayLabel(adj.weeks, adj.days))
        },
    )

    private fun MockBaby.toDto() = Baby(
        id = id, name = name, birthDate = birthDate, isPremature = isPremature, expectedDueDate = dueDate,
        gestationalWeeksAtBirth = gestationalWeeks, preferredMinutes = minutes, primaryGoal = goal,
        currentChallenge = challenge, age = ageOf(this).toDto(),
    )

    // Mirror of backend/app/domain/access.py: weeks 0–10 open (first activity free, the rest by ad), 11–25 opened by
    // an ad with their first two activities (the rest paid), 26–52 opened by two ads, then one ad per activity.
    // Premium opens everything.
    private fun weekAccess(week: Int, premium: Boolean) = if (premium || week <= FREE_WEEKS_LAST) Unlock.OPEN else Unlock.AD

    private fun weekAds(week: Int, premium: Boolean) = when {
        weekAccess(week, premium) != Unlock.AD -> 0
        week <= AD_WEEKS_LAST -> 1
        else -> LATE_WEEK_ADS
    }

    private fun exerciseAccess(week: Int, position: Int, premium: Boolean, openedByAd: Boolean) = when {
        premium -> Unlock.OPEN
        week <= FREE_WEEKS_LAST -> if (position == 1) Unlock.OPEN else Unlock.AD
        week <= AD_WEEKS_LAST -> when {
            position > AD_WEEK_OPEN_ACTIVITIES -> Unlock.PAID
            openedByAd -> Unlock.OPEN
            else -> Unlock.AD
        }
        else -> Unlock.AD  // weeks 26–52: one ad per activity
    }

    private fun accessOf(w: MockContent.Week, premium: Boolean, openedByAd: Boolean = false): Map<Long, Unlock> =
        weekExercises(w).mapIndexed { i, e -> e.id to exerciseAccess(w.number, i + 1, premium, openedByAd) }.toMap()

    private fun requireTickAllowed(week: Int, exerciseId: Long?, premium: Boolean) {
        if (premium) return
        val w = MockContent.weeks.getOrNull(week)?.takeIf { it.published } ?: return
        val paid = weekAccess(week, false) == Unlock.PAID ||
            (exerciseId != null && (accessOf(w, false)[exerciseId] ?: Unlock.PAID) == Unlock.PAID)
        if (paid) throw ApiException.PaymentRequired(msg.premiumRequired)
    }

    private fun weekExercises(w: MockContent.Week): List<MockContent.Ex> {
        val ids = (w.exerciseIds + w.steps.mapNotNull { it.exerciseId }).distinct()
        return ids.mapNotNull { id -> MockContent.exercises.firstOrNull { it.id == id } }
    }

    /** Simplified mirror of backend/app/domain/plan.py: rotate by day, one card per domain first, fit the budget, min 2. */
    private fun pickDaily(all: List<MockContent.Ex>, budget: Int, day: Int): List<MockContent.Ex> {
        if (all.isEmpty()) return emptyList()
        val k = day % all.size
        val ordered = all.drop(k) + all.take(k)
        val picked = mutableListOf<MockContent.Ex>()
        var used = 0
        for (pass in 0..1) for (e in ordered) {
            if (picked.size >= 3) break
            val newDomain = picked.none { it.domain == e.domain }
            if (e !in picked && used + e.minutes <= budget && (pass == 1 || newDomain)) { picked += e; used += e.minutes }
        }
        ordered.filter { it !in picked }.sortedBy { it.minutes }.forEach { if (picked.size < 2) picked += it }
        return picked
    }

    private fun exDone(s: State, baby: Long, ex: Long, week: Int) = "$baby:$ex:$week" in s.exerciseDone

    private fun stepDone(step: MockContent.Step, s: State, baby: Long, week: Int): Boolean =
        "$baby:${step.id}" in s.stepDone ||
            (step.type == StepType.ACTIVITY && step.exerciseId != null && exDone(s, baby, step.exerciseId, week))

    private fun statusOf(week: Int, active: Int) = when {
        week < active -> WeekStatus.PAST
        week == active -> WeekStatus.CURRENT
        else -> WeekStatus.UPCOMING
    }

    private fun card(e: MockContent.Ex, s: State, baby: Long, week: Int, access: Unlock): ExerciseCard {
        val visible = access == Unlock.OPEN
        val t = e.i18n.forLang()
        return ExerciseCard(
            id = e.id, title = pick(t?.title, e.title), shortSummary = if (visible) pick(t?.summary, e.summary) else "",
            durationMinutes = e.minutes, domain = e.domain,
            isFreePreview = e.free, locked = !visible, completed = exDone(s, baby, e.id, week),
            instructions = pickList(t?.instructions, e.instructions).takeIf { visible },
            whatToWatchFor = pick(t?.watchFor, e.watchFor).takeIf { visible },
            materials = pickList(t?.materials, e.materials).takeIf { visible }, mediaUrl = null, animationKey = e.animation,
            unlock = access,
        )
    }

    private fun milestone(m: MockContent.Ms, s: State, baby: Long) = MilestoneItem(
        id = m.id, title = pick(m.i18n.forLang()?.title, m.title), description = pick(m.i18n.forLang()?.description, m.description),
        domain = m.domain, typicalWeekStart = m.start, typicalWeekEnd = m.end, supportiveNote = pick(m.i18n.forLang()?.note, m.note),
        status = s.milestones["$baby:${m.id}"] ?: MilestoneStatus.NOT_YET, relatedWeeks = (m.start..m.end).toList(),
    )

    companion object {
        const val DEMO_EMAIL = "parent@example.com"
        const val DEMO_PASSWORD = "parent12345"
        private const val FREE_WEEKS_LAST = 10
        private const val AD_WEEKS_LAST = 25
        private const val AD_WEEK_OPEN_ACTIVITIES = 2
        private const val LATE_WEEK_ADS = 2
    }
}

/** Where the demo backend keeps its state on the device. */
interface MockStore {
    suspend fun load(): String?
    suspend fun save(json: String)
}

/** Demo billing: "purchases" start a 7-day trial inside the mock backend, so locked content unlocks. */
class MockBillingService(private val api: MockApiService) : BillingService {
    override suspend fun plans() = listOf(
        Plan("annual", "Annual (demo)", "$59.99 / year", "$5.00 / month", trialDays = 7, isAnnual = true),
        Plan("monthly", "Monthly (demo)", "$9.99 / month", null, trialDays = 7, isAnnual = false),
    )

    override suspend fun purchase(planId: String): PurchaseResult {
        api.startTrial(7)
        return PurchaseResult.Success
    }

    override suspend fun restore(): PurchaseResult =
        if (api.restore()) PurchaseResult.Success else PurchaseResult.Failed(I18n.strings.noPreviousPurchases)
}

/** Keeps demo state in its own DataStore file, separate from auth tokens and the response cache. */
class DataStoreMockStore(path: String) : MockStore {
    private val ds = createDataStore(path)
    private val key = stringPreferencesKey("mock_state")

    override suspend fun load(): String? = ds.data.first()[key]

    override suspend fun save(json: String) {
        ds.edit { it[key] = json }
    }
}
