package com.babyshark.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.lightColorScheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.babyshark.app.data.dto.Domain

private val Calm = lightColorScheme(
    primary = Color(0xFF2F726E),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDCEBEA),
    onPrimaryContainer = Color(0xFF173F3D),
    secondary = Color(0xFF7D8FE0),
    secondaryContainer = Color(0xFFE6E9FA),
    background = Color(0xFFF7FAF9),
    surface = Color.White,
    surfaceVariant = Color(0xFFEEF3F2),
    onSurface = Color(0xFF1F2A37),
    onSurfaceVariant = Color(0xFF5B6673),
    error = Color(0xFFB3261E),
)

fun domainColor(d: Domain): Color = when (d) {
    Domain.MOTOR -> Color(0xFFE7A35B)
    Domain.SENSORY -> Color(0xFF7D8FE0)
    Domain.LANGUAGE -> Color(0xFF5FB39A)
    Domain.SOCIAL -> Color(0xFFE07D9A)
}

@Composable
fun BabySharkTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = Calm,
        shapes = Shapes(
            small = RoundedCornerShape(10.dp),
            medium = RoundedCornerShape(16.dp),
            large = RoundedCornerShape(24.dp),
        ),
        content = content,
    )
}
