"""Panel-telefon bağlantısının testleri: gerçek paho istemcisi, yerel aktarıcı"""
import os
import sys
import threading
import time
import unittest

import paho.mqtt.client as mqtt

BURA = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(BURA, "..", "src"), BURA]
import kopru  # noqa: E402
from aktarici import Aktarici  # noqa: E402

KOD = "ABCDEFGHIJKLMNOPQRSTUVWXYE"


class Telefon:
    """Telefon uygulamasının yaptığını yapan küçük istemci"""

    def __init__(self, kapi, kod=KOD):
        self.s, self.gelen, self.no = kopru.Sifre(kod), [], 0
        self.c = c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        c.on_connect = lambda *a: [c.subscribe(f"{self.s.konu}/{k}", 1) for k in "dcvy"]
        c.on_message = lambda c, u, m: self.gelen.append((m.topic[-1], *self.s.ac(m.topic[-1], m.payload), m.retain))
        c.connect("127.0.0.1", kapi)
        c.loop_start()

    def yolla(self, k, **a):
        self.no += 1
        v = {"id": f"t{self.no}", "k": k, "an": time.time(), "oturum": self.oturum(), "telefon": "Deneme", **a}
        self.c.publish(f"{self.s.konu}/k", self.s.kapat("k", v), 1)
        return v["id"]

    def oturum(self):
        return next((n.get("oturum") for _, n, *_ in reversed(self.gelen) if n.get("oturum")), "")

    def bekle(self, kosul, sn=6):
        son = time.time() + sn
        while time.time() < son:
            for g in list(self.gelen):
                if kosul(g):
                    return g
            time.sleep(.03)
        raise AssertionError(f"gelmedi; gelenler: {[(g[0], g[1].get('tur')) for g in self.gelen]}")

    def yanit(self, kim):
        return self.bekle(lambda g: g[1].get("tur") == "yanit" and g[1]["id"] == kim)


