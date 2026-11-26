package com.babyshark.app.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.babyshark.app.data.dto.Domain

/**
 * Warm pastel themes. Buttons are pastel with dark cocoa text (instead of white on pastel),
 * so labels keep good contrast while the overall look stays soft.
 */
enum class AppTheme(val label: String, val swatch: List<Color>, val scheme: ColorScheme) {
    PEACH_BLOSSOM(
        "Peach Blossom", listOf(Color(0xFFF2A68A), Color(0xFFFDE3D7), Color(0xFFE9B8C0)),
        warmLight(
            primary = 0xFFF2A68A, onPrimary = 0xFF4A2E25, container = 0xFFFDE3D7, onContainer = 0xFF5A3527,
            secondary = 0xFFE9B8C0, secondaryContainer = 0xFFFBE6E9, background = 0xFFFFF8F3, variant = 0xFFF8EDE6,
        ),
    ),
    APRICOT_CREAM(
        "Apricot Cream", listOf(Color(0xFFF5B97A), Color(0xFFFDEBD3), Color(0xFFF2D59B)),
        warmLight(
            primary = 0xFFF5B97A, onPrimary = 0xFF4A3018, container = 0xFFFDEBD3, onContainer = 0xFF55371B,
            secondary = 0xFFF2D59B, secondaryContainer = 0xFFFBF1D9, background = 0xFFFFFAF2, variant = 0xFFF7EEDF,
        ),
    ),
    HONEY_MILK(
        "Honey Milk", listOf(Color(0xFFEBCB7E), Color(0xFFFAF0CF), Color(0xFFD9C3A3)),
        warmLight(
            primary = 0xFFEBCB7E, onPrimary = 0xFF43351A, container = 0xFFFAF0CF, onContainer = 0xFF4E3D1C,
            secondary = 0xFFD9C3A3, secondaryContainer = 0xFFF3EADB, background = 0xFFFFFCF4, variant = 0xFFF4EEDC,
        ),
    ),
    ROSE_CLAY(
        "Rose Clay", listOf(Color(0xFFE4A0A0), Color(0xFFF9DEDD), Color(0xFFD7B4A4)),
        warmLight(
            primary = 0xFFE4A0A0, onPrimary = 0xFF4A2629, container = 0xFFF9DEDD, onContainer = 0xFF57302F,
            secondary = 0xFFD7B4A4, secondaryContainer = 0xFFF4E3DA, background = 0xFFFFF7F6, variant = 0xFFF6E9E7,
        ),
    ),
    LAVENDER_DUSK(
        "Lavender Dusk", listOf(Color(0xFFC7AEDB), Color(0xFFEEE4F6), Color(0xFFEBC0B0)),
        warmLight(
            primary = 0xFFC7AEDB, onPrimary = 0xFF36294A, container = 0xFFEEE4F6, onContainer = 0xFF3F3052,
            secondary = 0xFFEBC0B0, secondaryContainer = 0xFFF9E7E0, background = 0xFFFCF8FB, variant = 0xFFF1EBF3,
        ),
    ),
    NIGHT_FEED(
        "Night Feed (dark)", listOf(Color(0xFF2A2220), Color(0xFFF2A68A), Color(0xFF5A3E33)),
        darkColorScheme(
            primary = Color(0xFFF2A68A), onPrimary = Color(0xFF3B231A),
            primaryContainer = Color(0xFF5A3E33), onPrimaryContainer = Color(0xFFFDE3D7),
            secondary = Color(0xFFE9B8C0), onSecondary = Color(0xFF3E2328),
            secondaryContainer = Color(0xFF4A3A3C), onSecondaryContainer = Color(0xFFF7E2E5),
            background = Color(0xFF2A2220), onBackground = Color(0xFFF3E6DF),
            surface = Color(0xFF342B28), onSurface = Color(0xFFF3E6DF),
            surfaceVariant = Color(0xFF3F3431), onSurfaceVariant = Color(0xFFC9B7AE),
            outline = Color(0xFF6E5C55), error = Color(0xFFF2B8B5),
        ),
    );

    val isDark: Boolean get() = this == NIGHT_FEED

    companion object {
        val Default = PEACH_BLOSSOM
        fun fromName(name: String?): AppTheme = entries.firstOrNull { it.name == name } ?: Default
    }
}

private fun warmLight(
    primary: Long, onPrimary: Long, container: Long, onContainer: Long,
    secondary: Long, secondaryContainer: Long, background: Long, variant: Long,
) = lightColorScheme(
    primary = Color(primary), onPrimary = Color(onPrimary),
    primaryContainer = Color(container), onPrimaryContainer = Color(onContainer),
    secondary = Color(secondary), onSecondary = Color(0xFF3B2F2B),
    secondaryContainer = Color(secondaryContainer), onSecondaryContainer = Color(0xFF3B2F2B),
    background = Color(background), onBackground = Color(0xFF3B2F2B),
    surface = Color.White, onSurface = Color(0xFF3B2F2B),
    surfaceVariant = Color(variant), onSurfaceVariant = Color(0xFF7A6760),
    outline = Color(0xFFD9C3B8), error = Color(0xFFB3261E),
)

/** Pastel domain colours, readable on every theme. */
fun domainColor(d: Domain): Color = when (d) {
    Domain.MOTOR -> Color(0xFFF0B27A)
    Domain.SENSORY -> Color(0xFFA8B8E8)
    Domain.LANGUAGE -> Color(0xFF8FCBB3)
    Domain.SOCIAL -> Color(0xFFEBA3B5)
}

@Composable
fun BabySharkTheme(theme: AppTheme = AppTheme.Default, content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = theme.scheme,
        shapes = Shapes(
            small = RoundedCornerShape(12.dp),
            medium = RoundedCornerShape(20.dp),
            large = RoundedCornerShape(28.dp),
        ),
        content = content,
    )
}
