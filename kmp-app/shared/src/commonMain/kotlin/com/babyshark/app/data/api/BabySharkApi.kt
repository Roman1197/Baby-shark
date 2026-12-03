package com.babyshark.app.data.api

import com.babyshark.app.data.dto.*
import com.babyshark.app.data.local.TokenStore
import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.plugins.HttpTimeout
import io.ktor.client.plugins.auth.Auth
import io.ktor.client.plugins.auth.providers.BearerTokens
import io.ktor.client.plugins.auth.providers.bearer
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.plugins.defaultRequest
import io.ktor.client.request.delete
import io.ktor.client.request.get
import io.ktor.client.request.parameter
import io.ktor.client.request.patch
import io.ktor.client.request.post
import io.ktor.client.request.put
import io.ktor.client.request.setBody
import io.ktor.client.statement.HttpResponse
import io.ktor.client.statement.bodyAsText
import com.babyshark.app.i18n.I18n
import io.ktor.client.request.header
import io.ktor.http.ContentType
import io.ktor.http.HttpHeaders
import io.ktor.http.contentType
import io.ktor.http.isSuccess
import io.ktor.serialization.kotlinx.json.json
import kotlinx.coroutines.CancellationException
import kotlinx.datetime.TimeZone
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/** Typed failures so screens can show calm, specific messages. */
sealed class ApiException(message: String) : Exception(message) {
    class Offline : ApiException(I18n.strings.errOffline)
    class Unauthorized : ApiException(I18n.strings.errSignInAgain)
    class PaymentRequired(msg: String) : ApiException(msg)
    class Http(val code: Int, msg: String) : ApiException(msg)
    /** Sign-in with an e-mail and password that do not match. */
    class WrongCredentials : ApiException(I18n.strings.errWrongCredentials)
    class EmailTaken : ApiException(I18n.strings.errEmailTaken)
    /** The server refused the password under the strength rules (the form shows which ones). */
    class WeakPassword : ApiException(I18n.strings.errWeakPassword)
    /** A recovery code that is wrong, used, or expired. */
    class InvalidCode : ApiException(I18n.strings.errInvalidCode)

    /** Worth retrying later (offline, server hiccup, rate limit, sign-in to renew), not a rejection. */
    val isTemporary: Boolean
        get() = this is Offline || this is Unauthorized || (this is Http && (this.code >= 500 || this.code == 408 || this.code == 429))
}

val AppJson = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    encodeDefaults = true
}

class BabySharkApi(baseUrl: String, engineClient: HttpClient, private val tokens: TokenStore) : ApiService {

    private val client = engineClient.config {
        install(ContentNegotiation) { json(AppJson) }
        install(HttpTimeout) {
            requestTimeoutMillis = 15_000
            connectTimeoutMillis = 10_000
        }
        install(Auth) {
            bearer {
                loadTokens {
                    val a = tokens.accessToken() ?: return@loadTokens null
                    BearerTokens(a, tokens.refreshToken() ?: "")
                }
                refreshTokens {
                    val rt = tokens.refreshToken() ?: return@refreshTokens null
                    val res = this.client.post("auth/refresh") {
                        markAsRefreshTokenRequest()
                        contentType(ContentType.Application.Json)
                        setBody(RefreshRequest(rt))
                    }
                    if (!res.status.isSuccess()) {
                        // Only a rejected refresh token signs the parent out. A server hiccup (5xx during a
                        // deploy, a timeout) must not: it surfaces as Offline, and the cached screens show.
                        if (res.status.value == 401 || res.status.value == 403) {
                            tokens.clear()
                            return@refreshTokens null
                        }
                        throw IllegalStateException("token refresh unavailable: ${res.status.value}")
                    }
                    val pair = res.body<TokenPair>()
                    tokens.saveTokens(pair.accessToken, pair.refreshToken)
                    BearerTokens(pair.accessToken, pair.refreshToken)
                }
                sendWithoutRequest { req -> "/auth/" !in req.url.buildString() }
            }
        }
        defaultRequest {
            // Evaluated per request, so a language change applies immediately.
            url(baseUrl.trimEnd('/') + "/")
            contentType(ContentType.Application.Json)
            header(HttpHeaders.AcceptLanguage, I18n.code)
            // The server works out "today", the baby's age and week in the parent's time zone.
            header("X-Timezone", TimeZone.currentSystemDefault().id)
        }
        expectSuccess = false
    }

    /** [authFlow]: sign-in, sign-up and recovery, where 401 and 400 mean a wrong password or code, not a dead session. */
    private suspend inline fun <reified T> call(authFlow: Boolean = false, block: () -> HttpResponse): T {
        val res = try {
            block()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // Ktor engines throw different IO exceptions per platform, so treat them all as offline.
            throw ApiException.Offline()
        }
        if (res.status.isSuccess()) return if (T::class == Unit::class) Unit as T else res.body()
        throw errorFor(res, authFlow)
    }

    /** Like [call] but returns the raw body, used for responses stored in the offline cache. */
    private suspend inline fun callText(block: () -> HttpResponse): String {
        val res = try {
            block()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            throw ApiException.Offline()
        }
        if (res.status.isSuccess()) return res.bodyAsText()
        throw errorFor(res, authFlow = false)
    }

    private suspend fun errorFor(res: HttpResponse, authFlow: Boolean): ApiException {
        val body = res.bodyAsText()
        val detail = parseDetail(body)
        return when (res.status.value) {
            401 -> if (authFlow) ApiException.WrongCredentials() else ApiException.Unauthorized()
            400 -> if (authFlow) ApiException.InvalidCode()
                   else ApiException.Http(400, detail ?: I18n.strings.f(I18n.strings.errWithCode, "code" to 400))
            402 -> ApiException.PaymentRequired(detail ?: I18n.strings.partOfFullPlan)
            409 -> ApiException.EmailTaken()
            422 -> if (isWeakPassword(body)) ApiException.WeakPassword()
                   else ApiException.Http(422, detail ?: I18n.strings.f(I18n.strings.errWithCode, "code" to 422))
            else -> ApiException.Http(res.status.value, detail ?: I18n.strings.f(I18n.strings.errWithCode, "code" to res.status.value))
        }
    }

