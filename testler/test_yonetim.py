"""Telefondan yönetim: panelin telefona verdiği durum, komutlar, tek pencere açma, bot durdurma"""
import json
import os
import queue
import sys
import threading
import time
import unittest
from unittest import mock

BURA = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(BURA, "..", "src"), BURA]
import balik_botu_nobeti as p  # noqa: E402
from test_panel import SahteOyun, duzen_yap  # noqa: E402


def panel(an=None, **ek):
    """Pencere açmadan Arayuz"""
    an = an or time.time()
    a = object.__new__(p.Arayuz)
    a.ayar = p.Ayar({**json.loads(json.dumps(p.VARSAYILAN)), "adlar": {"Alfa 2": "Yedek"}, "sessiz": ["Alfa 3"]})
    a.ayar.kaydet = lambda: None
    a.gelen, a.telefon, a.ekran = queue.Queue(), mock.MagicMock(), mock.MagicMock()
    a.ekran.kilitli.return_value = False
    a.duzen, a.nobetci = mock.MagicMock(), mock.MagicMock()
    a.duzen.HEDEF, a.duzen.acik, a.duzen.isler = p.Duzen.HEDEF, set(p.Duzen.HEDEF), queue.Queue()
    a.nobetci.hedef = {x: x for x in p.Duzen.HEDEF}
    z = lambda ad, durum="calisiyor", kalan=19000, yem=2964, once=600, calisti=True, bitis=30000: {
        "ad": ad, "durum": durum, "durum_an": an - once, "kalan": kalan, "yem": yem, "atis": 412, "tutulan": 163, "yazi": "",
        "yem_bitis": an + bitis if durum == "calisiyor" else None, "calisti": calisti, "bakildi": an - 1}
    a.ozetler = [z("Alfa 1", kalan=19283), z("Alfa 2", yem=3087), z("Alfa 3", kalan=19218, yem=512, bitis=9000), z("Firefox", kalan=18512)]
    a.durak, a.adim, a.yeni_surum, a.duzen_su = False, {}, "", "Açık: 4/4"
    a.baslik_su = ("4 bot da çalışıyor", "Son bakış az önce.", "yazi")
    a.gecmis = [[m, r, an - t] for m, r, t in (
        ("Bütün oyun pencereleri kapatıldı", "iyi", 420), ("Pencereler açılıyor, açıldıkça yerine konacak", "yazi", 416), ("Yerleştirildi: Firefox, Alfa 1, Alfa 2 ve Alfa 3", "iyi", 391),
        ("Firefox botu çalışıyor", "iyi", 365), ("Alfa 1 botu çalışıyor", "iyi", 354), ("Alfa 2 botu çalışıyor", "iyi", 336), ("Alfa 3: 512 yem kaldı", "uyari", 20))]
    a._doldur = lambda: None
    a.karartma = mock.MagicMock()
    a.karartma.durum.return_value = [("m1", "Yan ekran", False), ("m2", "Odyssey G8", True)]
    a.__dict__.update(ek)
    return a


def telefona_giden(a):
    p.Arayuz._telefona(a)
    d, imza = a.telefon.durum_ver.call_args[0]
    json.dumps(imza)
    liste = [{"ad": ad, "metin": m, "aciklama": c, "secenek": [list(s) for s in sec] if sec else None} for ad, m, c, sec in p.AYARLAR]
    return json.loads(json.dumps({**d, "tur": "durum", "an": time.time(), "oturum": "o1", "ara": 240, "haberler": [], "ayar_listesi": liste, "olaylar": a.gecmis}))


