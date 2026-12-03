package com.babyshark.app.data.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject

// Mirrors backend/app/schemas/{auth,baby,parent}.py. Contract-first: change the backend schema first.
// Unknown fields are ignored (Json { ignoreUnknownKeys = true }), so additive backend changes are safe.

@Serializable
enum class Domain {
    @SerialName("motor") MOTOR,
    @SerialName("sensory") SENSORY,
    @SerialName("language") LANGUAGE,
    @SerialName("social") SOCIAL;
    // Display names: Strings.domain(d)
}

@Serializable
enum class MilestoneStatus(val wire: String) {
    @SerialName("not_yet") NOT_YET("not_yet"),
    @SerialName("in_progress") IN_PROGRESS("in_progress"),
    @SerialName("achieved") ACHIEVED("achieved");
    // Display names: Strings.milestoneStatus(s)
}

@Serializable
enum class StepType {
    @SerialName("activity") ACTIVITY,
    @SerialName("check_in") CHECK_IN,
    @SerialName("milestone_focus") MILESTONE_FOCUS,
}

/** How locked content opens: [OPEN] shown, [AD] a rewarded ad opens it each time, [PAID] the full plan only. */
@Serializable
enum class Unlock {
    @SerialName("open") OPEN,
    @SerialName("ad") AD,
    @SerialName("paid") PAID,
}

@Serializable
enum class WeekStatus {
    @SerialName("past") PAST,
    @SerialName("current") CURRENT,
    @SerialName("upcoming") UPCOMING,
}

// ---------------- auth
@Serializable data class RegisterRequest(val email: String, val password: String)
@Serializable data class LoginRequest(val email: String, val password: String)
/** Sign in with Google: the ID token Google gave the app for our Web client id. */
@Serializable data class GoogleSignInRequest(@SerialName("id_token") val idToken: String)
@Serializable data class RefreshRequest(@SerialName("refresh_token") val refreshToken: String)
@Serializable data class ForgotPasswordRequest(val email: String)
@Serializable data class ResetPasswordRequest(
    val email: String,
    val code: String,
    @SerialName("new_password") val newPassword: String,
)

@Serializable
data class TokenPair(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    val role: String,
)

// ---------------- baby
@Serializable data class AgeWeekDay(val weeks: Int, val days: Int, val label: String)

@Serializable
data class BabyAge(
    val chronological: AgeWeekDay,
    val adjusted: AgeWeekDay? = null,
    @SerialName("active_week") val activeWeek: Int,
    @SerialName("day_in_week") val dayInWeek: Int,
    @SerialName("is_adjusted") val isAdjusted: Boolean,
    @SerialName("curriculum_complete") val curriculumComplete: Boolean,
    @SerialName("adjusted_note") val adjustedNote: String? = null,
)

@Serializable
data class Baby(
    val id: Long,
    val name: String,
    @SerialName("birth_date") val birthDate: String, // ISO yyyy-MM-dd
    @SerialName("is_premature") val isPremature: Boolean,
    @SerialName("expected_due_date") val expectedDueDate: String? = null,
    @SerialName("gestational_weeks_at_birth") val gestationalWeeksAtBirth: Int? = null,
    @SerialName("preferred_minutes") val preferredMinutes: Int,
    @SerialName("primary_goal") val primaryGoal: String? = null,
    @SerialName("current_challenge") val currentChallenge: String? = null,
    val age: BabyAge,
)

@Serializable
data class BabyCreate(
    val name: String,
    @SerialName("birth_date") val birthDate: String,
    @SerialName("is_premature") val isPremature: Boolean = false,
    @SerialName("expected_due_date") val expectedDueDate: String? = null,
    @SerialName("preferred_minutes") val preferredMinutes: Int = 10,
    @SerialName("primary_goal") val primaryGoal: String? = null,
    @SerialName("current_challenge") val currentChallenge: String? = null,
)

/** PATCH body. Null fields are omitted (explicitNulls = false), so they aren't changed. */
@Serializable
data class BabyUpdate(
    val name: String? = null,
    @SerialName("birth_date") val birthDate: String? = null,
    @SerialName("is_premature") val isPremature: Boolean? = null,
    @SerialName("expected_due_date") val expectedDueDate: String? = null,
    @SerialName("preferred_minutes") val preferredMinutes: Int? = null,
)

