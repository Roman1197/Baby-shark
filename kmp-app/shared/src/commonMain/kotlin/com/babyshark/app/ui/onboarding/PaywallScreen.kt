package com.babyshark.app.ui.onboarding

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.Plan
import com.babyshark.app.billing.PurchaseResult
import com.babyshark.app.ui.common.DisclaimerCard
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class PaywallState(
    val plans: List<Plan> = emptyList(),
    val selected: String? = null,
    val loading: Boolean = true,
    val purchasing: Boolean = false,
    val message: String? = null,
    val done: Boolean = false,
)

class PaywallViewModel(private val billing: BillingService) : ViewModel() {
    private val _state = MutableStateFlow(PaywallState())
    val state = _state.asStateFlow()

    init {
        viewModelScope.launch {
            try {
                val plans = billing.plans()
                _state.update { it.copy(plans = plans, selected = plans.firstOrNull { p -> p.isAnnual }?.id ?: plans.firstOrNull()?.id, loading = false) }
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                _state.update { it.copy(loading = false, message = "We couldn't load plans right now. You can continue with free activities.") }
            }
        }
    }

    fun select(id: String) = _state.update { it.copy(selected = id, message = null) }

    fun purchase() {
        val id = _state.value.selected ?: return
        perform { billing.purchase(id) }
    }

    fun restore() = perform { billing.restore() }

    private fun perform(action: suspend () -> PurchaseResult) = viewModelScope.launch {
        if (_state.value.purchasing) return@launch
        _state.update { it.copy(purchasing = true, message = null) }
        val r = try {
            action()
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            PurchaseResult.Failed("Something went wrong with the store. Please try again.")
        }
        _state.update {
            when (r) {
                PurchaseResult.Success -> it.copy(purchasing = false, done = true)
                PurchaseResult.Cancelled -> it.copy(purchasing = false)
                is PurchaseResult.Failed -> it.copy(purchasing = false, message = r.message)
            }
        }
    }
}

private val FAQ = listOf(
    "Can I cancel anytime?" to "Yes. Cancel in your App Store or Google Play settings before the trial ends and you won't be charged.",
    "What do I get for free?" to "A few free-preview activities every week, plus the full 0–52 week path overview.",
    "Is this medical advice?" to "No. It's play-based guidance. Your pediatrician is always the right person for health questions.",
)

@Composable
fun PaywallScreen(vm: PaywallViewModel, babyName: String, week: Int, onClose: () -> Unit) {
    val s by vm.state.collectAsState()
    LaunchedEffect(s.done) { if (s.done) onClose() }
    val trialDays = s.plans.firstOrNull { it.id == s.selected }?.trialDays ?: 7

    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        Row(Modifier.fillMaxWidth().padding(8.dp), horizontalArrangement = Arrangement.End) {
            IconButton(onClick = onClose) { Icon(Icons.Filled.Close, "Close and continue with free activities") }
        }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text("$babyName's plan for Week $week is ready", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            listOf(
                "2–3 gentle activities each day, matched to $babyName's week",
                "A step-by-step path through all 52 weeks of the first year",
                "Calm milestone tracking, without comparisons",
                "Short videos and clear 'what to watch for' notes",
            ).forEach { b ->
                Row(verticalAlignment = Alignment.Top) {
                    Icon(Icons.Filled.Check, null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(8.dp)); Text(b)
                }
            }

            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Timeline("Today", "Full access starts. No charge today.")
                    Timeline("Before trial ends", "We'll remind you 2 days before your trial ends.")
                    Timeline("After $trialDays days", "Your plan begins, unless you cancel first.")
                }
            }

            if (s.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
            s.plans.forEach { p ->
                val sel = p.id == s.selected
                OutlinedCard(
                    Modifier.fillMaxWidth().selectable(selected = sel, onClick = { vm.select(p.id) }),
                    border = if (sel) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else CardDefaults.outlinedCardBorder(),
                ) {
                    Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(p.title, fontWeight = FontWeight.SemiBold)
                            Text(p.priceLabel)
                            p.perMonthLabel?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                        }
                        if (p.isAnnual) AssistChip(onClick = { vm.select(p.id) }, label = { Text("Best value") })
                    }
                }
            }
            s.message?.let { Text(it, color = MaterialTheme.colorScheme.error) }

            Text("Questions", style = MaterialTheme.typography.titleMedium)
            FAQ.forEach { (q, a) ->
                Column { Text(q, fontWeight = FontWeight.Medium); Text(a, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            }
            DisclaimerCard("Guidance supports play and development and does not replace a pediatrician.")
        }
        Column(Modifier.padding(24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = vm::purchase, enabled = s.selected != null && !s.purchasing,
                modifier = Modifier.fillMaxWidth().height(52.dp)) {
                Text(if (s.purchasing) "Starting…" else "Start $trialDays-day free trial")
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                TextButton(onClick = onClose) { Text("Continue with free activities") }
                TextButton(onClick = vm::restore, enabled = !s.purchasing) { Text("Restore") }
            }
        }
    }
}

@Composable
private fun Timeline(title: String, body: String) {
    Column { Text(title, fontWeight = FontWeight.SemiBold); Text(body, style = MaterialTheme.typography.bodyMedium) }
}
