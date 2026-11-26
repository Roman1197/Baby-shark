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
    val weeklyNotifications: Boolean = true,
    val dailyReminder: Boolean = true,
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
            _messages.send("Profile saved")
            refresh()
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _messages.send(e.userMessage())
        } finally { _saving.value = false }
    }

    fun restore() = viewModelScope.launch {
        when (val r = billing.restore()) {
            PurchaseResult.Success -> { _messages.send("Purchases restored"); refresh() }
            PurchaseResult.Cancelled -> Unit
            is PurchaseResult.Failed -> _messages.send(r.message)
        }
    }

    fun signOut(done: () -> Unit) = viewModelScope.launch { repo.signOut(); done() }
}

@Composable
fun ProfileScreen(
    vm: ProfileViewModel,
    snackbar: SnackbarHostState,
    onUpgrade: () -> Unit,
    onSignedOut: () -> Unit,
    theme: AppTheme = AppTheme.Default,
    onThemeChange: (AppTheme) -> Unit = {},
) {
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
                Text("Profile & settings", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)

                SectionTitle("Baby")
                OutlinedTextField(f.name, { v -> vm.edit { copy(name = v.take(80)) } }, label = { Text("Name") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                SettingRow("Birth date", f.birthDate.toString()) { pickBirth = true }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Born early (premature)", Modifier.weight(1f))
                    Switch(f.isPremature, { v -> vm.edit { copy(isPremature = v) } })
                }
                if (f.isPremature) SettingRow("Original due date", f.dueDate?.toString() ?: "Choose a date") { pickDue = true }
                (f.validation as? AgeCalculator.Result.Invalid)?.let { Text(it.reason, color = MaterialTheme.colorScheme.error) }

                SectionTitle("Daily time")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TIME_BUDGETS.forEach { (m, label) ->
                        FilterChip(selected = f.minutes == m, onClick = { vm.edit { copy(minutes = m) } }, label = { Text(label) })
                    }
                }
                Button(onClick = { vm.save() }, enabled = !saving && f.name.isNotBlank() && f.validation is AgeCalculator.Result.Ok,
                    modifier = Modifier.fillMaxWidth()) { Text(if (saving) "Saving…" else "Save changes") }

                SectionTitle("Appearance")
                ThemePicker(selected = theme, onSelect = onThemeChange)

                SectionTitle("Notifications")
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("New week has started", Modifier.weight(1f))
                    Switch(f.weeklyNotifications, { v -> vm.edit { copy(weeklyNotifications = v) } })
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Gentle daily reminder", Modifier.weight(1f))
                    Switch(f.dailyReminder, { v -> vm.edit { copy(dailyReminder = v) } })
                }

                SectionTitle("Subscription")
                val sub = s.data.subscription
                Text(when {
                    sub == null -> "Status unavailable offline"
                    sub.hasPremium && sub.status == "trial" -> "Free trial active"
                    sub.hasPremium -> "Full plan active"
                    else -> "Free plan"
                })
                if (sub?.hasPremium != true) OutlinedButton(onClick = onUpgrade) { Text("See the full plan") }
                TextButton(onClick = { vm.restore() }) { Text("Restore purchases") }

                HorizontalDivider()
                TextButton(onClick = { vm.signOut(onSignedOut) }) { Text("Sign out", color = MaterialTheme.colorScheme.error) }
                DisclaimerCard("Guidance supports play and development and does not replace a pediatrician.")
            }
            if (pickBirth) DatePickerSheet(f.birthDate, { pickBirth = false }) { d -> vm.edit { copy(birthDate = d) } }
            if (pickDue) DatePickerSheet(f.dueDate ?: f.birthDate, { pickDue = false }) { d -> vm.edit { copy(dueDate = d) } }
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