class Durum(unittest.TestCase):
    def test_calisan(self):
        d = telefona_giden(panel())
        self.assertEqual([h["hedef"] for h in d["hesaplar"]], list(p.Duzen.HEDEF))
        self.assertEqual((d["calisan"], d["hesaplar"][2]["gorunen"], d["hesaplar"][3]["sessiz"], d["hesaplar"][0]["kalan"]), (4, "Yedek", True, 18512))
        self.assertEqual(set(d["ayar"]), {a["ad"] for a in d["ayar_listesi"]})

    def test_kapali_ve_acilan(self):
        a = panel(ozetler=[], adim={"Alfa 1": ("Giriş ekranında", time.time())})
        a.duzen.acik = {"Alfa 1"}
        h = telefona_giden(a)["hesaplar"]
        self.assertEqual([(x["acik"], x["yazi"]) for x in h], [(False, "Kapalı"), (True, "Giriş ekranında"), (False, "Kapalı"), (False, "Kapalı")])


class Komut(unittest.TestCase):
    def ver(self, a, k, **ek):
        s = p.Arayuz._komut(a, {"k": k, **ek})
        while not a.gelen.empty():
            a.gelen.get()[1]()
        return s

    def test_pencere_isleri(self):
        a = panel()
        for k, ek, beklenen in (("ac", {}, "ac"), ("kapat", {}, "kapat"), ("ac", {"hedef": "Alfa 1"}, ("ac", "Alfa 1", None)), ("kapat", {"hedef": "Firefox"}, ("kapat", "Firefox", None)),
                                ("yenile", {"hedef": "Alfa 2"}, ("yenile", "Alfa 2", None)), ("baslat", {"hedef": "Alfa 2"}, ("ac", "Alfa 2", 4)), ("durdur", {"hedef": "Alfa 3"}, ("durdur", "Alfa 3", None)), ("yerlestir", {}, "yerlestir"), ("pckapat", {}, "pckapat")):
            ok, mesaj = self.ver(a, k, **ek)
            self.assertTrue(ok and mesaj, k)
            self.assertEqual(a.duzen.isler.get_nowait(), beklenen)
        self.assertFalse(self.ver(a, "kapat", hedef="Başka")[0])
        a.ekran.kilitli.return_value = True
        self.assertIn("kilitli", self.ver(a, "ac")[1])
        self.assertTrue(a.duzen.isler.empty())
        self.assertFalse(self.ver(a, "bilinmeyen")[0])

    def test_ayar(self):
        a = panel()
        self.assertTrue(self.ver(a, "ayar", ad="yem_esik", deger=600)[0])
        self.assertTrue(self.ver(a, "ayar", ad="foto", deger=False)[0])
        self.assertEqual((a.ayar["yem_esik"], a.ayar["foto"]), (600, False))
        for ad, v in (("yem_esik", 123), ("foto", 1), ("kod", "X"), ("oto_adim", "4")):
            self.assertFalse(self.ver(a, "ayar", ad=ad, deger=v)[0], ad)
        self.ver(a, "isim", hesap="Alfa 1", deger="  Ana  ")
        self.assertEqual(a.ayar["adlar"]["Alfa 1"], "Ana")


    def test_siyah_ekran(self):
        a = panel()
        self.assertEqual(telefona_giden(a)["ekranlar"], [{"no": "m1", "ad": "Yan ekran", "kara": False}, {"no": "m2", "ad": "Odyssey G8", "kara": True}])
        self.assertTrue(p.Arayuz._komut(a, {"k": "kara", "ekran": "m1", "deger": True})[0])
        a.karartma.ayarla.assert_called_with("m1", True)
        self.assertTrue(p.Arayuz._komut(a, {"k": "kara", "ekran": "hepsi", "deger": False})[0])
        a.karartma.ayarla.assert_called_with("hepsi", False)
        self.assertFalse(p.Arayuz._komut(a, {"k": "kara", "ekran": "yok", "deger": True})[0])
        a.karartma.ayarla.return_value = lambda: False           # kararmadıysa telefona "oldu" denmez
        self.assertEqual(p.Arayuz._komut(a, {"k": "kara", "ekran": "hepsi", "deger": True}), (False, "Bütün ekranlar kararmadı, yeniden dene"))

    def test_dortlu_ayari_hemen_uygulanir(self):
        a = panel()
        p.Arayuz._komut(a, {"k": "ayar", "ad": "dortlu", "deger": False})
        while not a.gelen.empty():
            a.gelen.get()[1]()
        self.assertEqual(a.duzen.isler.get_nowait(), "yerlestir")


