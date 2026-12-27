package com.theburzzz.alfa2panel

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.os.Build
import android.os.PowerManager
import android.util.Log
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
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

/** Arka planda nasıl bağlı kalınıyor: IZLE bot çalışıyor, hep bağlı; SATIRLI oyunlar kapalı ama satır
 *  istendiği için hep bağlı; ITMELI bağlı değil, bilgisayar gerekince uyandırır; ARALIKLI uyandırılamıyor, 15 dakikada bir bakılır;
 *  NADIR günlük süreler dolmuş, gece yarısını bekler */
enum class Kip { IZLE, SATIRLI, ITMELI, ARALIKLI, NADIR }

enum class Bilgisayar { BILINMIYOR, VAR, YOK, KAPALI, GUNCELLENIYOR }

data class Gorunum(
    val kod: String? = null, val bagli: Boolean = false, val internet: Boolean = true, val pc: Bilgisayar = Bilgisayar.BILINMIYOR,
    val durum: Durum? = null, val fark: Double = 0.0,
    val uzunYok: Boolean = false, val ekran: Boolean = false, val gizle: Boolean = true, val dinleniyor: Boolean = false, val tik: Int = 0,
) {
    /** İzlenecek bir şey var mı; yoksa bildirim çubuğundaki satır "Oyunlar kapalıyken" türüne geçer */
    val izleniyor get() = when (pc) {
        Bilgisayar.YOK -> !uzunYok && (durum?.calisan ?: 0) > 0
        Bilgisayar.KAPALI -> false
        else -> durum?.bosta != true
    }
    /** Bütün hesapların günlük süresi dolmuş: gece yarısına kadar bakılacak bir şey yok */
    val kotaBitti get() = !izleniyor && (durum?.kotaBitis ?: 0.0) > pcAn()
    /** Bilgisayar bu telefonu Google üzerinden uyandırabiliyor mu */
    val itme get() = durum?.itme == true
    val kip get() = if (izleniyor) Kip.IZLE else if (kotaBitti) Kip.NADIR else if (!gizle) Kip.SATIRLI else if (itme) Kip.ITMELI else Kip.ARALIKLI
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
    var sunucular = listOf(Triple("broker.hivemq.com", 8883, true), Triple("broker.emqx.io", 8883, true))

    private val _gorunum = MutableStateFlow(Gorunum())
    val gorunum: StateFlow<Gorunum> = _gorunum

    private lateinit var ctx: Context
    private val prefs by lazy { ctx.getSharedPreferences("baglanti", Context.MODE_PRIVATE) }
    private val tercih by lazy { ctx.getSharedPreferences("tercih", Context.MODE_PRIVATE) }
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
        _gorunum.value = Gorunum(kod = kod, durum = sonHam?.let { runCatching { durumOku(it) }.getOrNull() }, fark = prefs.getFloat("fark", 0f).toDouble())
        _gorunum.update { it.copy(gizle = tercih.getBoolean("gizle", true), dinleniyor = prefs.getBoolean("dinleniyor", false)) }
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
        _gorunum.value = _gorunum.value.let { Gorunum(kod = kod, internet = it.internet, ekran = it.ekran, gizle = it.gizle) }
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
        _gorunum.value = _gorunum.value.let { Gorunum(internet = it.internet, ekran = it.ekran, gizle = it.gizle) }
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
            _gorunum.update { it.copy(durum = d, fark = fark) }
            pcVar()
        } else _gorunum.update { it.copy(durum = d) }
        if (!yeni.has("haberler")) return
        if (taze && !_gorunum.value.dinleniyor) Uyandirici.kur(ctx, (d.ara + 60) * 1000L)        // sıradaki yoklama gelmezse bak; geldikçe ertelenir
        dosya.writeText(j.toString())
        prefs.edit().putFloat("fark", _gorunum.value.fark.toFloat()).apply()
        haberler(haberleriOku(yeni), d.an)
        if (taze) {
            itmeKur(d)
            if (tamamBekliyor) itmeTamam()
        }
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

    fun gizle(v: Boolean) {
        tercih.edit().putBoolean("gizle", v).apply()
        _gorunum.update { it.copy(gizle = v) }
    }

    private val is_ = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    @Volatile private var kaydolAn = 0L

    /** İtme adresini bilgisayara ver. Google bazen adresi yeniler, o yüzden günde bir yeniden sorulur */
    private fun itmeKur(d: Durum) {
        if (d.vapid.isEmpty() || (kaydolAn != 0L && simdi() - kaydolAn < (if (d.itme) 24 * 3_600_000L else 180_000L))) return
        kaydolAn = simdi()
        is_.launch {
            // Bilgisayar eski adresi geçersiz bulduysa ya da anahtar değiştiyse yeni kimlikle baştan al
            var kimlik = prefs.getString("itme_kimlik", null)
            if (kimlik == null || prefs.getString("itme_vapid", null) != d.vapid || (!d.itme && prefs.getBoolean("itme_tamam", false))) kimlik = UUID.randomUUID().toString()
            val a = Itme.kaydol(ctx, d.vapid, kimlik)
            if (a == null) {
                kaydolAn = simdi() - 150_000L           // yarım dakika sonra yeniden dene
                return@launch
            }
            prefs.edit().putString("itme_kimlik", kimlik).putString("itme_vapid", d.vapid).putBoolean("itme_tamam", d.itme).apply()
            if (komut("itme", "adres" to a).ok) Log.i(ETIKET, "itme adresi bilgisayara verildi")
        }
    }

    fun itmeYenile() { kaydolAn = 0 }

    @Volatile private var tamamBekliyor = false

    /** Deneme dürtmesi ulaştı: bilgisayar bundan sonra bu yola güvenebilir */
    private fun itmeTamam() {
        is_.launch {
            if (_gorunum.value.canli && komut("itme_tamam").ok) {
                tamamBekliyor = false
                Log.i(ETIKET, "uyandırma yolu çalışıyor")
                prefs.edit().putBoolean("itme_tamam", true).apply()
            }
        }
    }

    /** Bilgisayar dürttü: bağlan, ne olduğuna bak; bot başlamışsa bağlı kalınır */
    suspend fun itildi(veri: ByteArray) {
        val (j, _) = sifre?.ac("i", veri) ?: return
        Log.i(ETIKET, "bilgisayar dürttü: ${j.optString("tur")}")
        if (j.optString("tur") == "dene") tamamBekliyor = true
        if (_gorunum.value.dinleniyor) kisaBak()
        else if (tamamBekliyor) itmeTamam()
        else yokla()
    }

    /** Saat ilerledi: gece yarısı geçmiş olabilir */
    fun tik() = _gorunum.update { it.copy(tik = it.tik + 1) }

    private fun dinlenmeArasi(): Long {
        val g = _gorunum.value
        if (g.kip == Kip.ARALIKLI) return 15 * 60_000L
        val enCok = if (g.itme) 6 * 3_600_000L else 2 * 3_600_000L          // uyandırılabiliyorsa bu yalnız emniyet
        return if (g.kotaBitti) ((g.durum!!.kotaBitis - g.pcAn() + 45) * 1000).toLong().coerceIn(30_000L, enCok) else enCok
    }

    /** Sürekli bağlı kalmaya gerek yok: bağlantıyı bırak, ara sıra kısaca bak */
    suspend fun dinlen() {
        if (sifre == null) return
        if (!ekranAcik) dinlenDe()
        val ara = dinlenmeArasi()
        Log.i(ETIKET, "dinleniyor (${_gorunum.value.kip}, ${ara / 1000} sn sonra bakılacak)")
        prefs.edit().putBoolean("dinleniyor", true).apply()
        _gorunum.update { it.copy(dinleniyor = true) }
        Uyandirici.kur(ctx, ara)
        if (!acikKal) mqtt?.kapat()
    }

    /** Bilgisayar bilsin: artık bağlı değilim, gerekirse uyandır */
    private suspend fun dinlenDe() {
        if (_gorunum.value.canli) komut("dinlen")
    }

    fun uyan() {
        if (_gorunum.value.dinleniyor) {
            Log.i(ETIKET, "uyandı (${_gorunum.value.kip})")
            prefs.edit().putBoolean("dinleniyor", false).apply()
            _gorunum.update { it.copy(dinleniyor = false) }
            Uyandirici.kur(ctx)
        }
        baslat()
        if (mqtt == null) uyandir()
    }

    /** Dinlenirken kısa bakış: bot bu arada başlamışsa uyanılır, kaçan haber varsa gösterilir */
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
        if (_gorunum.value.dinleniyor && !ekranAcik) dinlenDe()
        bakiyor = false
        if (!acikKal) {
            Uyandirici.kur(ctx, dinlenmeArasi())
            mqtt?.kapat()
        }
    }

    fun ekran(acik: Boolean) {
        ekranAcik = acik
        _gorunum.update { it.copy(ekran = acik) }
        if (acik) baslat()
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
        return y ?: Yanit(false, "Bilgisayardan cevap gelmedi, yeniden dene")
    }
}
