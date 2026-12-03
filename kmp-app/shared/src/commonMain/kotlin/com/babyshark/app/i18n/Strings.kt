package com.babyshark.app.i18n

import androidx.compose.runtime.staticCompositionLocalOf
import com.babyshark.app.data.dto.Domain
import com.babyshark.app.data.dto.MilestoneStatus

/**
 * Every user-facing UI string. One instance per language (StringsEn.kt, StringsHe.kt…).
 * Templates use {name}-style placeholders and are filled by the helpers below, so translators
 * can reorder words freely. Server-side text (age labels, disclaimer) comes from GeneratedMessages.
 * Adding a field breaks compilation until every language provides it, which is intentional.
 */
data class Strings(
    val language: String,
    // navigation & common
    val tabToday: String, val tabProgress: String, val tabProfile: String, val back: String, val activityTitle: String,
    val yourBaby: String, val demoBanner: String, val loading: String, val signIn: String, val tryAgain: String,
    val offlineBanner: String, val partOfFullPlan: String, val completed: String, val markCompleted: String,
    val minutes: String, val savedWillSync: String, val ok: String, val cancel: String, val chooseDate: String,
    // errors
    val errOffline: String, val errOfflineNothingSaved: String, val errSignInAgain: String, val errGeneric: String,
    val errUnexpected: String, val errWithCode: String,
    // domains & milestone statuses
    val domainMotor: String, val domainSensory: String, val domainLanguage: String, val domainSocial: String,
    val msNotYet: String, val msInProgress: String, val msAchieved: String,
    // onboarding
    val goalDailyPlay: String, val goalFussiness: String, val goalMilestones: String, val goalRhythm: String,
    val chNoIdeas: String, val chFussy: String, val chAdvice: String, val chTime: String,
    val assembly1: String, val assembly2: String, val assembly3: String, val assembly4: String,
    val qGoal: String, val qChallenge: String, val qTime: String, val letsBegin: String, val continueLabel: String,
    val welcomeTitle: String, val welcomeBody: String, val babyTitle: String, val babyName: String, val birthDate: String,
    val prematureToggle: String, val dueDate: String, val babyIsOld: String, val adjustedAge: String,
    val coversFirstYear: String, val startWithWeek: String, val trustTitle: String, val trust1: String, val trust2: String,
    val trust3: String, val trustDisclaimer: String, val welcomeBack: String, val savePlan: String, val accountSubtitle: String,
    val email: String, val password8: String, val newHereCreate: String, val haveAccount: String, val buildingPlan: String,
    val pwRuleLength: String, val pwRuleLetterDigit: String, val pwRuleNotGuessable: String, val errWrongCredentials: String, val errEmailTaken: String, val errWeakPassword: String, val errInvalidCode: String, val forgotPassword: String, val recoverTitle: String, val recoverSubtitle: String, val sendCode: String, val codeSentHint: String, val codeLabel: String, val newPasswordLabel: String, val saveNewPassword: String, val passwordChanged: String, val backToSignIn: String, val leaveTitle: String, val leaveMessage: String, val leaveAction: String, val stayAction: String, val weekLockedTitle: String, val weekLockedBody: String, val watchAdToOpen: String, val openWeekWithAd: String, val weekAdTitle: String, val weekAdBody: String, val openWeekWithTwoAds: String, val weekTwoAdsTitle: String, val weekTwoAdsBody: String, val adUnavailable: String, val continueWithGoogle: String, val orLabel: String, val googleFailed: String, val lockedTitle: String, val lockedSubtitle: String, val unlockAction: String, val biometricSetting: String, val addBabyNotice: String, val cal: CalendarStrings, val account: AccountStrings,
    val editDetails: String,
    // age validation
    val ageFuture: String, val ageDueBeforeBirth: String, val ageGestRange: String, val ageNeedDue: String,
    // paywall
    val plansError: String, val storeError: String, val faqCancelQ: String, val faqCancelA: String, val faqFreeQ: String,
    val faqFreeA: String, val faqMedicalQ: String, val faqMedicalA: String, val closeContinueFree: String,
    val paywallTitle: String, val pwBullet1: String, val pwBullet2: String, val pwBullet3: String, val pwBullet4: String,
    val tlToday: String, val tlTodayBody: String, val tlBefore: String, val tlBeforeBody: String, val tlAfter: String,
    val tlAfterBody: String, val bestValue: String, val questions: String, val guidanceDisclaimer: String,
    val starting: String, val startTrial: String, val continueFree: String, val restore: String, val perMonth: String, val planAnnual: String,
    val planMonthly: String, val noPreviousPurchases: String, val purchasesRestored: String,
    // today & exercise
    val preparingToday: String, val weekDayHeader: String, val todayWith: String, val thisStage: String,
    val firstYearTitle: String, val firstYearBody: String, val todaysActivities: String, val comingTitle: String,
    val comingBody: String, val unlockFullPlan: String, val lovelyDone: String, val watchVideo: String, val youllNeed: String,
    val stepsTitle: String, val whatToWatch: String, val completedUndo: String,
    // progress & week detail
    val loadingPath: String, val yourPath: String, val weekByWeek: String, val milestonesTitle: String,
    val milestonesNote: String, val noMilestonesTitle: String, val noMilestonesBody: String, val weekOf52: String,
    val activitiesCompleted: PluralForms, val acrossWeeks: PluralForms, val currentWeek: String, val comingUp: String,
    val weekProgress: String, val comingSoon: String, val oftenAround: String, val seeActivities: String, val wkShort: String,
    val forYou: String, val stepByStep: String, val noStepsTitle: String, val noStepsBody: String, val unlock: String,
    val open: String, val exercisesDone: String, val milestonesAround: String,
    // profile
    val profileSaved: String, val profileTitle: String, val babySection: String, val nameLabel: String,
    val bornEarly: String, val dailyTime: String, val saving: String, val saveChanges: String, val appearance: String,
    val languageLabel: String, val systemLanguage: String, val notifications: String, val newWeekStarted: String,
    val dailyReminder: String,
    // Push notifications: quiet hours (Profile) and Android notification channel names
    val quietHours: String, val quietFrom: String, val quietTo: String, val quietHoursNote: String,
    val channelWeekly: String, val channelDaily: String, val channelGeneral: String,
    val subscription: String, val statusUnavailable: String, val trialActive: String,
    val fullPlanActive: String, val freePlan: String, val seeFullPlan: String, val restorePurchases: String, val signOut: String,
    // themes
    val themePeach: String, val themeApricot: String, val themeHoney: String, val themeRose: String,
    val themeLavender: String, val themeNight: String,
    // animation descriptions (screen readers)
    val sceneCuddle: String, val sceneFace: String, val sceneCoo: String, val sceneContrast: String, val sceneTummy: String,
    val sceneSound: String, val sceneTracking: String, val sceneLegs: String, val sceneMirror: String, val sceneSong: String,
    val sceneTouch: String, val sceneSmile: String,
) {
    /** Fill {key} placeholders. */
    fun f(template: String, vararg args: Pair<String, Any>): String =
        args.fold(template) { acc, (k, v) -> acc.replace("{$k}", v.toString()) }

    private val server: ServerMessage get() = GeneratedMessages.forLanguage(language)

    /** "6 weeks, 3 days", using the server's plural forms so the app and API always agree. */
    fun weekDay(weeks: Int, days: Int): String =
        server.weeks.format(language, weeks) + server.joiner + server.days.format(language, days)

    fun weekTitle(n: Int): String = server.weekTitle.replace("{n}", n.toString())
    fun budget(minutes: Int): String = server.budget[minutes] ?: server.budget.getValue(10)
    fun minutes(n: Int) = f(minutes, "n" to n)

    fun domain(d: Domain) = when (d) {
        Domain.MOTOR -> domainMotor
        Domain.SENSORY -> domainSensory
        Domain.LANGUAGE -> domainLanguage
        Domain.SOCIAL -> domainSocial
    }

    fun milestoneStatus(s: MilestoneStatus) = when (s) {
        MilestoneStatus.NOT_YET -> msNotYet
        MilestoneStatus.IN_PROGRESS -> msInProgress
        MilestoneStatus.ACHIEVED -> msAchieved
    }

    fun goal(key: String) = when (key) {
        "daily_play" -> goalDailyPlay
        "fussiness_leaps" -> goalFussiness
        "milestones" -> goalMilestones
        else -> goalRhythm
    }

    fun challenge(key: String) = when (key) {
        "no_game_ideas" -> chNoIdeas
        "fussy_quickly" -> chFussy
        "conflicting_advice" -> chAdvice
        else -> chTime
    }

    val assemblySteps: List<String> get() = listOf(assembly1, assembly2, assembly3, assembly4)

    fun ageProblem(p: com.babyshark.app.domain.AgeCalculator.Problem) = when (p) {
        com.babyshark.app.domain.AgeCalculator.Problem.BIRTH_IN_FUTURE -> ageFuture
        com.babyshark.app.domain.AgeCalculator.Problem.DUE_BEFORE_BIRTH -> ageDueBeforeBirth
        com.babyshark.app.domain.AgeCalculator.Problem.GESTATION_OUT_OF_RANGE -> ageGestRange
        com.babyshark.app.domain.AgeCalculator.Problem.DUE_DATE_NEEDED -> ageNeedDue
    }

    fun activitiesSummary(activities: Int, weeks: Int) =
        activitiesCompleted.format(language, activities) + " " + acrossWeeks.format(language, weeks)
}

