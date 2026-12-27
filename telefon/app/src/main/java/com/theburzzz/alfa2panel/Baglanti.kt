package com.theburzzz.alfa2panel

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.os.Build
import android.os.PowerManager
import android.util.Log
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.io.File
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

enum class Bilgisayar { BILINMIYOR, VAR, YOK, KAPALI, GUNCELLENIYOR }

data class Gorunum(
    val kod: String? = null, val bagli: Boolean = false, val internet: Boolean = true, val pc: Bilgisayar = Bilgisayar.BILINMIYOR,
    val durum: Durum? = null, val fark: Double = 0.0,
    val ekran: Boolean = false, val isBekle: Boolean = false, val dinleniyor: Boolean = false, val uzunYok: Boolean = false,
) {
    /** Arka planda da sürekli bağlı kalmaya (ve bildirim çubuğundaki satıra) gerek var mı */
    val gerek get() = kod != null && (isBekle || when (pc) {
        Bilgisayar.VAR -> durum?.bosta != true
        Bilgisayar.YOK -> !dinleniyor && !uzunYok && (durum?.calisan ?: 0) > 0
        Bilgisayar.KAPALI -> false
        else -> !dinleniyor
    })
    val canli get() = bagli && pc == Bilgisayar.VAR
    fun pcAn() = System.currentTimeMillis() / 1000.0 + fark
}

class Yanit(val ok: Boolean, val mesaj: String, val ham: ByteArray = ByteArray(0))

/**
 * Bilgisayarla sürekli açık bağlantı. Pil için: arka planda telefon yalnız bilgisayardan bir şey gelince uyanır
 * (haber ya da birkaç dakikada bir kısa yoklama); canlı akış yalnız ekran açıkken istenir.
 */
object Baglanti {
    private const val ETIKET = "Alfa2"
    const val DINLENME = 15 * 60_000L
    var sunucular = listOf(Triple("broker.hivemq.com", 8883, true), Triple("broker.emqx.io", 8883, true))

    private val _gorunum = MutableStateFlow(Gorunum())
    val gorunum: StateFlow<Gorunum> = _gorunum

