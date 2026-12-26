package com.theburzzz.alfa2panel

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.util.Base64

@RunWith(RobolectricTestRunner::class)
@Config(application = android.app.Application::class, sdk = [34])
class SifreTest {
    private val s = Sifre("ABCDEFGHIJKLMNOPQRSTUVWXYE")

    @Test fun bilgisayarla_ayni() {
        assertEquals(PYTHON_KONU, s.konu)
        val (j, ham) = s.ac("d", Base64.getDecoder().decode(PYTHON_MESAJ))!!
        assertEquals("Şamandıra ığ", j.getString("a"))
        assertArrayEquals(byteArrayOf(1, 2, 3), ham)
    }

    @Test fun gidis_donus_ve_yanlis_kanal() {
        val m = s.kapat("k", JSONObject().put("k", "ac"))
        assertEquals("ac", s.ac("k", m)!!.first.getString("k"))
        assertNull(s.ac("d", m))
        assertNull(Sifre("BBCDEFGHIJKLMNOPQRSTUVWXYE").ac("k", m))
        assertNull(s.ac("k", ByteArray(5)))
    }

    @Test fun kod_bulma() {
        val k = "ABCDEFGHIJKLMNOPQRSTUVWXYE"
        for (m in listOf(k, "alfa2panel://bagla/$k", "abcde fghij klmno pqrst uvwxy e\n")) assertEquals(k, Sifre.kodBul(m))
        for (m in listOf(null, "", "https://github.com/x", k + "A", "alfa2panel://bagla/ABC")) assertNull(Sifre.kodBul(m))
    }
}

private const val PYTHON_KONU = "a2qkcumia6lppf2ygbeysrx3xtra"
private const val PYTHON_MESAJ = "RbLNoIQ96HMtILbywjwSyrGcPGmcv01HzMhdLM940hLrw5pRsfffwdUhXayhuBXEcBQJIilFobaao9ZFPilBu3oL2No="
