package com.babyshark.app.ui.onboarding

import androidx.compose.animation.AnimatedContent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.outlined.RadioButtonUnchecked
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.babyshark.app.domain.AgeCalculator
import com.babyshark.app.domain.PasswordPolicy
import com.babyshark.app.i18n.LocalStrings
import kotlinx.datetime.Instant
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.atStartOfDayIn
import kotlinx.datetime.toLocalDateTime

@Composable
fun OnboardingFlow(vm: OnboardingViewModel, onFinished: (babyName: String, week: Int) -> Unit) {
    val s by vm.state.collectAsState()
    val t = LocalStrings.current
    LaunchedEffect(Unit) {
        vm.effects.collect { e -> if (e is OnboardingEffect.Finished) onFinished(e.babyName, e.week) }
    }

    Column(Modifier.fillMaxSize().safeDrawingPadding().padding(24.dp)) {
        // Top bar: back arrow and step progress
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (s.step.ordinal > 0 && s.step != OnboardingStep.ASSEMBLY) {
                IconButton(onClick = vm::back) { Icon(Icons.AutoMirrored.Filled.ArrowBack, t.back) }
            } else Spacer(Modifier.size(48.dp))
            LinearProgressIndicator(
                progress = { (s.step.ordinal + 1f) / OnboardingStep.entries.size },
                modifier = Modifier.weight(1f).padding(horizontal = 8.dp),
            )
        }
        Spacer(Modifier.height(24.dp))

        Box(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            AnimatedContent(targetState = s.step, label = "onboarding") { step ->
                Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    when (step) {
                        OnboardingStep.WELCOME -> Welcome()
                        OnboardingStep.BABY -> BabyProfile(s, vm)
                        OnboardingStep.GOAL -> Choice(t.qGoal, GOAL_KEYS.map { Option(it, t.goal(it)) }, s.goal) { k -> vm.edit { copy(goal = k) } }
                        OnboardingStep.CHALLENGE -> Choice(t.qChallenge, CHALLENGE_KEYS.map { Option(it, t.challenge(it)) }, s.challenge) { k -> vm.edit { copy(challenge = k) } }
                        OnboardingStep.TIME -> Choice(
                            t.qTime,
                            TIME_BUDGETS.map { Option(it.toString(), t.budget(it)) },
                            s.minutes.toString(),
                        ) { k -> vm.edit { copy(minutes = k.toInt()) } }
                        OnboardingStep.TRUST -> Trust()
                        OnboardingStep.ACCOUNT -> Account(s, vm)
                        OnboardingStep.ASSEMBLY -> Assembly(s, vm)
                    }
                }
            }
        }

        // The recovery form has its own buttons, so the step button is hidden while it is open.
        if (s.step != OnboardingStep.ASSEMBLY && s.recovery == null) {
            Button(onClick = vm::next, enabled = s.canContinue, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                Text(if (s.step == OnboardingStep.WELCOME) t.letsBegin else t.continueLabel)
            }
            if (s.step == OnboardingStep.WELCOME) {
                // A parent with an account signs in straight away instead of answering the baby questions again.
                Spacer(Modifier.height(8.dp))
                OutlinedButton(onClick = vm::startReturning, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                    Text(t.haveAccount)
                }
            }
        }
    }
}

@Composable
private fun Heading(title: String, subtitle: String? = null) {
    Text(title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
    subtitle?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
}

@Composable
private fun Welcome() {
    val t = LocalStrings.current
    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        com.babyshark.app.ui.common.AppLogo(size = 140.dp, filledWeeks = 52)
    }
    Heading(t.welcomeTitle, t.welcomeBody)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun BabyProfile(s: OnboardingState, vm: OnboardingViewModel) {
    var pickBirth by remember { mutableStateOf(false) }
    var pickDue by remember { mutableStateOf(false) }
    val t = LocalStrings.current

    Heading(t.babyTitle)
    s.notice?.let { Text(it, color = MaterialTheme.colorScheme.primary) }
    OutlinedTextField(
        value = s.babyName, onValueChange = { v -> vm.edit { copy(babyName = v.take(80)) } },
        label = { Text(t.babyName) }, singleLine = true, modifier = Modifier.fillMaxWidth(),
    )
    DateField(t.birthDate, s.birthDate) { pickBirth = true }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Switch(checked = s.isPremature, onCheckedChange = { v -> vm.edit { copy(isPremature = v) } })
        Spacer(Modifier.width(12.dp))
        Text(t.prematureToggle)
    }
    if (s.isPremature) DateField(t.dueDate, s.dueDate) { pickDue = true }

    when (val p = s.agePreview) {
        is AgeCalculator.Result.Ok -> Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) {
            Column(Modifier.padding(16.dp)) {
                val c = p.age.chronological
                Text(t.f(t.babyIsOld, "name" to s.babyName.ifBlank { t.yourBaby.replaceFirstChar { it.uppercase() } },
                    "age" to t.weekDay(c.weeks, c.days)), fontWeight = FontWeight.SemiBold)
                p.age.adjusted?.let { Text(t.f(t.adjustedAge, "age" to t.weekDay(it.weeks, it.days))) }
                Text(
                    if (p.age.curriculumComplete) t.coversFirstYear
                    else t.f(t.startWithWeek, "n" to p.age.activeWeek),
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                )
            }
        }
        is AgeCalculator.Result.Invalid -> Text(t.ageProblem(p.reason), color = MaterialTheme.colorScheme.error)
        null -> Unit
    }

    if (pickBirth) DatePickerSheet(s.birthDate, onDismiss = { pickBirth = false }) { d -> vm.edit { copy(birthDate = d) } }
    if (pickDue) DatePickerSheet(s.dueDate ?: s.birthDate, onDismiss = { pickDue = false }) { d -> vm.edit { copy(dueDate = d) } }
}

