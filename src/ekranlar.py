"""Monitörler: listele, seçileni siyaha boya, dörde böl.

Siyah örtü bir penceredir: fare ve klavye altına geçer, ekran görüntülerine (AnyDesk dahil) girmez,
tarayıcılar onu örtü saymaz; yani altındaki oyun çizilmeye ve okunmaya devam eder."""
import ctypes
import logging
import os
import queue
import random
import struct
import threading
import time
import zlib
from ctypes import wintypes

LOG = logging.getLogger("nobet")
KISAYOL = "Ctrl+Alt+S"


class _Sinif(ctypes.Structure):
    """WNDCLASSW"""
    _fields_ = [("style", wintypes.UINT), ("proc", ctypes.c_void_p), ("a", ctypes.c_int), ("b", ctypes.c_int), ("ornek", wintypes.HANDLE),
                ("simge", wintypes.HANDLE), ("imlec", wintypes.HANDLE), ("firca", wintypes.HANDLE), ("menu", wintypes.LPCWSTR), ("ad", wintypes.LPCWSTR)]


class _Boya(ctypes.Structure):
    """PAINTSTRUCT"""
    _fields_ = [("dc", wintypes.HDC), ("sil", wintypes.BOOL), ("r", wintypes.RECT), ("x", wintypes.BOOL), ("y", wintypes.BOOL), ("z", ctypes.c_byte * 32)]


class _Monitor(ctypes.Structure):
    """MONITORINFOEXW"""
    _fields_ = [("boy", wintypes.DWORD), ("r", wintypes.RECT), ("calisma", wintypes.RECT), ("bayrak", wintypes.DWORD), ("ad", wintypes.WCHAR * 32)]


def _user32():
    u = ctypes.WinDLL("user32", use_last_error=True)
    H, B, I, U, L = wintypes.HWND, wintypes.BOOL, ctypes.c_int, wintypes.UINT, ctypes.c_ssize_t
    u.PROC = ctypes.WINFUNCTYPE(L, H, U, ctypes.c_size_t, L)
    u.MONPROC = ctypes.WINFUNCTYPE(B, wintypes.HANDLE, wintypes.HDC, ctypes.c_void_p, wintypes.LPARAM)
    for f, don, arg in (
        (u.DefWindowProcW, L, [H, U, ctypes.c_size_t, L]), (u.RegisterClassW, wintypes.ATOM, [ctypes.POINTER(_Sinif)]),
        (u.CreateWindowExW, H, [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, I, I, I, I, H, wintypes.HANDLE, wintypes.HANDLE, ctypes.c_void_p]),
        (u.DestroyWindow, B, [H]), (u.SetWindowPos, B, [H, H, I, I, I, I, U]), (u.ShowWindow, B, [H, I]),
        (u.SetLayeredWindowAttributes, B, [H, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD]), (u.SetWindowDisplayAffinity, B, [H, wintypes.DWORD]),
        (u.PeekMessageW, B, [ctypes.POINTER(wintypes.MSG), H, U, U, U]), (u.DispatchMessageW, L, [ctypes.POINTER(wintypes.MSG)]),
        (u.RegisterHotKey, B, [H, I, U, U]), (u.UnregisterHotKey, B, [H, I]), (u.GetCursorPos, B, [ctypes.POINTER(wintypes.POINT)]), (u.SetCursorPos, B, [I, I]),
        (u.InvalidateRect, B, [H, ctypes.c_void_p, B]), (u.BeginPaint, wintypes.HDC, [H, ctypes.POINTER(_Boya)]), (u.EndPaint, B, [H, ctypes.POINTER(_Boya)]),
        (u.FillRect, I, [wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.HANDLE]), (u.DrawTextW, I, [wintypes.HDC, wintypes.LPCWSTR, I, ctypes.POINTER(wintypes.RECT), U]),
        (u.EnumDisplayMonitors, B, [wintypes.HDC, ctypes.c_void_p, u.MONPROC, wintypes.LPARAM]), (u.GetMonitorInfoW, B, [wintypes.HANDLE, ctypes.POINTER(_Monitor)]),
        (u.IsWindow, B, [H]), (u.RedrawWindow, B, [H, ctypes.c_void_p, ctypes.c_void_p, U]),
        (u.GetDC, wintypes.HDC, [H]), (u.ReleaseDC, I, [H, wintypes.HDC]), (u.GetClientRect, B, [H, ctypes.POINTER(wintypes.RECT)]),
    ):
        f.restype, f.argtypes = don, arg
    return u


