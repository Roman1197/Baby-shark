package com.babyshark.app.data.repository

import com.babyshark.app.cache.BabySharkDb
import com.babyshark.app.data.api.ApiException
import com.babyshark.app.data.api.AppJson
import com.babyshark.app.data.api.ApiService
import com.babyshark.app.data.dto.*
import com.babyshark.app.data.local.TokenStore
import com.babyshark.app.i18n.I18n
import com.babyshark.app.push.PushToken
import com.babyshark.app.push.PushTokens
import kotlinx.datetime.Clock
import kotlinx.datetime.Instant
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime
import kotlinx.serialization.KSerializer

/** Data that may have come from the offline cache. */
data class Loaded<T>(val data: T, val fromCache: Boolean, val savedAtMs: Long?)

/**
 * The single gateway the UI uses for data.
 * - Reads of Today, Roadmap and Week are served from the local cache while fresh ([CachePolicy]); otherwise
 *   they go to the network and fall back to the cache when offline. Every successful read is cached.
 * - Any change to a baby (a tick, a milestone, an edit) or to the subscription makes the cached reads stale.
 * - Writes made while offline are queued in `pending_action` and replayed on the next network read.
 */
private const val ALL = -1L

class AppRepository(
    private val api: ApiService,
    private val db: BabySharkDb,
    val tokens: TokenStore,
) {
    private val q get() = db.cacheQueries
    private fun now() = Clock.System.now().toEpochMilliseconds()

    // When each baby (or everything, key -1) last changed in this app session. Cached reads saved before
    // that are stale. After a restart, offline changes are in pending_action, which also forces the network.
    private val changedAt = mutableMapOf<Long, Long>()
    private fun markChanged(babyId: Long? = null) { changedAt[babyId ?: ALL] = now() }
    private fun changedSince(babyId: Long) = maxOf(changedAt[babyId] ?: 0L, changedAt[ALL] ?: 0L)

    // ---------------------------------------------------------------- session
    suspend fun isSignedIn() = tokens.accessToken() != null
    suspend fun activeBabyId() = tokens.babyId()

    suspend fun register(email: String, password: String) = api.register(email, password).also { save(it) }
    suspend fun login(email: String, password: String) = api.login(email, password).also { save(it) }
    suspend fun googleSignIn(idToken: String) = api.googleSignIn(idToken).also { save(it) }
    suspend fun forgotPassword(email: String) = api.forgotPassword(email)
    suspend fun resetPassword(email: String, code: String, newPassword: String) = api.resetPassword(email, code, newPassword)
    private suspend fun save(p: TokenPair) = tokens.saveTokens(p.accessToken, p.refreshToken)

    /** Delete the account on the server, then forget it on this phone like a sign-out. */
    suspend fun deleteAccount() {
        PushTokens.current.value?.let { t -> runCatching { api.unregisterPushDevice(PushDeviceUnregister(t.token)) } }
        api.deleteAccount()
        lastPushRegistration = null
        changedAt.clear()
        tokens.clear()
        q.clearResponses()
        q.clearActions()
    }

    suspend fun signOut() {
        // Stop this parent's notifications on this phone before the account is forgotten.
        PushTokens.current.value?.let { t -> runCatching { api.unregisterPushDevice(PushDeviceUnregister(t.token)) } }
        lastPushRegistration = null
        changedAt.clear()
        tokens.clear()
        q.clearResponses()
        q.clearActions()
    }

    // ---------------------------------------------------------------- push notifications
    private var lastPushRegistration: Pair<String, String>? = null // (token, locale) last sent

    /** Sends the FCM token to the backend once per (token, language). Returns false when it couldn't. */
    suspend fun syncPushToken(token: PushToken): Boolean {
        if (!isSignedIn()) return false
        val key = token.token to lang
        if (lastPushRegistration == key) return true
        return runCatching {
            api.registerPushDevice(PushDeviceRegister(token.platform, token.token, tokens.installId(), lang))
        }.onSuccess { lastPushRegistration = key }.isSuccess
    }

    suspend fun notificationPreferences(): NotificationPreferences = api.notificationPreferences()
    suspend fun updateNotificationPreferences(body: NotificationPreferencesUpdate): NotificationPreferences =
        api.updateNotificationPreferences(body)

    // ---------------------------------------------------------------- babies
    suspend fun createBaby(body: BabyCreate): Baby = api.createBaby(body).also { tokens.saveBabyId(it.id) }

    // Account data: always asked from the server (force), the cache is only the offline fallback.
    suspend fun babies(): Loaded<List<Baby>> =
        cached("babies:$lang", kotlinx.serialization.builtins.ListSerializer(Baby.serializer()), ALL, 0, force = true) {
            AppJson.encodeToString(kotlinx.serialization.builtins.ListSerializer(Baby.serializer()), api.babies())
        }

    suspend fun updateBaby(id: Long, body: BabyUpdate): Baby = api.updateBaby(id, body).also { markChanged(id) }
    suspend fun subscription(): Subscription = api.subscription()
    // A purchase or restore unlocks cards: every cached read must be fetched again.
    suspend fun syncSubscription(): Subscription = api.syncSubscription().also { markChanged() }

    /**
     * At launch and after login: the stored baby if the account still has it, otherwise the account's first baby,
     * or null when it has none. Offline, the stored baby is kept (its screens come from the cache).
     */
    suspend fun ensureActiveBaby(): Long? {
        val stored = tokens.babyId()
        val babies = try {
            api.babies()
        } catch (e: ApiException) {
            if (e is ApiException.Offline || (e is ApiException.Http && e.code >= 500)) return stored
            throw e
        }
        if (stored != null && babies.any { it.id == stored }) return stored
        val first = babies.firstOrNull() ?: return null
        tokens.saveBabyId(first.id)
        return first.id
    }

    // ---------------------------------------------------------------- parent flow reads
    // Cache keys include the language, so offline content matches the language it was saved in.
    private val lang get() = I18n.code
    // force = true skips the freshness check (a manual retry or refresh).
    suspend fun today(babyId: Long, force: Boolean = false) =
        cached("today:$babyId:$lang", TodayResponse.serializer(), babyId, CachePolicy.TODAY_MS, force) { api.todayJson(babyId) }
    suspend fun roadmap(babyId: Long, force: Boolean = false) =
        cached("roadmap:$babyId:$lang", RoadmapResponse.serializer(), babyId, CachePolicy.ROADMAP_MS, force) { api.roadmapJson(babyId) }
    suspend fun week(babyId: Long, week: Int, force: Boolean = false) =
        cached("week:$babyId:$week:$lang", WeekDetailResponse.serializer(), babyId, CachePolicy.WEEK_MS, force) {
            api.weekJson(babyId, week)
        }

    /**
     * The calendar from [start] to [end] (ISO dates). Entries saved while offline and not sent yet are shown on
     * their day, marked pending (negative id), so a quick log shows up straight away.
     */
    suspend fun calendar(babyId: Long, start: LocalDate, end: LocalDate, force: Boolean = false): Loaded<CalendarResponse> {
        val loaded = cached("calendar:$babyId:$start:$end:$lang", CalendarResponse.serializer(), babyId,
            CachePolicy.TODAY_MS, force) { api.calendarJson(babyId, start.toString(), end.toString()) }
        val tz = TimeZone.currentSystemDefault()
        val waiting = q.pendingActions().executeAsList()
            .filter { it.kind == "care_create" && it.baby_id == babyId }
            .mapNotNull { a ->
                runCatching { AppJson.decodeFromString(CareLogCreate.serializer(), a.action_value ?: "") }.getOrNull()
                    ?.let { c -> -a.id to c }
            }
        if (waiting.isEmpty()) return loaded
        val days = loaded.data.days.map { day ->
            val mine = waiting.filter { (_, c) ->
                runCatching { Instant.parse(c.startedAt).toLocalDateTime(tz).date.toString() == day.date }.getOrDefault(false)
            }.map { (id, c) ->
                CareLogOut(id, c.kind, c.startedAt, c.endedAt, c.feedingMethod, c.breastSide, c.amountMl, c.diaper, c.mood, c.note)
            }
            if (mine.isEmpty()) day else day.copy(
                care = (day.care + mine).sortedBy { it.startedAt },
                feedings = day.feedings + mine.count { it.kind == CareKind.FEEDING },
                diapers = day.diapers + mine.count { it.kind == CareKind.DIAPER },
            )
        }
        return loaded.copy(data = loaded.data.copy(days = days))
    }

    /** Returns true if it was sent now, false if it was queued for later (shown as pending meanwhile). */
    suspend fun saveCareLog(babyId: Long, body: CareLogCreate): Boolean {
        val withId = if (body.clientId != null) body else body.copy(clientId = newClientId())
        return sendOrQueue("care_create", babyId, 0, null, AppJson.encodeToString(CareLogCreate.serializer(), withId)) {
            api.createCareLog(babyId, withId)
        }
    }

    suspend fun updateCareLog(babyId: Long, logId: Long, body: CareLogUpdate): Boolean =
        sendOrQueue("care_update", babyId, logId, null, AppJson.encodeToString(CareLogUpdate.serializer(), body)) {
            api.updateCareLog(babyId, logId, body)
        }

    suspend fun deleteCareLog(babyId: Long, logId: Long): Boolean =
        sendOrQueue("care_delete", babyId, logId, null, null) { api.deleteCareLog(babyId, logId) }

    private fun newClientId(): String =
        "c" + now().toString(36) + (1..12).map { "0123456789abcdefghijklmnopqrstuvwxyz"[kotlin.random.Random.nextInt(36)] }.joinToString("")

    // Opened by a rewarded ad: never cached, so opening it again needs another ad.
    suspend fun weekOpenedByAd(babyId: Long, week: Int): WeekDetailResponse = api.weekOpenedByAd(babyId, week)
    suspend fun exerciseOpenedByAd(babyId: Long, exerciseId: Long, week: Int): ExerciseCard =
        api.exerciseOpenedByAd(babyId, exerciseId, week)

    private suspend fun <T> cached(
        key: String, serializer: KSerializer<T>, babyId: Long, maxAgeMs: Long, force: Boolean, fetch: suspend () -> String,
    ): Loaded<T> {
        if (!force) {
            val row = q.getResponse(key).executeAsOneOrNull()
            if (row != null && CachePolicy.isFresh(
                    savedAtMs = row.saved_at_epoch_ms, nowMs = now(), maxAgeMs = maxAgeMs,
                    changedAtMs = changedSince(babyId), hasPendingWrites = q.pendingActions().executeAsList().isNotEmpty(),
                )
            ) {
                runCatching { return Loaded(AppJson.decodeFromString(serializer, row.json), fromCache = false, savedAtMs = null) }
                // An unreadable row (older app version's format) falls through to the network.
            }
        }
        return try {
            flushPending()
            val json = fetch()
            q.putResponse(key, json, now())
            Loaded(AppJson.decodeFromString(serializer, json), fromCache = false, savedAtMs = null)
        } catch (e: ApiException.Offline) {
            val row = q.getResponse(key).executeAsOneOrNull() ?: throw e
            Loaded(AppJson.decodeFromString(serializer, row.json), fromCache = true, savedAtMs = row.saved_at_epoch_ms)
        }
    }

    // ---------------------------------------------------------------- writes (with offline queue)
    /** Returns true if it was sent now, false if it was queued for later. */
    suspend fun setExerciseDone(babyId: Long, exerciseId: Long, week: Int?, done: Boolean): Boolean =
        sendOrQueue(if (done) "exercise_complete" else "exercise_uncomplete", babyId, exerciseId, week, null) {
            api.setExerciseDone(babyId, exerciseId, week, done)
        }

    suspend fun setStepDone(babyId: Long, stepId: Long, done: Boolean): Boolean =
        sendOrQueue(if (done) "step_complete" else "step_uncomplete", babyId, stepId, null, null) {
            api.setStepDone(babyId, stepId, done)
        }

    suspend fun setMilestone(babyId: Long, milestoneId: Long, status: MilestoneStatus): Boolean =
        sendOrQueue("milestone_status", babyId, milestoneId, null, status.wire) {
            api.setMilestone(babyId, milestoneId, status)
        }

    private suspend fun sendOrQueue(
        kind: String, babyId: Long, target: Long, week: Int?, value: String?, send: suspend () -> Unit,
    ): Boolean = try {
        send()
        true
    } catch (e: ApiException) {
        // Offline, a server hiccup or a sign-in to renew: keep the tick and send it later. A real rejection
        // (402 locked, 404 gone) is shown to the parent.
        if (!e.isTemporary) throw e
        q.enqueue(kind, babyId, target, week?.toLong(), value, now())
        false
    } finally {
        markChanged(babyId) // sent or queued, the cached screens no longer match
    }

    private suspend fun flushPending() {
        for (a in q.pendingActions().executeAsList()) {
            try {
                val week = a.week_number?.toInt()
                when (a.kind) {
                    "exercise_complete" -> api.setExerciseDone(a.baby_id, a.target_id, week, true)
                    "exercise_uncomplete" -> api.setExerciseDone(a.baby_id, a.target_id, week, false)
                    "step_complete" -> api.setStepDone(a.baby_id, a.target_id, true)
                    "step_uncomplete" -> api.setStepDone(a.baby_id, a.target_id, false)
                    "milestone_status" -> MilestoneStatus.entries.firstOrNull { it.wire == a.action_value }
                        ?.let { api.setMilestone(a.baby_id, a.target_id, it) }
                    "care_create" -> a.action_value?.let {
                        api.createCareLog(a.baby_id, AppJson.decodeFromString(CareLogCreate.serializer(), it))
                    }
                    "care_update" -> a.action_value?.let {
                        api.updateCareLog(a.baby_id, a.target_id, AppJson.decodeFromString(CareLogUpdate.serializer(), it))
                    }
                    "care_delete" -> api.deleteCareLog(a.baby_id, a.target_id)
                }
                q.deleteAction(a.id)
            } catch (e: ApiException) {
                // Offline, a 5xx or a 401 keeps the queue (in order) for the next try. Only a real rejection
                // (404 deleted, 402 locked) drops that one action.
                if (e.isTemporary) return
                q.deleteAction(a.id)
            }
        }
    }
}