@Composable
private fun DateField(label: String, value: LocalDate?, onClick: () -> Unit) {
    OutlinedCard(Modifier.fillMaxWidth().clickable(onClick = onClick)) {
        Column(Modifier.padding(16.dp)) {
            Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value?.toString() ?: LocalStrings.current.chooseDate, style = MaterialTheme.typography.bodyLarge)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DatePickerSheet(initial: LocalDate?, onDismiss: () -> Unit, onPicked: (LocalDate) -> Unit) {
    val state = rememberDatePickerState(initialSelectedDateMillis = initial?.atStartOfDayIn(TimeZone.UTC)?.toEpochMilliseconds())
    DatePickerDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            TextButton(onClick = {
                state.selectedDateMillis?.let {
                    onPicked(Instant.fromEpochMilliseconds(it).toLocalDateTime(TimeZone.UTC).date)
                }
                onDismiss()
            }) { Text(LocalStrings.current.ok) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(LocalStrings.current.cancel) } },
    ) { DatePicker(state = state) }
}

@Composable
private fun Choice(title: String, options: List<Option>, selected: String?, onSelect: (String) -> Unit) {
    Heading(title)
    options.forEach { o ->
        val isSel = o.key == selected
        OutlinedCard(
            Modifier.fillMaxWidth().selectable(selected = isSel, onClick = { onSelect(o.key) }),
            border = if (isSel) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else CardDefaults.outlinedCardBorder(),
        ) {
            Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                if (isSel) Icon(Icons.Filled.CheckCircle, null, tint = MaterialTheme.colorScheme.primary)
                else Icon(Icons.Outlined.RadioButtonUnchecked, null)
                Spacer(Modifier.width(12.dp))
                Text(o.label)
            }
        }
    }
}