@Serializable
data class Subscription(
    val status: String,
    @SerialName("product_id") val productId: String? = null,
    @SerialName("expires_at") val expiresAt: String? = null,
    @SerialName("has_premium") val hasPremium: Boolean,
    // RevenueCat appUserID for this account (BillingService.identify)
    @SerialName("app_user_id") val appUserId: String? = null,
)

@Serializable
data class DeviceRegister(
    val platform: String,
    val token: String,
    @SerialName("weekly_updates") val weeklyUpdates: Boolean = true,
    @SerialName("daily_reminder") val dailyReminder: Boolean = true,
)

// ---------------- push notifications (backend/app/schemas/notifications.py)
@Serializable
data class PushDeviceRegister(
    val platform: String, // android | ios
    @SerialName("fcm_token") val fcmToken: String,
    @SerialName("device_id") val deviceId: String? = null,
    val locale: String = "en",
)

@Serializable
data class PushDeviceUnregister(@SerialName("fcm_token") val fcmToken: String)

@Serializable
data class PushDeviceOut(
    val id: Long,
    val platform: String,
    @SerialName("device_id") val deviceId: String? = null,
    @SerialName("is_active") val isActive: Boolean,
    @SerialName("last_seen_at") val lastSeenAt: String,
)

@Serializable
data class NotificationPreferences(
    @SerialName("weekly_stage_enabled") val weeklyStageEnabled: Boolean = true,
    @SerialName("daily_exercises_enabled") val dailyExercisesEnabled: Boolean = true,
    @SerialName("quiet_hours_start") val quietHoursStart: String = "21:30", // "HH:MM" local time
    @SerialName("quiet_hours_end") val quietHoursEnd: String = "08:30",
    val timezone: String = "UTC",
)

/** PATCH body: null fields are left out (AppJson has explicitNulls = false), so they stay unchanged. */
@Serializable
data class NotificationPreferencesUpdate(
    @SerialName("weekly_stage_enabled") val weeklyStageEnabled: Boolean? = null,
    @SerialName("daily_exercises_enabled") val dailyExercisesEnabled: Boolean? = null,
    @SerialName("quiet_hours_start") val quietHoursStart: String? = null,
    @SerialName("quiet_hours_end") val quietHoursEnd: String? = null,
    val timezone: String? = null,
)

// ---------------- parent flow
@Serializable
data class ExerciseCard(
    val id: Long,
    val title: String,
    @SerialName("short_summary") val shortSummary: String,
    @SerialName("duration_minutes") val durationMinutes: Int,
    val domain: Domain,
    @SerialName("is_free_preview") val isFreePreview: Boolean,
    val locked: Boolean,
    val completed: Boolean,
    val instructions: List<String>? = null,
    @SerialName("what_to_watch_for") val whatToWatchFor: String? = null,
    val materials: List<String>? = null,
    @SerialName("media_url") val mediaUrl: String? = null,
    @SerialName("animation_key") val animationKey: String? = null,
    val unlock: Unlock = Unlock.OPEN,
)

@Serializable
data class TodayResponse(
    @SerialName("baby_id") val babyId: Long,
    @SerialName("baby_name") val babyName: String,
    val age: BabyAge,
    @SerialName("week_number") val weekNumber: Int,
    @SerialName("week_title") val weekTitle: String? = null,
    @SerialName("leap_or_stage_note") val leapOrStageNote: String? = null,
    @SerialName("week_published") val weekPublished: Boolean,
    @SerialName("budget_label") val budgetLabel: String,
    val exercises: List<ExerciseCard>,
    @SerialName("has_premium") val hasPremium: Boolean,
    @SerialName("medical_disclaimer") val medicalDisclaimer: String,
    /** The current week is part of the full plan: no activities are sent. */
    @SerialName("week_locked") val weekLocked: Boolean = false,
    @SerialName("week_unlock") val weekUnlock: Unlock = Unlock.OPEN,
    /** Ads in a row that open the week: 1 in weeks 11–25, 2 in weeks 26–52. */
    @SerialName("week_unlock_ads") val weekUnlockAds: Int = 0,
)

