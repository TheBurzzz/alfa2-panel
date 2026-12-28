package com.theburzzz.alfa2panel

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.net.Uri
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

object Bildirimler {
    private const val CANLI = 1
    private const val BOSTA = 4
    fun kimlik(g: Gorunum) = if (g.izleniyor || g.gizle) CANLI else BOSTA
    private const val KOPTU = 2
    private const val SONUC = 3
    @Volatile private var sonBitis = 0.0
    private val sonHaberler = LinkedHashMap<Long, Haber>()

    fun kanallar(c: Context) {
        val nm = c.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("alarm", "Bot durdu", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Bot durduğunda ya da bilgisayara ulaşılamadığında"
            enableVibration(true)
            vibrationPattern = longArrayOf(0, 500, 250, 500, 250, 700)
            setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build())
            lockscreenVisibility = Notification.VISIBILITY_PUBLIC
        })
        nm.createNotificationChannel(NotificationChannel("uyari", "Yem ve süre uyarıları", NotificationManager.IMPORTANCE_DEFAULT))
        nm.createNotificationChannel(NotificationChannel("bilgi", "Bilgi", NotificationManager.IMPORTANCE_LOW).apply { description = "Bot yeniden çalıştı, günlük süre doldu gibi haberler" })
        nm.createNotificationChannel(NotificationChannel("canli", "Son durum", NotificationManager.IMPORTANCE_LOW).apply {
            description = "Botlar çalışırken bildirim çubuğunda duran sessiz satır"
            setShowBadge(false)
        })
        nm.createNotificationChannel(NotificationChannel("bosta", "Oyunlar kapalıyken durum satırı", NotificationManager.IMPORTANCE_LOW).apply {
            description = "Uygulamanın ayarlarından açılıp kapatılır"
            setShowBadge(false)
        })
    }

    private fun ac(c: Context): PendingIntent =
        PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    private fun goster(c: Context, no: Int, b: NotificationCompat.Builder) {
        // Her haber kendi başına dursun: gruplanınca düğmesi ve fotoğrafı gizleniyor
        runCatching { NotificationManagerCompat.from(c).notify(no, b.setGroup("haber$no").build()) }
    }

    /** Bildirim çubuğundaki kalıcı satır: metni yalnız durum değişince değişsin */
    fun canli(c: Context, g: Gorunum): Notification {
        val d = g.durum
        val baslik = when {
            !g.internet -> "Telefonun interneti yok"
            g.pc == Bilgisayar.YOK -> "Bilgisayara ulaşılamıyor"
            g.pc == Bilgisayar.KAPALI -> "Bilgisayardaki panel kapalı"
            g.pc == Bilgisayar.GUNCELLENIYOR -> "Bilgisayardaki panel güncelleniyor"
            d == null -> "Bilgisayara bağlanılıyor"
            else -> d.baslik
        }
        val calisan = d?.hesaplar?.filter { it.calisiyor }.orEmpty()
        val alt = if (!g.canli || calisan.isEmpty()) "" else listOfNotNull(
            calisan.mapNotNull { it.sureBitis }.minOrNull()?.let {
                if (kotlin.math.abs(it - sonBitis) > 150) sonBitis = it        // bir dakikalık oynamada satır yenilenmesin
                "Süre ${saat(sonBitis)}'${ek(saat(sonBitis))} bitiyor"
            },
        ).joinToString(", ")
        return NotificationCompat.Builder(c, if (kimlik(g) == CANLI) "canli" else "bosta").setSmallIcon(if (d?.hesaplar?.any { it.sorun } == true) R.drawable.b_durdu else R.drawable.b_samandira)
            .setGroup("canli").setContentTitle(baslik).setContentText(alt).setContentIntent(ac(c)).setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false)
            .setColor(0xFF2F7F86.toInt()).setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE).setCategory(NotificationCompat.CATEGORY_STATUS).build()
    }

    /** 07:20'de, 07:06'da, 04:10'da, 05:40'ta */
    fun ek(saat: String): String {
        val dk = saat.takeLast(2).toInt()
        val n = if (dk == 0) saat.take(2).toInt() else dk
        return when {
            n == 0 -> "da"
            n % 10 != 0 -> listOf("", "de", "de", "te", "te", "te", "da", "de", "de", "da")[n % 10]
            else -> listOf("", "da", "de", "da", "ta", "de")[n / 10]
        }
    }

    /** Her haber türünün kendi simgesi ve rengi: kilitli ekranda yazı okunmadan ne olduğu anlaşılsın */
    enum class Tur(val simge: Int, val renk: Int, val ad: String) {
        DURDU(R.drawable.b_durdu, 0xFFE5484D.toInt(), "Bot durdu"),
        DUSTU(R.drawable.b_dustu, 0xFFD6409F.toInt(), "Oyundan düştü"),
        DONDU(R.drawable.b_dondu, 0xFF3E8EF7.toInt(), "Oyun dondu"),
        TAKILDI(R.drawable.b_takildi, 0xFFB5642A.toInt(), "Olta atmıyor"),
        KAPANDI(R.drawable.b_kapandi, 0xFF8E4EC6.toInt(), "Pencere kapandı"),
        GORUNMUYOR(R.drawable.b_gorunmuyor, 0xFF6B7A82.toInt(), "Bot görülemiyor"),
        YEM_AZ(R.drawable.b_yem, 0xFFE08600.toInt(), "Yem azaldı"),
        YEM_BITTI(R.drawable.b_yem_bitti, 0xFFC2410C.toInt(), "Yem bitti"),
        SURE_AZ(R.drawable.b_sure, 0xFFB98A00.toInt(), "Süre bitiyor"),
        SURE_DOLDU(R.drawable.b_doldu, 0xFF12806A.toInt(), "Bugünkü süre doldu"),
        KOPTU(R.drawable.b_koptu, 0xFFA61B2B.toInt(), "Bilgisayara ulaşılamıyor"),
        IYI(R.drawable.b_iyi, 0xFF3F9142.toInt(), "Yeniden çalışıyor"),
        SORUN(R.drawable.b_hatirlatma, 0xFFE5484D.toInt(), "Birden çok sorun"),
        TAMAM(R.drawable.b_tamam, 0xFF3F9142.toInt(), "Komut yapıldı"),
        DENEME(R.drawable.b_deneme, 0xFF2F7F86.toInt(), "Deneme"),
    }

    fun tur(h: Haber): Tur = when (h.tur) {
        "yem_az" -> Tur.YEM_AZ
        "sure_az" -> Tur.SURE_AZ
        "sure_doldu" -> Tur.SURE_DOLDU
        "iyi" -> Tur.IYI
        "deneme" -> Tur.DENEME
        "gizli" -> Tur.GORUNMUYOR
        else -> when (h.cesit) {
            "panelsiz" -> Tur.DUSTU
            "dondu" -> Tur.DONDU
            "takildi" -> Tur.TAKILDI
            "kapandi" -> Tur.KAPANDI
            "yem_bitti" -> Tur.YEM_BITTI
            "okunamiyor", "ufak", "kucuk", "gizli" -> Tur.GORUNMUYOR
            "karisik" -> Tur.SORUN
            else -> if (h.baslik.contains("yem bitti")) Tur.YEM_BITTI else Tur.DURDU
        }
    }

    /** Kartın sağındaki büyük renkli simge */
    fun buyuk(c: Context, t: Tur): Bitmap {
        val n = 192
        val im = Bitmap.createBitmap(n, n, Bitmap.Config.ARGB_8888)
        val t2 = Canvas(im)
        t2.drawCircle(n / 2f, n / 2f, n / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = t.renk })
        ContextCompat.getDrawable(c, t.simge)!!.mutate().apply { setBounds(n / 5, n / 5, n * 4 / 5, n * 4 / 5) }.draw(t2)
        return im
    }

    private fun NotificationCompat.Builder.simgele(c: Context, t: Tur) = setSmallIcon(t.simge).setColor(t.renk).setLargeIcon(buyuk(c, t))

    private fun kur(c: Context, h: Haber): NotificationCompat.Builder {
        val kanal = if (h.tur == "iyi" || (h.tur == "sure_doldu" && h.onem < 3) || (h.tur == "sure_az" && h.onem < 3)) "bilgi" else "uyari"
        val b = NotificationCompat.Builder(c, if (h.onem >= 4) "alarm" else kanal).simgele(c, tur(h)).setContentTitle(h.baslik).setContentText(h.metin.replace("\n", ", "))
            .setStyle(NotificationCompat.BigTextStyle().bigText(h.metin)).setContentIntent(ac(c)).setAutoCancel(true).setWhen(h.no).setShowWhen(true)
            .setPriority(if (h.onem >= 4) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_DEFAULT)
            .setCategory(if (h.onem >= 4) NotificationCompat.CATEGORY_ALARM else NotificationCompat.CATEGORY_STATUS)
        if (h.hedef.isNotEmpty()) {
            val duran = h.tur == "durdu" || h.tur == "basta"
            b.addAction(0, (if (duran) "Botu başlat" else "Yeniden aç") + if (h.hedef.size > 1) " (${h.hedef.size})" else "", dugme(c, if (duran) "baslat" else "yenile", h))
        }
        return b
    }

    private fun kimlik(no: Long) = 100 + (no % 1_000_000).toInt()

    private fun dugme(c: Context, k: String, h: Haber): PendingIntent = PendingIntent.getBroadcast(
        c, kimlik(h.no), Intent(c, BildirimDugmesi::class.java).setAction("$k:${h.no}").putExtra("k", k).putExtra("hedef", h.hedef.toTypedArray()).putExtra("bildirim", kimlik(h.no)),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
    )

    fun haber(c: Context, h: Haber) {
        synchronized(sonHaberler) {
            sonHaberler[h.no] = h
            while (sonHaberler.size > 12) sonHaberler.remove(sonHaberler.keys.first())
        }
        goster(c, kimlik(h.no), kur(c, h))
    }

    /** Fotoğraf haberden hemen sonra gelir: bildirim hâlâ duruyorsa sessizce ekle */
    fun foto(c: Context, no: Long, ham: ByteArray) {
        Thread.sleep(1200)          // bildirim az önce verildi, çubuğa yerleşmesi biraz sürer
        val h = synchronized(sonHaberler) { sonHaberler[no] } ?: return
        if (c.getSystemService(NotificationManager::class.java).activeNotifications.none { it.id == kimlik(no) }) return
        val im = BitmapFactory.decodeByteArray(ham, 0, ham.size) ?: return
        goster(c, kimlik(no), kur(c, h).setOnlyAlertOnce(true)
            .setStyle(NotificationCompat.BigPictureStyle().bigPicture(im).bigLargeIcon(null as android.graphics.Bitmap?).setSummaryText(h.metin.replace("\n", ", "))))
    }

    fun koptu(c: Context, d: Durum) = goster(
        c, KOPTU, NotificationCompat.Builder(c, "alarm").simgele(c, Tur.KOPTU).setContentTitle("Bilgisayara ulaşılamıyor")
            .setStyle(NotificationCompat.BigTextStyle().bigText("Son bilgi ${saat(d.an)}: ${d.calisan} bot çalışıyordu. Bilgisayar kapanmış, uyumuş ya da interneti kesilmiş olabilir."))
            .setContentText("Son bilgi ${saat(d.an)}: ${d.calisan} bot çalışıyordu").setContentIntent(ac(c)).setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH).setCategory(NotificationCompat.CATEGORY_ALARM),
    )

    fun kopmaSil(c: Context) = NotificationManagerCompat.from(c).cancel(KOPTU)

    fun geriGeldi(c: Context) {
        if (c.getSystemService(NotificationManager::class.java).activeNotifications.none { it.id == KOPTU }) return
        goster(c, KOPTU, NotificationCompat.Builder(c, "bilgi").simgele(c, Tur.TAMAM).setContentTitle("Bilgisayar yeniden bağlandı")
            .setContentIntent(ac(c)).setAutoCancel(true).setTimeoutAfter(600_000))
    }

    fun sonuc(c: Context, ok: Boolean, metin: String) = goster(
        c, SONUC, NotificationCompat.Builder(c, if (ok) "bilgi" else "uyari").simgele(c, if (ok) Tur.TAMAM else Tur.SORUN)
            .setContentTitle(metin).setContentIntent(ac(c)).setAutoCancel(true).setTimeoutAfter(if (ok) 60_000 else 600_000),
    )

    fun ayarNiyeti(c: Context): Intent = Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, c.packageName)
    fun pilNiyeti(c: Context): Intent = Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:${c.packageName}"))
}

/** Bildirimdeki "Botu başlat" / "Yeniden aç" */
class BildirimDugmesi : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        val k = i.getStringExtra("k") ?: return
        val hedefler = i.getStringArrayExtra("hedef") ?: return
        val bekle = goAsync()
        NotificationManagerCompat.from(c).cancel(i.getIntExtra("bildirim", 0))
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val y = hedefler.map { Baglanti.komut(k, "hedef" to it) }
                val hata = y.firstOrNull { !it.ok }
                Bildirimler.sonuc(c, hata == null, hata?.mesaj ?: if (y.size == 1) y[0].mesaj else "${y.size} pencere için komut gitti")
            } finally {
                bekle.finish()
            }
        }
    }
}
