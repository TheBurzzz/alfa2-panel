package com.theburzzz.alfa2panel

import android.app.AlarmManager
import android.app.Application
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import androidx.core.app.ServiceCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

class Uygulama : Application() {
    override fun onCreate() {
        super.onCreate()
        Bildirimler.kanallar(this)
        Baglanti.kur(this)
        CoroutineScope(SupervisorJob() + Dispatchers.Default).launch {
            Baglanti.gorunum.map { if (it.kod == null) null else Triple(it.kod, it.kip, it.ekran) to it.tik }.distinctUntilChanged().collectLatest { yonet(it?.first?.second ?: return@collectLatest) }
        }
    }

    /** Arka planda ne kadar bağlı kalınacağını duruma göre seçer */
    private suspend fun yonet(kip: Kip) {
        when (kip) {
            Kip.IZLE, Kip.SATIRLI -> {
                Baglanti.uyan()
                NobetServisi.baslat(this)
            }
            Kip.ITMELI, Kip.ARALIKLI, Kip.NADIR -> {
                // Uyandırılabiliyorsa geç kalan haber telefonu yine uyandırır; değilse son haberler ulaşsın diye bekle
                val g = Baglanti.gorunum.value
                delay(if (g.dinleniyor) 4_000 else if (g.itme) 8_000 else 45_000)
                Baglanti.dinlen()
                NobetServisi.durdur(this)
            }
        }
    }
}

/** Uygulama kapalıyken de bağlantıyı açık tutar */
class NobetServisi : Service() {
    private val tur = if (Build.VERSION.SDK_INT >= 34) ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE else 0
    @Volatile private var sonNo = 0
    private val kapsam = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    override fun onStartCommand(i: Intent?, f: Int, no: Int): Int {
        ServiceCompat.startForeground(this, Bildirimler.kimlik(Baglanti.gorunum.value), Bildirimler.canli(this, Baglanti.gorunum.value), tur)
        sonNo = Bildirimler.kimlik(Baglanti.gorunum.value)
        if (!Baglanti.eslesti) {
            stopSelf()
            return START_NOT_STICKY
        }
        Baglanti.baslat()
        Uyandirici.kur(this)
        return START_STICKY
    }

    override fun onCreate() {
        super.onCreate()
        ayakta = true
        kapsam.launch {
            var son = ""
            Baglanti.gorunum.map { it.copy(fark = 0.0) }.distinctUntilChanged().collect { g ->
                val b = Bildirimler.canli(this@NobetServisi, g)
                val yazi = "${b.extras.getCharSequence("android.title")}|${b.extras.getCharSequence("android.text")}|${b.smallIcon?.resId}|${b.channelId}"
                if (yazi != son) {
                    son = yazi
                    if (!Baglanti.eslesti) return@collect
                    val no = Bildirimler.kimlik(g)
                    // Satırın türü değişince numarası da değişir: Android eskisini kaldırıp yenisini koyar
                    if (no != sonNo) runCatching { ServiceCompat.startForeground(this@NobetServisi, no, b, tur) }.onSuccess { sonNo = no }
                    else getSystemService(NotificationManager::class.java).notify(no, b)
                }
            }
        }
    }

    override fun onDestroy() {
        ayakta = false
        kapsam.cancel()
        super.onDestroy()
    }

    override fun onBind(i: Intent?): IBinder? = null

    companion object {
        @Volatile private var ayakta = false

        /** Zaten ayaktaysa dokunma: yeniden başlatmak aynı bildirimi yeniden gösteriyor */
        fun baslat(c: Context) {
            if (Baglanti.eslesti && !ayakta) runCatching { c.startForegroundService(Intent(c, NobetServisi::class.java)) }
        }

        fun durdur(c: Context) {
            c.stopService(Intent(c, NobetServisi::class.java))
        }
    }
}

/** Telefon açılınca, uygulama güncellenince ve ara sıra: servis ayakta mı, bağlantı yaşıyor mu */
class Uyandirici : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        if (!Baglanti.eslesti) return
        Baglanti.tik()
        val kip = Baglanti.gorunum.value.kip
        val bekle = goAsync()
        CoroutineScope(Dispatchers.Default).launch {
            try {
                if (kip != Kip.IZLE && kip != Kip.SATIRLI) {
                    kur(c, 15 * 60_000L)
                    Baglanti.kisaBak()
                } else {
                    kur(c)
                    Baglanti.yokla()
                    delay(4_000)            // Uygulama.yonet işini bitirsin
                }
            } finally {
                bekle.finish()
            }
        }
    }

    companion object {
        fun kur(c: Context, sonra: Long = 11 * 60_000L) {
            val p = PendingIntent.getBroadcast(c, 0, Intent(c, Uyandirici::class.java).setAction("yokla"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val a = c.getSystemService(AlarmManager::class.java)
            val an = SystemClock.elapsedRealtime() + sonra
            if (Build.VERSION.SDK_INT < 31 || a.canScheduleExactAlarms()) runCatching { a.setExactAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, an, p) }
                .onFailure { a.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, an, p) }
            else a.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, an, p)
        }
    }
}
