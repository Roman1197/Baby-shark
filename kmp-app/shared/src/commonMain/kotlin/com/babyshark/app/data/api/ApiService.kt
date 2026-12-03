package com.babyshark.app.data.api

import com.babyshark.app.data.dto.*

/**
 * Everything the app needs from the backend. [BabySharkApi] is the real HTTP client;
 * [com.babyshark.app.data.mock.MockApiService] is the on-device demo backend.
 * Read endpoints return raw JSON so [com.babyshark.app.data.repository.AppRepository] can cache it.
 */
interface ApiService {
    suspend fun register(email: String, password: String): TokenPair
    suspend fun login(email: String, password: String): TokenPair
    /** Delete the signed-in account and all its data (DELETE /me). */
    suspend fun deleteAccount()
    /** Sign in or sign up with a Google ID token (an account with the same e-mail is linked). */
    suspend fun googleSignIn(idToken: String): TokenPair
    suspend fun forgotPassword(email: String)
    suspend fun resetPassword(email: String, code: String, newPassword: String)

    suspend fun babies(): List<Baby>
    suspend fun createBaby(body: BabyCreate): Baby
    suspend fun updateBaby(id: Long, body: BabyUpdate): Baby
    suspend fun subscription(): Subscription
    /** Asks the server to confirm a just-made store purchase with RevenueCat. */
    suspend fun syncSubscription(): Subscription
    suspend fun registerDevice(body: DeviceRegister)

    suspend fun registerPushDevice(body: PushDeviceRegister): PushDeviceOut
    suspend fun unregisterPushDevice(body: PushDeviceUnregister)
    suspend fun notificationPreferences(): NotificationPreferences
    suspend fun updateNotificationPreferences(body: NotificationPreferencesUpdate): NotificationPreferences

    suspend fun todayJson(babyId: Long): String
    suspend fun roadmapJson(babyId: Long): String
    suspend fun weekJson(babyId: Long, week: Int): String
    /** Right after a rewarded ad: the week (weeks 11–25) or one activity, sent once and never cached. */
    suspend fun weekOpenedByAd(babyId: Long, week: Int): WeekDetailResponse
    suspend fun exerciseOpenedByAd(babyId: Long, exerciseId: Long, week: Int): ExerciseCard

    suspend fun calendarJson(babyId: Long, start: String, end: String): String
    suspend fun createCareLog(babyId: Long, body: CareLogCreate): CareLogOut
    suspend fun updateCareLog(babyId: Long, logId: Long, body: CareLogUpdate): CareLogOut
    suspend fun deleteCareLog(babyId: Long, logId: Long)

    suspend fun setExerciseDone(babyId: Long, exerciseId: Long, week: Int?, done: Boolean): CompletionOut
    suspend fun setStepDone(babyId: Long, stepId: Long, done: Boolean): StepCompletionOut
    suspend fun setMilestone(babyId: Long, milestoneId: Long, status: MilestoneStatus): MilestoneStatusOut
}
