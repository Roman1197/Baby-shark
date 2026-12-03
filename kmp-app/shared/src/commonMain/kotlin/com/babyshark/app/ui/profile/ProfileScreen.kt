package com.babyshark.app.ui.profile

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.PurchaseResult
import com.babyshark.app.data.dto.Baby
import com.babyshark.app.data.dto.BabyUpdate
import com.babyshark.app.data.dto.Subscription
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.domain.AgeCalculator
import com.babyshark.app.i18n.AppLanguage
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.ui.common.*
import com.babyshark.app.ui.onboarding.DatePickerSheet
import com.babyshark.app.ui.onboarding.TIME_BUDGETS
import com.babyshark.app.ui.theme.AppTheme
import com.babyshark.app.ui.theme.ThemePicker
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch
import kotlinx.datetime.Clock
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.todayIn

data class ProfileData(val baby: Baby, val subscription: Subscription?)

data class ProfileForm(
    val name: String,
    val birthDate: LocalDate,
    val isPremature: Boolean,
    val dueDate: LocalDate?,
    val minutes: Int,
) {
    val validation: AgeCalculator.Result
        get() = AgeCalculator.compute(birthDate, Clock.System.todayIn(TimeZone.currentSystemDefault()), isPremature, dueDate)

    companion object {
        fun from(b: Baby) = ProfileForm(
            name = b.name, birthDate = LocalDate.parse(b.birthDate), isPremature = b.isPremature,
            dueDate = b.expectedDueDate?.let(LocalDate::parse), minutes = b.preferredMinutes,
        )
    }
}

class ProfileViewModel(private val repo: AppRepository, private val billing: BillingService, private val babyId: Long) : ViewModel() {
    private val _state = MutableStateFlow<UiState<ProfileData>>(UiState.Loading)
    val state = _state.asStateFlow()
    private val _form = MutableStateFlow<ProfileForm?>(null)
    val form = _form.asStateFlow()
    private val _saving = MutableStateFlow(false)
    val saving = _saving.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()

    init { refresh() }

    fun refresh() = viewModelScope.launch {
        _state.value = UiState.Loading
        _state.value = try {
            val babies = repo.babies()
            val baby = babies.data.firstOrNull { it.id == babyId } ?: babies.data.first()
            val sub = runCatching { repo.subscription() }.getOrNull()
            _form.value = ProfileForm.from(baby)
            UiState.Ready(ProfileData(baby, sub), offline = babies.fromCache)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            e.toUiError()
        }
    }

    fun edit(t: ProfileForm.() -> ProfileForm) { _form.value = _form.value?.t() }

    fun save() = viewModelScope.launch {
        val f = _form.value ?: return@launch
        if (f.validation is AgeCalculator.Result.Invalid || f.name.isBlank()) return@launch
        _saving.value = true
        try {
            repo.updateBaby(babyId, BabyUpdate(
                name = f.name.trim(), birthDate = f.birthDate.toString(), isPremature = f.isPremature,
                expectedDueDate = if (f.isPremature) f.dueDate?.toString() else null, preferredMinutes = f.minutes,
            ))
            _messages.send(I18n.strings.profileSaved)
            refresh()
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _messages.send(e.userMessage())
        } finally { _saving.value = false }
    }

    private val premium = com.babyshark.app.billing.PremiumSync(billing, repo::subscription, repo::syncSubscription)

    fun restore() = viewModelScope.launch {
        premium.prepare()
        when (val r = billing.restore()) {
            PurchaseResult.Success -> { premium.confirm(); _messages.send(I18n.strings.purchasesRestored); refresh() }
            PurchaseResult.Cancelled -> Unit
            is PurchaseResult.Failed -> _messages.send(r.message)
        }
    }

    fun signOut(done: () -> Unit) = viewModelScope.launch { premium.signedOut(); repo.signOut(); done() }

    fun deleteAccount(done: () -> Unit) = viewModelScope.launch {
        try {
            repo.deleteAccount()
            premium.signedOut()
            _messages.send(I18n.strings.account.accountDeleted)
            done()
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _messages.send(e.userMessage())
        }
    }
}

