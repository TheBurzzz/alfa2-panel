"""Sürüm çıkmadan önce koşan testler. Ekran görüntülerindeki adlar karartılmıştır."""
import collections
import ctypes
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from PIL import Image

BURA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURA, "..", "src"))
import balik_botu_nobeti as p  # noqa: E402

NT = os.name == "nt"
PENCERE = (1, 2, 3, 4)


def ekran(ad):
    return Image.open(os.path.join(BURA, "ekran", ad + ".png")).convert("RGB")


def renkli(im):
    """Panelin gördüğü biçim: gri görüntü, yanında renklisi"""
    g = p.parlak(im)
    g.renkli = im
    return g


def panelli():
    im = ekran("oyun")
    im.paste(Image.open(p.veri("panel.png")).convert("RGB"), (240, 110))
    return im


def duzen_yap(**ayar):
    """Windows'a dokunmayan Duzen"""
    d = object.__new__(p.Duzen)
    d.cikti, d.ayar = queue.Queue(), {"oto_adim": 4, "giris_sirayla": True, **ayar}
    d.eylem, d.sefer = threading.Lock(), p.Sefer(p.Duzen.HEDEF)
    d.panel_durum, d.panel_ipucu, d.kisa, d.konan, d.vazgec = {}, set(), set(), {}, lambda ad=None: None
    d.dolphin_an, d.dolphin_is, d.kendi_tik = 0.0, None, 0
    return d


class Tanima(unittest.TestCase):
    """Her ekran yalnızca kendisi olarak tanınmalı"""
    BEKLENEN = {"giris1": "legal", "giris2": "legal", "giris3": "legal", "giris4": "legal", "yukleniyor": None,
                "sunucu": "sunucu", "karakter": "karakter", "oyun": "balikbotu"}

    def bak(self, im, beklenen, not_):
        d, g = duzen_yap(), p.parlak(im)
        gorulen = {ad for ad in p.Duzen.HEPSI if d._gor(g, ad)}
        self.assertEqual(gorulen, {beklenen} if beklenen else set(), not_)

    def test_ekranlar(self):
        for ad, b in self.BEKLENEN.items():
            self.bak(ekran(ad), b, ad)

    def test_boyutlar(self):
        for o in (.8, 1.3):
            for ad in ("giris2", "sunucu", "karakter", "oyun", "yukleniyor"):
                im = ekran(ad)
                self.bak(im.resize((round(im.width * o), round(im.height * o)), Image.LANCZOS), self.BEKLENEN[ad], f"{ad} x{o}")

    def test_panel_ve_dugme_yerleri(self):
        d = duzen_yap()
        r = d._gor(p.parlak(panelli()), "panel")
        self.assertAlmostEqual(r[0] + 363 * r[2], 240 + 363, delta=4)
        self.assertAlmostEqual(r[1] + 253 * r[2], 110 + 253, delta=4)
        x, y = d._gor(p.parlak(ekran("oyun")), "balikbotu")
        self.assertTrue(445 < x < 515 and 53 < y < 68, (x, y))
        for ad in ("giris1", "giris2", "giris3", "giris4"):
            x, y = d._gor(p.parlak(ekran(ad)), "legal")
            self.assertTrue(40 < x < 160 and 150 < y < 245, (ad, x, y))

    def test_bilgi_pencereleri(self):
        """Başlık ve çarpı her pencere boyutunda görülerek bulunur"""
        k = p.kutu_bulucu()
        for ad, x, y in (("surum", 1331, 165), ("odul", 1451, 316)):
            im = ekran(ad)
            for w, h in ((im.width, im.height), (951, 466), (957, 375), (800, 420), (1280, 620)):
                r = k.bul(im.resize((w, h), Image.LANCZOS)) if abs(w / h - im.width / im.height) < .12 else k.bul(im.resize((w, round(w * im.height / im.width)), Image.LANCZOS))
                self.assertEqual([z[0] for z in r], [ad], (w, h, r))
                self.assertAlmostEqual(r[0][1], x * w / 1919, delta=5)
        r = k.bul(ekran("oyun"))                       # küçük pencereden alınmış gerçek görüntü
        self.assertEqual(r[0][0], "odul")
        self.assertTrue(abs(r[0][1] - 779) < 4 and abs(r[0][2] - 142) < 4, r)
        for ad in ("giris1", "giris2", "sunucu", "karakter", "yukleniyor"):
            self.assertEqual(k.bul(ekran(ad)), [], ad)
        self.assertEqual(k.bul(Image.open(p.veri("panel.png")).convert("RGB")), [], "bot panelinin kendi çarpısına basılmamalı")

    def test_sanal_monitor_gizli(self):
        ad = lambda a: {"no": a, "ad": a}
        self.assertEqual([p.ekranlar.sanal(ad(a)) for a in ("VDD by MTT", "VX2776 Series", "Odyssey G85SB", "Ekran 1", "")], [True, False, False, False, False])

    def test_dorde_bolme(self):
        e = [{"no": "a", "ad": "Yan", "yer": (-1920, 0, 0, 1080), "calisma": (-1920, 0, 0, 1040), "ana": False},
             {"no": "b", "ad": "Odyssey G80SD", "yer": (0, 0, 3840, 2160), "calisma": (0, 0, 3840, 2100), "ana": True}]
        sec = p.ekranlar.ekran_sec
        self.assertEqual(sec(e, [])["no"], "a")
        self.assertEqual(sec(e, [[100, 100, 900, 500]])["no"], "a")      # OLED kendiliğinden seçilmez
        self.assertEqual(sec(e, [], "b")["no"], "b")
        self.assertIsNone(sec(e[:1], [], "b"))
        y = p.ekranlar.dorde_bol(e[0]["calisma"])
        self.assertEqual(sum(w * h for _, _, w, h in y.values()), 1920 * 1040)
        self.assertEqual(y["Alfa 2"], [-960, 520, 960, 520])

    def test_panel_okuma(self):
        o = p.Goz(None)._oku(panelli(), (240.0, 110.0, 1.0), {"alan": {}}, 0)
        self.assertEqual((o.calisiyor, o.kalan, o.yem, o.atis), (True, 19400, 4549, 442))