class Toparla(unittest.TestCase):
    """Gece oyun düşerse panel kendisi geri getirir; kullanıcının kapattığına dokunmaz"""

    def kur(self, durum="panelsiz", bos=float("inf"), onde=False):
        n = object.__new__(p.Nobetci)
        n.ayar, n.cikti, n.hedef, n.toparla = p.Ayar(json.loads(json.dumps(p.VARSAYILAN))), queue.Queue(), {"Alfa 1": "Alfa 1"}, {}
        n.acik, n.duzen = threading.Event(), mock.MagicMock()
        n.acik.set()
        n.duzen.isler, n.duzen.acik, n.duzen.sefer.suren, n.duzen.kisa = queue.Queue(), {"Alfa 1"}, set(), set()
        n.duzen.kullanici_sn.side_effect = lambda: bos
        n.duzen.onde.return_value = onde
        t = p.BotTakip("Alfa 1", n.ayar, 0, 0)
        t.calisti, t.durum, t.durum_an = True, durum, 1000
        n.takip = {"Alfa 1": t}
        return n, t

    def isler(self, n):
        r = []
        while not n.duzen.isler.empty():
            r.append(n.duzen.isler.get()[:2])
        return r

    def test_once_yerinde_sonra_yenileyerek(self):
        n, t = self.kur()
        self.assertEqual(n._toparla(1090), [])
        self.assertEqual(self.isler(n), [("ac", "Alfa 1")])
        self.assertTrue(t.tut)
        self.assertEqual(t._haberler(1090), [])
        n._toparla(1092)
        self.assertEqual(self.isler(n), [])                      # sonucu bekliyor
        n._toparla(1110)
        self.assertEqual(self.isler(n), [("yenile", "Alfa 1")])
        t.durum = "calisiyor"
        n._toparla(1200)
        self.assertFalse(n.toparla)
        self.assertIn("geri getirildi", [n.cikti.get()[1] for _ in range(2)][1])

    def test_on_dakikada_olmazsa_haber(self):
        n, t = self.kur()
        n._toparla(1090)
        n._toparla(1000 + p.Nobetci.HABER + 5)
        self.assertFalse(t.tut)
        self.assertEqual([o.tur for o in t._haberler(1610)], ["alarm"])
        self.assertTrue(n.toparla)                               # haber verdi ama denemeyi bırakmadı
        n, t = self.kur()
        n._toparla(1090)
        n.takip = {}                                             # pencere hiç açılamadı
        self.assertEqual([o.tur for o in n._toparla(1000 + p.Nobetci.HABER + 5)], ["alarm"])
        self.assertEqual(n._toparla(1000 + p.Nobetci.HABER + 9), [])

    def test_donan_sayfa_yenilenir(self):
        n, _ = self.kur("dondu")
        n._toparla(1090)
        self.assertEqual(self.isler(n), [("yenile", "Alfa 1")])

    def test_kullanici_yaptiysa_dokunma(self):
        for durum, bos, onde in (("kapandi", 5, False), ("durdu", 20, False), ("panelsiz", 3, True)):
            n, t = self.kur(durum, bos, onde)
            n._toparla(1090)
            self.assertFalse(n.toparla, durum)
            self.assertEqual([o.tur for o in t._haberler(1091)], ["alarm"])
        n, t = self.kur()
        t.calisti = False
        n._toparla(1090)
        self.assertFalse(n.toparla)

    def test_kapatinca_ve_kapali_ayarda_birak(self):
        n, t = self.kur()
        n._toparla(1090)
        n.birak()
        self.assertFalse(n.toparla)
        n, t = self.kur()
        n.ayar["toparla"] = False
        n._toparla(1090)
        self.assertFalse(n.toparla or t.tut)

    def test_duran_botta_pencere_yenilenmez(self):
        n, _ = self.kur("durdu")
        for an in range(1100, 1400, 5):
            n._toparla(an)
        self.assertEqual(self.isler(n)[:2], [("ac", "Alfa 1")] * 2)