@Composable
private fun Trust() {
    val t = LocalStrings.current
    Heading(t.trustTitle)
    Card {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            listOf(t.trust1, t.trust2, t.trust3).map { "• $it" }.forEachIndexed { i, line -> com.babyshark.app.ui.animation.Appear(i) { Text(line) } }
            // Parent feedback: show only real quotes collected with consent (e.g. served from the backend).
            // Don't ship invented testimonials.
            PARENT_QUOTES.firstOrNull()?.let { q ->
                Text("“${q.text}” ${q.attribution}", style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
    Text(
        t.trustDisclaimer,
        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
private fun Account(s: OnboardingState, vm: OnboardingViewModel) {
    val t = LocalStrings.current
    if (s.recovery != null) {
        Recovery(s, vm)
        return
    }
    Heading(if (s.hasAccount) t.welcomeBack else t.f(t.savePlan, "name" to s.babyName.ifBlank { t.yourBaby }),
        t.accountSubtitle)
    s.notice?.let { Text(it, color = MaterialTheme.colorScheme.primary) }
    if (vm.googleAvailable) {
        // Signs in, or creates the account, with Google: no password needed.
        OutlinedButton(onClick = vm::continueWithGoogle, enabled = !s.busy, modifier = Modifier.fillMaxWidth().height(52.dp)) {
            Text("G", fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.width(12.dp))
            Text(t.continueWithGoogle)
        }
        s.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        Text(t.orLabel, Modifier.fillMaxWidth(), textAlign = androidx.compose.ui.text.style.TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
    OutlinedTextField(
        value = s.email, onValueChange = { v -> vm.edit { copy(email = v) } }, label = { Text(t.email) },
        singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email), modifier = Modifier.fillMaxWidth(),
    )
    OutlinedTextField(
        value = s.password, onValueChange = { v -> vm.edit { copy(password = v) } }, label = { Text(t.password8) },
        singleLine = true, visualTransformation = PasswordVisualTransformation(),
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password), modifier = Modifier.fillMaxWidth(),
    )
    if (!s.hasAccount && s.password.isNotEmpty()) PasswordRules(s.password, s.email)
    TextButton(onClick = vm::toggleHasAccount) {
        Text(if (s.hasAccount) t.newHereCreate else t.haveAccount)
    }
    if (s.hasAccount) {
        TextButton(onClick = vm::startRecovery) { Text(t.forgotPassword) }
    }
}

/** Live checklist of the password rules. The server enforces the same rules (backend/app/domain/password.py). */
@Composable
private fun PasswordRules(password: String, email: String) {
    val t = LocalStrings.current
    val unmet = PasswordPolicy.unmet(password, email)
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        listOf(
            PasswordPolicy.Rule.LENGTH to t.pwRuleLength,
            PasswordPolicy.Rule.LETTER_AND_DIGIT to t.pwRuleLetterDigit,
            PasswordPolicy.Rule.NOT_GUESSABLE to t.pwRuleNotGuessable,
        ).forEach { (rule, label) ->
            val ok = rule !in unmet
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    if (ok) Icons.Filled.CheckCircle else Icons.Outlined.RadioButtonUnchecked, null,
                    tint = if (ok) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline,
                )
                Spacer(Modifier.width(8.dp))
                Text(label, style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

/** E-mail a code, then enter it with a new password. */
@Composable
private fun Recovery(s: OnboardingState, vm: OnboardingViewModel) {
    val t = LocalStrings.current
    Heading(t.recoverTitle, t.recoverSubtitle)
    if (s.recovery == RecoveryStage.EMAIL) {
        OutlinedTextField(
            value = s.email, onValueChange = { v -> vm.edit { copy(email = v) } }, label = { Text(t.email) },
            singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email), modifier = Modifier.fillMaxWidth(),
        )
        Button(onClick = vm::requestCode, enabled = s.email.contains('@') && !s.busy, modifier = Modifier.fillMaxWidth()) {
            Text(t.sendCode)
        }
    } else {
        Text(t.f(t.codeSentHint, "email" to s.email), color = MaterialTheme.colorScheme.onSurfaceVariant)
        OutlinedTextField(
            value = s.code, onValueChange = { v -> vm.edit { copy(code = v.filter(Char::isDigit).take(6)) } },
            label = { Text(t.codeLabel) }, singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = s.newPassword, onValueChange = { v -> vm.edit { copy(newPassword = v) } },
            label = { Text(t.newPasswordLabel) }, singleLine = true, visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password), modifier = Modifier.fillMaxWidth(),
        )
        PasswordRules(s.newPassword, s.email)
        Button(
            onClick = vm::resetPassword,
            enabled = s.code.length == 6 && PasswordPolicy.acceptable(s.newPassword, s.email) && !s.busy,
            modifier = Modifier.fillMaxWidth(),
        ) { Text(t.saveNewPassword) }
        TextButton(onClick = vm::requestCode, enabled = !s.busy) { Text(t.sendCode) }
    }
    s.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
    TextButton(onClick = vm::cancelRecovery) { Text(t.backToSignIn) }
}

@Composable
private fun Assembly(s: OnboardingState, vm: OnboardingViewModel) {
    val t = LocalStrings.current
    Heading(t.f(t.buildingPlan, "name" to s.babyName.ifBlank { t.yourBaby }))
    t.assemblySteps.forEachIndexed { i, label ->
        Row(verticalAlignment = Alignment.CenterVertically) {
            when {
                i < s.assemblyProgress -> Icon(Icons.Filled.CheckCircle, null, tint = MaterialTheme.colorScheme.primary)
                i == s.assemblyProgress && s.error == null -> CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp)
                else -> Icon(Icons.Outlined.RadioButtonUnchecked, null, tint = MaterialTheme.colorScheme.outline)
            }
            Spacer(Modifier.width(12.dp))
            Text(label)
        }
    }
    s.error?.let {
        Text(it, color = MaterialTheme.colorScheme.error)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = vm::retryAssembly) { Text(t.tryAgain) }
            OutlinedButton(onClick = vm::back) { Text(t.editDetails) }
        }
    }
}

private data class Option(val key: String, val label: String)

data class ParentQuote(val text: String, val attribution: String)

/** Fill with real, consented parent feedback before launch. Leave it empty to hide the quote. */
val PARENT_QUOTES: List<ParentQuote> = emptyList()