class Bag(unittest.TestCase):
    def setUp(self):
        self.ak = [Aktarici(saklasin=n == 0) for n in range(2)]
        self.islenen = []
        self.k = self.ac()

    def ac(self):
        k = kopru.Kopru(KOD, self.islet, sunucular=[("127.0.0.1", a.kapi) for a in self.ak], tls=False)
        k.durum_ver({"baslik": "4 bot da çalışıyor", "calisan": 4}, 1)
        k.start()
        return k

    def islet(self, k):
        self.islenen.append(k["k"])
        if k["k"] == "patla":
            raise RuntimeError
        return (True, "tamam", b"resim") if k["k"] == "goster" else (True, "tamam")

    def tearDown(self):
        self.k.kapat()
        [a.shutdown() for a in self.ak]

    def test_durum_iki_yoldan_da_gelir(self):
        for a in self.ak:                       # ikincisi mesaj saklamaz, "merhaba" ile istenir
            t = Telefon(a.kapi)
            time.sleep(.5)
            t.yolla("merhaba")
            d = t.bekle(lambda g: g[0] == "d" and not g[3])[1]
            self.assertEqual((d["baslik"], d["calisan"], d["ara"]), ("4 bot da çalışıyor", 4, 240))
        time.sleep(.2)
        self.assertEqual(self.k.telefon, "Deneme")

    def test_komut_bir_kez_islenir(self):
        t = Telefon(self.ak[0].kapi)
        t.bekle(lambda g: g[0] == "d")
        kim = t.yolla("goster")
        g = t.yanit(kim)
        self.assertEqual((g[1]["ok"], g[2]), (True, b"resim"))
        t.yolla("goster", id=kim)
        self.assertTrue(t.yanit(t.yolla("ac"))[1]["ok"])
        self.assertFalse(t.yanit(t.yolla("patla"))[1]["ok"])
        self.assertEqual(self.islenen, ["goster", "ac", "patla"])

    def test_eski_ve_yabanci_komut_islenmez(self):
        t = Telefon(self.ak[0].kapi)
        t.bekle(lambda g: g[0] == "d")
        self.assertFalse(t.yanit(t.yolla("kapat", an=time.time() - 300))[1]["ok"])
        self.assertFalse(t.yanit(t.yolla("kapat", oturum="eski"))[1]["ok"])
        y = kopru.Sifre(kopru.kod_uret())
        t.c.publish(f"{t.s.konu}/k", y.kapat("k", {"id": "x", "k": "kapat", "an": time.time(), "oturum": t.oturum()}), 1)
        t.c.publish(f"{t.s.konu}/k", t.s.kapat("d", {"id": "y", "k": "kapat", "an": time.time(), "oturum": t.oturum()}), 1)
        t.c.publish(f"{t.s.konu}/k", b"\0" * 50, 1)
        t.yanit(t.yolla("son"))
        self.assertEqual(self.islenen, ["son"])

    def test_haber_ve_fotograf(self):
        t = Telefon(self.ak[1].kapi)
        time.sleep(.5)
        no = self.k.haber("alarm", "Alfa 1 durdu", "Saat 02:00", 4, b"jpeg", ["Alfa 1"])
        d = t.bekle(lambda g: g[0] == "d" and any(h["no"] == no for h in g[1]["haberler"]))
        self.assertEqual(d[1]["haberler"][-1]["hedef"], ["Alfa 1"])
        self.assertEqual(t.bekle(lambda g: g[1].get("tur") == "foto")[2], b"jpeg")
        self.assertEqual(t.yanit(t.yolla("haberfoto", no=no))[2], b"jpeg")
        t.yolla("aldim", no=no)
        time.sleep(.6)
        self.assertEqual(self.k.onaylanan, no)

    def test_canli_yalniz_izlenirken(self):
        t, dur = Telefon(self.ak[0].kapi), threading.Event()
        t.bekle(lambda g: g[0] == "d")

        def akit():
            n = 0
            while not dur.wait(.2):
                n += 1
                self.k.durum_ver({"n": n, "calisan": 4}, 1)
        threading.Thread(target=akit, daemon=True).start()
        time.sleep(2)
        self.assertFalse([g for g in t.gelen if g[0] == "c"])
        t.yolla("izle")
        time.sleep(4.5)
        n = len([g for g in t.gelen if g[0] == "c"])
        self.assertIn(n, (2, 3))
        t.yolla("birak")
        time.sleep(.5)
        n = len([g for g in t.gelen if g[0] == "c"])
        time.sleep(2)
        dur.set()
        self.assertEqual(len([g for g in t.gelen if g[0] == "c"]), n)

    def test_kopma_ve_kapanma(self):
        t = Telefon(self.ak[0].kapi)
        t.bekle(lambda g: g[0] == "v" and g[1]["tur"] == "burada")
        with self.ak[0].kilit:
            pc = [b for b in self.ak[0].baglanan if t.s.konu + "/k" in b.abone]
            pc[0].request.shutdown(2)
        t.bekle(lambda g: g[0] == "v" and g[1]["tur"] == "koptu")
        t.gelen.clear()
        t.bekle(lambda g: g[0] == "v" and g[1]["tur"] == "burada", 10)
        self.k.kapat("guncelleniyor")
        t.bekle(lambda g: g[0] == "v" and g[1]["tur"] == "guncelleniyor")
        time.sleep(.5)
        self.assertNotIn("koptu", [g[1].get("tur") for g in t.gelen])

    def test_uyandirma(self):
        """Dinlenen telefon bot başlayınca ve haber çıkınca uyandırılır, bağlıyken ve boştayken uyandırılmaz"""
        self.k.kapat()
        itilen, kayit = [], []
        i = kopru.Itici(kopru.Itici.uret())
        i.it = lambda adres, veri: itilen.append(kopru.Sifre(KOD).ac("i", veri)[0]["tur"]) or 201
        bos = {"calisan": 0, "hesaplar": [{"acik": False, "durum": "yok"}, {"acik": True, "durum": "sure_doldu"}]}
        self.k = k = kopru.Kopru(KOD, self.islet, sunucular=[("127.0.0.1", self.ak[0].kapi)], tls=False, itici=i, itme_kaydet=kayit.append)
        k.itme_sonra = 0
        k.durum_ver(bos, 1)
        k.start()
        t = Telefon(self.ak[0].kapi)
        d = t.bekle(lambda g: g[0] == "d" and g[1].get("vapid"))[1]
        self.assertEqual((d["vapid"], d["itme"]), (i.acik, False))
        self.assertFalse(t.yanit(t.yolla("itme", adres="https://kotu.example/fcm/send/x"))[1]["ok"])
        adres = "https://fcm.googleapis.com/fcm/send/abc:APA91_x-y"
        self.assertTrue(t.yanit(t.yolla("itme", adres=adres))[1]["ok"])
        self.assertEqual(kayit, [])                 # deneme dürtmesi ulaşmadan güvenilmez
        t.bekle(lambda g: itilen == ["dene"])
        self.assertTrue(t.yanit(t.yolla("itme_tamam"))[1]["ok"])
        self.assertEqual(kayit, [adres])
        itilen.clear()
        k.durum_ver({**bos, "calisan": 1}, 2)
        time.sleep(1)
        self.assertEqual(itilen, [])                # bağlı: uyandırmaya gerek yok
        k.durum_ver(bos, 3)
        t.yanit(t.yolla("dinlen"))
        time.sleep(1)
        self.assertEqual(itilen, [])                # boşta: rahatsız etme
        k.durum_ver({**bos, "calisan": 1}, 4)
        time.sleep(1)
        self.assertEqual(itilen, ["uyan"])          # bir kez; sıradaki 20 sn sonra
        t.yolla("merhaba")
        k.durum_ver(bos, 5)
        time.sleep(.6)
        t.yanit(t.yolla("dinlen"))
        k.haber("alarm", "x", "y", 4)
        time.sleep(1)
        self.assertEqual(itilen, ["uyan", "uyan"])

    def test_kod_yenilenince_eski_telefon_yetkisiz(self):
        t = Telefon(self.ak[0].kapi)
        t.bekle(lambda g: g[0] == "d")
        yeni = kopru.kod_uret()
        self.k.kod_degis(yeni)
        t.yolla("kapat")
        time.sleep(1)
        self.assertEqual(self.islenen, [])
        self.assertFalse([k for k in self.ak[0].saklanan if k.startswith(t.s.konu)])
        y = Telefon(self.ak[0].kapi, yeni)
        y.bekle(lambda g: g[0] == "d")
        self.assertTrue(y.yanit(y.yolla("ac"))[1]["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