@Serializable
data class StepProgress(
    val id: Long,
    @SerialName("step_order") val stepOrder: Int,
    val title: String,
    val description: String,
    @SerialName("step_type") val stepType: StepType,
    @SerialName("exercise_id") val exerciseId: Long? = null,
    val done: Boolean,
)

@Serializable
data class MilestoneItem(
    val id: Long,
    val title: String,
    val description: String,
    val domain: Domain,
    @SerialName("typical_week_start") val typicalWeekStart: Int,
    @SerialName("typical_week_end") val typicalWeekEnd: Int,
    @SerialName("supportive_note") val supportiveNote: String,
    val status: MilestoneStatus,
    @SerialName("related_weeks") val relatedWeeks: List<Int> = emptyList(),
)

@Serializable
data class WeekSummary(
    @SerialName("week_number") val weekNumber: Int,
    val title: String,
    val status: WeekStatus,
    @SerialName("is_published") val isPublished: Boolean,
    @SerialName("steps_done") val stepsDone: Int,
    @SerialName("steps_total") val stepsTotal: Int,
    @SerialName("exercises_done") val exercisesDone: Int,
    @SerialName("exercises_total") val exercisesTotal: Int,
    val locked: Boolean = false,
    val unlock: Unlock = Unlock.OPEN,
    @SerialName("unlock_ads") val unlockAds: Int = 0,
)

@Serializable
data class RoadmapResponse(
    @SerialName("baby_id") val babyId: Long,
    @SerialName("active_week") val activeWeek: Int,
    val weeks: List<WeekSummary>,
    @SerialName("weeks_with_activity") val weeksWithActivity: Int,
    @SerialName("total_exercises_completed") val totalExercisesCompleted: Int,
    @SerialName("domain_breakdown") val domainBreakdown: Map<String, Int>,
    val milestones: List<MilestoneItem>,
)

@Serializable
data class WeekDetailResponse(
    @SerialName("week_number") val weekNumber: Int,
    val title: String,
    val summary: String,
    @SerialName("parent_guidance") val parentGuidance: String,
    @SerialName("leap_or_stage_note") val leapOrStageNote: String,
    @SerialName("is_published") val isPublished: Boolean,
    val status: WeekStatus,
    val steps: List<StepProgress>,
    val exercises: List<ExerciseCard>,
    val milestones: List<MilestoneItem>,
    @SerialName("steps_done") val stepsDone: Int,
    @SerialName("steps_total") val stepsTotal: Int,
    @SerialName("exercises_done") val exercisesDone: Int,
    @SerialName("exercises_total") val exercisesTotal: Int,
    @SerialName("medical_disclaimer") val medicalDisclaimer: String,
    /** Not open to this parent: guidance, steps and activities are empty; the totals still count them. */
    val locked: Boolean = false,
    val unlock: Unlock = Unlock.OPEN,
    /** Ads in a row that open the week: 1 in weeks 11–25, 2 in weeks 26–52. */
    @SerialName("unlock_ads") val unlockAds: Int = 0,
)

@Serializable
data class CompletionOut(
    @SerialName("exercise_id") val exerciseId: Long,
    @SerialName("week_number") val weekNumber: Int,
    val completed: Boolean,
)

@Serializable data class StepCompletionOut(@SerialName("step_id") val stepId: Long, val done: Boolean)
@Serializable data class MilestoneStatusUpdate(val status: MilestoneStatus)
@Serializable data class MilestoneStatusOut(@SerialName("milestone_id") val milestoneId: Long, val status: MilestoneStatus)
@Serializable data class ErrorBody(val detail: kotlinx.serialization.json.JsonElement? = null)

// Calendar tab: daily care entries and the calendar (backend/app/schemas/care.py). Rules: backend/app/domain/care.py.

@Serializable
enum class CareKind {
    @SerialName("feeding") FEEDING,
    @SerialName("diaper") DIAPER,
    @SerialName("sleep") SLEEP,
    @SerialName("play") PLAY,
    @SerialName("mood") MOOD,
    @SerialName("health") HEALTH;

