package com.theburzzz.alfa2panel.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import com.theburzzz.alfa2panel.Monitor
import com.theburzzz.alfa2panel.Bilgisayar
import com.theburzzz.alfa2panel.Durum
import com.theburzzz.alfa2panel.Gorunum
import com.theburzzz.alfa2panel.Hesap
import com.theburzzz.alfa2panel.R
import com.theburzzz.alfa2panel.Sifre
import com.theburzzz.alfa2panel.Yanit
import com.theburzzz.alfa2panel.binlik
import com.theburzzz.alfa2panel.gunSaat
import com.theburzzz.alfa2panel.saat
import com.theburzzz.alfa2panel.sureYaz
import kotlinx.coroutines.delay

/** Ekranların dışarıya yaptırdığı işler */
class Isler(
    val komut: (String, Map<String, Any?>) -> Unit = { _, _ -> },
    val goster: suspend (String) -> Yanit = { Yanit(false, "") },
    val kareOkut: () -> Unit = {}, val esles: (String) -> Unit = {}, val ayril: () -> Unit = {}, val ayarlar: () -> Unit = {}, val geri: () -> Unit = {},
    val izinIste: () -> Unit = {}, val bildirimAyari: () -> Unit = {}, val gizle: (Boolean) -> Unit = {}, val guncelle: () -> Unit = {},
)

data class Eksik(val bildirim: Boolean = false, val pil: Boolean = false)

@Composable
private fun pcSaati(g: Gorunum): Double {
    var an by remember { mutableDoubleStateOf(g.pcAn()) }
    LaunchedEffect(g.fark) { while (true) { an = g.pcAn(); delay(1000) } }
    return an
}

/** Monitör açık kalır, görüntüsü siyah olur; altındaki oyun çalışmaya devam eder */
@Composable
private fun SiyahEkran(ekranlar: List<Monitor>, acik: Boolean, degis: (String, Boolean) -> Unit) = Column(Modifier.padding(top = 6.dp)) {
    Text("Ekranı siyah yap", style = yazi(18, FontWeight.SemiBold))
    Text("Ekranlar açık kalır, botlar altında çalışır. Bilgisayarda geri açmak için Ctrl+Alt+S.", Modifier.padding(top = 2.dp), style = yazi(14, renk = Soluk))
    if (ekranlar.size > 1) Satir(if (ekranlar.size == 2) "İkisi birden" else "Hepsi birden") { Anahtar(ekranlar.all { it.kara }, acik) { degis("hepsi", it) } }
    ekranlar.forEach { e -> Satir(e.ad) { Anahtar(e.kara, acik) { degis(e.no, it) } } }
}