class Yonetim(unittest.TestCase):
    def duzen(self, **ek):
        d = duzen_yap(dolphin_oto=True)
        d.isler, d.acik, d.ekran, d.kapatilan = queue.Queue(), set(), mock.MagicMock(), set()
        d.ekran.gorunen.return_value = 1
        d.durduruluyor = mock.Mock()
        d.__dict__.update(ek)
        return d

    def test_bot_durdurma(self):
        for bot in (True, False):
            d = self.duzen()
            o = SahteOyun(d, bot=bot)
            o.hal = {i: ("panel", 0) for i in o.hal}
            p.Duzen._durdur(d, "Alfa 1")
            o.bitti.set()
            self.assertFalse(o.bot[2])
            self.assertEqual(dict(o.tik), {(2, "basla"): 1} if bot else {})
            self.assertEqual(d.durduruluyor.call_args_list, [mock.call("Alfa 1", False), mock.call("Alfa 1", True)] if bot else [])

    def test_tek_pencere_yenileme(self):
        """Yalnız istenen pencere kapanır, açılır, girişi yapılır; öbürlerine dokunulmaz"""
        d = self.duzen()
        o = SahteOyun(d, bot=True)
        o.hal, acik, baslatilan = {i: ("panel", 0) for i in o.hal}, set(p.Duzen.HEDEF), []
        o.bot[3] = True
        d.bul = lambda: {a: h for a, h in zip(p.Duzen.HEDEF, (1, 2, 3, 4)) if a in acik}
        d._hepsi = lambda dolphin=False: [] if dolphin else list(d.bul().items())
        d.yerler, d.koy = lambda x: {a: [0, 0, 9, 9] for a in p.Duzen.HEDEF}, lambda h, y: None
        d.ekran.var = lambda h: h in d.bul().values()

        def kapat(pencere, sure):
            acik.difference_update(a for a, _ in pencere)
            return []

        def baslat(kapali, iptal, isaret):
            baslatilan.extend(a for a, _ in kapali)
            for a, _ in kapali:
                h = list(p.Duzen.HEDEF).index(a) + 1
                o.hal[h], o.bot[h] = ("giris1", 0), False
                acik.add(a)
            return 0
        d._kapat_bekle, d._ac, d._surec_yazisi = kapat, lambda *a: True, lambda pid: ""
        with mock.patch.object(p, "dolphin_baslat", baslat):
            threading.Thread(target=p.Duzen.run, args=(d,), daemon=True).start()
            d.isler.put(("yenile", "Alfa 2", None))
            son = time.time() + 90
            time.sleep(8)
            while (d.sefer.suren or not o.bot[3]) and time.time() < son:
                time.sleep(.3)
        o.bitti.set()
        self.assertEqual(baslatilan, ["Alfa 2"])
        self.assertTrue(all(o.bot.values()))
        self.assertEqual({h for h, _ in o.tik}, {3}, dict(o.tik))
        self.assertEqual(d.kapatilan, {3})


@unittest.skipUnless(p.NT, "Windows gerekir")
class Simge(unittest.TestCase):
    def test_windows_acilisi(self):
        import winreg
        bak = lambda: winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"), "Alfa2 Deneme")[0]
        p.acilis_kaydi(True, '"C:\\Şamil\\a.exe" --gizli', "Alfa2 Deneme")
        self.assertEqual(bak(), '"C:\\Şamil\\a.exe" --gizli')
        p.acilis_kaydi(False, "x", "Alfa2 Deneme")
        self.assertRaises(FileNotFoundError, bak)

    def test_gercek_pencere(self):
        """Gizli başlar, haber gelince bozulmaz, açılır, X ile simgeye iner, temiz kapanır"""
        a = p.Ayar({**json.loads(json.dumps(p.VARSAYILAN)), "kod": p.kopru.kod_uret(), "telefon": "Deneme", "acilista": False, "ipucu": True})
        a.kaydet = lambda: None
        hata, adim = [], []
        w = p.Arayuz(a, p.Ekran(), True)
        w.kok.report_callback_exception = lambda *x: (hata.append(x), w.kok.destroy())
        ornek = panel().ozetler

        def yap(n=0):
            w.gelen.put(("ozet", ornek))
            if n == 4:
                adim.append(w.kok.state())
                w.one_gel()
            elif n == 8:
                adim.append((w.kok.state(), len(w.sutun)))
                w._simgeye_in()
            elif n == 10:
                adim.append((w.kok.state(), bool(w.tepsi)))
                w.kapat()
                return
            w.kok.after(700, yap, n + 1)
        w.kok.after(1500, yap)
        w.kok.mainloop()
        self.assertFalse(hata, hata)
        self.assertEqual(adim, ["withdrawn", ("normal", 4), ("withdrawn", True)])