    /** Kinds that can have an end time (and so a length). */
    val hasEnd: Boolean get() = this == FEEDING || this == SLEEP || this == PLAY
}

/** Values the server accepts for the option fields (same lists as backend/app/domain/care.py). */
object CareOptions {
    val feedingMethods = listOf("breast", "bottle", "solids")
    val breastSides = listOf("left", "right", "both")
    val diaperTypes = listOf("wet", "dirty", "both")
    val moods = listOf("happy", "calm", "fussy", "crying")
    const val MAX_NOTE = 500
    const val MAX_AMOUNT_ML = 1000
}

@Serializable
data class CareLogCreate(
    val kind: CareKind,
    @SerialName("started_at") val startedAt: String,
    @SerialName("ended_at") val endedAt: String? = null,
    @SerialName("feeding_method") val feedingMethod: String? = null,
    @SerialName("breast_side") val breastSide: String? = null,
    @SerialName("amount_ml") val amountMl: Int? = null,
    val diaper: String? = null,
    val mood: String? = null,
    val note: String = "",
    /** Set for every save, so an entry sent again after being offline is kept once. */
    @SerialName("client_id") val clientId: String? = null,
)

/** PATCH body. The app always sends every field, so a field set to null on screen is cleared on the server. */
@Serializable
data class CareLogUpdate(
    val kind: CareKind,
    @SerialName("started_at") val startedAt: String,
    @SerialName("ended_at") val endedAt: String? = null,
    @SerialName("feeding_method") val feedingMethod: String? = null,
    @SerialName("breast_side") val breastSide: String? = null,
    @SerialName("amount_ml") val amountMl: Int? = null,
    val diaper: String? = null,
    val mood: String? = null,
    val note: String = "",
) {
    /** The JSON the server gets: nulls written out (the app's JSON settings would otherwise leave them out). */
    fun toPatchJson(): JsonObject = buildJsonObject {
        fun s(v: String?) = v?.let(::JsonPrimitive) ?: JsonNull
        put("kind", JsonPrimitive(kind.name.lowercase()))
        put("started_at", JsonPrimitive(startedAt))
        put("ended_at", s(endedAt))
        put("feeding_method", s(feedingMethod))
        put("breast_side", s(breastSide))
        put("amount_ml", amountMl?.let(::JsonPrimitive) ?: JsonNull)
        put("diaper", s(diaper))
        put("mood", s(mood))
        put("note", JsonPrimitive(note))
    }
}

@Serializable
data class CareLogOut(
    val id: Long,
    val kind: CareKind,
    @SerialName("started_at") val startedAt: String,
    @SerialName("ended_at") val endedAt: String? = null,
    @SerialName("feeding_method") val feedingMethod: String? = null,
    @SerialName("breast_side") val breastSide: String? = null,
    @SerialName("amount_ml") val amountMl: Int? = null,
    val diaper: String? = null,
    val mood: String? = null,
    val note: String = "",
    @SerialName("updated_at") val updatedAt: String = "",
) {
    /** Saved on this phone while offline and not sent yet (shown, but not editable until it is). */
    val pending: Boolean get() = id < 0
}

@Serializable
data class CalendarExercise(
    @SerialName("exercise_id") val exerciseId: Long,
    @SerialName("week_number") val weekNumber: Int,
    val title: String,
    val domain: Domain,
    @SerialName("duration_minutes") val durationMinutes: Int,
    @SerialName("completed_at") val completedAt: String,
)

@Serializable
data class CalendarDay(
    val date: String,
    val exercises: List<CalendarExercise> = emptyList(),
    val care: List<CareLogOut> = emptyList(),
    val feedings: Int = 0,
    val diapers: Int = 0,
    @SerialName("sleep_minutes") val sleepMinutes: Int = 0,
    val activities: Int = 0,
)

@Serializable
data class CalendarResponse(
    @SerialName("baby_id") val babyId: Long,
    val start: String,
    val end: String,
    val timezone: String = "",
    val days: List<CalendarDay>,
)
