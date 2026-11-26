package com.babyshark.app.ui.animation

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.MutableTransitionState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.slideInVertically
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember

/**
 * Fades and slides content in the first time it appears. Pass increasing [index] values for a
 * gentle staggered reveal (steps, explanation cards).
 */
@Composable
fun Appear(index: Int = 0, content: @Composable () -> Unit) {
    val state = remember { MutableTransitionState(false).apply { targetState = true } }
    AnimatedVisibility(
        visibleState = state,
        enter = fadeIn(tween(450, delayMillis = 90 * index)) +
            slideInVertically(tween(450, delayMillis = 90 * index)) { it / 4 },
    ) { content() }
}
