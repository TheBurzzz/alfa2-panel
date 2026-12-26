package com.theburzzz.alfa2panel

import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.IOException
import java.net.InetSocketAddress
import java.net.Socket
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory

/** İhtiyacımız kadar MQTT 3.1.1: bağlan, abone ol, yayınla, oku. Tek kullanımlık; koparsa yenisi kurulur. */
class Mqtt(private val adres: String, private val kapi: Int, private val tls: Boolean = true) {
    private val soket = Socket()
    private lateinit var ag: Socket
    private lateinit var giris: DataInputStream
    private var no = 0

    /** Aktarıcıdan en son bir şey geldiği an (System.nanoTime) */
    @Volatile var sonGelen = System.nanoTime()
        private set

    fun baglan(kimlik: String, konular: List<String>, canlilik: Int = 900) {
        soket.connect(InetSocketAddress(adres, kapi), 10_000)
        soket.tcpNoDelay = true
        ag = if (!tls) soket else (SSLSocketFactory.getDefault() as SSLSocketFactory).createSocket(soket, adres, kapi, true).also {
            (it as SSLSocket).sslParameters = it.sslParameters.apply { endpointIdentificationAlgorithm = "HTTPS" }
        }
        ag.soTimeout = 10_000
        giris = DataInputStream(BufferedInputStream(ag.getInputStream(), 16384))
        yaz(0x10, govde { metin("MQTT"); write(4); write(2); kisa(canlilik); metin(kimlik) })
        val (tur, g) = oku()
        if (tur shr 4 != 2 || g[1].toInt() != 0) throw IOException("aktarıcı kabul etmedi")
        yaz(0x82, govde { kisa(++no); konular.forEach { metin(it); write(1) } })
        if (oku { it shr 4 == 9 }.second.drop(2).any { it.toInt() and 0x80 != 0 }) throw IOException("abonelik kabul edilmedi")
        ag.soTimeout = 0
    }

    private val erken = ArrayDeque<Pair<Int, ByteArray>>()

    /** Kopana kadar okur: (konu, veri, saklanmış mı) */
    fun dongu(geldi: (String, ByteArray, Boolean) -> Unit) {
        while (true) {
            val (tur, g) = erken.removeFirstOrNull() ?: oku()
            if (tur shr 4 != 3) continue
            val u = (g[0].toInt() and 255 shl 8) or (g[1].toInt() and 255)
            var i = 2 + u
            if (tur and 6 != 0) {
                yaz(0x40, g.copyOfRange(i, i + 2))
                i += 2
            }
            geldi(String(g, 2, u), g.copyOfRange(i, g.size), tur and 1 != 0)
        }
    }

    fun yayinla(konu: String, veri: ByteArray) =
        yaz(0x32, govde { metin(konu); kisa(synchronized(this@Mqtt) { no = no % 65000 + 1; no }); write(veri) })

    fun yokla() = yaz(0xC0, ByteArray(0))

    fun kapat() {
        runCatching { soket.close() }
    }

    private fun oku(istenen: (Int) -> Boolean = { true }): Pair<Int, ByteArray> {
        while (true) {
            val tur = giris.readUnsignedByte()
            var n = 0
            var kay = 0
            do {
                val b = giris.readUnsignedByte()
                n = n or ((b and 127) shl kay)
                kay += 7
            } while (b > 127 && kay < 28)
            if (n > 4_000_000) throw IOException("çok büyük mesaj")
            val g = ByteArray(n).also { giris.readFully(it) }
            sonGelen = System.nanoTime()
            if (istenen(tur)) return tur to g
            erken.add(tur to g)
        }
    }

    private fun yaz(tur: Int, g: ByteArray) {
        val o = ByteArrayOutputStream(g.size + 5)
        o.write(tur)
        var n = g.size
        do {
            o.write(n % 128 or if (n > 127) 128 else 0)
            n /= 128
        } while (n > 0)
        o.write(g)
        synchronized(soket) { ag.getOutputStream().run { write(o.toByteArray()); flush() } }
    }

    private fun govde(b: ByteArrayOutputStream.() -> Unit) = ByteArrayOutputStream().apply(b).toByteArray()
    private fun ByteArrayOutputStream.kisa(n: Int) { write(n shr 8); write(n and 255) }
    private fun ByteArrayOutputStream.metin(m: String) = m.toByteArray().let { kisa(it.size); write(it) }
}
