package com.babyshark.app.ui.common

import androidx.compose.runtime.Composable

/** Runs [onBack] when the system back gesture or button is used. On Android this is the hardware/gesture back. */
@Composable
expect fun PlatformBackHandler(onBack: () -> Unit)
