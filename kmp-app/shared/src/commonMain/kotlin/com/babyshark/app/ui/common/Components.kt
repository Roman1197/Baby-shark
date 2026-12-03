package com.babyshark.app.ui.common

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.PlayCircle
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.RadioButtonUnchecked
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.babyshark.app.data.dto.Domain
import com.babyshark.app.data.dto.ExerciseCard
import com.babyshark.app.data.dto.Unlock
import com.babyshark.app.i18n.LocalStrings
import com.babyshark.app.ui.theme.domainColor

@Composable
fun LoadingView(label: String? = null) {
    Column(Modifier.fillMaxSize(), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
        CircularProgressIndicator()
        Spacer(Modifier.height(12.dp))
        Text(label ?: LocalStrings.current.loading, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
fun ErrorView(message: String, onRetry: () -> Unit, onSignIn: (() -> Unit)? = null) {
    Column(
        Modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(message, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyLarge)
        Spacer(Modifier.height(16.dp))
        val s = LocalStrings.current
        if (onSignIn != null) Button(onClick = onSignIn) { Text(s.signIn) }
        else Button(onClick = onRetry) { Text(s.tryAgain) }
    }
}

@Composable
fun EmptyView(title: String, body: String) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
        Column(Modifier.fillMaxWidth().padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(title, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
            Spacer(Modifier.height(6.dp))
            Text(body, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
fun OfflineBanner(visible: Boolean) {
    if (!visible) return
    Row(
        Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.secondaryContainer, RoundedCornerShape(12.dp)).padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Filled.CloudOff, contentDescription = null, tint = MaterialTheme.colorScheme.onSecondaryContainer)
        Spacer(Modifier.width(8.dp))
        Text(LocalStrings.current.offlineBanner, color = MaterialTheme.colorScheme.onSecondaryContainer,
            style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
fun DisclaimerCard(text: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.Top) {
        Icon(Icons.Outlined.Info, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(8.dp))
        Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
fun DomainChip(domain: Domain) {
    val c = domainColor(domain)
    Row(
        Modifier.background(c.copy(alpha = 0.15f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(8.dp).background(c, CircleShape))
        Spacer(Modifier.width(6.dp))
        Text(LocalStrings.current.domain(domain), style = MaterialTheme.typography.labelSmall)
    }
}

/**
 * A week that isn't open to this parent: what's inside stays hidden. [Unlock.AD] weeks (11–25) offer a rewarded
 * ad that opens the week once; [Unlock.PAID] weeks (26–52) open only with the full plan.
 */
@Composable
fun LockedWeekCard(unlock: Unlock, onUnlock: () -> Unit, onWatchAd: () -> Unit, busy: Boolean = false, ads: Int = 1) {
    val s = LocalStrings.current
    val byAd = unlock == Unlock.AD
    val two = ads >= 2  // weeks 26–52: two ads open the week, then one per activity
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
        Column(Modifier.fillMaxWidth().padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Icon(Icons.Filled.Lock, null, tint = MaterialTheme.colorScheme.primary)
            Text(if (two) s.weekTwoAdsTitle else if (byAd) s.weekAdTitle else s.weekLockedTitle, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
            Text(if (two) s.weekTwoAdsBody else if (byAd) s.weekAdBody else s.weekLockedBody, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (byAd) {
                Button(onClick = onWatchAd, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                    Icon(Icons.Filled.PlayCircle, null); Spacer(Modifier.width(8.dp)); Text(if (two) s.openWeekWithTwoAds else s.openWeekWithAd)
                }
                OutlinedButton(onClick = onUnlock, modifier = Modifier.fillMaxWidth()) { Text(s.unlockFullPlan) }
            } else {
                Button(onClick = onUnlock, modifier = Modifier.fillMaxWidth()) { Text(s.unlockFullPlan) }
            }
        }
    }
}

@Composable
fun ExerciseCardView(card: ExerciseCard, onOpen: () -> Unit, onToggleDone: () -> Unit) {
    val s = LocalStrings.current
    Card(Modifier.fillMaxWidth().clickable(onClick = onOpen), elevation = CardDefaults.cardElevation(1.dp)) {
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            com.babyshark.app.ui.animation.ExerciseAnimation(
                card.animationKey, card.domain, Modifier.width(64.dp), height = 64.dp, animated = false,
            )
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    DomainChip(card.domain)
                    Spacer(Modifier.width(8.dp))
                    Text(s.minutes(card.durationMinutes), style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(8.dp))
                Text(card.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                if (card.unlock == Unlock.AD) Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.PlayCircle, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(4.dp))
                    Text(s.watchAdToOpen, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.primary)
                } else if (card.shortSummary.isNotBlank()) Text(card.shortSummary, style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.width(12.dp))
            when {
                // An activity that opens with an ad can still be ticked: ticking shows nothing new.
                card.locked && card.unlock != Unlock.AD -> Icon(Icons.Filled.Lock, contentDescription = s.partOfFullPlan,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant)
                else -> IconButton(onClick = onToggleDone) {
                    if (card.completed) Icon(Icons.Filled.CheckCircle, s.completed, tint = MaterialTheme.colorScheme.primary)
                    else Icon(Icons.Outlined.RadioButtonUnchecked, s.markCompleted)
                }
            }
        }
    }
}

@Composable
fun SectionTitle(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(top = 8.dp, bottom = 4.dp))
}
