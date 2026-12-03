package com.babyshark.app

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.ui.unit.dp
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Route
import androidx.compose.material.icons.filled.WbSunny
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import com.babyshark.app.ads.AdResult
import com.babyshark.app.auth.BiometricResult
import com.babyshark.app.ui.common.LockScreen
import com.babyshark.app.ui.calendar.CalendarScreen
import com.babyshark.app.ui.calendar.CalendarViewModel
import com.babyshark.app.ui.calendar.CareDraft
import com.babyshark.app.ui.calendar.CareEditorDialog
import kotlinx.datetime.TimeZone
import kotlinx.datetime.todayIn
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import kotlinx.coroutines.flow.first
import kotlinx.datetime.Clock
import com.babyshark.app.data.dto.ExerciseCard
import com.babyshark.app.data.dto.Unlock
import com.babyshark.app.ui.common.userMessage
import com.babyshark.app.i18n.AppLanguage
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.i18n.Strings
import com.babyshark.app.i18n.systemLanguageCode
import com.babyshark.app.ui.common.LoadingView
import com.babyshark.app.ui.common.PlatformBackHandler
import com.babyshark.app.ui.onboarding.OnboardingFlow
import com.babyshark.app.ui.onboarding.OnboardingViewModel
import com.babyshark.app.ui.onboarding.PaywallScreen
import com.babyshark.app.ui.onboarding.PaywallViewModel
import com.babyshark.app.ui.profile.ProfileScreen
import com.babyshark.app.ui.profile.NotificationSettingsViewModel
import com.babyshark.app.ui.profile.ProfileViewModel
import com.babyshark.app.push.AppRoute
import com.babyshark.app.push.PushNavigationCoordinator
import com.babyshark.app.push.PushTokens
import com.babyshark.app.ui.progress.ProgressScreen
import com.babyshark.app.ui.progress.ProgressViewModel
import com.babyshark.app.ui.progress.WeekDetailScreen
import com.babyshark.app.ui.progress.WeekDetailViewModel
import com.babyshark.app.ui.theme.AppTheme
import com.babyshark.app.ui.theme.BabySharkTheme
import kotlinx.coroutines.launch
import com.babyshark.app.ui.today.ExerciseDetailScreen
import com.babyshark.app.ui.today.TodayScreen
import com.babyshark.app.ui.today.TodayViewModel

enum class Tab(val icon: ImageVector) {
    TODAY(Icons.Filled.WbSunny),
    PROGRESS(Icons.Filled.Route),
    CALENDAR(Icons.Filled.CalendarMonth),
    PROFILE(Icons.Filled.Person);

    fun label(s: Strings) = when (this) {
        TODAY -> s.tabToday; PROGRESS -> s.tabProgress; CALENDAR -> s.cal.tabCalendar; PROFILE -> s.tabProfile
    }
}

/** A tiny back stack, so no extra navigation library is needed. Screens are pushed on top of the tabs. */
sealed interface Route {
    data object Splash : Route
    data object Onboarding : Route
    data class Paywall(val babyName: String, val week: Int) : Route
    data object Main : Route
    data class Exercise(val card: ExerciseCard, val week: Int) : Route
    /** [visit] makes each opening of a week its own screen state, so a week opened by an ad closes again on the next visit. */
    data class Week(val number: Int, val openWithAd: Boolean = false, val visit: Long = nextVisit()) : Route
}

private var visits = 0L
private fun nextVisit() = ++visits

