package com.theburzzz.alfa2panel

import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.Message
import android.os.Messenger
import android.util.Log
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Google Play hizmetlerinin itme kanalı (web push). Telefon bağlı değilken bilgisayar bununla uyandırır.
 * Hesap ya da proje gerekmez: adres, bilgisayarın açık anahtarına bağlı alınır; yalnız o bilgisayar kullanabilir.
 * Kayıt biçimi UnifiedPush'un embedded-fcm-distributor kitaplığındaki gibidir.
 */
object Itme {
    private const val GMS = "com.google.android.gms"

    /** İtme adresi; alınamazsa null. kimlik UUID olmalı, başka biçimde Google geçersiz adres veriyor */
    suspend fun kaydol(c: Context, vapid: String, kimlik: String): String? {
        val cevap = gonder(c, 1, false, Bundle().apply {
            putString("scope", "GCM")
            putString("sender", vapid)
            putString("subscription", vapid)
            putString("X-subscription", vapid)
            putString("subtype", "wp:$kimlik")
            putString("X-subtype", "wp:$kimlik")
            putString("kid", "0:$kimlik")
        })?.getBundle("data")
        val kod = cevap?.getString("registration_id")?.split(':', limit = 3)?.getOrNull(2)
        if (kod == null) Log.w("Alfa2", "itme adresi alınamadı: ${cevap?.keySet()?.joinToString { "$it=${cevap.getString(it)}" }}")
        return kod?.let { "https://fcm.googleapis.com/fcm/send/$it" }
    }

    /** Play hizmetlerine mesajın alındığını söyle; yoksa yeniden yollayabilir */
    fun alindi(c: Context, i: Bundle) {
        val b = Bundle().apply {
            i.getString("google.message_id")?.let { putString("google.message_id", it) }
            if (i.containsKey("google.product_id")) putInt("google.product_id", i.getInt("google.product_id"))
            putBoolean("supports_message_handled", true)
        }
        CoroutineScope(Dispatchers.IO).launch { runCatching { gonder(c, 2, true, b) } }
    }

    private suspend fun gonder(c: Context, ne: Int, tekYon: Boolean, veri: Bundle): Bundle? {
        val cevap = CompletableDeferred<Bundle?>()
        val alici = Messenger(object : Handler(Looper.getMainLooper()) {
            override fun handleMessage(m: Message) {
                cevap.complete(if (m.data.getBoolean("unsupported")) null else m.data)
            }
        })
        val bag = object : ServiceConnection {
            override fun onServiceConnected(ad: ComponentName, b: IBinder) {
                runCatching {
                    Messenger(b).send(Message.obtain().apply {
                        what = ne
                        arg1 = 1
                        replyTo = alici
                        data = Bundle().apply {
                            putBoolean("oneWay", tekYon)
                            putString("pkg", c.packageName)
                            putBundle("data", veri)
                        }
                    })
                }.onFailure { cevap.complete(null) }
            }

            override fun onServiceDisconnected(ad: ComponentName) { cevap.complete(null) }
            override fun onNullBinding(ad: ComponentName) { cevap.complete(null) }
        }
        val app = c.applicationContext
        val kuruldu = runCatching { app.bindService(Intent("com.google.android.c2dm.intent.REGISTER").setPackage(GMS), bag, Context.BIND_AUTO_CREATE) }.getOrDefault(false)
        try {
            return if (kuruldu) withTimeoutOrNull(15_000) { cevap.await() } else null
        } finally {
            runCatching { app.unbindService(bag) }
        }
    }
}

/** Bilgisayarın dürtmesi buraya düşer. Yalnız Play hizmetleri yollayabilir; içerik de bizim anahtarla denetlenir */
class ItmeAlici : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        if (i.action == "com.google.android.c2dm.intent.REGISTRATION") return Baglanti.itmeYenile()
        i.extras?.let { Itme.alindi(c, it) }
        val veri = i.getByteArrayExtra("rawData") ?: return
        val bekle = goAsync()
        CoroutineScope(Dispatchers.Default).launch { try { Baglanti.itildi(veri) } finally { bekle.finish() } }
    }
}
