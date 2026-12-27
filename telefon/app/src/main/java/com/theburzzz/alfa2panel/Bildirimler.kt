package com.theburzzz.alfa2panel

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.graphics.BitmapFactory
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.net.Uri
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

object Bildirimler {
    private const val CANLI = 1
    private const val BOSTA = 4
    fun kimlik(g: Gorunum) = if (g.izleniyor) CANLI else BOSTA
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
            description = "Kapatırsan satır görünmez, bağlantı ve haberler aynen sürer"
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
        return NotificationCompat.Builder(c, if (g.izleniyor) "canli" else "bosta").setSmallIcon(if (d?.hesaplar?.any { it.sorun } == true) R.drawable.b_durdu else R.drawable.b_samandira)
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

    private fun kur(c: Context, h: Haber): NotificationCompat.Builder {
        val (kanal, simge) = when {
            h.tur == "yem_az" || h.durumYem() -> "uyari" to R.drawable.b_yem
            h.tur == "sure_az" || h.tur == "sure_doldu" -> (if (h.onem >= 3) "uyari" else "bilgi") to R.drawable.b_sure
            h.tur == "iyi" -> "bilgi" to R.drawable.b_samandira
            h.tur == "deneme" -> "uyari" to R.drawable.b_samandira
            else -> (if (h.onem >= 4) "alarm" else "uyari") to R.drawable.b_durdu
        }
        val b = NotificationCompat.Builder(c, if (h.onem >= 4) "alarm" else kanal).setSmallIcon(simge).setContentTitle(h.baslik).setContentText(h.metin.replace("\n", ", "))
            .setStyle(NotificationCompat.BigTextStyle().bigText(h.metin)).setContentIntent(ac(c)).setAutoCancel(true).setWhen(h.no).setShowWhen(true)
            .setPriority(if (h.onem >= 4) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_DEFAULT)
            .setColor(if (h.onem >= 4) 0xFFFF6A55.toInt() else 0xFF2F7F86.toInt()).setCategory(if (h.onem >= 4) NotificationCompat.CATEGORY_ALARM else NotificationCompat.CATEGORY_STATUS)
        if (h.hedef.isNotEmpty()) {
            val duran = h.tur == "durdu" || h.tur == "basta"
            b.addAction(0, (if (duran) "Botu başlat" else "Yeniden aç") + if (h.hedef.size > 1) " (${h.hedef.size})" else "", dugme(c, if (duran) "baslat" else "yenile", h))
        }
        return b
    }

    private fun Haber.durumYem() = baslik.contains("yem bitti")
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
        goster(c, kimlik(no), kur(c, h).setLargeIcon(im).setOnlyAlertOnce(true)
            .setStyle(NotificationCompat.BigPictureStyle().bigPicture(im).bigLargeIcon(null as android.graphics.Bitmap?).setSummaryText(h.metin.replace("\n", ", "))))
    }

    fun koptu(c: Context, d: Durum) = goster(
        c, KOPTU, NotificationCompat.Builder(c, "alarm").setSmallIcon(R.drawable.b_koptu).setContentTitle("Bilgisayara ulaşılamıyor")
            .setStyle(NotificationCompat.BigTextStyle().bigText("Son bilgi ${saat(d.an)}: ${d.calisan} bot çalışıyordu. Bilgisayar kapanmış, uyumuş ya da interneti kesilmiş olabilir."))
            .setContentText("Son bilgi ${saat(d.an)}: ${d.calisan} bot çalışıyordu").setContentIntent(ac(c)).setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH).setCategory(NotificationCompat.CATEGORY_ALARM).setColor(0xFFFF6A55.toInt()),
    )

    fun kopmaSil(c: Context) = NotificationManagerCompat.from(c).cancel(KOPTU)

    fun geriGeldi(c: Context) {
        if (c.getSystemService(NotificationManager::class.java).activeNotifications.none { it.id == KOPTU }) return
        goster(c, KOPTU, NotificationCompat.Builder(c, "bilgi").setSmallIcon(R.drawable.b_samandira).setContentTitle("Bilgisayar yeniden bağlandı")
            .setContentIntent(ac(c)).setAutoCancel(true).setTimeoutAfter(600_000).setColor(0xFF2F7F86.toInt()))
    }

    fun sonuc(c: Context, ok: Boolean, metin: String) = goster(
        c, SONUC, NotificationCompat.Builder(c, if (ok) "bilgi" else "uyari").setSmallIcon(if (ok) R.drawable.b_samandira else R.drawable.b_koptu)
            .setContentTitle(metin).setContentIntent(ac(c)).setAutoCancel(true).setTimeoutAfter(if (ok) 60_000 else 600_000).setColor(0xFF2F7F86.toInt()),
    )

    fun ayarNiyeti(c: Context): Intent = Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, c.packageName)
    fun bostaAcik(c: Context) = c.getSystemService(NotificationManager::class.java).getNotificationChannel("bosta")?.importance != NotificationManager.IMPORTANCE_NONE
    fun bostaNiyeti(c: Context): Intent = Intent(android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
        .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, c.packageName).putExtra(android.provider.Settings.EXTRA_CHANNEL_ID, "bosta")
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