/**
 * @param onSignedInWithBaby called once the parent reaches the main screens; Android asks for the
 *   notification permission there, so it isn't asked before the parent has seen the app.
 * @param onExit closes the app; called only after the parent confirms they want to leave.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun App(graph: AppGraph, onSignedInWithBaby: () -> Unit = {}, onExit: () -> Unit = {}) {
    val repo = graph.repository
    val stack = remember { mutableStateListOf<Route>(Route.Splash) }
    var tab by remember { mutableStateOf(Tab.TODAY) }
    var babyId by remember { mutableStateOf<Long?>(null) }
    var refreshKey by remember { mutableStateOf(0) } // bumps when returning to tabs, so the data reloads
    val snackbar = remember { SnackbarHostState() }
    var confirmLeave by remember { mutableStateOf(false) }
    var quickLog by remember { mutableStateOf<CareDraft?>(null) } // Today's quick-log dialog
    // Fingerprint or face lock (a Profile setting): locked when the app opens and after a minute in the background.
    var locked by remember { mutableStateOf(false) }
    var stoppedAtMs by remember { mutableStateOf(0L) }
    val lockOn by graph.tokens.biometricLockOn.collectAsState(initial = false)
    val canLock = remember { graph.biometrics.available() }
    val onboardingVm = viewModel { OnboardingViewModel(repo, graph.googleSignIn) }
    val onboardingState by onboardingVm.state.collectAsState()

    fun resetTo(r: Route) { stack.clear(); stack.add(r) }
    fun push(r: Route) { stack.add(r) }
    fun pop() { if (stack.size > 1) { stack.removeAt(stack.lastIndex); refreshKey++ } }
    val toOnboarding = { babyId = null; resetTo(Route.Onboarding) }

    LaunchedEffect(Unit) {
        val id = if (repo.isSignedIn()) {
            runCatching { repo.ensureActiveBaby() }.getOrElse { e ->
                // A rejected sign-in (account removed, password reset) goes back to sign-in; anything else keeps the stored baby.
                if (e is com.babyshark.app.data.api.ApiException.Unauthorized) null else repo.activeBabyId()
            }
        } else null
        // Signed in but the account has no baby (or the saved one was removed): start again cleanly.
        if (id == null && repo.isSignedIn()) runCatching { repo.signOut() }
        locked = id != null && canLock && graph.tokens.biometricLockOn.first()
        babyId = id
        resetTo(if (id != null) Route.Main else Route.Onboarding)
    }

    val themeName by graph.tokens.themeName.collectAsState(initial = null)
    val theme = AppTheme.fromName(themeName)
    val scope = rememberCoroutineScope()
    val setTheme: (AppTheme) -> Unit = { t -> scope.launch { graph.tokens.saveTheme(t.name) } }

    // Language: the saved choice, or the phone's language when none is saved.
    val languagePref by graph.tokens.languageCode.collectAsState(initial = null)
    val chosenLanguage = languagePref?.let(AppLanguage::fromCode)
    val language = chosenLanguage ?: AppLanguage.fromCode(systemLanguageCode())
    // Set synchronously so view models created in this composition already use the new language.
    remember(language) { I18n.set(language); language }
    val strings = language.strings
    val lang = language.code
    val setLanguage: (AppLanguage?) -> Unit = { l -> scope.launch { graph.tokens.saveLanguage(l?.code) } }
    val yourBaby = strings.yourBaby.replaceFirstChar { it.uppercase() }

    // Android back: go to the previous screen, one step at a time. Only when there is none does it ask
    // whether to leave the app.
    PlatformBackHandler {
        val current = stack.last()
        when {
            locked -> confirmLeave = true
            stack.size > 1 -> pop()
            current == Route.Onboarding && onboardingState.step.ordinal > 0 && !onboardingState.busy -> onboardingVm.back()
            current == Route.Main && tab != Tab.TODAY -> { tab = Tab.TODAY; refreshKey++ }
            else -> confirmLeave = true
        }
    }

    // Push: send the FCM token to the backend once signed in, and again when it or the language changes.
    val pushToken by PushTokens.current.collectAsState()
    LaunchedEffect(pushToken, babyId, lang) {
        val t = pushToken
        if (t != null && babyId != null) repo.syncPushToken(t)
    }
    LaunchedEffect(babyId != null) {
        if (babyId != null) {
            onSignedInWithBaby()
            graph.premium.prepare() // store purchases belong to this account
        }
    }
    val pendingPushRoute by PushNavigationCoordinator.route.collectAsState()

    // Back after a minute or more in the background: lock again (only when the parent turned the lock on).
    LifecycleEventEffect(Lifecycle.Event.ON_STOP) { stoppedAtMs = Clock.System.now().toEpochMilliseconds() }
    LifecycleEventEffect(Lifecycle.Event.ON_START) {
        val away = Clock.System.now().toEpochMilliseconds() - stoppedAtMs
        if (stoppedAtMs > 0 && away >= LOCK_AFTER_MS && lockOn && canLock && babyId != null) locked = true
    }
    val unlockApp: () -> Unit = {
        scope.launch {
            if (graph.biometrics.authenticate(strings.lockedTitle, strings.lockedSubtitle, strings.cancel) == BiometricResult.Success) {
                locked = false
            }
        }
    }
    // The switch in Profile: turning it on needs one successful fingerprint or face check first.
    val setLock: (Boolean) -> Unit = { on ->
        scope.launch {
            if (!on) graph.tokens.saveBiometricLock(false)
            else if (graph.biometrics.authenticate(strings.biometricSetting, strings.lockedSubtitle, strings.cancel) ==
                BiometricResult.Success
            ) graph.tokens.saveBiometricLock(true)
        }
    }

    CompositionLocalProvider(
        LocalStrings provides strings,
        LocalLayoutDirection provides if (language.isRtl) LayoutDirection.Rtl else LayoutDirection.Ltr,
    ) {
    BabySharkTheme(theme) {
        Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
            if (locked) {
                LockScreen(onUnlock = unlockApp, onSignOut = {
                    scope.launch {
                        runCatching { graph.premium.signedOut() }
                        repo.signOut()
                        locked = false
                        toOnboarding()
                    }
                })
            } else when (val route = stack.last()) {
                Route.Splash -> Box(Modifier.fillMaxSize(), contentAlignment = androidx.compose.ui.Alignment.Center) {
                    com.babyshark.app.ui.common.AppLogo(size = 160.dp)
                }
                Route.Onboarding -> OnboardingFlow(onboardingVm) { name, week ->
                    babyId = null // re-read below
                    resetTo(Route.Paywall(name, week))
                }
                is Route.Paywall -> PaywallScreen(viewModel(key = "paywall") { PaywallViewModel(graph.billing, graph.premium) }, route.babyName, route.week) {
                    if (stack.size > 1) pop() else resetTo(Route.Main)
                }
                else -> {
                    // Main + pushed detail screens share one Scaffold (with a back arrow on detail screens).
                    val id = babyId
                    if (id == null) {
                        LaunchedEffect(Unit) { babyId = repo.activeBabyId() ?: run { toOnboarding(); null } }
                        LoadingView()
                        return@Surface
                    }
                    // A tapped notification (cold or warm launch): open its screen, then clear it.
                    LaunchedEffect(pendingPushRoute, id) {
                        val r = pendingPushRoute ?: return@LaunchedEffect
                        resetTo(Route.Main)
                        when (r) {
                            AppRoute.Today -> tab = Tab.TODAY
                            AppRoute.Roadmap -> tab = Tab.PROGRESS
                            is AppRoute.WeekDetail -> {
                                tab = Tab.PROGRESS
                                // Only this phone's baby; a notification for another account's baby opens Progress.
                                if (r.babyId == id.toString()) push(Route.Week(r.weekNumber))
                            }
                        }
                        refreshKey++
                        PushNavigationCoordinator.consumeRoute()
                    }
                    val isDetail = route !is Route.Main
                    Scaffold(
                        snackbarHost = { SnackbarHost(snackbar) },
                        topBar = {
                            if (isDetail) TopAppBar(
                                title = { Text(if (route is Route.Week) strings.weekTitle(route.number) else strings.activityTitle) },
                                navigationIcon = { IconButton(onClick = ::pop) { Icon(Icons.AutoMirrored.Filled.ArrowBack, strings.back) } },
                            ) else if (graph.isDemo) DemoBanner()
                        },
                        bottomBar = {
                            if (!isDetail) NavigationBar {
                                Tab.entries.forEach { t ->
                                    NavigationBarItem(selected = tab == t, onClick = { if (tab != t) { tab = t; refreshKey++ } }, icon = { Icon(t.icon, null) }, label = { Text(t.label(strings)) })
                                }
                            }
                        },
                    ) { padding ->
                        Box(Modifier.padding(padding)) {
                            // An activity that opens with an ad: show the ad, then fetch it once (never cached).
                            val openExercise: (ExerciseCard, Int) -> Unit = { c, w ->
                                if (c.locked && c.unlock == Unlock.AD) scope.launch {
                                    when (graph.ads.show()) {
                                        AdResult.Rewarded -> try {
                                            push(Route.Exercise(repo.exerciseOpenedByAd(id, c.id, w), w))
                                        } catch (e: Exception) {
                                            if (e is kotlinx.coroutines.CancellationException) throw e
                                            snackbar.showSnackbar(e.userMessage())
                                        }
                                        AdResult.Dismissed -> Unit
                                        AdResult.Unavailable -> snackbar.showSnackbar(strings.adUnavailable)
                                    }
                                } else push(Route.Exercise(c, w))
                            }
                            val unlock = { name: String, w: Int -> push(Route.Paywall(name, w)) }
                            when (route) {
                                is Route.Exercise -> ExerciseDetailScreen(route.card, route.week, id, repo, snackbar)
                                is Route.Week -> {
                                    val weekVm = viewModel(key = "week-$id-${route.number}-${route.visit}-$lang") {
                                        WeekDetailViewModel(repo, id, route.number, graph.ads)
                                    }
                                    // Back from an exercise, a tick saved there must show here too, so reload.
                                    LaunchedEffect(refreshKey) { if (refreshKey > 0) weekVm.refresh() }
                                    WeekDetailScreen(weekVm, snackbar, openExercise, onUnlock = { unlock(yourBaby, route.number) },
                                        openWithAdNow = route.openWithAd)
                                }
                                else -> when (tab) {
                                    Tab.TODAY -> {
                                        val vm = viewModel(key = "today-$id-$lang") { TodayViewModel(repo, id) }
                                        LaunchedEffect(refreshKey) { if (refreshKey > 0) vm.refresh() }
                                        TodayScreen(vm, snackbar, openExercise, unlock, onSignIn = toOnboarding,
                                            onOpenWeekWithAd = { w -> push(Route.Week(w, openWithAd = true)) },
                                            onQuickLog = { kind -> quickLog = CareDraft.new(today(), kind) })
                                    }
                                    Tab.PROGRESS -> {
                                        val vm = viewModel(key = "progress-$id-$lang") { ProgressViewModel(repo, id) }
                                        LaunchedEffect(refreshKey) { if (refreshKey > 0) vm.refresh() }
                                        ProgressScreen(vm, snackbar, onOpenWeek = { push(Route.Week(it)) }, onSignIn = toOnboarding,
                                            onOpenCalendar = { tab = Tab.CALENDAR; refreshKey++ })
                                    }
                                    Tab.CALENDAR -> {
                                        val vm = viewModel(key = "calendar-$id-$lang") { CalendarViewModel(repo, id) }
                                        LaunchedEffect(refreshKey) { if (refreshKey > 0) vm.refresh() }
                                        CalendarScreen(vm, snackbar, onSignIn = toOnboarding)
                                    }
                                    Tab.PROFILE -> ProfileScreen(
                                        viewModel(key = "profile-$id-$lang") { ProfileViewModel(repo, graph.billing, id) }, snackbar,
                                        onUpgrade = { unlock(yourBaby, 0) }, onSignedOut = toOnboarding,
                                        theme = theme, onThemeChange = setTheme,
                                        language = chosenLanguage, onLanguageChange = setLanguage,
                                        notifications = viewModel(key = "notifications-$id") { NotificationSettingsViewModel(repo) },
                                        biometricLockOn = lockOn.takeIf { canLock }, onBiometricLockChange = setLock,
                                    )
                                }
                            }
                        }
                    }
                }
            }
            quickLog?.let { draft ->
                CareEditorDialog(draft, onSave = { d ->
                    quickLog = null
                    val id = babyId ?: return@CareEditorDialog
                    scope.launch {
                        val sent = runCatching { repo.saveCareLog(id, d.toCreate()) }
                        snackbar.showSnackbar(sent.fold({ if (it) strings.cal.careSaved else strings.savedWillSync }, { it.userMessage() }))
                        refreshKey++
                    }
                }, onDelete = null, onDismiss = { quickLog = null })
            }
            if (confirmLeave) AlertDialog(
                onDismissRequest = { confirmLeave = false },
                title = { Text(strings.leaveTitle) },
                text = { Text(strings.leaveMessage) },
                confirmButton = { TextButton(onClick = onExit) { Text(strings.leaveAction) } },
                dismissButton = { TextButton(onClick = { confirmLeave = false }) { Text(strings.stayAction) } },
            )
        }
    }
    }
}

private fun today() = Clock.System.todayIn(TimeZone.currentSystemDefault())

/** How long the app may be in the background before the fingerprint or face lock closes it again. */
private const val LOCK_AFTER_MS = 60_000L

/** Shown in demo builds (API_BASE_URL = "mock"), so testers know data lives only on this phone. */
@Composable
private fun DemoBanner() {
    Surface(color = MaterialTheme.colorScheme.secondaryContainer, modifier = Modifier.fillMaxWidth()) {
        Text(
            LocalStrings.current.demoBanner,
            style = MaterialTheme.typography.labelMedium,
            modifier = Modifier.statusBarsPadding().padding(horizontal = 16.dp, vertical = 6.dp),
        )
    }
}
