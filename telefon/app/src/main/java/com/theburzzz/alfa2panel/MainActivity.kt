package com.theburzzz.alfa2panel

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.core.app.NotificationManagerCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import com.google.android.gms.common.moduleinstall.ModuleInstall
import com.google.android.gms.common.moduleinstall.ModuleInstallRequest
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.theburzzz.alfa2panel.ui.AnaEkran
import com.theburzzz.alfa2panel.ui.AyarEkrani
import com.theburzzz.alfa2panel.ui.Dugme
import com.theburzzz.alfa2panel.ui.Eksik
import com.theburzzz.alfa2panel.ui.EslesmeEkrani
import com.theburzzz.alfa2panel.ui.Isler
import com.theburzzz.alfa2panel.ui.Tema
import com.theburzzz.alfa2panel.ui.yazi
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private var ayarda by mutableStateOf(false)
    private var eksik by mutableStateOf(Eksik())
    private var yeni by mutableStateOf<YeniSurum?>(null)
    private var guncelleme by mutableStateOf("Yeni sürüm çıkınca burada görünür")
    private var bakildi = 0L
    private val haberci = SnackbarHostState()
    private var nabiz: Job? = null

    private val izin = registerForActivityResult(ActivityResultContracts.RequestPermission()) { verildi ->
        if (!verildi && !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)) startActivity(Bildirimler.ayarNiyeti(this))
        izinBak()
    }

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        enableEdgeToEdge(SystemBarStyle.dark(0), SystemBarStyle.dark(0))
        if (b == null) bagla(intent)
        val isler = Isler(
            komut = { k, ek -> lifecycleScope.launch { soyle(Baglanti.komut(k, *ek.map { it.key to it.value }.toTypedArray())) } },
            goster = { Baglanti.komut("goster", "hedef" to it) },
            kareOkut = ::kareOkut, esles = ::esles,
            ayril = { Baglanti.ayril(); NobetServisi.durdur(this); ayarda = false },
            ayarlar = { ayarda = true }, geri = { ayarda = false }, izinIste = ::izinIste, bildirimAyari = { startActivity(Bildirimler.ayarNiyeti(this)) }, bostaAyari = { startActivity(Bildirimler.bostaNiyeti(this)) },
            guncelle = { lifecycleScope.launch { guncelle() } },
        )
        setContent {
            Tema {
                val g by Baglanti.gorunum.collectAsStateWithLifecycle()
                Box(Modifier.fillMaxSize()) {
                    BackHandler(ayarda) { ayarda = false }
                    if (g.kod == null) EslesmeEkrani(isler)
                    else if (ayarda) AyarEkrani(g, eksik, BuildConfig.VERSION_NAME, guncelleme, isler)
                    else AnaEkran(g, eksik, yeni?.surum, isler)
                    SnackbarHost(haberci, Modifier.align(Alignment.BottomCenter).navigationBarsPadding()) { Snackbar(Modifier.padding(12.dp), containerColor = Dugme) { Text(it.visuals.message, style = yazi(16)) } }
                }
                LaunchedEffect(g.kod) { if (g.kod != null && eksik.bildirim) izinIste() }
            }
        }
    }

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        bagla(i)
    }

    private fun bagla(i: Intent?) {
        if (i?.action == Intent.ACTION_VIEW) Sifre.kodBul(i.dataString)?.let { if (it != Baglanti.gorunum.value.kod) esles(it) }
    }

    private fun esles(kod: String) {
        Baglanti.esles(kod)
        NobetServisi.baslat(this)
        if (nabiz != null) Baglanti.ekran(true)
    }

    override fun onStart() {
        super.onStart()
        izinBak()
        NobetServisi.baslat(this)
        Baglanti.baslat()
        Baglanti.ekran(true)
        nabiz = lifecycleScope.launch {
            while (true) {
                Baglanti.yokla()
                delay(10_000)
                Baglanti.izleYolla()
            }
        }
        if (System.currentTimeMillis() - bakildi > 3_600_000) lifecycleScope.launch { surumBak() }
    }

    override fun onStop() {
        nabiz?.cancel()
        nabiz = null
        Baglanti.ekran(false)
        super.onStop()
    }

    private suspend fun soyle(y: Yanit) {
        if (y.mesaj.isEmpty()) return
        haberci.currentSnackbarData?.dismiss()
        haberci.showSnackbar(y.mesaj)
    }

    private fun izinBak() {
        eksik = Eksik(!NotificationManagerCompat.from(this).areNotificationsEnabled(), !getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName), Bildirimler.bostaAcik(this))
    }

    @SuppressLint("BatteryLife")
    private fun izinIste() {
        if (eksik.bildirim) {
            if (Build.VERSION.SDK_INT >= 33) izin.launch(Manifest.permission.POST_NOTIFICATIONS) else startActivity(Bildirimler.ayarNiyeti(this))
        } else if (eksik.pil) runCatching { startActivity(Bildirimler.pilNiyeti(this)) }
    }

    private suspend fun surumBak() {
        runCatching { yeni = Guncelleme.bak() }.onSuccess {
            bakildi = System.currentTimeMillis()
            guncelleme = yeni?.let { "Yeni sürüm ${it.surum} hazır" } ?: "En son sürüm"
        }.onFailure { guncelleme = "Yeni sürüme bakılamadı" }
    }

    private suspend fun guncelle() {
        if (yeni == null) surumBak()
        val y = yeni ?: return soyle(Yanit(true, guncelleme))
        guncelleme = "İndiriliyor"
        runCatching { Guncelleme.kur(this, y) { guncelleme = "İndiriliyor, %$it" } }
            .onSuccess { guncelleme = "Kuruluyor" }
            .onFailure { guncelleme = "İndirilemedi, yeniden dene"; soyle(Yanit(false, guncelleme)) }
    }

    /** Google'ın okuyucusu; ilk kullanımda telefona inmesi gerekebilir */
    private fun kareOkut() {
        val o = GmsBarcodeScanning.getClient(this, GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build())
        ModuleInstall.getClient(this).areModulesAvailable(o).addOnSuccessListener { r ->
            if (!r.areModulesAvailable()) {
                ModuleInstall.getClient(this).installModules(ModuleInstallRequest.newBuilder().addApi(o).build())
                lifecycleScope.launch { soyle(Yanit(true, "Kare okuyucu telefona iniyor, birkaç saniye sonra yeniden bas")) }
            } else o.startScan().addOnSuccessListener { k ->
                val kod = Sifre.kodBul(k.rawValue)
                if (kod != null) esles(kod) else lifecycleScope.launch { soyle(Yanit(false, "Bu, eşleştirme karesi değil. Bilgisayardaki ikinci kareyi okut")) }
            }.addOnFailureListener { okunamadi() }
        }.addOnFailureListener { okunamadi() }
    }

    private fun okunamadi() {
        lifecycleScope.launch { soyle(Yanit(false, "Kare okuyucu açılamadı, kodu elle yazabilirsin")) }
    }
}
