package com.babyshark.app.ui.profile

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.data.dto.NotificationPreferences
import com.babyshark.app.data.dto.NotificationPreferencesUpdate
import com.babyshark.app.data.repository.AppRepository
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.ui.common.SectionTitle
import com.babyshark.app.ui.common.userMessage
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch
import kotlinx.datetime.TimeZone

/** Push settings, stored on the server (GET/PATCH /notifications/preferences), so every device follows them. */
class NotificationSettingsViewModel(private val repo: AppRepository) : ViewModel() {
    private val _prefs = MutableStateFlow<NotificationPreferences?>(null)
    val prefs = _prefs.asStateFlow()
    private val _messages = Channel<String>(Channel.BUFFERED)
    val messages = _messages.receiveAsFlow()

    init { load() }

    fun load() = viewModelScope.launch {
        val p = runCatching { repo.notificationPreferences() }.getOrNull() ?: return@launch
        _prefs.value = p
        // Quiet hours are in the phone's time zone; keep the server in step (e.g. after travelling).
        val tz = TimeZone.currentSystemDefault().id
        if (p.timezone != tz) runCatching { repo.updateNotificationPreferences(NotificationPreferencesUpdate(timezone = tz)) }
            .onSuccess { _prefs.value = it }
    }

    fun update(body: NotificationPreferencesUpdate) = viewModelScope.launch {
        val before = _prefs.value ?: return@launch
        _prefs.value = before.copy( // optimistic
            weeklyStageEnabled = body.weeklyStageEnabled ?: before.weeklyStageEnabled,
            dailyExercisesEnabled = body.dailyExercisesEnabled ?: before.dailyExercisesEnabled,
            quietHoursStart = body.quietHoursStart ?: before.quietHoursStart,
            quietHoursEnd = body.quietHoursEnd ?: before.quietHoursEnd,
        )
        try {
            _prefs.value = repo.updateNotificationPreferences(body)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            _prefs.value = before
            _messages.send(e.userMessage())
        }
    }
}

@Composable
fun NotificationSettingsSection(vm: NotificationSettingsViewModel, snackbar: SnackbarHostState) {
    val t = LocalStrings.current
    val p by vm.prefs.collectAsState()
    LaunchedEffect(Unit) { vm.messages.collect { snackbar.showSnackbar(it) } }

    SectionTitle(t.notifications)
    val prefs = p ?: run { Text(t.statusUnavailable, color = MaterialTheme.colorScheme.onSurfaceVariant); return }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(t.newWeekStarted, Modifier.weight(1f))
        Switch(prefs.weeklyStageEnabled, { vm.update(NotificationPreferencesUpdate(weeklyStageEnabled = it)) })
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(t.dailyReminder, Modifier.weight(1f))
        Switch(prefs.dailyExercisesEnabled, { vm.update(NotificationPreferencesUpdate(dailyExercisesEnabled = it)) })
    }
    Text(t.quietHours, style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(top = 8.dp))
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        TimeField(t.quietFrom, prefs.quietHoursStart, Modifier.weight(1f)) { vm.update(NotificationPreferencesUpdate(quietHoursStart = it)) }
        TimeField(t.quietTo, prefs.quietHoursEnd, Modifier.weight(1f)) { vm.update(NotificationPreferencesUpdate(quietHoursEnd = it)) }
    }
    Text(t.quietHoursNote, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TimeField(label: String, value: String, modifier: Modifier, onPicked: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    OutlinedCard(modifier.clickable { open = true }) {
        Column(Modifier.padding(12.dp)) {
            Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value.take(5), style = MaterialTheme.typography.titleMedium)
        }
    }
    if (!open) return
    val (h, m) = value.split(":").let { (it.getOrNull(0)?.toIntOrNull() ?: 0) to (it.getOrNull(1)?.toIntOrNull() ?: 0) }
    val state = rememberTimePickerState(initialHour = h, initialMinute = m, is24Hour = true)
    val s = LocalStrings.current
    AlertDialog(
        onDismissRequest = { open = false },
        confirmButton = {
            TextButton(onClick = {
                open = false
                onPicked("${state.hour.toString().padStart(2, '0')}:${state.minute.toString().padStart(2, '0')}")
            }) { Text(s.ok) }
        },
        dismissButton = { TextButton(onClick = { open = false }) { Text(s.cancel) } },
        text = { TimePicker(state = state) },
    )
}
