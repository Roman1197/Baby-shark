package com.babyshark.app.ui.today

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.background
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.PlayCircle
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.babyshark.app.data.dto.ExerciseCard
import com.babyshark.app.data.repository.AppRepository
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.ui.draw.scale
import com.babyshark.app.ui.animation.Appear
import com.babyshark.app.ui.animation.ExerciseAnimation
import com.babyshark.app.ui.common.DisclaimerCard
import com.babyshark.app.ui.common.DomainChip
import com.babyshark.app.ui.common.SectionTitle
import com.babyshark.app.ui.common.userMessage
import kotlinx.coroutines.launch

private const val DISCLAIMER =
    "These activities support everyday play and development. They don't replace advice from your pediatrician."

@Composable
fun ExerciseDetailScreen(
    card: ExerciseCard,
    weekNumber: Int,
    babyId: Long,
    repo: AppRepository,
    snackbar: SnackbarHostState,
) {
    var done by remember(card.id) { mutableStateOf(card.completed) }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val uri = LocalUriHandler.current
    val bounce = remember { Animatable(1f) }
    LaunchedEffect(done) {
        // Celebrate only a fresh completion, not when opening an already-done card.
        if (done && !card.completed) {
            bounce.animateTo(1.06f, tween(140))
            bounce.animateTo(1f, spring(dampingRatio = 0.4f))
        }
    }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            DomainChip(card.domain)
            Spacer(Modifier.width(8.dp))
            Text("${card.durationMinutes} min", color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        ExerciseAnimation(card.animationKey, card.domain, height = 200.dp)
        Text(card.title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
        Text(card.shortSummary)

        card.mediaUrl?.let { url ->
            OutlinedButton(onClick = { runCatching { uri.openUri(url) } }) {
                Icon(Icons.Filled.PlayCircle, null); Spacer(Modifier.width(8.dp)); Text("Watch the short video")
            }
        }

        if (!card.materials.isNullOrEmpty()) {
            SectionTitle("You'll need")
            card.materials.forEach { Text("• $it") }
        }

        SectionTitle("Steps")
        card.instructions.orEmpty().forEachIndexed { i, step ->
            Appear(i) { Row(verticalAlignment = Alignment.Top) {
                Box(Modifier.size(26.dp).background(MaterialTheme.colorScheme.primaryContainer, CircleShape), contentAlignment = Alignment.Center) {
                    Text("${i + 1}", style = MaterialTheme.typography.labelMedium)
                }
                Spacer(Modifier.width(10.dp))
                Text(step, Modifier.padding(top = 3.dp))
            } }
        }

        card.whatToWatchFor?.takeIf { it.isNotBlank() }?.let {
            SectionTitle("What to watch for")
            Text(it)
        }

        Spacer(Modifier.height(8.dp))
        Button(
            onClick = {
                busy = true
                scope.launch {
                    val target = !done
                    try {
                        val sent = repo.setExerciseDone(babyId, card.id, weekNumber, target)
                        done = target
                        if (!sent) snackbar.showSnackbar("Saved. It will sync when you're back online.")
                    } catch (e: Exception) {
                        if (e is kotlinx.coroutines.CancellationException) throw e
                        snackbar.showSnackbar(e.userMessage())
                    } finally { busy = false }
                }
            },
            enabled = !busy,
            modifier = Modifier.fillMaxWidth().height(52.dp).scale(bounce.value),
            colors = if (done) ButtonDefaults.outlinedButtonColors() else ButtonDefaults.buttonColors(),
        ) {
            if (done) { Icon(Icons.Filled.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text("Completed · tap to undo") }
            else Text("Mark as completed")
        }
        DisclaimerCard(DISCLAIMER)
    }
}