class Kota(unittest.TestCase):
    def test_gun_ve_yenilenme(self):
        an = time.mktime((2026, 12, 27, 16, 20, 0, 0, 0, -1))
        dolu = dict.fromkeys(p.Duzen.HEDEF, "2026-12-27")
        self.assertEqual(p.kota_bitis(dolu, an), time.mktime((2026, 12, 28, 0, 0, 0, 0, 0, -1)))
        self.assertEqual(p.kota_bitis(dolu, an + 8 * 3600), 0)
        self.assertEqual(p.kota_bitis({**dolu, "Alfa 2": "2026-12-26"}, an), 0)
        self.assertEqual(p.kota_bitis({}, an), 0)

    def test_dolunca_yazilir_yenilenince_silinir(self):
        n = object.__new__(p.Nobetci)
        n.ayar, n.cikti, n.hedef = p.Ayar({"kota": {}}), queue.Queue(), {"Balıkçı": "Firefox"}
        n.ayar.kaydet = lambda: None
        t = mock.Mock(durum="sure_doldu", kalan=0, durum_an=time.mktime((2026, 12, 27, 23, 50, 0, 0, 0, -1)))
        n.takip = {"Balıkçı": t}

        def tur():
            n._kota_isle()
            m = n.cikti.qsize()
            while not n.cikti.empty():
                n.cikti.get()[1]()
            return m
        self.assertEqual((tur(), tur(), n.ayar["kota"]), (1, 0, {"Firefox": "2026-12-27"}))
        t.durum, t.kalan = "calisiyor", 21000
        self.assertEqual((tur(), n.ayar["kota"]), (1, {}))


class Haber(unittest.TestCase):
    def test_sure_uyarisi_bir_kez(self):
        """Bir anlık yanlış okuma 'süre bitiyor' haberini yeniden göndermez, gece yenilenen süre gönderir"""
        t = p.BotTakip("Firefox", {"yem_esik": 0, "sure_uyari_dk": 10, "takilma_dk": 4}, 0, 0)
        t.durum, t.calisti = "calisiyor", True
        n = [0]

        def gec(bas, son, kalan):
            for an in range(bas, son, 2):
                t.kalan = kalan(an)
                n[0] += sum(o.tur == "sure_az" for o in t._haberler(an))
        gec(1000, 1060, lambda an: 1600 - an)
        gec(1060, 1080, lambda an: 21000)
        gec(1080, 1500, lambda an: 1600 - an)
        self.assertEqual(n[0], 1)
        gec(2000, 2400, lambda an: 21600)
        gec(2400, 2410, lambda an: 500)
        self.assertEqual(n[0], 2)

    def test_bildirim_dugmesi(self):
        t = mock.MagicMock()
        b = p.Bildirici({"foto": False}, t)
        for durum, tur, hedef in (("durdu", "durdu", ["Alfa 1"]), ("panelsiz", "alarm", ["Alfa 1"]), ("yem_bitti", "alarm", [])):
            b.gelen = [(0, p.Olay("alarm", "Alfa 1", time.time(), durum, time.time() - 60, hedef="Alfa 1"))]
            b._birlestir()
            a = t.haber.call_args[0]
            self.assertEqual((a[0], a[3], a[5]), (tur, 4, hedef), durum)


if __name__ == "__main__":
    unittest.main(verbosity=2)
