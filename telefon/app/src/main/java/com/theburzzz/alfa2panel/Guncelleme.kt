package com.theburzzz.alfa2panel

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import android.widget.Toast
import androidx.core.content.IntentCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

data class YeniSurum(val surum: String, val kod: Int, val boyut: Long, val sha256: String)

/** Yeni sürümü depodaki telefon/surum.json'dan öğrenir, indirip doğrular ve Android'e kurdurur */
object Guncelleme {
    private const val KOK = "https://raw.githubusercontent.com/TheBurzzz/alfa2-panel/main/telefon"

    private fun baglan(adres: String) = (URL(adres).openConnection() as HttpURLConnection).apply {
        connectTimeout = 10_000
        readTimeout = 30_000
        setRequestProperty("Cache-Control", "no-cache")
        if (responseCode != 200) throw IOException("HTTP $responseCode")
    }

    /** Yeni sürüm varsa onu, yoksa null; bakılamazsa hata fırlatır */
    suspend fun bak(): YeniSurum? = withContext(Dispatchers.IO) {
        val j = JSONObject(baglan("$KOK/surum.json").inputStream.use { it.readBytes().decodeToString() })
        YeniSurum(j.getString("surum"), j.getInt("kod"), j.getLong("boyut"), j.getString("sha256")).takeIf { it.kod > BuildConfig.VERSION_CODE }
    }

    suspend fun kur(c: Context, y: YeniSurum, ilerleme: (Int) -> Unit) = withContext(Dispatchers.IO) {
        val yukleyici = c.packageManager.packageInstaller
        val p = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(c.packageName)
            if (Build.VERSION.SDK_INT >= 31) setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
        }
        val no = yukleyici.createSession(p)
        try {
            yukleyici.openSession(no).use { s ->
                val ozet = MessageDigest.getInstance("SHA-256")
                var n = 0L
                s.openWrite("panel.apk", 0, y.boyut).use { o ->
                    baglan("$KOK/Alfa2-Panel.apk").inputStream.use { g ->
                        val t = ByteArray(65536)
                        while (true) {
                            val b = g.read(t)
                            if (b < 0) break
                            o.write(t, 0, b)
                            ozet.update(t, 0, b)
                            n += b
                            ilerleme((n * 100 / y.boyut).toInt().coerceAtMost(100))
                        }
                    }
                    s.fsync(o)
                }
                if (n != y.boyut || ozet.digest().joinToString("") { "%02x".format(it) } != y.sha256) throw IOException("eksik indi")
                val i = Intent(c, KurulumAlici::class.java)
                s.commit(PendingIntent.getBroadcast(c, no, i, PendingIntent.FLAG_UPDATE_CURRENT or if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0).intentSender)
            }
        } catch (e: Exception) {
            runCatching { yukleyici.abandonSession(no) }
            throw e
        }
    }
}

class KurulumAlici : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        when (i.getIntExtra(PackageInstaller.EXTRA_STATUS, -99)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION ->
                IntentCompat.getParcelableExtra(i, Intent.EXTRA_INTENT, Intent::class.java)?.let { runCatching { c.startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } }
            PackageInstaller.STATUS_SUCCESS, PackageInstaller.STATUS_FAILURE_ABORTED -> Unit
            else -> Toast.makeText(c, "Güncelleme kurulamadı", Toast.LENGTH_LONG).show()
        }
    }
}
