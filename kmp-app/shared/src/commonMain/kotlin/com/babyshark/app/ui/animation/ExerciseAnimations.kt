package com.babyshark.app.ui.animation

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.babyshark.app.data.dto.Domain
import com.babyshark.app.ui.theme.domainColor
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** Keys match AnimationKey in backend/app/schemas/common.py. Unknown or null keys fall back by domain. */
enum class Scene(val key: String, val description: String) {
    CUDDLE("cuddle", "A baby resting on a parent's chest, with a gentle heartbeat"),
    FACE("face", "A friendly face blinking and changing expression"),
    COO("coo", "Parent and baby taking turns making sounds"),
    CONTRAST("contrast", "Black and white shapes slowly changing"),
    TUMMY("tummy", "A baby on their tummy lifting their head"),
    SOUND("sound", "A rattle gently shaking with sound waves"),
    TRACKING("tracking", "A baby's eyes following a ball side to side"),
    LEGS("legs", "A baby on their back with legs cycling"),
    MIRROR("mirror", "A baby looking at their reflection"),
    SONG("song", "Music notes floating up from a singing parent"),
    TOUCH("touch", "A soft texture brushing a baby's palm"),
    SMILE("smile", "A baby's smile growing, with sparkles");

    companion object {
        fun resolve(key: String?, domain: Domain): Scene = entries.firstOrNull { it.key == key } ?: when (domain) {
            Domain.MOTOR -> TUMMY
            Domain.SENSORY -> TRACKING
            Domain.LANGUAGE -> COO
            Domain.SOCIAL -> SMILE
        }
    }
}

private class Palette(val skin: Color, val parent: Color, val accent: Color, val ink: Color, val soft: Color, val bg: Color)

/**
 * Looping illustration for an exercise. [animated] = false draws a still frame
 * (used for small thumbnails, which saves battery in lists).
 */
@Composable
fun ExerciseAnimation(
    key: String?,
    domain: Domain,
    modifier: Modifier = Modifier,
    height: Dp = 180.dp,
    animated: Boolean = true,
) {
    val scene = Scene.resolve(key, domain)
    val str = com.babyshark.app.i18n.LocalStrings.current
    val description = when (scene) {
        Scene.CUDDLE -> str.sceneCuddle; Scene.FACE -> str.sceneFace; Scene.COO -> str.sceneCoo
        Scene.CONTRAST -> str.sceneContrast; Scene.TUMMY -> str.sceneTummy; Scene.SOUND -> str.sceneSound
        Scene.TRACKING -> str.sceneTracking; Scene.LEGS -> str.sceneLegs; Scene.MIRROR -> str.sceneMirror
        Scene.SONG -> str.sceneSong; Scene.TOUCH -> str.sceneTouch; Scene.SMILE -> str.sceneSmile
    }
    val cs = MaterialTheme.colorScheme
    val pal = Palette(
        skin = Color(0xFFF6D3B5), parent = cs.primaryContainer, accent = domainColor(domain),
        ink = Color(0xFF6B4E45), soft = cs.secondaryContainer, bg = cs.surfaceVariant,
    )
    val tr = rememberInfiniteTransition(label = "scene")
    val loop by tr.animateFloat(0f, 1f, infiniteRepeatable(tween(3200, easing = LinearEasing)), label = "loop")
    val t = if (animated) loop else 0.3f
    Canvas(
        modifier.fillMaxWidth().height(height)
            .background(pal.bg, RoundedCornerShape(20.dp))
            .semantics { contentDescription = description },
    ) { drawScene(scene, t, pal) }
}

/** 0→1→0 smoothly over one loop. */
private fun wave(t: Float, phase: Float = 0f) = ((1 - cos(2 * PI * (t + phase))) / 2).toFloat()