val LocalStrings = staticCompositionLocalOf { StringsEn }

/**
 * The Calendar tab and the daily care log. Kept as its own group: a JVM constructor takes at most 255
 * parameters, and [Strings] is close to that, so new screens should add a group like this one.
 */
data class CalendarStrings(
    val tabCalendar: String,
    val weekView: String,
    val monthView: String,
    val goToday: String,
    val noEntriesDay: String,
    val addEntry: String,
    val newEntry: String,
    val editEntry: String,
    val quickLog: String,
    val careFeeding: String,
    val careDiaper: String,
    val careSleep: String,
    val carePlay: String,
    val careMood: String,
    val careHealth: String,
    val feedBreast: String,
    val feedBottle: String,
    val feedSolids: String,
    val sideLeft: String,
    val sideRight: String,
    val sideBoth: String,
    val amountMl: String,
    val diaperWet: String,
    val diaperDirty: String,
    val diaperBoth: String,
    val moodHappy: String,
    val moodCalm: String,
    val moodFussy: String,
    val moodCrying: String,
    val startLabel: String,
    val endLabel: String,
    val noEnd: String,
    val noteLabel: String,
    val noteRequired: String,
    val saveLabel: String,
    val deleteLabel: String,
    val waitingSync: String,
    val sumFeedings: String,
    val sumDiapers: String,
    val sumSleep: String,
    val sumActivities: String,
    val activityDone: String,
    val openCalendar: String,
    val careSaved: String,
    val monthNamesCsv: String,
    val weekdaysCsv: String,
    val errFutureTime: String,
    val errTooLong: String,
    val errPickOption: String,
    val errNoteNeeded: String,
    val errAmount: String,
)

/** Account settings (delete account). A group of its own, like [CalendarStrings]. */
data class AccountStrings(
    val deleteAccount: String,
    val deleteAccountTitle: String,
    val deleteAccountBody: String,
    val deleteAccountConfirm: String,
    val accountDeleted: String,
)
