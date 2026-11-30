package com.babyshark.app.ui.common

import androidx.compose.runtime.Composable

// iOS has no system back button; navigation there uses the on-screen back arrows.
@Composable
actual fun PlatformBackHandler(onBack: () -> Unit) {
}