private fun DrawScope.drawScene(scene: Scene, t: Float, p: Palette) {
    val u = size.minDimension / 100f
    val c = Offset(size.width / 2, size.height / 2)
    fun o(x: Float, y: Float) = Offset(c.x + x * u, c.y + y * u)
    val line = Stroke(width = 2.4f * u, cap = StrokeCap.Round)

    fun face(at: Offset, r: Float, eyesOpen: Boolean = true, smile: Float = 0.5f, color: Color = p.skin) {
        drawCircle(color, r * u, at)
        val eyeDy = -0.15f * r * u
        for (dx in listOf(-0.35f, 0.35f)) {
            val e = Offset(at.x + dx * r * u, at.y + eyeDy)
            if (eyesOpen) drawCircle(p.ink, 0.09f * r * u, e)
            else drawLine(p.ink, Offset(e.x - 0.12f * r * u, e.y), Offset(e.x + 0.12f * r * u, e.y), 0.07f * r * u, StrokeCap.Round)
        }
        val m = Path().apply {
            moveTo(at.x - 0.3f * r * u, at.y + 0.3f * r * u)
            quadraticTo(at.x, at.y + (0.3f + 0.35f * smile) * r * u, at.x + 0.3f * r * u, at.y + 0.3f * r * u)
        }
        drawPath(m, p.ink, style = Stroke(0.08f * r * u, cap = StrokeCap.Round))
        drawCircle(Color(0x55E8A0A8), 0.12f * r * u, Offset(at.x - 0.55f * r * u, at.y + 0.2f * r * u))
        drawCircle(Color(0x55E8A0A8), 0.12f * r * u, Offset(at.x + 0.55f * r * u, at.y + 0.2f * r * u))
    }

    fun heart(at: Offset, s: Float, color: Color) {
        val h = Path().apply {
            moveTo(at.x, at.y + 6 * s * u)
            cubicTo(at.x - 10 * s * u, at.y - 2 * s * u, at.x - 4 * s * u, at.y - 10 * s * u, at.x, at.y - 4 * s * u)
            cubicTo(at.x + 4 * s * u, at.y - 10 * s * u, at.x + 10 * s * u, at.y - 2 * s * u, at.x, at.y + 6 * s * u)
        }
        drawPath(h, color)
    }

    fun note(at: Offset, alpha: Float) {
        val col = p.ink.copy(alpha = alpha)
        drawCircle(col, 2.4f * u, at)
        drawLine(col, Offset(at.x + 2.2f * u, at.y), Offset(at.x + 2.2f * u, at.y - 9 * u), 1.2f * u)
        drawLine(col, Offset(at.x + 2.2f * u, at.y - 9 * u), Offset(at.x + 6 * u, at.y - 7 * u), 1.2f * u)
    }

    fun ground() = drawLine(p.soft, o(-90f, 30f), o(90f, 30f), 3 * u, StrokeCap.Round)

    when (scene) {
        Scene.CUDDLE -> {
            drawCircle(p.parent, 36 * u, o(0f, 22f)) // parent chest
            face(o(-4f, -6f), 16f, eyesOpen = false, smile = 0.6f)
            val beat = 1f + 0.18f * wave(t * 2)
            heart(o(22f, -24f), beat, p.accent)
        }
        Scene.FACE -> {
            val blink = (t % 0.5f) in 0.44f..0.48f
            face(c, 30f, eyesOpen = !blink, smile = wave(t))
        }
        Scene.COO -> {
            face(o(-32f, 4f), 20f, color = p.parent)
            face(o(30f, 10f), 14f, smile = 0.7f)
            val parentTurn = t < 0.5f
            val k = (t % 0.5f) * 2
            for (i in 0..2) {
                val a = ((k * 3 - i).coerceIn(0f, 1f))
                val r = (6 + i * 6) * u
                val at = if (parentTurn) o(-10f, 0f) else o(16f, 6f)
                drawArc(p.accent.copy(alpha = a), if (parentTurn) -40f else 140f, 80f, false,
                    Offset(at.x - r, at.y - r), Size(2 * r, 2 * r), style = line)
            }
        }
        Scene.CONTRAST -> {
            val card = Size(56 * u, 56 * u)
            val tl = Offset(c.x - card.width / 2, c.y - card.height / 2)
            drawRect(Color.White, tl, card)
            if (t < 0.5f) {
                for (i in 0 until 4) drawRect(Color.Black, Offset(tl.x + i * 14 * u, tl.y), Size(7 * u, card.height))
            } else {
                for (r in 4 downTo 1) drawCircle(if (r % 2 == 0) Color.Black else Color.White, r * 6.5f * u, c)
            }
            drawRect(p.ink, Offset(tl.x - 2 * u, tl.y - 2 * u), Size(card.width + 4 * u, card.height + 4 * u), style = Stroke(1.5f * u))
        }
        Scene.TUMMY -> {
            ground()
            drawOval(p.skin, o(-26f, 14f), Size(52 * u, 16 * u)) // body on tummy
            drawLine(p.skin, o(-10f, 24f), o(-18f, 30f), 5 * u, StrokeCap.Round) // arm
            val lift = wave(t)
            face(o(-30f, 10f - 14f * lift), 12f, smile = 0.4f + 0.4f * lift)
        }
        Scene.SOUND -> {
            val ang = 18f * sin(2 * PI * t * 3).toFloat()
            rotate(ang, o(0f, 26f)) {
                drawLine(p.ink, o(0f, 26f), o(0f, 2f), 3 * u, StrokeCap.Round)
                drawCircle(p.accent, 12 * u, o(0f, -8f))
                drawCircle(p.parent, 4 * u, o(-4f, -11f))
            }
            for (i in 0..2) {
                val k = ((t * 1.5f + i / 3f) % 1f)
                val r = (16 + 24 * k) * u
                drawArc(p.accent.copy(alpha = 1 - k), -50f, 100f, false, Offset(o(0f, -8f).x - r, o(0f, -8f).y - r), Size(2 * r, 2 * r), style = line)
                drawArc(p.accent.copy(alpha = 1 - k), 130f, 100f, false, Offset(o(0f, -8f).x - r, o(0f, -8f).y - r), Size(2 * r, 2 * r), style = line)
            }
        }
        Scene.TRACKING -> {
            val x = 36f * sin(2 * PI * t).toFloat()
            drawCircle(p.accent, 7 * u, o(x, -26f))
            val f = o(0f, 16f)
            drawCircle(p.skin, 22 * u, f)
            for (dx in listOf(-8f, 8f)) {
                drawCircle(Color.White, 5 * u, o(dx, 12f))
                drawCircle(p.ink, 2.4f * u, o(dx + x / 18f, 11f - 1.5f))
            }
            val mouth = Path().apply { moveTo(o(-6f, 22f).x, o(-6f, 22f).y); quadraticTo(o(0f, 27f).x, o(0f, 27f).y, o(6f, 22f).x, o(6f, 22f).y) }
            drawPath(mouth, p.ink, style = Stroke(1.8f * u, cap = StrokeCap.Round))
        }
        Scene.LEGS -> {
            ground()
            face(o(-34f, 18f), 11f, smile = 0.7f)
            drawOval(p.skin, o(-24f, 12f), Size(30 * u, 14 * u))
            val hip = o(4f, 18f)
            for (phase in listOf(0f, 0.5f)) {
                val a = 2 * PI * (t + phase)
                val knee = Offset(hip.x + (8 + 6 * cos(a).toFloat()) * u, hip.y - (12 + 6 * sin(a).toFloat()) * u)
                val foot = Offset(knee.x + 10 * u, knee.y + 4 * u)
                drawLine(p.skin, hip, knee, 5 * u, StrokeCap.Round)
                drawLine(p.skin, knee, foot, 5 * u, StrokeCap.Round)
            }
        }
        Scene.MIRROR -> {
            val frameTl = o(4f, -34f)
            drawRoundRect(p.soft, frameTl, Size(40 * u, 68 * u), androidx.compose.ui.geometry.CornerRadius(8 * u))
            face(o(-24f, 0f), 15f, smile = 0.4f + 0.5f * wave(t))
            face(o(24f, 0f), 15f, smile = 0.4f + 0.5f * wave(t), color = p.skin.copy(alpha = 0.6f))
            val sx = frameTl.x + (40 * u) * ((t * 1.2f) % 1f)
            drawLine(Color.White.copy(alpha = 0.7f), Offset(sx, frameTl.y + 4 * u), Offset(sx - 8 * u, frameTl.y + 64 * u), 2 * u)
        }
        Scene.SONG -> {
            face(o(-20f, 14f), 20f, eyesOpen = false, smile = 0.8f, color = p.parent)
            for (i in 0..2) {
                val k = (t + i / 3f) % 1f
                note(o(4f + 10f * i + 6f * sin(2 * PI * k).toFloat(), 10f - 40f * k), 1f - k)
            }
        }
        Scene.TOUCH -> {
            val palm = o(-6f, 10f)
            drawCircle(p.skin, 16 * u, palm)
            for (i in 0 until 4) {
                val a = (-150 + i * 30) * PI / 180
                drawLine(p.skin, palm, Offset(palm.x + (24 * cos(a)).toFloat() * u, palm.y + (24 * sin(a)).toFloat() * u), 6 * u, StrokeCap.Round)
            }
            val bx = -30f + 60f * wave(t)
            drawRoundRect(p.accent, o(bx - 10f, -6f), Size(20 * u, 8 * u), androidx.compose.ui.geometry.CornerRadius(4 * u))
            for (i in 0..2) {
                val k = (t * 2 + i / 3f) % 1f
                drawCircle(p.accent.copy(alpha = 1 - k), (4 + 14 * k) * u, palm, style = Stroke(1.5f * u))
            }
        }
        Scene.SMILE -> {
            val s = wave(t)
            face(c, 28f, smile = 0.2f + 0.8f * s)
            for (i in 0..2) {
                val a = 2 * PI * (i / 3.0 + t / 4)
                val at = o((40 * cos(a)).toFloat(), (34 * sin(a)).toFloat())
                val r = (2 + 3 * s) * u
                drawLine(p.accent, Offset(at.x - r, at.y), Offset(at.x + r, at.y), 1.6f * u, StrokeCap.Round)
                drawLine(p.accent, Offset(at.x, at.y - r), Offset(at.x, at.y + r), 1.6f * u, StrokeCap.Round)
            }
        }
    }
}
