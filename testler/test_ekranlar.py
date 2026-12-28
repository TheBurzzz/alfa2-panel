"""Siyah ekran ve dörtlü düzen, gerçek Windows'ta: oyunun altta çizilmeye ve okunmaya devam ettiği burada sınanır"""
import ctypes
import os
import queue
import subprocess
import sys
import tempfile
import time
import unittest

import numpy as np

BURA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURA, "..", "src"))
import balik_botu_nobeti as p  # noqa: E402
from ekranlar import Karartma, dorde_bol, monitorler  # noqa: E402

NT = os.name == "nt"
SAYFA = """<!doctype html><meta charset=utf-8><title>Alfa 0</title><body style="margin:0;background:#264"><canvas id=c width=600 height=300></canvas>
<script>let n=0,c=document.getElementById('c').getContext('2d');(function f(){n++;c.fillStyle=`hsl(${n%360},80%,60%)`;c.fillRect(0,0,600,300);
if(n%5==0)document.title='Alfa '+n;requestAnimationFrame(f)})()</script>"""


def bekle(f, sn=20):
    son = time.time() + sn
    while time.time() < son:
        r = f()
        if r:
            return r
        time.sleep(.2)
    return f()


def tk_pencere(ad, yer="400x300+50+50", renk="red", ek=""):
    return subprocess.Popen([sys.executable, "-c", (
        f"import ctypes;ctypes.windll.shcore.SetProcessDpiAwareness(2);import tkinter as t;k=t.Tk();k.title({ad!r});k.geometry({yer!r});k.configure(bg={renk!r});{ek}"
        "k.bind('<Button-1>',lambda e:print('tik',e.x,e.y,flush=True));k.after(120000,k.destroy);k.mainloop()")], stdout=subprocess.PIPE, text=True)


