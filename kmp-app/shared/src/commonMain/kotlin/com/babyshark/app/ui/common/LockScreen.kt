package com.babyshark.app.ui.common

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Fingerprint
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.babyshark.app.i18n.LocalStrings

/**
 * Shown instead of the app while the fingerprint or face lock is on. The prompt opens by itself; if the parent
 * closes it, "Unlock" opens it again and "Sign out" is the way out (then signing in with a password works).
 */
@Composable
fun LockScreen(onUnlock: () -> Unit, onSignOut: () -> Unit) {
    val t = LocalStrings.current
    LaunchedEffect(Unit) { onUnlock() }
    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(32.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        AppLogo(size = 120.dp)
        Text(t.lockedTitle, style = MaterialTheme.typography.headlineSmall, textAlign = TextAlign.Center)
        Text(t.lockedSubtitle, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Button(onClick = onUnlock, modifier = Modifier.fillMaxWidth().height(52.dp)) {
            Icon(Icons.Filled.Fingerprint, null)
            Spacer(Modifier.width(8.dp))
            Text(t.unlockAction)
        }
        TextButton(onClick = onSignOut) { Text(t.signOut) }
    }
}