class PanelHali(unittest.TestCase):
    """Emin olmadan Başlat'a basılmamalı (düğme Durdur olabilir)"""

    def hal(self, *okuma, sonra=None):
        d, an = duzen_yap(), time.time()
        d.panel_durum[1] = collections.deque((c, k, an + t) for c, k, t in okuma)
        return d._panel_hali(1, an - 60 if sonra is None else an + sonra)

    def test_haller(self):
        self.assertIsNone(self.hal())
        self.assertIsNone(self.hal((False, 100, -1)))                              # tek okuma yetmez
        self.assertEqual(self.hal((False, 100, -3), (False, 100, -1)), "duruyor")
        self.assertEqual(self.hal((False, 100, -3), (False, 98, -1)), "calisiyor")  # yazı okunamadı ama süre akıyor
        self.assertEqual(self.hal((False, 100, -3), (True, 98, -1)), "calisiyor")
        self.assertEqual(self.hal((False, 0, -3), (False, 0, -1)), "suresiz")
        self.assertIsNone(self.hal((False, 100, -30), (False, 100, -28)))          # bayat
        self.assertIsNone(self.hal((False, 100, -5), (False, 100, -3), sonra=-2))  # tıklamadan önceki okuma


class SahteOyun:
    """Dört pencerelik oyun: her pencere kendi hızında ilerler"""

    def __init__(self, d, bot=False, kalan=21600, yuk=1.0, kutular=()):
        self.d, self.tik, self.kilit = d, collections.Counter(), threading.Lock()
        self.adlar = list(p.Duzen.HEDEF)
        self.hal = {i: ("giris" + str(i), 0) for i in PENCERE}
        self.bot, self.kalan, self.yuk = {i: bot for i in PENCERE}, {i: kalan for i in PENCERE}, yuk
        self.kutu = {i: list(kutular) for i in PENCERE}
        self.resim = {a: p.parlak(ekran(a)) for a in ("giris1", "giris2", "giris3", "giris4", "yukleniyor", "sunucu", "karakter", "oyun")}
        self.resim["panel"] = p.parlak(panelli())
        self.resim.update({a: renkli(ekran(a).resize((951, 460), Image.LANCZOS)) for a in ("surum", "odul")})
        d.bul = lambda: dict(zip(self.adlar, PENCERE))
        d._goruntu = lambda h: self.resim[self.gorunen(h)]
        d._bosta = lambda sn: True
        d._enter, d._tikla = self.enter, self.tikla
        self.bitti = threading.Event()
        threading.Thread(target=self.oku, daemon=True).start()

    def ekran(self, h):
        ad, an = self.hal[h]
        return ad if time.time() >= an else "yukleniyor"

    def gorunen(self, h):
        e = self.ekran(h)
        return self.kutu[h][0] if e in ("oyun", "panel") and self.kutu[h] else e

    def git(self, h, ad, sure):
        self.hal[h] = (ad, time.time() + sure * self.yuk * (1 + h * .3))

    def enter(self, h):
        e = self.ekran(h)
        self.tik[h, "enter-" + e] += 1
        if e in ("sunucu", "karakter"):
            self.git(h, {"sunucu": "karakter", "karakter": "oyun"}[e], 2)
        return True

    def tikla(self, h, x, y):
        e = self.ekran(h)
        if self.gorunen(h) in ("surum", "odul"):
            ad = self.gorunen(h)
            kx, ky = {"surum": (1331, 165), "odul": (1451, 316)}[ad]
            dogru = abs(x - kx * 951 / 1919) < 6 and abs(y - ky * 460 / 928) < 6
            self.tik[h, ad if dogru else "yanlis"] += 1
            if dogru:
                self.kutu[h].pop(0)
        elif e.startswith("giris"):
            self.tik[h, "legal"] += 1
            self.git(h, "sunucu", 3)
        elif abs(x - 603) < 40 and abs(y - 363) < 8 and e == "panel":
            self.tik[h, "basla"] += 1
            self.bot[h] = not self.bot[h]
        elif y < 80:
            self.tik[h, "dugme"] += 1
            self.hal[h] = ("oyun" if e == "panel" else "panel", 0)
        return True

    def oku(self):
        while not self.bitti.wait(1.7):
            for h in PENCERE:
                if self.gorunen(h) == "panel":
                    self.kalan[h] -= 2 if self.bot[h] else 0
                    self.d.panel_durum.setdefault(h, collections.deque(maxlen=4)).append((self.bot[h], self.kalan[h], time.time()))

    def calistir(self, sure=150):
        s = self.d.sefer
        t = [threading.Thread(target=self.d._giris_tek, args=(ad, s), daemon=True) for ad in self.adlar]
        [x.start() for x in t]
        son = time.time() + sure
        [x.join(max(0, son - time.time())) for x in t]
        self.bitti.set()
        return not any(x.is_alive() for x in t)