def _adlar(u):
    r"""{'\\.\DISPLAY1': (değişmeyen no, ekranın kendi adı)}"""
    yol, kip = wintypes.UINT(), wintypes.UINT()
    if u.GetDisplayConfigBufferSizes(2, ctypes.byref(yol), ctypes.byref(kip)):
        return {}
    y, k = ctypes.create_string_buffer(72 * max(1, yol.value)), ctypes.create_string_buffer(64 * max(1, kip.value))
    if u.QueryDisplayConfig(2, ctypes.byref(yol), y, ctypes.byref(kip), k, None):
        return {}
    sonuc = {}
    for i in range(yol.value):
        p = y.raw[72 * i:72 * i + 72]
        kaynak, hedef = ctypes.create_string_buffer(84), ctypes.create_string_buffer(420)
        struct.pack_into("<II8sI", kaynak, 0, 1, 84, p[0:8], struct.unpack_from("<I", p, 8)[0])
        struct.pack_into("<II8sI", hedef, 0, 2, 420, p[20:28], struct.unpack_from("<I", p, 28)[0])
        if u.DisplayConfigGetDeviceInfo(kaynak) or u.DisplayConfigGetDeviceInfo(hedef):
            continue
        metin = lambda b: b.decode("utf-16-le", "ignore").split("\0")[0]
        aygit = metin(hedef.raw[164:420])
        sonuc[metin(kaynak.raw[20:84])] = (f"{zlib.crc32(aygit.encode()):08x}" if aygit else "", metin(hedef.raw[36:164]).strip())
    return sonuc


def monitorler(u=None):
    """[{no, ad, yer: (x0, y0, x1, y1), calisma: (...), ana}], soldan sağa"""
    if os.name != "nt" and u is None:
        return []
    u, sonuc = u or _user32(), []

    def bak(m, *_):
        b = _Monitor(boy=ctypes.sizeof(_Monitor))
        if u.GetMonitorInfoW(m, ctypes.byref(b)):
            r = lambda k: (k.left, k.top, k.right, k.bottom)
            sonuc.append({"no": b.ad, "ad": "", "yer": r(b.r), "calisma": r(b.calisma), "ana": bool(b.bayrak & 1)})
        return True

    u.EnumDisplayMonitors(None, None, u.MONPROC(bak), 0)
    try:
        adlar = _adlar(u)
    except (OSError, struct.error, AttributeError):
        adlar = {}
    for m in sonuc:
        no, ad = adlar.get(m["no"], ("", ""))
        m["no"], m["ad"] = no or m["no"], ad
    sonuc = [m for m in sonuc if not sanal(m)] or sonuc
    sonuc.sort(key=lambda m: m["yer"][:2])
    gorulen = set()
    for i, m in enumerate(sonuc, 1):
        m["ad"] = m["ad"] or f"Ekran {i}"
        if m["ad"] in gorulen:
            m["ad"] += f" ({i})"
        gorulen.add(m["ad"])
    return sonuc


def sanal(m):
    """Yazılımın oluşturduğu, gerçekte olmayan monitör mü (Virtual Display Driver); hiçbir yerde gösterilmez"""
    ad = m["ad"].lower()
    return ad.startswith("vdd") or "by mtt" in ad or "virtual display" in ad


def oled(m):
    """Yanma derdi olan büyük ekran mı (Odyssey G8)"""
    return any(x in m["ad"].lower() for x in ("odyssey", "g8", "oled"))


def dorde_bol(calisma):
    """Bir ekranın çalışma alanındaki dört köşe"""
    x0, y0, x1, y1 = calisma
    w, h = (x1 - x0) // 2, (y1 - y0) // 2
    return {"Firefox": [x0, y0, w, h], "Alfa 1": [x0 + w, y0, x1 - x0 - w, h],
            "Alfa 3": [x0, y0 + h, w, y1 - y0 - h], "Alfa 2": [x0 + w, y0 + h, x1 - x0 - w, y1 - y0 - h]}