@Composable
fun AnaEkran(g: Gorunum, eksik: Eksik, yeniSurum: String?, isler: Isler) {
    val d = g.durum
    val an = pcSaati(g)
    var secilen by remember { mutableStateOf<String?>(null) }
    var soru by remember { mutableStateOf(false) }
    var pcKapat by remember { mutableStateOf(false) }
    var hepOlay by remember { mutableStateOf(false) }
    val canli = g.canli && d != null
    LazyColumn(Modifier.fillMaxSize().background(Dip)) {
        item {
            Column(Modifier.background(Gok).statusBarsPadding()) {
                Row(Modifier.fillMaxWidth().padding(start = 20.dp, end = 8.dp, top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    val (nokta, metin) = when {
                        !g.internet -> Kotu to "Telefonun interneti yok"
                        g.canli -> Iyi to "Canlı"
                        g.pc == Bilgisayar.YOK -> Kotu to "Bilgisayara ulaşılamıyor"
                        g.pc == Bilgisayar.KAPALI -> Soluk to "Bilgisayardaki panel kapalı"
                        g.pc == Bilgisayar.GUNCELLENIYOR -> Uyari to "Panel güncelleniyor"
                        else -> Uyari to "Bağlanıyor"
                    }
                    Box(Modifier.size(9.dp).background(nokta, CircleShape))
                    Text(metin + if (!g.canli && d != null) ", son bilgi ${gunSaat(d.an)}" else "", Modifier.padding(start = 9.dp).weight(1f), style = yazi(15, renk = Soluk))
                    if (canli) Dugmecik("AnyDesk", Modifier.padding(end = 4.dp), zemin = AnyDeskKirmizi) { isler.komut("anydesk", emptyMap()) }
                    IconButton(isler.ayarlar) { Icon(painterResource(R.drawable.u_cark), "Ayarlar", Modifier.size(24.dp), Yazi) }
                }
                Column(Modifier.padding(horizontal = 20.dp).alpha(if (canli) 1f else .6f)) {
                    Text(d?.baslik ?: "Bilgisayar bekleniyor", Modifier.padding(top = 2.dp), style = yazi(32, FontWeight.SemiBold, renk(d?.renk ?: "")))
                    Text(altYazi(g, d, an), Modifier.padding(top = 4.dp).heightIn(min = 42.dp), style = yazi(16, renk = Soluk))
                }
                val h = d?.hesaplar.orEmpty()
                SuUstu(if (h.isEmpty()) List(4) { Samandira.SOLUK } else h.map { if (!canli || d!!.durak) Samandira.SOLUK else if (it.calisiyor) Samandira.DIK else if (it.sorun) Samandira.YATIK else Samandira.SOLUK }, Modifier.fillMaxWidth().height(104.dp))
            }
        }
        if (d != null) item { Tablo(d, an, canli) { secilen = it.ad } }
        item {
            Column(Modifier.padding(horizontal = 20.dp, vertical = 16.dp), Arrangement.spacedBy(10.dp)) {
                if (d?.kilitli == true && canli) Uyari_("Bilgisayarın ekranı kilitli. Kilit açılana kadar pencereler açılıp kapatılamaz.")
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Dugmecik("Hepsini aç", Modifier.weight(1f), asil = true, acik = canli) { isler.komut("ac", emptyMap()) }
                    Dugmecik("Hepsini kapat", Modifier.weight(1f), tehlike = true, acik = canli) { soru = true }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Dugmecik(if (d?.durak == true) "Nöbeti başlat" else "Nöbeti duraklat", Modifier.weight(1f), acik = canli) { isler.komut("nobet", mapOf("deger" to (d?.durak == true))) }
                    Dugmecik("Yerleştir", Modifier.weight(1f), acik = canli) { isler.komut("yerlestir", emptyMap()) }
                }
                Row(
                    Modifier.align(Alignment.CenterHorizontally).heightIn(min = 48.dp).clip(RoundedCornerShape(10.dp)).clickable(canli) { pcKapat = true }.padding(horizontal = 14.dp).alpha(if (canli) 1f else .5f),
                    Arrangement.spacedBy(8.dp), Alignment.CenterVertically,
                ) {
                    Icon(painterResource(R.drawable.u_guc), null, Modifier.size(20.dp), Kotu)
                    Text("PC'yi kapat", style = yazi(16, FontWeight.Medium))
                }
                if (!d?.ekranlar.isNullOrEmpty()) SiyahEkran(d!!.ekranlar, canli) { no, kara -> isler.komut("kara", mapOf("ekran" to no, "deger" to kara)) }
                if (eksik.bildirim || eksik.pil) Oneri(
                    if (eksik.bildirim) "Bildirim izni kapalı, bot durunca haber veremem." else "Telefon uyurken haberler gecikmesin diye pil kısıtlamasını kaldır.", "İzin ver", isler.izinIste,
                )
                if (yeniSurum != null) Oneri("Uygulamanın $yeniSurum sürümü hazır.", "Güncelle", isler.guncelle)
                if (canli && d!!.yeniSurum.isNotEmpty()) Oneri("Bilgisayardaki panelin ${d.yeniSurum} sürümü hazır.", "Güncelle") { isler.komut("guncelle", emptyMap()) }
            }
        }
        if (d != null && d.olaylar.isNotEmpty()) {
            item {
                HorizontalDivider(Modifier.padding(horizontal = 20.dp), color = Cizgi)
                Text("Son olaylar", Modifier.padding(start = 20.dp, top = 14.dp, bottom = 6.dp), style = yazi(20, FontWeight.SemiBold))
            }
            items(if (hepOlay) d.olaylar else d.olaylar.take(5)) { o ->
                Row(Modifier.padding(horizontal = 20.dp, vertical = 5.dp)) {
                    Text(gunSaat(o.an), Modifier.width(52.dp), style = yazi(16, renk = Soluk))
                    Text(o.metin, style = yazi(16, renk = renk(o.renk)))
                }
            }
            if (d.olaylar.size > 5) item {
                Text(
                    if (hepOlay) "Daha az göster" else "Daha fazla göster",
                    Modifier.padding(horizontal = 8.dp).clip(RoundedCornerShape(10.dp)).clickable { hepOlay = !hepOlay }.padding(horizontal = 12.dp, vertical = 14.dp), style = yazi(15, FontWeight.Medium, Soluk),
                )
            }
        }
        item { Spacer(Modifier.navigationBarsPadding().height(24.dp)) }
    }
    d?.hesaplar?.firstOrNull { it.ad == secilen }?.let { HesapSayfasi(it, d, an, canli, isler) { secilen = null } }
    if (pcKapat) Soru("Bilgisayar kapansın mı?", "Oyunlar ve botlar da kapanır. Bilgisayarı telefondan geri açamazsın.", "Bilgisayarı kapat", { pcKapat = false }) { isler.komut("pckapat", emptyMap()) }
    if (soru) Soru(
        "Bütün oyunlar kapansın mı?", "Firefox IP, Dolphin profilleri ve Dolphin Anty kapanır." + if ((d?.calisan ?: 0) > 0) " Şu an ${d!!.calisan} bot çalışıyor, onlar da durur." else "",
        "Hepsini kapat", { soru = false },
    ) { isler.komut("kapat", emptyMap()) }
}

