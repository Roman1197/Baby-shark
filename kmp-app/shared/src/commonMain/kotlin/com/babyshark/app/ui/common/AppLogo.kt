package com.babyshark.app.ui.common

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

// Brand colours: fixed, independent of the selected theme (matches design/logo/concept-a-week-ring.svg).
private val Peach = Color(0xFFF4A98A)
private val PeachLight = Color(0xFFF9CDB8)
private val Honey = Color(0xFFF2CF8C)
private val Rose = Color(0xFFE8A0A8)
private val Cocoa = Color(0xFF6B4E45)

/**
 * The "week ring" logo: 52 dots for the 52 weeks, a sleeping baby in the middle.
 * When [animated], the ring fills to [filledWeeks] dot by dot and the baby breathes gently.
 */
@Composable
fun AppLogo(size: Dp = 120.dp, filledWeeks: Int = 18, animated: Boolean = true, modifier: Modifier = Modifier) {
    val t = rememberInfiniteTransition(label = "logo")
    val breath by t.animateFloat(
        1f, if (animated) 1.04f else 1f,
        infiniteRepeatable(tween(1800, easing = FastOutSlowInEasing), RepeatMode.Reverse), label = "breath",
    )
    val target = filledWeeks.coerceIn(0, 52)
    val fill = remember { Animatable(if (animated) 0f else target.toFloat()) }
    LaunchedEffect(target, animated) {
        if (animated) fill.animateTo(target.toFloat(), tween(durationMillis = 1400, easing = LinearEasing))
        else fill.snapTo(target.toFloat())
    }
    Canvas(modifier.size(size)) { drawWeekRing(fill.value.toInt(), breath) }
}

private fun DrawScope.drawWeekRing(filled: Int, breath: Float) {
    val u = this.size.minDimension / 512f // design units → px
    fun p(x: Float, y: Float) = Offset(x * u, y * u)
    for (i in 0 until 52) {
        val a = -PI / 2 + 2 * PI * i / 52
        drawCircle(if (i < filled) Peach else PeachLight, 8 * u, p(256 + 170 * cos(a).toFloat(), 256 + 170 * sin(a).toFloat()))
    }
    scale(breath, pivot = p(256f, 262f)) {
        drawCircle(Honey, 104 * u, p(256f, 262f))
        drawCircle(Rose.copy(alpha = .7f), 14 * u, p(196f, 296f))
        drawCircle(Rose.copy(alpha = .7f), 14 * u, p(316f, 296f))
        val stroke = Stroke(width = 10 * u, cap = StrokeCap.Round)
        // closed eyes and smile as shallow arcs
        drawArc(Cocoa, 20f, 140f, false, p(206f, 248f), Size(32 * u, 22 * u), style = stroke)
        drawArc(Cocoa, 20f, 140f, false, p(274f, 248f), Size(32 * u, 22 * u), style = stroke)
        drawArc(Cocoa, 20f, 140f, false, p(240f, 298f), Size(32 * u, 18 * u), style = Stroke(9 * u, cap = StrokeCap.Round))
        // little curl of hair
        drawArc(Cocoa, 90f, 230f, false, p(236f, 120f), Size(30 * u, 40 * u), style = stroke)
    }
}