def ekran_sec(ekranlar, yerler, secili=""):
    """Dörtlünün duracağı ekran: seçilmiş olan, yoksa pencerelerin zaten durduğu; büyük OLED kendiliğinden seçilmez"""
    if not ekranlar:
        return None
    m = next((m for m in ekranlar if m["no"] == secili), None)
    if m or secili:
        return m                    # seçilmiş ekran şu an kapalıysa başkasına geçme, geri gelmesini bekle

    def pay(m):
        a, t = m["yer"], 0
        for x, y, w, h in yerler:
            t += max(0, min(a[2], x + w) - max(a[0], x)) * max(0, min(a[3], y + h) - max(a[1], y))
        return t
    aday = [m for m in ekranlar if not oled(m)] or ekranlar
    return max(aday, key=lambda m: (pay(m), not m["ana"]))


class Karartma(threading.Thread):
    """Seçilen monitörleri siyaha boyar; monitör açık kalır"""

    ES, HATIRLAT = 0x80000003, 5

    def __init__(self, degisti=lambda: None, siyah=(), durt=lambda: None):
        super().__init__(daemon=True, name="karartma")
        self.degisti, self.siyah, self.isler, self.durt = degisti, set(siyah), queue.Queue(), durt
        self.onayli, self.zorla, self.deneme = set(), [], {}         # gerçekten karardığı görülen ekranlar; görüntüyü yenilemeye zorlama anları
        self.pencere, self.ekranlar = {}, []
        self.yazi_son, self.yazi_yer = {}, {}
        self.u = None

    def durum(self):
        """[(no, ad, siyah mı)]; siyah olduğu görülmeden siyah denmez"""
        return [(m["no"], m["ad"], m["no"] in self.siyah and m["no"] in self.onayli) for m in self.ekranlar]

    def ayarla(self, no, acik):
        """Bir ekranı ('hepsi': bütün ekranları) karart ya da geri aç. Dönen sonuc() işin gerçekten olup olmadığını bekleyip söyler"""
        bitti, oldu = threading.Event(), []
        self.isler.put((no, bool(acik), lambda x: (oldu.append(x), bitti.set())))
        return lambda sure=6: bitti.wait(sure) and oldu[0]

    def degistir(self):
        """Kısayol: siyah ekran varsa hepsini aç, yoksa hepsini karart"""
        self.isler.put(("hepsi", not self.siyah, lambda x: None))

    def run(self):
        """Ana döngü"""
        try:
            self._kur()
        except Exception:
            LOG.exception("siyah ekran kurulamadı")
            return
        son = son_fare = 0.0
        fare, uyanik, m = None, False, wintypes.MSG()
        while True:
            try:
                while self.u.PeekMessageW(ctypes.byref(m), None, 0, 0, 1):
                    if m.message == 0x0312:
                        self.degistir()
                    self.u.DispatchMessageW(ctypes.byref(m))
                try:
                    is_ = self.isler.get(timeout=.1)
                except queue.Empty:
                    is_ = None
                if is_:
                    no, acik, bitti = is_
                    hedef = {e["no"] for e in monitorler(self.u)} | (set() if acik else set(self.siyah)) if no == "hepsi" else {no}
                    self.siyah = self.siyah | hedef if acik else self.siyah - hedef
                    LOG.info("siyah ekranlar: %s", [e["ad"] for e in monitorler(self.u) if e["no"] in self.siyah] or "yok")
                    son = 0.0
                an = time.time()
                if an - son >= 1:
                    son = an
                    self._esitle(an)
                    if is_:
                        # Durgun ekranda Windows yeni görüntüyü göstermeyebiliyor: birkaç kez yenilet, fareyi kıpırdat
                        self.zorla = [an, an + .3, an + .7, an + 1.2, an + 2, an + 3.5, an + 6]
                        bitti(all(n in self.onayli for n in hedef & {m["no"] for m in self.ekranlar}) if acik else True)
                        self.degisti()
                while self.zorla and self.zorla[0] <= an:
                    self.zorla.pop(0)
                    self._yenilet()
                if self.pencere:
                    p = wintypes.POINT()
                    self.u.GetCursorPos(ctypes.byref(p))
                    if fare and (p.x, p.y) != fare:
                        son_fare = an
                        self._hatirlat(p, an)
                    fare = (p.x, p.y)
                    if an - son_fare > 60:
                        fare = self._kenara(p) or fare
                    for no, h in self.pencere.items():
                        if 0 < self.yazi_son.get(no, 0) < an:
                            self.yazi_son[no] = 0
                            self.u.InvalidateRect(h, None, False)
                if bool(self.pencere) != uyanik:
                    uyanik = bool(self.pencere)
                    self.k.SetThreadExecutionState(self.ES if uyanik else 0x80000000)
            except Exception:
                LOG.exception("siyah ekran hatası")
                time.sleep(1)

    def _kur(self):
        self.u, self.g, self.k = _user32(), ctypes.WinDLL("gdi32"), ctypes.WinDLL("kernel32")
        g, k = self.g, self.k
        self.dwm = ctypes.WinDLL("dwmapi")
        HA, I = wintypes.HANDLE, ctypes.c_int
        for f, don, arg in ((g.CreateCompatibleDC, HA, [HA]), (g.CreateCompatibleBitmap, HA, [HA, I, I]), (g.DeleteObject, I, [HA]), (g.DeleteDC, I, [HA]),
                            (g.StretchBlt, I, [HA, I, I, I, I, HA, I, I, I, I, wintypes.DWORD]), (g.GetPixel, wintypes.DWORD, [HA, I, I])):
            f.restype, f.argtypes = don, arg
        k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = wintypes.HANDLE, [wintypes.LPCWSTR]
        k.SetThreadExecutionState.argtypes = [wintypes.DWORD]
        g.GetStockObject.restype = g.CreateFontW.restype = g.SelectObject.restype = wintypes.HANDLE
        g.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
        g.SetTextColor.argtypes, g.SetBkMode.argtypes = [wintypes.HDC, wintypes.DWORD], [wintypes.HDC, ctypes.c_int]
        self.firca = g.GetStockObject(4)
        self.font = g.CreateFontW(-22, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        self.proc = self.u.PROC(self._olay)
        self.sinif = "Alfa2SiyahEkran"
        s = _Sinif(proc=ctypes.cast(self.proc, ctypes.c_void_p), ornek=k.GetModuleHandleW(None), firca=self.firca, ad=self.sinif)
        self.u.RegisterClassW(ctypes.byref(s))
        if not self.u.RegisterHotKey(None, 1, 0x4003, ord("S")):
            LOG.warning("%s kısayolu alınamadı", KISAYOL)

    def _olay(self, h, m, w, l):
        if m == 0x000F:
            b, r = _Boya(), wintypes.RECT()
            d = self.u.BeginPaint(h, ctypes.byref(b))
            self.u.GetClientRect(h, ctypes.byref(r))
            self.u.FillRect(d, ctypes.byref(r), self.firca)
            no = next((n for n, x in self.pencere.items() if x == h), None)
            if self.yazi_son.get(no, 0) > time.time():
                x, y = self.yazi_yer[no]
                self.g.SelectObject(d, self.font)
                self.g.SetTextColor(d, 0x606060)
                self.g.SetBkMode(d, 1)
                t = wintypes.RECT(x, y, x + 700, y + 40)
                self.u.DrawTextW(d, f"Ekran siyah. Açmak için {KISAYOL}", -1, ctypes.byref(t), 0)
            self.u.EndPaint(h, ctypes.byref(b))
            return 0
        if m == 0x0014:
            return 1
        return self.u.DefWindowProcW(h, m, w, l)

    def _yenilet(self):
        """Ekranın görüntüsünü yenilenmeye zorla"""
        for h in self.pencere.values():
            self.u.SetLayeredWindowAttributes(h, 0, 254, 2)
            self.u.RedrawWindow(h, None, None, 0x0105)
        self.dwm.DwmFlush()
        for h in self.pencere.values():
            self.u.SetLayeredWindowAttributes(h, 0, 255, 2)
            self.u.RedrawWindow(h, None, None, 0x0105)
        self.durt()
        self.dwm.DwmFlush()

    def _karardi(self, yer):
        """Ekranın o anki görüntüsünden seyrek örnek al: siyah mı"""
        x0, y0, x1, y1 = yer
        w, h, g = 96, 54, self.g
        dc = self.u.GetDC(None)
        b = g.CreateCompatibleDC(dc)
        im = g.CreateCompatibleBitmap(dc, w, h)
        eski = g.SelectObject(b, im)
        try:
            if not g.StretchBlt(b, 0, 0, w, h, dc, x0, y0, x1 - x0, y1 - y0, 0x00CC0020):
                return False
            siyah = sum(g.GetPixel(b, x, y) & 0xFFFFFF == 0 for y in range(1, h, 4) for x in range(1, w, 4))
            return siyah >= .97 * len(range(1, h, 4)) * len(range(1, w, 4))
        finally:
            g.SelectObject(b, eski)
            g.DeleteObject(im)
            g.DeleteDC(b)
            self.u.ReleaseDC(None, dc)

    def _dogrula(self, no, h, yer):
        """Örtü yeni kondu: çizilip ekranı kapladığını gör, sonra görüntülerden gizle"""
        oldu = False
        for _ in range(8):
            self.u.SetWindowDisplayAffinity(h, 0)
            self.u.RedrawWindow(h, None, None, 0x0105)
            self.dwm.DwmFlush()
            time.sleep(.04)
            oldu = self._karardi(yer)
            if oldu:
                break
            self.durt()
            time.sleep(.1)
        if not self.u.SetWindowDisplayAffinity(h, 0x11):
            LOG.warning("siyah ekran görüntülerden gizlenemedi")
        return oldu

    def _yaz(self, no, an):
        """Nasıl açılacağını birkaç saniye göster; hep başka yerde ki iz kalmasın"""
        x0, y0, x1, y1 = next(m["yer"] for m in self.ekranlar if m["no"] == no)
        self.yazi_yer[no] = (random.randint(40, max(41, x1 - x0 - 560)), random.randint(40, max(41, y1 - y0 - 100)))
        self.yazi_son[no] = an + self.HATIRLAT
        self.u.InvalidateRect(self.pencere[no], None, False)

    def _esitle(self, an):
        """Örtüleri istenen ekranlara koy; takılıp çıkarılan monitörü izle, hep en üstte tut"""
        yeni = monitorler(self.u)
        fark = yeni != self.ekranlar
        self.ekranlar = yeni
        yer = {m["no"]: m["yer"] for m in yeni if m["no"] in self.siyah}
        for no in [n for n, h in self.pencere.items() if n not in yer or not self.u.IsWindow(h)]:
            self.u.DestroyWindow(self.pencere.pop(no))
            self.onayli.discard(no)
        for no, (x0, y0, x1, y1) in yer.items():
            ilk = no not in self.pencere
            if ilk:
                # üstte | görev çubuğunda yok | katmanlı | tıklama altına geçer | etkinleşmez
                h = self.u.CreateWindowExW(0x080800A8, self.sinif, "", 0x80000000, x0, y0, x1 - x0, y1 - y0, None, None, None, None)
                if not h:
                    raise ctypes.WinError(ctypes.get_last_error())
                self.u.SetLayeredWindowAttributes(h, 0, 255, 2)
                self.pencere[no] = h
            self.u.SetWindowPos(self.pencere[no], -1, x0, y0, x1 - x0, y1 - y0, 0x0250 if ilk else 0x0210)
            if ilk:
                self.deneme[no] = 0
            if no not in self.onayli and self.deneme[no] < 6:          # örtü dursun ama görülmeden "siyah" denmesin
                self.deneme[no] += 1
                if self._dogrula(no, self.pencere[no], (x0, y0, x1, y1)):
                    self.onayli.add(no)
                    self._yaz(no, an)
                else:
                    LOG.warning("ekranın karardığı görülemedi (%d. deneme): %s", self.deneme[no], no)
                fark = True
        if fark:
            self.degisti()

    def _hatirlat(self, p, an):
        for m in self.ekranlar:
            x0, y0, x1, y1 = m["yer"]
            if m["no"] in self.pencere and x0 <= p.x < x1 and y0 <= p.y < y1 and self.yazi_son.get(m["no"], 0) < an:
                self._yaz(m["no"], an)

    def _kenara(self, p):
        """Uzun süre oynamayan imleci siyah ekranın köşesine çek"""
        for m in self.ekranlar:
            x0, y0, x1, y1 = m["yer"]
            if m["no"] in self.pencere and x0 <= p.x < x1 and y0 <= p.y < y1 and (p.x, p.y) != (x1 - 1, y1 - 1):
                self.u.SetCursorPos(x1 - 1, y1 - 1)
                return x1 - 1, y1 - 1
        return None