private fun altYazi(g: Gorunum, d: Durum?, an: Double): String = when {
    d == null -> "Bilgisayarda Alfa2 Panel açık olmalı."
    !g.canli || d.calisan == 0 || d.renk == "kotu" || d.durak -> d.alt.takeIf { g.canli || !it.startsWith("Son bakış") } ?: "Aşağıdakiler son bilinen durum."
    !d.alt.startsWith("Son bakış") -> d.alt
    g.kotaBitti -> d.alt
    else -> d.hesaplar.mapNotNull { it.sureBitis }.minOrNull()?.takeIf { it > an }?.let { "İlk biten ${saat(it)}, ${sureYaz((it - an).toInt())} sonra." } ?: d.alt
}

@Composable
private fun Uyari_(m: String) = Text(m, Modifier.padding(bottom = 4.dp), style = yazi(15, renk = Uyari))

@Composable
private fun Oneri(m: String, dugme: String, tik: () -> Unit) =
    Row(Modifier.fillMaxWidth().padding(top = 4.dp).background(Su, RoundedCornerShape(10.dp)).padding(start = 14.dp, end = 8.dp, top = 8.dp, bottom = 8.dp), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
        Text(m, Modifier.weight(1f), style = yazi(15))
        Dugmecik(dugme, tik = tik)
    }

