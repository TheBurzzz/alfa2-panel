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
        // Bot çalışırken servis ve bildirim satırı ayakta; izlenecek bir şey yoksa ikisi de kalkar
        CoroutineScope(SupervisorJob() + Dispatchers.Default).launch {
            Baglanti.gorunum.map { Triple(it.kod, it.gerek, it.ekran) }.distinctUntilChanged().collectLatest { (kod, gerek, _) ->
                if (kod == null) return@collectLatest
                if (gerek) {
                    Baglanti.uyan()
                    NobetServisi.baslat(this@Uygulama)
                } else {
                    delay(if (Baglanti.gorunum.value.dinleniyor) 5_000 else 45_000)
                    NobetServisi.durdur(this@Uygulama)
                    Baglanti.dinlen()
                }
            }
        }
    }
}

/** Uygulama kapalıyken de bağlantıyı açık tutar */
class NobetServisi : Service() {
    private val kapsam = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    override fun onStartCommand(i: Intent?, f: Int, no: Int): Int {
        val tur = if (Build.VERSION.SDK_INT >= 34) ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE else 0
        ServiceCompat.startForeground(this, Bildirimler.CANLI, Bildirimler.canli(this, Baglanti.gorunum.value), tur)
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
                val yazi = "${b.extras.getCharSequence("android.title")}|${b.extras.getCharSequence("android.text")}|${b.smallIcon?.resId}"
                if (yazi != son) {
                    son = yazi
                    if (Baglanti.eslesti) getSystemService(NotificationManager::class.java).notify(Bildirimler.CANLI, b)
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
        if (Baglanti.gorunum.value.dinleniyor) {
            kur(c, Baglanti.DINLENME)
            val bekle = goAsync()
            CoroutineScope(Dispatchers.Default).launch { try { Baglanti.kisaBak() } finally { bekle.finish() } }
            return
        }
        kur(c)
        if (Baglanti.gorunum.value.gerek) NobetServisi.baslat(c)
        Baglanti.yokla()
    }

    companion object {
        fun kur(c: Context, sonra: Long = 11 * 60_000L) {
            val p = PendingIntent.getBroadcast(c, 0, Intent(c, Uyandirici::class.java).setAction("yokla"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            c.getSystemService(AlarmManager::class.java).setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, SystemClock.elapsedRealtime() + sonra, p)
        }
    }
}
