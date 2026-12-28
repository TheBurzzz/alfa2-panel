package com.theburzzz.alfa2panel

import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Bilgisayardan gelen durumun ekrana hazır hâli. Zamanlar bilgisayarın saatiyle, saniye cinsinden. */
data class Durum(
    val an: Double, val oturum: String, val surum: String, val yeniSurum: String, val ara: Int,
    val durak: Boolean, val kilitli: Boolean, val baslik: String, val alt: String, val renk: String,
    val pencere: String, val kotaBitis: Double, val vapid: String, val itme: Boolean, val calisan: Int, val ekranlar: List<Monitor>, val hesaplar: List<Hesap>, val olaylar: List<OlaySatiri>, val ayarlar: List<Ayar>,
) {
    /** İzlenecek bir şey yok: oyunlar kapalı ya da açık olanların günlük süresi dolmuş */
    val bosta get() = calisan == 0 && hesaplar.all { !it.aciliyor && (!it.acik || it.durum == "sure_doldu") }
    val kalpAcik get() = ayarlar.firstOrNull { it.ad == "kalp" }?.deger != false
}

data class Hesap(
    val ad: String, val gorunen: String, val hedef: String, val acik: Boolean, val durum: String, val yazi: String, val renk: String,
    val sorun: Boolean, val sessiz: Boolean, val aciliyor: Boolean, val durumAn: Double, val bakildi: Double,
    val kalan: Int?, val yem: Int?, val yemBitis: Double?, val tutulan: Int?, val atis: Int?,
) {
    val calisiyor get() = durum == "calisiyor"

    /** Çalışan botun süresi akmaya devam eder */
    fun kalanSimdi(pcAn: Double) = kalan?.let { if (calisiyor) (it - (pcAn - bakildi).coerceAtLeast(0.0)).toInt().coerceAtLeast(0) else it }
    val sureBitis get() = kalan?.takeIf { calisiyor && it > 0 }?.let { bakildi + it }
    val yemYetmez get() = yemBitis != null && sureBitis != null && yemBitis < sureBitis!!
}

/** Bilgisayara bağlı ekran; kara: siyaha boyanmış */
data class Monitor(val no: String, val ad: String, val kara: Boolean)
data class OlaySatiri(val metin: String, val renk: String, val an: Double)
data class Ayar(val ad: String, val metin: String, val aciklama: String, val secenek: List<Pair<String, Int>>?, val deger: Any?)
data class Haber(val no: Long, val tur: String, val baslik: String, val metin: String, val onem: Int, val foto: Boolean, val hedef: List<String>, val cesit: String = "")

private fun <T> JSONArray?.liste(f: (JSONArray, Int) -> T): List<T> = if (this == null) emptyList() else (0 until length()).map { f(this, it) }
private fun JSONObject.sayi(ad: String): Double? = if (isNull(ad)) null else optDouble(ad).takeIf { !it.isNaN() }

/** Canlı mesajda olmayan alanları (olay listesi, ayar listesi) son tam mesajdan tamamla */
fun birlestir(eski: JSONObject?, yeni: JSONObject): JSONObject {
    if (eski == null) return yeni
    for (k in listOf("olaylar", "ayar_listesi", "haberler", "vapid", "itme")) if (!yeni.has(k) && eski.has(k)) yeni.put(k, eski.get(k))
    return yeni
}

fun durumOku(j: JSONObject): Durum {
    val deger = j.optJSONObject("ayar") ?: JSONObject()
    val olay = { a: JSONArray, i: Int -> a.getJSONArray(i).let { OlaySatiri(it.getString(0), it.getString(1), it.getDouble(2)) } }
    return Durum(
        j.optDouble("an", 0.0), j.optString("oturum"), j.optString("surum"), j.optString("yeni_surum"), j.optInt("ara", 480),
        j.optBoolean("durak"), j.optBoolean("kilitli"), j.optString("baslik"), j.optString("alt"), j.optString("renk"),
        j.optString("pencere"), j.optDouble("kota_bitis", 0.0), j.optString("vapid"), j.optBoolean("itme"), j.optInt("calisan"),
        j.optJSONArray("ekranlar").liste { a, i -> a.getJSONObject(i).let { Monitor(it.getString("no"), it.optString("ad"), it.optBoolean("kara")) } },
        j.optJSONArray("hesaplar").liste { a, i ->
            val h = a.getJSONObject(i)
            Hesap(
                h.getString("ad"), h.optString("gorunen", h.getString("ad")), h.optString("hedef"), h.optBoolean("acik"), h.optString("durum"),
                h.optString("yazi"), h.optString("renk"), h.optBoolean("sorun"), h.optBoolean("sessiz"), h.optBoolean("aciliyor"),
                h.sayi("durum_an") ?: 0.0, h.sayi("bakildi") ?: 0.0, h.sayi("kalan")?.toInt(), h.sayi("yem")?.toInt(), h.sayi("yem_bitis"),
                h.sayi("tutulan")?.toInt(), h.sayi("atis")?.toInt(),
            )
        },
        (j.optJSONArray("olaylar").liste(olay) + j.optJSONArray("son_olaylar").liste(olay)).distinctBy { it.an to it.metin }.sortedByDescending { it.an },
        j.optJSONArray("ayar_listesi").liste { a, i ->
            val s = a.getJSONObject(i)
            Ayar(
                s.getString("ad"), s.getString("metin"), s.optString("aciklama"),
                s.optJSONArray("secenek")?.liste { b, n -> b.getJSONArray(n).let { it.getString(0) to it.getInt(1) } }, deger.opt(s.getString("ad")),
            )
        },
    )
}

fun haberleriOku(j: JSONObject): List<Haber> = j.optJSONArray("haberler").liste { a, i ->
    val h = a.getJSONObject(i)
    Haber(h.getLong("no"), h.optString("tur"), h.optString("baslik"), h.optString("metin"), h.optInt("onem", 3), h.optBoolean("foto"), h.optJSONArray("hedef").liste { b, n -> b.getString(n) }, h.optString("cesit"))
}

private val TR = Locale("tr", "TR")
fun saat(an: Double): String = SimpleDateFormat("HH:mm", TR).format(Date((an * 1000).toLong()))
/** Son 18 saat için saat, daha eskisi için gün */
fun gunSaat(an: Double): String =
    if (System.currentTimeMillis() / 1000.0 - an < 18 * 3600) saat(an) else SimpleDateFormat("dd.MM", TR).format(Date((an * 1000).toLong()))
fun sureYaz(sn: Int): String = (sn / 60).let { d -> if (d >= 60) "${d / 60} sa ${d % 60} dk" else if (d > 0) "$d dk" else "$sn sn" }
fun binlik(n: Int): String = String.format(TR, "%,d", n)