    private fun isWeakPassword(text: String): Boolean = runCatching {
        AppJson.parseToJsonElement(text).jsonObject["detail"]?.jsonObject?.get("code")?.jsonPrimitive?.content == "weak_password"
    }.getOrDefault(false)

    private fun parseDetail(text: String): String? = runCatching {
        when (val d = AppJson.parseToJsonElement(text).jsonObject["detail"]) {
            is JsonPrimitive -> d.content
            is JsonArray -> d.joinToString("; ") { it.jsonObject["msg"]?.jsonPrimitive?.content ?: "" }
            else -> null
        }
    }.getOrNull()

    // ---- auth
    override suspend fun register(email: String, password: String): TokenPair =
        call(authFlow = true) { client.post("auth/register") { setBody(RegisterRequest(email, password)) } }

    override suspend fun login(email: String, password: String): TokenPair =
        call(authFlow = true) { client.post("auth/login") { setBody(LoginRequest(email, password)) } }

    override suspend fun deleteAccount(): Unit = call { client.delete("me") }

    override suspend fun googleSignIn(idToken: String): TokenPair =
        call(authFlow = true) { client.post("auth/google") { setBody(GoogleSignInRequest(idToken)) } }

    override suspend fun forgotPassword(email: String): Unit =
        call { client.post("auth/password/forgot") { setBody(ForgotPasswordRequest(email)) } }

    override suspend fun resetPassword(email: String, code: String, newPassword: String): Unit =
        call(authFlow = true) { client.post("auth/password/reset") { setBody(ResetPasswordRequest(email, code, newPassword)) } }

    // ---- me
    override suspend fun babies(): List<Baby> = call { client.get("me/babies") }
    override suspend fun createBaby(body: BabyCreate): Baby = call { client.post("me/babies") { setBody(body) } }
    override suspend fun updateBaby(id: Long, body: BabyUpdate): Baby = call { client.patch("me/babies/$id") { setBody(body) } }
    override suspend fun subscription(): Subscription = call { client.get("me/subscription") }
    override suspend fun syncSubscription(): Subscription = call { client.post("me/subscription/sync") }
    override suspend fun registerDevice(body: DeviceRegister): Unit = call { client.put("me/devices") { setBody(body) } }

    // ---- push notifications
    override suspend fun registerPushDevice(body: PushDeviceRegister): PushDeviceOut =
        call { client.post("notifications/devices/register") { setBody(body) } }
    override suspend fun unregisterPushDevice(body: PushDeviceUnregister): Unit =
        call { client.post("notifications/devices/unregister") { setBody(body) } }
    override suspend fun notificationPreferences(): NotificationPreferences = call { client.get("notifications/preferences") }
    override suspend fun updateNotificationPreferences(body: NotificationPreferencesUpdate): NotificationPreferences =
        call { client.patch("notifications/preferences") { setBody(body) } }

    // ---- parent flow (raw JSON variants feed the offline cache)
    override suspend fun todayJson(babyId: Long): String = callText { client.get("babies/$babyId/today") }
    override suspend fun roadmapJson(babyId: Long): String = callText { client.get("babies/$babyId/roadmap") }
    override suspend fun weekJson(babyId: Long, week: Int): String =
        callText { client.get("babies/$babyId/weeks/$week") }

    override suspend fun calendarJson(babyId: Long, start: String, end: String): String =
        callText { client.get("babies/$babyId/calendar") { parameter("start", start); parameter("end", end) } }

    override suspend fun createCareLog(babyId: Long, body: CareLogCreate): CareLogOut = call {
        client.post("babies/$babyId/care-logs") { setBody(body) }
    }

    override suspend fun updateCareLog(babyId: Long, logId: Long, body: CareLogUpdate): CareLogOut = call {
        client.patch("babies/$babyId/care-logs/$logId") { setBody(body.toPatchJson()) }
    }

    override suspend fun deleteCareLog(babyId: Long, logId: Long): Unit = call {
        client.delete("babies/$babyId/care-logs/$logId")
    }

    override suspend fun weekOpenedByAd(babyId: Long, week: Int): WeekDetailResponse = call {
        client.post("babies/$babyId/weeks/$week/ad-unlock")
    }

    override suspend fun exerciseOpenedByAd(babyId: Long, exerciseId: Long, week: Int): ExerciseCard = call {
        client.post("babies/$babyId/exercises/$exerciseId/ad-unlock") { parameter("week_number", week) }
    }

    override suspend fun setExerciseDone(babyId: Long, exerciseId: Long, week: Int?, done: Boolean): CompletionOut = call {
        val path = "babies/$babyId/exercises/$exerciseId/complete"
        if (done) client.post(path) { week?.let { parameter("week_number", it) } }
        else client.delete(path) { week?.let { parameter("week_number", it) } }
    }

    override suspend fun setStepDone(babyId: Long, stepId: Long, done: Boolean): StepCompletionOut = call {
        val path = "babies/$babyId/steps/$stepId/complete"
        if (done) client.post(path) else client.delete(path)
    }

    override suspend fun setMilestone(babyId: Long, milestoneId: Long, status: MilestoneStatus): MilestoneStatusOut =
        call { client.put("babies/$babyId/milestones/$milestoneId") { setBody(MilestoneStatusUpdate(status)) } }
}
