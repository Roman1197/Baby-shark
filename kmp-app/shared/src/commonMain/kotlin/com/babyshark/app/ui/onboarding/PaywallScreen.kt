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
import com.babyshark.app.i18n.I18n
import com.babyshark.app.i18n.LocalStrings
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

class PaywallViewModel(
    private val billing: BillingService,
    private val premium: com.babyshark.app.billing.PremiumSync? = null,
) : ViewModel() {
    private val _state = MutableStateFlow(PaywallState())
    val state = _state.asStateFlow()

    init {
        viewModelScope.launch {
            try {
                val plans = billing.plans()
                // An empty list means the store has no offering yet (see docs/MONETIZATION.md): say so, do not fail silently.
                _state.update {
                    it.copy(plans = plans, selected = plans.firstOrNull { p -> p.isAnnual }?.id ?: plans.firstOrNull()?.id,
                        loading = false, message = if (plans.isEmpty()) I18n.strings.plansError else null)
                }
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                _state.update { it.copy(loading = false, message = I18n.strings.plansError) }
            }
        }
    }

    fun select(id: String) = _state.update { it.copy(selected = id, message = null) }

    fun purchase() {
        val id = _state.value.selected
        if (id == null) {
            _state.update { it.copy(message = I18n.strings.plansError) }
            return
        }
        perform { billing.purchase(id) }
    }

    fun restore() = perform { billing.restore() }

    /** Link the store to this account first; after a yes, wait briefly for the server to confirm. */
    private suspend fun withServer(action: suspend () -> PurchaseResult): PurchaseResult {
        premium?.prepare()
        val r = action()
        if (r == PurchaseResult.Success) premium?.confirm()
        return r
    }

    private fun perform(action: suspend () -> PurchaseResult) = viewModelScope.launch {
        if (_state.value.purchasing) return@launch
        _state.update { it.copy(purchasing = true, message = null) }
        val r = try {
            withServer(action)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            PurchaseResult.Failed(I18n.strings.storeError)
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


@Composable
fun PaywallScreen(vm: PaywallViewModel, babyName: String, week: Int, onClose: () -> Unit) {
    val s by vm.state.collectAsState()
    val t = LocalStrings.current
    LaunchedEffect(s.done) { if (s.done) onClose() }
    val trialDays = s.plans.firstOrNull { it.id == s.selected }?.trialDays ?: 7

    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        Row(Modifier.fillMaxWidth().padding(8.dp), horizontalArrangement = Arrangement.End) {
            IconButton(onClick = onClose) { Icon(Icons.Filled.Close, t.closeContinueFree) }
        }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text(t.f(t.paywallTitle, "name" to babyName, "n" to week), style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            listOf(t.f(t.pwBullet1, "name" to babyName), t.pwBullet2, t.pwBullet3, t.pwBullet4).forEach { b ->
                Row(verticalAlignment = Alignment.Top) {
                    Icon(Icons.Filled.Check, null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(8.dp)); Text(b)
                }
            }

            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Timeline(t.tlToday, t.tlTodayBody)
                    Timeline(t.tlBefore, t.tlBeforeBody)
                    Timeline(t.f(t.tlAfter, "n" to trialDays), t.tlAfterBody)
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
                            Text(if (p.isAnnual) t.planAnnual else t.planMonthly, fontWeight = FontWeight.SemiBold)
                            Text(p.priceLabel)
                            p.perMonthLabel?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                        }
                        if (p.isAnnual) AssistChip(onClick = { vm.select(p.id) }, label = { Text(t.bestValue) })
                    }
                }
            }
            s.message?.let { Text(it, color = MaterialTheme.colorScheme.error) }

            Text(t.questions, style = MaterialTheme.typography.titleMedium)
            listOf(t.faqCancelQ to t.faqCancelA, t.faqFreeQ to t.faqFreeA, t.faqMedicalQ to t.faqMedicalA).forEach { (q, a) ->
                Column { Text(q, fontWeight = FontWeight.Medium); Text(a, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            }
            DisclaimerCard(t.guidanceDisclaimer)
        }
        Column(Modifier.padding(24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = vm::purchase, enabled = s.selected != null && !s.purchasing,
                modifier = Modifier.fillMaxWidth().height(52.dp)) {
                Text(if (s.purchasing) t.starting else t.f(t.startTrial, "n" to trialDays))
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                TextButton(onClick = onClose) { Text(t.continueFree) }
                TextButton(onClick = vm::restore, enabled = !s.purchasing) { Text(t.restore) }
            }
        }
    }
}

@Composable
private fun Timeline(title: String, body: String) {
    Column { Text(title, fontWeight = FontWeight.SemiBold); Text(body, style = MaterialTheme.typography.bodyMedium) }
}