class Acilis(unittest.TestCase):
    def test_dort_pencere(self):
        d = duzen_yap()
        o = SahteOyun(d)
        self.assertTrue(o.calistir(), "takıldı")
        self.assertTrue(all(o.bot.values()), o.bot)
        for h in PENCERE:
            for is_ in ("legal", "enter-sunucu", "enter-karakter", "dugme", "basla"):
                self.assertEqual(o.tik[h, is_], 1, (h, is_, dict(o.tik)))
        self.assertEqual(sum(o.tik.values()), 20, dict(o.tik))
        self.assertFalse(d.sefer.suren)

    def test_bilgi_pencereleri_kapanir(self):
        """Girişte Sürüm Notları ve arkasındaki ödül penceresi kapanmadan panele geçilmez"""
        o = SahteOyun(duzen_yap(), kutular=("surum", "odul"))
        self.assertTrue(o.calistir(), "takıldı")
        self.assertTrue(all(o.bot.values()), o.bot)
        for h in PENCERE:
            self.assertEqual([o.tik[h, a] for a in ("surum", "odul", "yanlis", "dugme", "basla")], [1, 1, 0, 1, 1], dict(o.tik))

    def test_calisan_botun_ustu_acilir(self):
        o = SahteOyun(duzen_yap(), bot=True, kutular=("surum",))
        o.hal = {i: ("panel", 0) for i in PENCERE}
        self.assertTrue(o.calistir())
        self.assertEqual({a for _, a in o.tik}, {"surum"})

    def test_calisan_bota_dokunma(self):
        o = SahteOyun(duzen_yap(), bot=True)
        o.hal = {i: ("panel", 0) for i in PENCERE}
        self.assertTrue(o.calistir())
        self.assertFalse(o.tik)

    def test_sure_bittiyse_baslatma(self):
        o = SahteOyun(duzen_yap(), kalan=0)
        o.hal = {i: ("panel", 0) for i in PENCERE}
        self.assertTrue(o.calistir())
        self.assertFalse(o.tik)

    def test_secilen_adimda_dur(self):
        o = SahteOyun(duzen_yap(oto_adim=1))
        self.assertTrue(o.calistir())
        self.assertEqual({a for _, a in o.tik}, {"legal"})

    def test_iptal(self):
        d = duzen_yap()
        o = SahteOyun(d, yuk=50)
        threading.Timer(4, d.sefer.iptal.set).start()
        t = time.time()
        self.assertTrue(o.calistir())
        self.assertLess(time.time() - t, 25)