/** Bilgisayardaki sütunların aynısı; sütuna dokununca o hesabın işleri açılır */
@Composable
private fun Tablo(d: Durum, an: Double, canli: Boolean, sec: (Hesap) -> Unit) {
    // "5 sa 20 dk" sütuna hep sığsın: yazı, sütunun eninden fazla büyümesin
    val y = LocalDensity.current
    val sutun = LocalConfiguration.current.screenWidthDp / d.hesaplar.size.coerceAtLeast(1)
    CompositionLocalProvider(LocalDensity provides Density(y.density, minOf(y.fontScale, sutun / 88f))) { Box(Modifier.fillMaxWidth().background(Su)) {
        Row(Modifier.fillMaxWidth().padding(bottom = 10.dp).alpha(if (canli && !d.durak) 1f else .55f)) {
            for (h in d.hesaplar) Column(
                Modifier.weight(1f).clip(RoundedCornerShape(10.dp)).clickable(onClickLabel = "${h.gorunen} işleri", role = Role.Button) { sec(h) }.padding(horizontal = 3.dp, vertical = 4.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(h.gorunen, style = yazi(18, FontWeight.SemiBold), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    if (h.sessiz) Icon(painterResource(R.drawable.u_sessiz), "Haber kapalı", Modifier.padding(start = 3.dp).size(14.dp), Soluk)
                }
                Text(
                    h.yazi + if (h.sorun && an - h.durumAn >= 60) "\n${sureYaz((an - h.durumAn).toInt())}" else "",
                    Modifier.heightIn(min = 46.dp), style = yazi(15, FontWeight.Medium, renk(h.renk), satir = yazi(15).fontSize * 1.2f), textAlign = TextAlign.Center,
                )
                val kalan = h.kalanSimdi(an)
                Deger("Kalan", if (kalan == null) "-" else if (kalan < 1) "bitti" else sureYaz(kalan), h.sureBitis?.let { "bitiş ${saat(it)}" } ?: "", h.calisiyor)
                Deger("Yem", h.yem?.let(::binlik) ?: "-", if (!h.calisiyor || h.yemBitis == null) "" else if (h.yemYetmez) "bitiş ${saat(h.yemBitis)}" else "süreye yeter", h.calisiyor, h.yemYetmez)
                Deger("Tutulan", h.tutulan?.let(::binlik) ?: "-", h.atis?.let { "${binlik(it)} atış" } ?: "", h.calisiyor)
            }
        }
    } }
}

@Composable
private fun Deger(ad: String, deger: String, alt: String, parlak: Boolean, uyar: Boolean = false) {
    Text(ad, Modifier.padding(top = 8.dp), style = yazi(13, renk = Soluk))
    Text(deger, style = yazi(18, FontWeight.SemiBold, if (parlak) Yazi else Soluk), maxLines = 1, softWrap = false)
    Text(alt, style = yazi(13, renk = if (uyar) Uyari else Soluk), maxLines = 1, softWrap = false)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun HesapSayfasi(h: Hesap, d: Durum, an: Double, canli: Boolean, isler: Isler, kapat: () -> Unit) {
    ModalBottomSheet(kapat, sheetState = rememberModalBottomSheetState(true), containerColor = Su, dragHandle = null) { HesapIci(h, d, an, canli, isler, kapat) }
}

@Composable
fun HesapIci(h: Hesap, d: Durum, an: Double, canli: Boolean, isler: Isler, kapat: () -> Unit) {
    var soru by remember { mutableStateOf<Triple<String, String, String>?>(null) }
    var adDegis by remember { mutableStateOf(false) }
    var resim by remember { mutableStateOf<ImageBitmap?>(null) }
    var izle by remember { mutableStateOf(false) }
    var hata by remember { mutableStateOf("") }
    val komut = { k: String -> isler.komut(k, mapOf("hedef" to h.hedef)); kapat() }
    val omur = LocalLifecycleOwner.current
    if (izle) LaunchedEffect(h.hedef) {
        omur.repeatOnLifecycle(Lifecycle.State.STARTED) {       // uygulamadan çıkınca görüntü istemeyi bırak
            while (true) {
                val y = isler.goster(h.hedef)
                hata = if (y.ok) "" else y.mesaj
                if (y.ok) resim = android.graphics.BitmapFactory.decodeByteArray(y.ham, 0, y.ham.size)?.asImageBitmap()
                delay(if (y.ok) 2500 else 5000)
            }
        }
    }
    Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(top = 20.dp).navigationBarsPadding().padding(bottom = 20.dp), Arrangement.spacedBy(10.dp)) {
        Text(h.gorunen, style = yazi(26, FontWeight.SemiBold))
        Text(
            listOfNotNull(h.yazi, h.kalanSimdi(an)?.takeIf { it > 0 }?.let { "kalan ${sureYaz(it)}" }, h.yem?.let { "yem ${binlik(it)}" }).joinToString(", "),
            style = yazi(16, renk = if (h.renk == "soluk") Soluk else renk(h.renk)),
        )
        if (izle) {
            var olcek by remember { mutableFloatStateOf(1f) }
            var kay by remember { mutableStateOf(Offset.Zero) }
            Box(
                Modifier.fillMaxWidth().aspectRatio(resim?.let { it.width.toFloat() / it.height } ?: 1.8f).clip(RoundedCornerShape(10.dp)).background(Dip)
                    .pointerInput(Unit) { detectTransformGestures { _, p, z, _ -> olcek = (olcek * z).coerceIn(1f, 5f); kay = if (olcek == 1f) Offset.Zero else kay + p } },
                Alignment.Center,
            ) {
                resim?.let { Image(it, "${h.gorunen} penceresi", Modifier.fillMaxSize().graphicsLayer { scaleX = olcek; scaleY = olcek; translationX = kay.x; translationY = kay.y }, contentScale = ContentScale.Fit) }
                if (resim == null || hata.isNotEmpty()) Text(hata.ifEmpty { "Görüntü geliyor" }, Modifier.background(Dip.copy(alpha = .7f), RoundedCornerShape(6.dp)).padding(8.dp), style = yazi(15, renk = Soluk))
            }
        } else if (h.acik && h.hedef.isNotEmpty()) Dugmecik("Pencereyi göster", Modifier.fillMaxWidth(), acik = canli) { izle = true }
        if (h.hedef.isNotEmpty()) {
            if (!h.acik) Dugmecik("Pencereyi aç", Modifier.fillMaxWidth(), asil = true, acik = canli) { komut("ac") }
            else {
                if (h.calisiyor) Dugmecik("Botu durdur", Modifier.fillMaxWidth(), acik = canli) { soru = Triple("durdur", "${h.gorunen} botu dursun mu?", "Botu durdur") }
                else Dugmecik("Botu başlat", Modifier.fillMaxWidth(), asil = true, acik = canli) { komut("baslat") }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Dugmecik("Kapatıp yeniden aç", Modifier.weight(1.4f), acik = canli) { if (h.calisiyor) soru = Triple("yenile", "${h.gorunen} yeniden açılsın mı?", "Yeniden aç") else komut("yenile") }
                    Dugmecik("Kapat", Modifier.weight(1f), tehlike = true, acik = canli) { soru = Triple("kapat", "${h.gorunen} kapansın mı?", "Kapat") }
                }
            }
        }
        if (h.durum == "kapandi") Dugmecik("Listeden kaldır", Modifier.fillMaxWidth(), acik = canli) { isler.komut("kaldir", mapOf("hesap" to h.ad)); kapat() }
        Satir("Haber ver", "Bu hesabın botu durunca telefon uyarsın") { Anahtar(!h.sessiz, canli) { isler.komut("sessiz", mapOf("hesap" to h.ad, "deger" to !it)) } }
        Dugmecik("Adını değiştir", Modifier.fillMaxWidth(), acik = canli) { adDegis = true }
    }
    soru?.let { (k, b, e) -> Soru(b, if (h.calisiyor) "Bot şu an çalışıyor, balık tutmayı bırakır." else "Oyun penceresi kapanır.", e, { soru = null }) { komut(k) } }
    if (adDegis) YaziSoru("Hesabın adı", "Bilgisayardaki panelde de değişir.", h.gorunen, denetle = { it.trim().takeIf { m -> m.length in 1..18 } }, kapat = { adDegis = false }) { isler.komut("isim", mapOf("hesap" to h.ad, "deger" to it)) }
}