@unittest.skipUnless(NT, "Windows gerekir")
class Siyah(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p.dpi_ayarla()
        cls.e, cls.isler = p.Ekran(), []
        cls.u = ctypes.windll.user32
        cls.k = Karartma()
        cls.k.start()
        bekle(lambda: cls.k.ekranlar)

    @classmethod
    def tearDownClass(cls):
        for s in cls.isler:
            subprocess.run(["taskkill", "/f", "/t", "/pid", str(s.pid)], capture_output=True)

    def karart(self, acik):
        self.k.ayarla("hepsi", acik)
        self.assertTrue(bekle(lambda: bool(self.k.pencere) == acik))
        time.sleep(1.5)

    def bul(self, ad):
        h = bekle(lambda: self.u.FindWindowW(None, ad))
        self.assertTrue(h, ad)
        time.sleep(1)
        return h

    def ekran_resmi(self):
        x0, y0, x1, y1 = self.k.ekranlar[0]["yer"]
        return np.asarray(self.e.yakala(0, (x0, y0, x1 - x0, y1 - y0), False))

    def test_a_liste(self):
        m = monitorler()
        print("monitörler:", m)
        self.assertTrue(m and m[0]["no"] and m[0]["ad"])

    def test_b_siyah_ve_gorunmez(self):
        """Ekranda simsiyah; görüntüde altındaki pencere; tıklama altına geçer"""
        s = tk_pencere("KarartmaDeneme")
        self.isler.append(s)
        h = self.bul("KarartmaDeneme")
        self.karart(True)
        try:
            kutu = self.e.kutu(h)
            im = np.asarray(self.e.yakala(h, kutu, False))
            self.assertGreater(im[..., 0].mean(), 200, "örtü ekran görüntüsüne girdi")
            self.assertEqual(self.e.gorunen(h, *kutu), 1.0)
            self.assertEqual(self.e.ustteki(h, *kutu), [])
            d = p.Duzen(self.e, queue.Queue(), dict(p.VARSAYILAN))
            self.assertTrue(d._tikla(h, 120, 90))
            self.assertEqual(s.stdout.readline().split(), ["tik", "120", "90"])
            time.sleep(6)                                    # hatırlatma yazısı silinsin
            for c in self.k.pencere.values():
                self.assertTrue(self.u.SetWindowDisplayAffinity(ctypes.c_void_p(c), 0))
            time.sleep(.5)
            self.assertEqual(int(self.ekran_resmi().max()), 0, "ekran tam siyah değil")
        finally:
            self.karart(False)
        self.assertGreater(int(self.ekran_resmi().max()), 100)

    def test_b2_dogrulama(self):
        """'Karardı' ancak görüntü gerçekten siyahsa denir; art arda aç kapa hep tutar"""
        for _ in range(6):
            self.assertTrue(self.k.ayarla("hepsi", True)())
            self.assertTrue(all(z for _, _, z in self.k.durum()))
            self.assertTrue(self.k.ayarla("hepsi", False)())
            self.assertFalse(any(z for _, _, z in self.k.durum()))
        time.sleep(1)
        self.assertFalse(self.k._karardi(self.k.ekranlar[0]["yer"]), "açık ekrana siyah dedi")
        asil, self.k._karardi = self.k._karardi, lambda yer: False
        try:
            self.assertFalse(self.k.ayarla("hepsi", True)(8))
            self.assertFalse(any(z for _, _, z in self.k.durum()))
        finally:
            self.k._karardi = asil
        self.assertTrue(bekle(lambda: all(z for _, _, z in self.k.durum()), 8), "sonradan kendisi yeniden denemedi")
        self.karart(False)

    def cizim(self, h):
        """Saniyedeki kare sayısı (sayfa başlığından)"""
        no = lambda: int((self.e.baslik(h).split("Alfa ")[1].split() or ["0"])[0])
        a, t = no(), time.time()
        time.sleep(4)
        return (no() - a) / (time.time() - t)

    def tarayici(self, ad, komut):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "s.html"), "w", encoding="utf-8") as f:
            f.write(SAYFA)
        eski = {h for h, _ in self.e.pencereler("alfa")}
        self.isler.append(subprocess.Popen(komut(d, "file:///" + os.path.join(d, "s.html").replace("\\", "/"))))
        h = bekle(lambda: next((h for h, b in self.e.pencereler("alfa") if h not in eski and "Alfa " in b), 0), 60)
        self.assertTrue(h, ad + " açılmadı")
        time.sleep(4)
        acik = self.cizim(h)
        self.karart(True)
        time.sleep(6)
        ortulu = self.cizim(h)
        im = self.e.yakala(h, self.e.kutu(h), True)
        canli = np.asarray(im).max()
        self.karart(False)
        o = tk_pencere("Opak", "%dx%d+0+0" % (self.u.GetSystemMetrics(0), self.u.GetSystemMetrics(1)), "black", "k.state('zoomed');k.attributes('-topmost',1);")
        time.sleep(8)
        opak = self.cizim(h)
        subprocess.run(["taskkill", "/f", "/t", "/pid", str(o.pid)], capture_output=True)
        print(f"{ad}: açıkken {acik:.0f}, siyah örtünün altında {ortulu:.0f}, sıradan pencerenin altında {opak:.0f} kare/sn")
        self.assertGreater(acik, 5)
        self.assertGreater(ortulu, acik * .5, "tarayıcı siyah örtünün altında çizmeyi bıraktı")
        self.assertGreater(canli, 100)
        subprocess.run(["taskkill", "/f", "/t", "/pid", str(self.isler[-1].pid)], capture_output=True)
        time.sleep(2)

    def test_c_chrome(self):
        yol = next((y for y in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe") if os.path.exists(y)), None)
        if not yol:
            self.skipTest("Chrome yok")
        self.tarayici("Chrome", lambda d, s: [yol, f"--user-data-dir={d}\\p", "--no-first-run", "--no-default-browser-check", "--window-size=800,600", "--window-position=20,20", "--new-window", s])

    def test_d_firefox(self):
        yol = r"C:\Program Files\Mozilla Firefox\firefox.exe"
        if not os.path.exists(yol):
            self.skipTest("Firefox yok")
        self.tarayici("Firefox", lambda d, s: [yol, "-no-remote", "-profile", os.makedirs(d + "\\p") or d + "\\p", s])

    def test_e_dortlu(self):
        """Görünen kenarlar ekranın dört köşesine tam oturur; biri öne gelince hepsi gelir; kayan yerine döner"""
        d = p.Duzen(self.e, queue.Queue(), p.Ayar(p.VARSAYILAN))
        yer = dorde_bol(self.k.ekranlar[0]["calisma"])
        h = {}
        for ad in yer:
            self.isler.append(tk_pencere("D " + ad))
            h[ad] = self.bul("D " + ad)
            d.koy(h[ad], yer[ad])
        for ad, x in h.items():
            sol, ust, sag, alt = d._kenarlik(x)
            a = d._pencere_yeri(x)
            self.assertEqual([a[0] + sol, a[1] + ust, a[2] - sol - sag, a[3] - ust - alt], yer[ad], ad)
        ust = tk_pencere("Ustteki", "%dx%d+0+0" % (self.u.GetSystemMetrics(0), self.u.GetSystemMetrics(1) - 80), "blue")
        self.isler.append(ust)
        self.bul("Ustteki")
        gor = lambda: [round(self.e.gorunen(x, *self.e.kutu(x)), 1) for x in h.values()]
        b, d.bul = p.Bekci(d, lambda: True), lambda: dict(h)
        b._birlikte(h)
        d._one_alip(h["Alfa 2"], lambda: True)
        self.u.keybd_event(0xFC, 0, 0, 0)
        self.u.keybd_event(0xFC, 0, 2, 0)
        self.u.SetForegroundWindow(ctypes.c_void_p(h["Alfa 2"]))
        time.sleep(.6)
        b._birlikte(h)
        time.sleep(.5)
        self.assertEqual(gor(), [1.0] * 4)
        m, an = monitorler(), time.time()
        d.kullanici_sn = lambda: 100
        b._ekran_bak(h, m, an)
        self.u.SetWindowPos(ctypes.c_void_p(h["Alfa 1"]), None, 5, 5, 300, 200, 0x14)
        b._ekran_bak(h, m, an + 2)
        self.assertEqual(d._pencere_yeri(h["Alfa 1"]), d.konan[h["Alfa 1"]])
        # monitör gidip gelir: Windows hepsini kaydırmış
        b._ekran_bak(h, m, an + 4)
        b._ekran_bak(h, [], an + 6)
        for x in h.values():
            self.u.SetWindowPos(ctypes.c_void_p(x), None, 9, 9, 300, 200, 0x14)
        b._ekran_bak(h, [], an + 30)
        b._ekran_bak(h, m, an + 32)
        b._ekran_bak(h, m, an + 37)
        self.assertEqual([d._pencere_yeri(x) for x in h.values()], [d.konan[x] for x in h.values()])
        # kullanıcı taşıdıysa dokunma
        d.kullanici_sn = lambda: 1
        b._ekran_bak(h, m, an + 40)
        self.u.SetWindowPos(ctypes.c_void_p(h["Alfa 1"]), None, 5, 5, 300, 200, 0x14)
        b._ekran_bak(h, m, an + 42)
        d.kullanici_sn = lambda: 100
        b._ekran_bak(h, m, an + 44)
        self.assertEqual(d._pencere_yeri(h["Alfa 1"])[:2], [5, 5])


if __name__ == "__main__":
    unittest.main(verbosity=2)