@Composable
fun ProfileScreen(
    vm: ProfileViewModel,
    snackbar: SnackbarHostState,
    onUpgrade: () -> Unit,
    onSignedOut: () -> Unit,
    theme: AppTheme = AppTheme.Default,
    onThemeChange: (AppTheme) -> Unit = {},
    language: AppLanguage? = null,
    onLanguageChange: (AppLanguage?) -> Unit = {},
    notifications: NotificationSettingsViewModel? = null,
    /** Null when the phone has no fingerprint or face unlock: the switch is hidden. */
    biometricLockOn: Boolean? = null,
    onBiometricLockChange: (Boolean) -> Unit = {},
) {
    val t = LocalStrings.current
    val state by vm.state.collectAsState()
    val form by vm.form.collectAsState()
    val saving by vm.saving.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }
    var pickBirth by remember { mutableStateOf(false) }
    var pickDue by remember { mutableStateOf(false) }

    when (val s = state) {
        UiState.Loading -> LoadingView()
        is UiState.Error -> ErrorView(s.message, onRetry = { vm.refresh() }, onSignIn = if (s.needsSignIn) onSignedOut else null)
        is UiState.Ready -> {
            val f = form ?: return
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                OfflineBanner(s.offline)
                Text(t.profileTitle, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)

                SectionTitle(t.babySection)
                OutlinedTextField(f.name, { v -> vm.edit { copy(name = v.take(80)) } }, label = { Text(t.nameLabel) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                SettingRow(t.birthDate, f.birthDate.toString()) { pickBirth = true }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(t.bornEarly, Modifier.weight(1f))
                    Switch(f.isPremature, { v -> vm.edit { copy(isPremature = v) } })
                }
                if (f.isPremature) SettingRow(t.dueDate, f.dueDate?.toString() ?: t.chooseDate) { pickDue = true }
                (f.validation as? AgeCalculator.Result.Invalid)?.let { Text(t.ageProblem(it.reason), color = MaterialTheme.colorScheme.error) }

                SectionTitle(t.dailyTime)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TIME_BUDGETS.forEach { m ->
                        FilterChip(selected = f.minutes == m, onClick = { vm.edit { copy(minutes = m) } }, label = { Text(t.budget(m)) })
                    }
                }
                Button(onClick = { vm.save() }, enabled = !saving && f.name.isNotBlank() && f.validation is AgeCalculator.Result.Ok,
                    modifier = Modifier.fillMaxWidth()) { Text(if (saving) t.saving else t.saveChanges) }

                SectionTitle(t.appearance)
                ThemePicker(selected = theme, onSelect = onThemeChange)

                SectionTitle(t.languageLabel)
                LanguagePicker(language, onLanguageChange)

                if (biometricLockOn != null) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(t.biometricSetting, Modifier.weight(1f))
                    Switch(checked = biometricLockOn, onCheckedChange = onBiometricLockChange)
                }

                if (notifications != null) NotificationSettingsSection(notifications, snackbar)

                SectionTitle(t.subscription)
                val sub = s.data.subscription
                Text(when {
                    sub == null -> t.statusUnavailable
                    sub.hasPremium && sub.status == "trial" -> t.trialActive
                    sub.hasPremium -> t.fullPlanActive
                    else -> t.freePlan
                })
                if (sub?.hasPremium != true) OutlinedButton(onClick = onUpgrade) { Text(t.seeFullPlan) }
                TextButton(onClick = { vm.restore() }) { Text(t.restorePurchases) }

                HorizontalDivider()
                TextButton(onClick = { vm.signOut(onSignedOut) }) { Text(t.signOut, color = MaterialTheme.colorScheme.error) }
                // Required by Google Play and the App Store: delete the account and its data from inside the app.
                var confirmDelete by remember { mutableStateOf(false) }
                TextButton(onClick = { confirmDelete = true }) { Text(t.account.deleteAccount, color = MaterialTheme.colorScheme.error) }
                if (confirmDelete) AlertDialog(
                    onDismissRequest = { confirmDelete = false },
                    title = { Text(t.account.deleteAccountTitle) },
                    text = { Text(t.account.deleteAccountBody) },
                    confirmButton = {
                        TextButton(onClick = { confirmDelete = false; vm.deleteAccount(onSignedOut) }) {
                            Text(t.account.deleteAccountConfirm, color = MaterialTheme.colorScheme.error)
                        }
                    },
                    dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text(t.cancel) } },
                )
                DisclaimerCard(t.guidanceDisclaimer)
            }
            if (pickBirth) DatePickerSheet(f.birthDate, { pickBirth = false }) { d -> vm.edit { copy(birthDate = d) } }
            if (pickDue) DatePickerSheet(f.dueDate ?: f.birthDate, { pickDue = false }) { d -> vm.edit { copy(dueDate = d) } }
        }
    }
}

/** Phone language (null) plus each supported language, shown in its own name. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun LanguagePicker(selected: AppLanguage?, onSelect: (AppLanguage?) -> Unit) {
    val t = LocalStrings.current
    var open by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(expanded = open, onExpandedChange = { open = it }) {
        OutlinedTextField(
            value = selected?.nativeName ?: "${t.systemLanguage} · ${AppLanguage.fromCode(com.babyshark.app.i18n.systemLanguageCode()).nativeName}",
            onValueChange = {}, readOnly = true, singleLine = true,
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(open) },
            modifier = Modifier.fillMaxWidth().menuAnchor(),
        )
        ExposedDropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            DropdownMenuItem(text = { Text(t.systemLanguage) }, onClick = { open = false; onSelect(null) })
            AppLanguage.available.forEach { l ->
                DropdownMenuItem(text = { Text(l.nativeName) }, onClick = { open = false; onSelect(l) })
            }
        }
    }
}

@Composable
private fun SettingRow(label: String, value: String, onClick: () -> Unit) {
    OutlinedCard(Modifier.fillMaxWidth().clickable(onClick = onClick)) {
        Column(Modifier.padding(14.dp)) {
            Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value)
        }
    }
}