class Alarm(unittest.TestCase):
    def takip(self, giriste):
        t, olay = p.BotTakip("A", {"takilma_dk": 4, "yem_esik": 0, "sure_uyari_dk": 0}, 0, 0), []
        for an in range(0, 60, 2):
            if giriste and an < 40:
                t.sessiz_bitis = max(t.sessiz_bitis, an + 20)
            o = p.Okuma(an, "okundu", an >= 30, 21600 - max(0, an - 30), 3000, max(0, an - 30) // 4)
            olay += [x.tur for x in t.isle(o)]
        return olay

    def test_acilista_yanlis_haber_yok(self):
        self.assertEqual(self.takip(True), [])
        self.assertIn("basta", self.takip(False))


class Sira(unittest.TestCase):
    def test_oncelik_ve_kira(self):
        s = p.Sefer()
        self.assertTrue(s.sira_al("Alfa 1"))
        self.assertFalse(s.sira_al("Alfa 2"))
        self.assertFalse(s.sira_al("Firefox"))
        s.sahip_an -= 9                       # öndeki yükleme bekliyor
        self.assertFalse(s.sira_al("Alfa 2"))  # Firefox da istiyor, önce o
        self.assertTrue(s.sira_al("Firefox"))


@unittest.skipUnless(NT, "Windows gerekir")
class Windows(unittest.TestCase):
    def test_guncelleme(self):
        """Dosya değişir ve açılır; olmazsa eski sürüm açılır"""
        k = os.path.join(tempfile.mkdtemp(), "Şamil ığüş")
        os.makedirs(k)
        for ad, var, beklenen in (("a", True, "yeni"), ("b", False, "eski")):
            exe, yeni, iz = (os.path.join(k, ad + x) for x in (".bat", ".yeni", ".iz"))
            with open(exe, "w") as f:
                f.write(f"@echo eski>\"%~dpn0.iz\"\r\n@exit\r\n")
            if var:
                with open(yeni, "w") as f:
                    f.write(f"@echo yeni>\"%~dpn0.iz\"\r\n@exit\r\n")
            p.Guncelleme.degistir(yeni, exe).wait(90)
            son = time.time() + 10
            while not os.path.exists(iz) and time.time() < son:
                time.sleep(.3)
            time.sleep(.5)
            with open(iz) as f:
                self.assertEqual(f.read().strip(), beklenen)
            self.assertFalse(os.path.exists(exe + ".yedek"))

    def test_gercek_tiklama(self):
        """Gerçek pencereye tıklama ve Enter; kullanıcı araya girerse hiçbir şey yapılmaz"""
        p.dpi_ayarla()
        d = p.Duzen(p.Ekran(), queue.Queue(), dict(p.VARSAYILAN))
        kod = ("import tkinter as t;k=t.Tk();k.title('AlfaDeneme');k.geometry('500x300+100+100');"
               "k.bind('<Button-1>',lambda e:print('tik',e.x,e.y,flush=True));k.bind('<Return>',lambda e:print('enter',flush=True));"
               "k.after(40000,k.destroy);k.mainloop()")
        s = subprocess.Popen([sys.executable, "-c", kod], stdout=subprocess.PIPE, text=True)
        try:
            h, son = 0, time.time() + 15
            while not h and time.time() < son:
                time.sleep(.3)
                h = ctypes.windll.user32.FindWindowW(None, "AlfaDeneme")
            self.assertTrue(h)
            time.sleep(1)
            self.assertTrue(d._bosta(.1))
            self.assertTrue(d._tikla(h, 200, 120))
            self.assertEqual(s.stdout.readline().split(), ["tik", "200", "120"])
            self.assertTrue(d._enter(h))
            self.assertEqual(s.stdout.readline().strip(), "enter")
            with mock.patch.object(d, "_girdi_yasi", return_value=200):
                self.assertFalse(d._enter(h))
        finally:
            s.kill()


if __name__ == "__main__":
    unittest.main(verbosity=2)
