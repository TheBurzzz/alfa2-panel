package com.theburzzz.alfa2panel.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.background
import androidx.compose.material3.CircularProgressIndicator

@Composable
fun Dugmecik(metin: String, modifier: Modifier = Modifier, asil: Boolean = false, tehlike: Boolean = false, acik: Boolean = true, bekliyor: Boolean = false, zemin: Color? = null, tik: () -> Unit) {
    Button(
        tik, modifier.heightIn(min = 50.dp), enabled = acik && !bekliyor, shape = RoundedCornerShape(10.dp), contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
        border = if (tehlike) BorderStroke(1.dp, Kotu.copy(alpha = if (acik) .55f else .2f)) else null,
        colors = ButtonDefaults.buttonColors(
            containerColor = zemin ?: if (asil) Uyari else if (tehlike) Color.Transparent else Dugme, contentColor = if (zemin != null) Color.White else if (asil) Koyu else if (tehlike) Kotu else Yazi,
            disabledContainerColor = if (tehlike) Color.Transparent else Dugme.copy(alpha = .45f), disabledContentColor = Soluk.copy(alpha = .7f),
        ),
    ) {
        if (bekliyor) CircularProgressIndicator(Modifier.size(20.dp), Soluk, 2.dp)
        else Text(metin, style = yazi(17, FontWeight.Medium, Color.Unspecified), textAlign = TextAlign.Center)
    }
}

@Composable
fun Anahtar(acik: Boolean, etkin: Boolean = true, degis: (Boolean) -> Unit) = Switch(
    acik, degis, enabled = etkin,
    colors = SwitchDefaults.colors(
        checkedTrackColor = Color(0xFF6FA83A), checkedThumbColor = Yazi, checkedBorderColor = Color.Transparent, uncheckedTrackColor = Color(0xFF2F5662), uncheckedThumbColor = Yazi, uncheckedBorderColor = Color.Transparent,
        disabledCheckedTrackColor = Color(0xFF3E5A3A), disabledCheckedThumbColor = Soluk, disabledUncheckedTrackColor = Cizgi, disabledUncheckedThumbColor = Soluk,
    ),
)

@Composable
fun Satir(baslik: String, aciklama: String = "", sag: @Composable () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(baslik, style = yazi(17))
            if (aciklama.isNotEmpty()) Text(aciklama, Modifier.padding(top = 2.dp), style = yazi(14, renk = Soluk))
        }
        sag()
    }
}

@Composable
fun Bolum(baslik: String) {
    HorizontalDivider(Modifier.padding(top = 14.dp), color = Cizgi)
    Text(baslik, Modifier.padding(top = 16.dp, bottom = 4.dp), style = yazi(20, FontWeight.SemiBold))
}

@Composable
fun Soru(baslik: String, metin: String, evet: String, kapat: () -> Unit, yap: () -> Unit) = AlertDialog(
    kapat, containerColor = Su, shape = RoundedCornerShape(16.dp),
    title = { Text(baslik, style = yazi(22, FontWeight.SemiBold)) },
    text = { Text(metin, style = yazi(16, renk = Soluk)) },
    confirmButton = { TextButton({ kapat(); yap() }) { Text(evet, style = yazi(17, FontWeight.SemiBold, Uyari)) } },
    dismissButton = { TextButton(kapat) { Text("Vazgeç", style = yazi(17, FontWeight.Medium, Soluk)) } },
)

@Composable
fun YaziSoru(baslik: String, aciklama: String, ilk: String, buyuk: Boolean = false, denetle: (String) -> String? = { it.trim() }, kapat: () -> Unit, yap: (String) -> Unit) {
    var m by remember { mutableStateOf(ilk) }
    val sonuc = denetle(m)
    AlertDialog(
        kapat, containerColor = Su, shape = RoundedCornerShape(16.dp),
        title = { Text(baslik, style = yazi(22, FontWeight.SemiBold)) },
        text = {
            Column {
                Text(aciklama, style = yazi(16, renk = Soluk))
                BasicTextField(
                    m, { m = it }, Modifier.padding(top = 14.dp).fillMaxWidth().background(Dip, RoundedCornerShape(8.dp)).padding(14.dp), textStyle = yazi(19), cursorBrush = SolidColor(Uyari),
                    keyboardOptions = KeyboardOptions(capitalization = if (buyuk) KeyboardCapitalization.Characters else KeyboardCapitalization.Words, autoCorrectEnabled = false),
                )
            }
        },
        confirmButton = { TextButton({ sonuc?.let { kapat(); yap(it) } }, enabled = sonuc != null) { Text("Tamam", style = yazi(17, FontWeight.SemiBold, if (sonuc != null) Uyari else Soluk)) } },
        dismissButton = { TextButton(kapat) { Text("Vazgeç", style = yazi(17, FontWeight.Medium, Soluk)) } },
    )
}
