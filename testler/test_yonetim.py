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
