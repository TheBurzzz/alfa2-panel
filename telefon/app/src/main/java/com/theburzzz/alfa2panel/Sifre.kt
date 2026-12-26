package com.theburzzz.alfa2panel

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.security.SecureRandom
import java.util.zip.Deflater
import java.util.zip.Inflater
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** Bilgisayardaki kopru.py içindeki Sifre sınıfının aynısı; ikisi birlikte değişmeli. */
class Sifre(kod: String) {
    private val anahtar: SecretKeySpec
    val konu: String

    init {
        val gizli = coz32(kod)
        konu = "a2" + kodla32(turet(gizli, "konu")).take(26).lowercase()
        anahtar = SecretKeySpec(turet(gizli, "sifre"), "AES")
    }

    fun kapat(kanal: String, nesne: JSONObject, ham: ByteArray = ByteArray(0)): ByteArray {
        val j = sikistir(nesne.toString().toByteArray())
        val n = ByteArray(12).also { rastgele.nextBytes(it) }
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, anahtar, GCMParameterSpec(128, n))
        c.updateAAD("1$kanal".toByteArray())
        return n + c.doFinal(ByteBuffer.allocate(4 + j.size + ham.size).putInt(j.size).put(j).put(ham).array())
    }

    /** (nesne, ham) ya da mesaj bozuksa null */
    fun ac(kanal: String, veri: ByteArray): Pair<JSONObject, ByteArray>? = runCatching {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.DECRYPT_MODE, anahtar, GCMParameterSpec(128, veri, 0, 12))
        c.updateAAD("1$kanal".toByteArray())
        val a = c.doFinal(veri, 12, veri.size - 12)
        val u = ByteBuffer.wrap(a).int
        JSONObject(String(genislet(a, 4, u))) to a.copyOfRange(4 + u, a.size)
    }.getOrNull()

    companion object {
        private const val HARF = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
        private val rastgele = SecureRandom()

        /** Kareden, bağlantıdan ya da elle yazılandan kodu çıkar */
        fun kodBul(metin: String?): String? {
            val k = metin.orEmpty().substringAfterLast('/').filter { !it.isWhitespace() && it != '-' }
                .uppercase(java.util.Locale.ROOT).replace('İ', 'I').replace('0', 'O').replace('1', 'I')
            return k.takeIf { it.length == 26 && it.all { h -> h in HARF } }
        }

        private fun turet(gizli: ByteArray, ad: String): ByteArray =
            Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(gizli, "HmacSHA256")) }.doFinal(ad.toByteArray())

        private fun coz32(m: String): ByteArray {
            val o = ByteArrayOutputStream()
            var b = 0
            var n = 0
            for (h in m) {
                b = (b shl 5) or HARF.indexOf(h)
                n += 5
                if (n >= 8) {
                    n -= 8
                    o.write(b shr n)
                    b = b and ((1 shl n) - 1)
                }
            }
            return o.toByteArray()
        }

        private fun kodla32(v: ByteArray): String = buildString {
            var b = 0
            var n = 0
            for (x in v) {
                b = (b shl 8) or (x.toInt() and 255)
                n += 8
                while (n >= 5) {
                    n -= 5
                    append(HARF[b shr n])
                    b = b and ((1 shl n) - 1)
                }
            }
            if (n > 0) append(HARF[(b shl (5 - n)) and 31])
        }

        private fun sikistir(v: ByteArray): ByteArray {
            val d = Deflater(6).apply { setInput(v); finish() }
            val o = ByteArrayOutputStream()
            val t = ByteArray(4096)
            while (!d.finished()) o.write(t, 0, d.deflate(t))
            d.end()
            return o.toByteArray()
        }

        private fun genislet(v: ByteArray, bas: Int, boy: Int): ByteArray {
            val i = Inflater().apply { setInput(v, bas, boy) }
            val o = ByteArrayOutputStream()
            val t = ByteArray(8192)
            while (!i.finished() && o.size() < 400_000) {
                val n = i.inflate(t)
                if (n == 0) break
                o.write(t, 0, n)
            }
            i.end()
            return o.toByteArray()
        }
    }
}
