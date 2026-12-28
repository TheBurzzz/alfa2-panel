package com.theburzzz.alfa2panel.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.sp
import com.theburzzz.alfa2panel.R

// Bilgisayardaki panelin renkleri: gece göğü, su, derin su
val Gok = Color(0xFF1C2A3D)
val Su = Color(0xFF113641)
val Dip = Color(0xFF0C2831)
val Cizgi = Color(0xFF1F4A56)
val Yazi = Color(0xFFEAF0F0)
val Soluk = Color(0xFF93ADB5)
val Iyi = Color(0xFFA9D65C)
val Kotu = Color(0xFFFF7F6B)
val AnyDeskKirmizi = Color(0xFFEF443B)
val Uyari = Color(0xFFF5C542)
val Dugme = Color(0xFF1D4B58)
val Koyu = Color(0xFF22200F)

fun renk(ad: String) = when (ad) { "iyi" -> Iyi; "kotu" -> Kotu; "uyari" -> Uyari; "soluk" -> Soluk; else -> Yazi }

val Barlow = FontFamily(Font(R.font.barlow_normal, FontWeight.Normal), Font(R.font.barlow_orta, FontWeight.Medium), Font(R.font.barlow_kalin, FontWeight.SemiBold))

fun yazi(boy: Int, agirlik: FontWeight = FontWeight.Normal, renk: Color = Yazi, satir: TextUnit = (boy * 1.28f).sp) =
    TextStyle(fontFamily = Barlow, fontSize = boy.sp, fontWeight = agirlik, color = renk, lineHeight = satir, fontFeatureSettings = "tnum")

@Composable
fun Tema(icerik: @Composable () -> Unit) = MaterialTheme(
    darkColorScheme(
        primary = Uyari, onPrimary = Koyu, background = Dip, onBackground = Yazi, surface = Dip, onSurface = Yazi, surfaceVariant = Su, onSurfaceVariant = Soluk,
        outline = Cizgi, outlineVariant = Cizgi, surfaceContainer = Su, surfaceContainerHigh = Su, surfaceContainerLow = Su, surfaceContainerHighest = Dugme,
        secondaryContainer = Dugme, onSecondaryContainer = Yazi, error = Kotu,
    ),
    content = icerik,
)