    private lateinit var ctx: Context
    private val prefs by lazy { ctx.getSharedPreferences("baglanti", Context.MODE_PRIVATE) }
    private val dosya by lazy { File(ctx.filesDir, "son-durum.json") }
    private val saatci = Executors.newSingleThreadScheduledExecutor()
    private val kilit = Object()
    private val bekleyen = ConcurrentHashMap<String, CompletableDeferred<Yanit>>()
    private val uyanik by lazy {
        (ctx.getSystemService(Context.POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "alfa2:baglanti").apply { setReferenceCounted(false) }
    }

    @Volatile private var sifre: Sifre? = null
    @Volatile private var mqtt: Mqtt? = null
    @Volatile private var pcMesaj = 0L          // bilgisayardan son taze mesaj (elapsedRealtime)
    @Volatile private var sira = 0              // kullanılan aktarıcı
    @Volatile private var denenen = 0           // bilgisayar aranırken bakılan aktarıcı sayısı
    @Volatile private var ekranAcik = false
    @Volatile private var uyandirildi = false
    @Volatile private var kosuyor = false
    private var sonHam: JSONObject? = null
    private var sonGeldi = 0L
    private var arama = 0
    private var yokBas = 0L
    private var isNo = 0
    @Volatile private var bakiyor = false
    private val acikKal get() = ekranAcik || bakiyor || !_gorunum.value.dinleniyor

    private fun simdi() = android.os.SystemClock.elapsedRealtime()
    private val telefonAdi: String by lazy {
        android.provider.Settings.Global.getString(ctx.contentResolver, "device_name")?.takeIf { it.isNotBlank() } ?: Build.MODEL
    }

    fun kur(c: Context) {
        ctx = c.applicationContext
        val kod = prefs.getString("kod", null)
        sifre = kod?.let { Sifre(it) }
        sonHam = kod?.let { runCatching { JSONObject(dosya.readText()) }.getOrNull() }
        _gorunum.value = Gorunum(kod = kod, durum = sonHam?.let { runCatching { durumOku(it) }.getOrNull() }, fark = prefs.getFloat("fark", 0f).toDouble(), dinleniyor = prefs.getBoolean("dinleniyor", false))
        val cm = ctx.getSystemService(ConnectivityManager::class.java)
        _gorunum.update { it.copy(internet = cm.activeNetwork != null) }
        cm.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
            private var son: Network? = null
            override fun onAvailable(n: Network) {
                _gorunum.update { it.copy(internet = true) }
                if (n != son) mqtt?.kapat()         // ağ değişti: eski bağlantı artık ölü
                son = n
                uyandir()
            }

            override fun onLost(n: Network) {
                son = null
                _gorunum.update { it.copy(internet = false) }
                mqtt?.kapat()
            }
        })
    }

    val eslesti get() = sifre != null

    fun esles(kod: String) {
        prefs.edit().clear().putString("kod", kod).apply()
        dosya.delete()
        sonHam = null
        sifre = Sifre(kod)
        _gorunum.value = Gorunum(kod = kod, internet = _gorunum.value.internet, ekran = ekranAcik)
        pcMesaj = 0
        sira = 0
        mqtt?.kapat()
        baslat()
        uyandir()
    }

    fun ayril() {
        sifre = null
        prefs.edit().clear().apply()
        dosya.delete()
        sonHam = null
        _gorunum.value = Gorunum(internet = _gorunum.value.internet, ekran = ekranAcik)
        mqtt?.kapat()
    }

    @Synchronized
    fun baslat() {
        if (kosuyor || sifre == null) return
        kosuyor = true
        Thread(::dongu, "baglanti").start()
    }

    private fun uyandir() = synchronized(kilit) { uyandirildi = true; kilit.notifyAll() }

    private fun dongu() {
        var hata = 0
        while (true) {
            val s = sifre ?: break
            if (!_gorunum.value.internet || !acikKal) {
                bekle(600_000)
                continue
            }
            var kuruldu = false
            try {
                uyanik.acquire(20_000)
                val (adres, kapi, tls) = sunucular[sira]
                val m = Mqtt(adres, kapi, tls)
                mqtt = m
                m.baglan("a2" + UUID.randomUUID().toString().replace("-", "").take(20), listOf("d", "c", "v", "y").map { "${s.konu}/$it" })
                kuruldu = true
                hata = 0
                Log.i(ETIKET, "bağlandı: $adres")
                _gorunum.update { it.copy(bagli = true) }
                ara(denenen)
                if (ekranAcik) izleYolla()
                m.dongu { konu, veri, sakli -> if (sifre === s) runCatching { geldi(s, konu.last().toString(), veri, sakli) }.onFailure { Log.w(ETIKET, "mesaj hatası", it) } }
            } catch (e: Exception) {
                Log.i(ETIKET, "koptu: ${e.javaClass.simpleName} ${e.message}")
            }
            mqtt?.kapat()
            mqtt = null
            _gorunum.update { it.copy(bagli = false) }
            if (!kuruldu) {
                sira = (sira + 1) % sunucular.size
                hata++
            }
            if (sifre === s && !uyandirildi) bekle(if (hata == 0) 500 else if (ekranAcik) 2_000 else minOf(300_000L, 3_000L shl minOf(hata, 7)))
            uyandirildi = false
        }
        kosuyor = false
        if (sifre != null) baslat()
    }

    private fun bekle(ms: Long) = synchronized(kilit) {
        if (!uyandirildi) kilit.wait(ms)
        uyandirildi = false
    }

    private fun geldi(s: Sifre, kanal: String, veri: ByteArray, sakli: Boolean) {
        if (veri.isEmpty()) return
        uyanik.acquire(5_000)
        val (j, ham) = s.ac(kanal, veri) ?: return
        val taze = !sakli
        when (j.optString("tur")) {
            "durum" -> durumGeldi(j, taze)
            "burada" -> if (taze) pcVar()
            "koptu" -> if (taze) supheli()         // saklanan eskisi bir şey söylemez, yeni bağlantıda zaten sesleniliyor
            "kapandi", "guncelleniyor" -> if (taze || _gorunum.value.pc == Bilgisayar.BILINMIYOR) {
                arama++
                Bildirimler.kopmaSil(ctx)
                _gorunum.update { it.copy(pc = if (j.optString("tur") == "kapandi") Bilgisayar.KAPALI else Bilgisayar.GUNCELLENIYOR) }
                if (j.optString("tur") == "guncelleniyor" && taze) saatci.schedule({ if (_gorunum.value.pc == Bilgisayar.GUNCELLENIYOR) ara(0) }, 3, TimeUnit.MINUTES)
            }
            "foto" -> saatci.execute { Bildirimler.foto(ctx, j.getLong("no"), ham) }
            "yanit" -> {
                pcVar()
                bekleyen.remove(j.optString("id"))?.complete(Yanit(j.optBoolean("ok"), j.optString("mesaj"), ham))
            }
        }
    }

    private fun durumGeldi(yeni: JSONObject, taze: Boolean) {
        val eskiAn = sonHam?.optDouble("an", 0.0) ?: 0.0
        if (!taze && yeni.optDouble("an") <= eskiAn) return
        val j = birlestir(sonHam, yeni)
        sonHam = j
        val d = durumOku(j)
        if (taze) {
            val fark = d.an - System.currentTimeMillis() / 1000.0
            _gorunum.update { it.copy(durum = d, fark = fark, isBekle = it.isBekle && d.bosta) }       // açılış göründü, ayrıca beklemeye gerek yok
            pcVar()
        } else _gorunum.update { it.copy(durum = d) }
        if (!yeni.has("haberler")) return
        if (taze && !_gorunum.value.dinleniyor) Uyandirici.kur(ctx, (d.ara + 60) * 1000L)        // sıradaki yoklama gelmezse bak; geldikçe ertelenir
        dosya.writeText(j.toString())
        prefs.edit().putFloat("fark", _gorunum.value.fark.toFloat()).apply()
        haberler(haberleriOku(yeni), d.an)
        if (taze && !ekranAcik && simdi() - sonGeldi > 200_000) {
            sonGeldi = simdi()
            yolla("geldi")
        }
    }

    private fun haberler(l: List<Haber>, an: Double) {
        val son = prefs.getLong("haber", -1)
        val enYeni = l.maxOfOrNull { it.no } ?: if (son < 0) 0 else return
        if (enYeni <= son) return
        prefs.edit().putLong("haber", enYeni).commit()
        if (son < 0) return                 // ilk eşleşme: eski haberler yeniymiş gibi çalmasın
        l.filter { it.no > son && an - it.no / 1000.0 < 6 * 3600 }.forEach { Bildirimler.haber(ctx, it) }
        if (_gorunum.value.canli) yolla("aldim") { put("no", enYeni) }
    }

    private fun pcVar() {
        pcMesaj = simdi()
        denenen = 0
        arama++
        if (prefs.getBoolean("koptu", false)) prefs.edit().putBoolean("koptu", false).apply()
        if (_gorunum.value.pc != Bilgisayar.VAR) {
            Log.i(ETIKET, "bilgisayar var")
            _gorunum.update { it.copy(pc = Bilgisayar.VAR, uzunYok = false) }
            Bildirimler.geriGeldi(ctx)
        }
    }

    /** Bilgisayar düştü dendi: kendi toparlanabilir, 45 sn bekle, sonra öteki aktarıcıya da bak */
    private fun supheli() {
        if (_gorunum.value.pc == Bilgisayar.YOK) return
        val no = ++arama
        Log.i(ETIKET, "bilgisayar düştü dendi")
        uyanik.acquire(80_000)
        saatci.schedule({
            if (no == arama) {
                denenen = 1
                sira = (sira + 1) % sunucular.size
                mqtt?.kapat()
            }
        }, 45, TimeUnit.SECONDS)
    }

    /** Bilgisayara seslen; 10 sn cevap gelmezse öteki aktarıcıyı dene, orada da yoksa kopuk say */
    private fun ara(kacinci: Int) {
        val no = ++arama
        Log.i(ETIKET, "bilgisayar aranıyor ($kacinci, aktarıcı $sira)")
        uyanik.acquire(15_000)
        yolla("merhaba")
        saatci.schedule({
            if (no != arama) return@schedule
            if (kacinci == 0) {
                denenen = 1
                sira = (sira + 1) % sunucular.size
                mqtt?.kapat()
            } else {
                denenen = 0
                val once = _gorunum.value
                if (once.pc == Bilgisayar.KAPALI) return@schedule
                Log.i(ETIKET, "bilgisayara ulaşılamıyor")
                if (once.pc != Bilgisayar.YOK) yokBas = simdi()
                _gorunum.update { it.copy(pc = Bilgisayar.YOK) }
                once.durum?.let {
                    if (it.calisan > 0 && it.kalpAcik && !prefs.getBoolean("koptu", false)) {        // aynı kopmayı bir kez söyle
                        prefs.edit().putBoolean("koptu", true).apply()
                        Bildirimler.koptu(ctx, it)
                    }
                }
            }
        }, 10, TimeUnit.SECONDS)
    }

    /** Ara sıra (alarmla) ve ekran açıkken çağrılır: bağlantı gerçekten yaşıyor mu */
    fun yokla() {
        if (sifre == null) return
        baslat()
        if (_gorunum.value.pc == Bilgisayar.YOK && simdi() - yokBas > 3_600_000) _gorunum.update { it.copy(uzunYok = true) }
        val m = mqtt ?: return uyandir()
        if (!_gorunum.value.bagli) return
        uyanik.acquire(12_000)
        saatci.execute {
            val once = m.sonGelen
            runCatching { m.yokla() }.onFailure { m.kapat() }
            saatci.schedule({ if (m.sonGelen == once) m.kapat() }, 8, TimeUnit.SECONDS)
            val ara = _gorunum.value.durum?.ara ?: 480
            if (simdi() - pcMesaj > (ara + 45) * 1000L && _gorunum.value.pc != Bilgisayar.KAPALI) ara(0)
        }
    }

    /** İzlenecek bir şey kalmadı: bağlantıyı bırak, ara sıra kısaca bak */
    fun dinlen() {
        if (sifre == null) return
        Log.i(ETIKET, "dinleniyor")
        prefs.edit().putBoolean("dinleniyor", true).apply()
        _gorunum.update { it.copy(dinleniyor = true) }
        Uyandirici.kur(ctx, DINLENME)
        if (!ekranAcik && !bakiyor) mqtt?.kapat()
    }

    fun uyan() {
        if (_gorunum.value.dinleniyor) {
            Log.i(ETIKET, "uyandı")
            prefs.edit().putBoolean("dinleniyor", false).apply()
            _gorunum.update { it.copy(dinleniyor = false) }
        }
        baslat()
        if (mqtt == null) uyandir()
    }

    /** Dinlenirken kısa bakış: bot bilgisayardan başlatılmışsa uyanılır, kaçan haber varsa gösterilir */
    suspend fun kisaBak() {
        if (ekranAcik) return
        uyanik.acquire(40_000)
        bakiyor = true
        val once = pcMesaj
        _gorunum.update { it.copy(pc = Bilgisayar.BILINMIYOR) }
        baslat()
        uyandir()
        withTimeoutOrNull(27_000) { while (pcMesaj == once && _gorunum.value.pc.let { it != Bilgisayar.YOK && it != Bilgisayar.KAPALI }) delay(250) }
        delay(1500)
        bakiyor = false
        Uyandirici.kur(ctx, DINLENME)
        if (!acikKal) mqtt?.kapat()
    }

    fun ekran(acik: Boolean) {
        ekranAcik = acik
        _gorunum.update { it.copy(ekran = acik) }
        if (acik) {
            if (mqtt == null) uyandir()
            izleYolla()
        } else yolla("birak")
    }

    fun izleYolla() = yolla("izle")

    private fun yolla(k: String, id: String = UUID.randomUUID().toString().take(13), ek: JSONObject.() -> Unit = {}) {
        val s = sifre ?: return
        val m = mqtt ?: return
        val j = JSONObject().put("id", id).put("k", k).put("an", _gorunum.value.pcAn()).put("telefon", telefonAdi)
            .put("oturum", _gorunum.value.durum?.oturum ?: "").apply(ek)
        saatci.execute { runCatching { m.yayinla("${s.konu}/k", s.kapat("k", j)) } }
    }

    /** Bilgisayara iş yaptır ve cevabını bekle */
    suspend fun komut(k: String, vararg ek: Pair<String, Any?>): Yanit {
        val g = _gorunum.value
        if (!g.internet) return Yanit(false, "Telefonun interneti yok")
        if (!g.canli) return Yanit(false, "Bilgisayara ulaşılamıyor")
        val id = UUID.randomUUID().toString()
        val c = CompletableDeferred<Yanit>()
        bekleyen[id] = c
        yolla(k, id) { ek.forEach { (a, v) -> put(a, v) } }
        val y = withTimeoutOrNull(12_000) { c.await() }
        bekleyen.remove(id)
        if (y == null && _gorunum.value.pc == Bilgisayar.VAR && simdi() - pcMesaj > 12_000) ara(0)
        if (y?.ok == true && k in listOf("ac", "baslat", "yenile")) {        // pencereler açılana kadar bağlı kal
            val no = ++isNo
            _gorunum.update { it.copy(isBekle = true) }
            saatci.schedule({ if (no == isNo) _gorunum.update { it.copy(isBekle = false) } }, 4, TimeUnit.MINUTES)
        }
        return y ?: Yanit(false, "Bilgisayardan cevap gelmedi, yeniden dene")
    }
}