@Composable
fun AyarEkrani(g: Gorunum, eksik: Eksik, surum: String, guncelleme: String, isler: Isler) {
    val d = g.durum
    var ayril by remember { mutableStateOf(false) }
    var sorPanel by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().background(Dip).statusBarsPadding()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(isler.geri) { Icon(painterResource(R.drawable.u_geri), "Geri", Modifier.size(24.dp), Yazi) }
            Text("Ayarlar", Modifier.padding(start = 6.dp), style = yazi(24, FontWeight.SemiBold))
        }
        Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).navigationBarsPadding()) {
            if (d == null || !g.canli) Text("Bilgisayara bağlanınca ayarlar değiştirilebilir.", Modifier.padding(vertical = 6.dp), style = yazi(15, renk = Uyari))
            d?.ayarlar?.forEach { a ->
                val yaz = { v: Any -> isler.komut("ayar", mapOf("ad" to a.ad, "deger" to v)) }
                Satir(a.metin, a.aciklama) {
                    if (a.secenek == null) Anahtar(a.deger == true, g.canli) { yaz(it) }
                    else Secim(a.secenek, (a.deger as? Number)?.toInt(), g.canli) { yaz(it) }
                }
            }
            Bolum("Bilgisayar")
            Satir("Pencerelerin yerini kaydet", "Şu an durdukları yer yeni düzen olur") { Dugmecik("Kaydet", acik = g.canli) { isler.komut("kaydet", emptyMap()) } }
            Satir("Panel ${d?.surum.orEmpty()}", if (d?.yeniSurum.isNullOrEmpty()) "Yeni sürüm varsa indirip kendini yeniler" else "Yeni sürüm ${d!!.yeniSurum} hazır") { Dugmecik("Güncelle", acik = g.canli) { sorPanel = true } }
            Bolum("Telefon")
            Satir("Deneme bildirimi", "Botların durumu fotoğrafıyla gelir") { Dugmecik("Gönder", acik = g.canli) { isler.komut("deneme", emptyMap()) } }
            Satir("Bildirim sesleri", if (eksik.bildirim) "Bildirim izni kapalı" else "Her haber türünün sesi ayrı seçilir") { Dugmecik("Aç", tik = isler.bildirimAyari) }
            Satir(
                "Oyunlar kapalı bildirimini gösterme",
                if (!g.gizle) "Şu an sessiz bir satır olarak duruyor" else if (g.itme) "Satır görünmez, bot başlayınca bilgisayar telefonu uyandırır"
                else "Bilgisayar telefonu henüz uyandıramıyor, oyunlar kapalıyken 15 dakikada bir bakılır",
            ) { Anahtar(g.gizle) { isler.gizle(it) } }
            if (eksik.pil) Satir("Pil kısıtlaması", "Telefon uyurken haberler gecikebilir") { Dugmecik("Kaldır", tik = isler.izinIste) }
            Satir("Uygulama $surum", guncelleme) { Dugmecik("Güncelle", tik = isler.guncelle) }
            Satir("Eşleşme", "Bu telefonun bilgisayarla bağını koparır") { Dugmecik("Ayır", tehlike = true) { ayril = true } }
            Spacer(Modifier.height(28.dp))
        }
    }
    if (ayril) Soru("Bağ kopsun mu?", "Bu telefona haber gelmez. Yeniden bağlamak için bilgisayardaki kareyi okutman gerekir.", "Ayır", { ayril = false }, isler.ayril)
    if (sorPanel) Soru("Panel güncellensin mi?", "Yeni sürüm varsa panel yarım dakika kapanıp açılır. Botlar çalışmaya devam eder.", "Güncelle", { sorPanel = false }) { isler.komut("guncelle", emptyMap()) }
}

