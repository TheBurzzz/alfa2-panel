package com.theburzzz.alfa2panel.ui

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.platform.LocalContext
import kotlin.math.PI
import kotlin.math.sin

enum class Samandira { DIK, YATIK, SOLUK }

/** Su yüzeyi ve her hesap için bir şamandıra: dik duran çalışıyor, yatan durmuş, soluk olan kapalı */
@Composable
fun SuUstu(samandiralar: List<Samandira>, modifier: Modifier) {
    val c = LocalContext.current
    val oynasin = remember { android.provider.Settings.Global.getFloat(c.contentResolver, "animator_duration_scale", 1f) > 0f }
    val an by if (oynasin) rememberInfiniteTransition(label = "su").animateFloat(0f, 1f, infiniteRepeatable(tween(12_000, easing = LinearEasing)), label = "an")
    else remember { mutableFloatStateOf(.2f) }
    Canvas(modifier) {
        val b = density
        val su = size.height * .56f
        fun dalga(renk: Color, genlik: Float, boy: Float, kay: Float, hiz: Int, y: Float) {
            val p = Path().apply {
                moveTo(0f, size.height)
                var x = 0f
                while (x <= size.width + 6 * b) {
                    lineTo(x, y + genlik * b * sin(2 * PI.toFloat() * (x / (boy * b) + kay + an * hiz)))
                    x += 5 * b
                }
                lineTo(size.width, size.height)
                close()
            }
            drawPath(p, renk)
        }
        dalga(Color(0xFF28505E), 3f, 122f, .1f, 2, su - 6 * b)
        dalga(Color(0xFF1A4350), 2.6f, 168f, .5f, -1, su)
        val en = size.width / samandiralar.size.coerceAtLeast(1)
        samandiralar.forEachIndexed { n, t ->
            val sal = if (t == Samandira.SOLUK) 0f else sin(2 * PI.toFloat() * (an * 3 + n * .27f))
            val x = en * (n + .5f)
            rotate(if (t == Samandira.YATIK) 78f + sal * 3 else sal * 2.5f, Offset(x, su)) { samandira(Offset(x, su + sal * 2.2f * b), 46 * b, t) }
        }
        dalga(Su.copy(alpha = .82f), 2.2f, 98f, 0f, 1, su + 13 * b)
    }
}

private fun DrawScope.samandira(o: Offset, boy: Float, t: Samandira) {
    val (ust, kusak, alt, cubuk) = when (t) {
        Samandira.DIK -> listOf(Color(0xFFF5C542), Color.White, Color(0xFF6FAEB3), Yazi)
        Samandira.YATIK -> listOf(Color(0xFFFF6A55), Color.White, Color(0xFFB9423A), Yazi)
        Samandira.SOLUK -> listOf(Color(0xFF5F7884), Color(0xFF8FA5AD), Color(0xFF2F5963), Color(0xFF6E8791))
    }
    val r = Rect(o.x - boy * .27f, o.y - boy * .40f, o.x + boy * .27f, o.y + boy * .40f)
    drawLine(cubuk, Offset(o.x, r.top - boy * .46f), Offset(o.x, r.bottom + boy * .28f), boy * .045f, StrokeCap.Round)
    drawCircle(ust, boy * .065f, Offset(o.x, r.top - boy * .46f))
    clipPath(Path().apply { addOval(r) }) {
        drawRect(alt, r.topLeft, r.size)
        drawRect(ust, r.topLeft, Size(r.width, r.height * .5f))
        drawRect(kusak, Offset(r.left, r.top + r.height * .45f), Size(r.width, r.height * .10f))
    }
}
