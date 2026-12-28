package com.theburzzz.alfa2panel

import android.graphics.Bitmap
import androidx.compose.runtime.Composable
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.theburzzz.alfa2panel.ui.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** Panelin gerçekten ürettiği durumlarla ekranlar çizilir; görüntüler build/ekranlar içine konur */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(application = android.app.Application::class, sdk = [34], qualifiers = "w384dp-h832dp-xxhdpi")
class EkranTest {
    @get:Rule val k = createAndroidComposeRule<androidx.activity.ComponentActivity>()
    private val hepsi = JSONObject(javaClass.getResource("/durumlar.json")!!.readText())
    private val verilen = mutableListOf<Pair<String, Map<String, Any?>>>()
    private val isler = Isler(komut = { a, b -> verilen += a to b })

    private fun gorunum(ad: String, pc: Bilgisayar = Bilgisayar.VAR): Gorunum {
        val d = durumOku(hepsi.getJSONObject(ad))
        return Gorunum("K", true, true, pc, d, d.an - System.currentTimeMillis() / 1000.0)
    }

    /** Her haberin simgesi ayrı; hepsi tek görüntüde: üstte küçük (durum çubuğu), altta büyük (kart) */
    @Test fun simgeler() {
        val c = k.activity
        assertEquals(Bildirimler.Tur.entries.size, Bildirimler.Tur.entries.map { it.simge }.toSet().size)
        val im = Bitmap.createBitmap(5 * 220, 3 * 330, Bitmap.Config.ARGB_8888)
        val t = android.graphics.Canvas(im)
        t.drawColor(0xFF101418.toInt())
        val y = android.graphics.Paint(1).apply { color = -1; textSize = 20f; textAlign = android.graphics.Paint.Align.CENTER }
        Bildirimler.Tur.entries.forEachIndexed { i, x ->
            val sx = i % 5 * 220f
            val sy = i / 5 * 330f
            c.getDrawable(x.simge)!!.apply { setBounds(sx.toInt() + 86, sy.toInt() + 20, sx.toInt() + 134, sy.toInt() + 68) }.draw(t)
            t.drawBitmap(Bildirimler.buyuk(c, x), sx + 14, sy + 85, null)
            t.drawText(x.ad, sx + 110, sy + 305, y)
        }
        File("build/ekranlar").mkdirs()
        File("build/ekranlar/9-simgeler.png").outputStream().use { im.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test fun haberinSimgesi() {
        fun h(tur: String, cesit: String = "") = Bildirimler.tur(Haber(1, tur, "x", "y", 4, false, emptyList(), cesit))
        assertEquals(Bildirimler.Tur.SURE_AZ, h("sure_az"))
        assertEquals(Bildirimler.Tur.SURE_DOLDU, h("sure_doldu", "sure_doldu"))
        assertEquals(Bildirimler.Tur.DURDU, h("durdu", "durdu"))
        assertEquals(Bildirimler.Tur.DUSTU, h("alarm", "panelsiz"))
        assertEquals(Bildirimler.Tur.DONDU, h("hatirlatma", "dondu"))
        assertEquals(Bildirimler.Tur.YEM_BITTI, h("alarm", "yem_bitti"))
        assertEquals(Bildirimler.Tur.SORUN, h("alarm", "karisik"))
        assertEquals(Bildirimler.Tur.DURDU, h("alarm"))
    }

    private fun ciz(ad: String, icerik: @Composable () -> Unit) {
        k.mainClock.autoAdvance = false
        k.setContent { Tema(icerik) }
        k.mainClock.advanceTimeBy(1500)
        File("build/ekranlar").mkdirs()
        File("build/ekranlar/$ad.png").outputStream().use { resim().compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun resim(): Bitmap {
        val v = k.activity.window.decorView
        return Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888).also { v.draw(android.graphics.Canvas(it)) }
    }

    @Test fun calisan() {
        ciz("1-calisan") { AnaEkran(gorunum("calisan"), Eksik(pil = true), null, isler) }
        k.onNodeWithText("Hepsini aç").performClick()
        k.onNodeWithText("Nöbeti duraklat").performClick()
        assertEquals(listOf("ac" to emptyMap<String, Any?>(), "nobet" to mapOf("deger" to false)), verilen)
        k.onNodeWithText("Hepsini kapat").performClick()
        k.mainClock.advanceTimeBy(500)
        assertEquals(2, verilen.size)       // önce sorar
        k.onNode(hasText("4 bot çalışıyor", substring = true)).assertExists()
    }

    @Test fun sorun() = ciz("2-sorun") { AnaEkran(gorunum("sorun"), Eksik(), null, isler) }
    @Test fun acilan() = ciz("3-acilan") { AnaEkran(gorunum("acilan"), Eksik(), null, isler) }
    @Test fun kopuk() {
        ciz("4-kopuk") { AnaEkran(gorunum("calisan", Bilgisayar.YOK), Eksik(), null, isler) }
        k.onNodeWithText("Hepsini aç").performClick()
        assertTrue(verilen.isEmpty())
    }
    @Test fun hesap() {
        val g = gorunum("calisan")
        ciz("5-hesap") { HesapIci(g.durum!!.hesaplar[1], g.durum!!, g.pcAn(), true, isler) {} }
        k.onNodeWithText("Botu durdur").performClick()
        assertTrue(verilen.isEmpty())
    }
    @Test fun ayarlar() = ciz("6-ayarlar") { AyarEkrani(gorunum("calisan"), Eksik(), "6.0", "En son sürüm", isler) }
    @Test fun eslesme() = ciz("7-eslesme") { EslesmeEkrani(isler) }
    @Test @Config(qualifiers = "w320dp-h640dp-xhdpi", fontScale = 1.3f) fun dar() = ciz("8-dar") { AnaEkran(gorunum("sorun"), Eksik(), null, isler) }

    @Test fun saat_eki() {
        for ((s, e) in listOf("07:20" to "de", "04:10" to "da", "05:40" to "ta", "07:06" to "da", "09:03" to "te", "07:00" to "de", "00:00" to "da", "05:50" to "de", "06:00" to "da", "03:30" to "da"))
            assertEquals(s, e, Bildirimler.ek(s))
    }

    @Test fun canli_mesaj_eksigi_tamamlanir() {
        val tam = hepsi.getJSONObject("calisan")
        val canli = JSONObject(tam.toString()).apply { remove("olaylar"); remove("ayar_listesi") }
        val d = durumOku(birlestir(tam, canli))
        assertEquals(14, d.ayarlar.size)
        assertEquals(listOf(false, true), d.ekranlar.map { it.kara })
        assertEquals(7, d.olaylar.size)
        assertTrue(d.kalpAcik)
    }
}