@Composable
private fun Secim(secenek: List<Pair<String, Int>>, deger: Int?, etkin: Boolean, sec: (Int) -> Unit) {
    var acik by remember { mutableStateOf(false) }
    Box {
        Dugmecik(secenek.firstOrNull { it.second == deger }?.first ?: "$deger", Modifier.widthIn(max = 160.dp), acik = etkin) { acik = true }
        DropdownMenu(acik, { acik = false }, containerColor = Dugme) {
            secenek.forEach { (m, v) -> DropdownMenuItem({ Text(m, style = yazi(17, if (v == deger) FontWeight.SemiBold else FontWeight.Normal, if (v == deger) Uyari else Yazi)) }, { acik = false; sec(v) }) }
        }
    }
}

@Composable
fun EslesmeEkrani(isler: Isler) {
    var yaz by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().background(Dip)) {
        Column(Modifier.background(Gok).statusBarsPadding().padding(top = 56.dp)) {
            Text("Bilgisayarınla eşleştir", Modifier.padding(horizontal = 24.dp), style = yazi(34, FontWeight.SemiBold))
            Text("Bilgisayardaki Alfa2 Panel'de “Telefonu bağla”ya bas. Çıkan ikinci kareyi buradan okut.", Modifier.padding(horizontal = 24.dp, vertical = 10.dp), style = yazi(18, renk = Soluk))
            SuUstu(listOf(Samandira.DIK), Modifier.fillMaxWidth().height(170.dp))
        }
        Column(Modifier.background(Su).fillMaxHeight().fillMaxWidth().padding(24.dp).navigationBarsPadding(), Arrangement.spacedBy(12.dp)) {
            Dugmecik("Kareyi okut", Modifier.fillMaxWidth(), asil = true, tik = isler.kareOkut)
            Dugmecik("Kodu elle yaz", Modifier.fillMaxWidth()) { yaz = true }
        }
    }
    if (yaz) YaziSoru("Eşleştirme kodu", "Karenin yanındaki 26 harfli kod. Boşlukları yazmasan da olur.", "", buyuk = true, denetle = Sifre::kodBul, kapat = { yaz = false }, yap = isler.esles)
}
