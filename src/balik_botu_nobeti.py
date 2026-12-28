"""Balık Botu Nöbeti: oyundaki Balık Botu panelini izler, bot durunca telefona haber verir."""
import collections
import ctypes
import hashlib
import io
import json
import logging
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from ctypes import wintypes
from dataclasses import dataclass, replace
from logging.handlers import RotatingFileHandler

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import customtkinter as ctk
import numpy as np
import requests
import segno
from numpy.fft import irfft2, rfft2
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageTk

import ekranlar
import kopru

SURUM = "6.6"
UYGULAMA = "Balık Botu Nöbeti"
NT = os.name == "nt"
KOK = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
EXE_YERI = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
VERI = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share"), "BalikBotuNobeti")
AYAR_YOLU = os.path.join(VERI, "ayar.json")
KAYIT = r"C:\alfa2-nobetci" if os.path.isdir(r"C:\alfa2-nobetci") else VERI
LOG_YOLU = os.path.join(KAYIT, "nobet.log")
OLAY_YOLU = os.path.join(KAYIT, "olaylar.json")
PROGRAM = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Programs")
DUZEN_YOLU = os.path.join(PROGRAM, "Alfa2 Duzen", "duzen.json")
FIREFOX_YOLU = os.path.join(PROGRAM, "Firefox IP", "firefox.exe")
DOLPHIN_YOLU = r"C:\Program Files\Dolphin Anty\Dolphin Anty.exe"
DOLPHIN_API = "http://127.0.0.1:3001/v1.0"
ANYDESK = r"C:\Users\User\Desktop\Uygulamalar\AnyDesk.exe"
LOG = logging.getLogger("nobet")

VARSAYILAN = {
    "kod": "",
    "telefon": "",
    "yem_esik": 100,
    "sure_uyari_dk": 10,
    "takilma_dk": 4,
    "foto": True,
    "kalp": True,
    "ses": False,
    "uyanik": 2,
    "acilista": True,
    "ipucu": False,
    "saydam": True,
    "dolphin_oto": True,
    "toparla": True,
    "dortlu": True,
    "dortlu_ekran": "",
    "kara": [],
    "oto_adim": 4,
    "giris_sirayla": True,
    "adlar": {},
    "sessiz": [],
    "kota": {},
    "itme_anahtar": "",
    "itme_adres": "",
    "konum": "",
    "baslik_anahtari": "alfa",
}

# (ad, yazı, açıklama, seçenekler); seçenek yoksa aç/kapa. Bilgisayardaki ve telefondaki ayar sayfası buradan çizilir
AYARLAR = (
    ("yem_esik", "Yem azalınca haber ver", "", (("Kapalı", 0), *((f"{n} kalınca", n) for n in (50, 100, 200, 500, 600, 700)))),
    ("sure_uyari_dk", "Günlük süre bitmeden haber ver", "", (("Kapalı", 0), ("10 dk önce", 10), ("30 dk önce", 30), ("60 dk önce", 60))),
    ("takilma_dk", "Olta atmazsa durmuş say", "Bot çalışıyor görünüp olta atmadığında", tuple((f"{n} dk sonra", n) for n in (3, 4, 6, 10))),
    ("foto", "Habere panelin fotoğrafını ekle", "Yalnızca Balık Botu paneli gönderilir, ekranın geri kalanı değil", None),
    ("kalp", "Bilgisayar ya da internet giderse haber ver", "Botlar çalışırken bağlantı 2 dakika kesilirse telefon uyarır", None),
    ("ses", "Bot durunca bilgisayarda da ses çal", "", None),
    ("uyanik", "Bilgisayar uyumasın", "Uyuyan bilgisayara telefondan ulaşılamaz. Ekran yine kapanabilir", (("Kapalı", 0), ("Botlar çalışırken", 1), ("Panel açıkken", 2))),
    ("acilista", "Bilgisayar açılınca kendiliğinden başlasın", "Pencere açılmaz, saatin yanında simge olarak durur", None),
    ("oto_adim", "Hepsini aç nereye kadar gitsin", "Her adımda önce pencereye bakar, tanıdığı ekranı görürse davranır",
     (("Pencereleri açsın", 0), ("Hesaba girsin", 1), ("Oyuna girsin", 2), ("Balık Botu'nu açsın", 3), ("Botu başlatsın", 4))),
    ("toparla", "Düşen botu kendisi geri getirsin",
     "Oyun güncellenince ya da bağlantı kopunca yeniden girer, bilgi pencerelerini kapatır, botu başlatır. 10 dakikada olmazsa haber verir", None),
    ("dortlu", "Pencereleri dörtlü tek ekran yap",
     "Dördü yan monitörü eşit böler, birlikte öne gelir. Başka monitöre geçirmek için pencereleri oraya taşıyıp Düzeni kaydet'e bas", None),
    ("giris_sirayla", "Girişleri sırayla yap", "Önce Firefox, sonra Alfa 1, 2, 3. Öndeki yükleme beklerken sıradaki geçer", None),
    ("dolphin_oto", "Hepsini aç derken Dolphin profillerini de başlat", "Dolphin Anty açıldıktan sonra Alfa 1, 2 ve 3'ü tek tek Start'a basmadan başlatır", None),
    ("saydam", "Üstünü kapatan pencereyi saydamlaştır",
     "Tam ekran video gibi bir pencere oyunun üstünü kapatınca, tarayıcı çizmeyi bırakıp bot görünmez oluyor. "
     "Üstteki pencere %99,6 opak yapılırsa bu olmuyor; gözle fark edilmez.", None),
)


DEPO = "TheBurzzz/alfa2-panel"
UYGULAMA_SAYFASI = f"https://github.com/{DEPO}/blob/main/telefon/Alfa2-Panel.apk"


def surum_sayi(m):
    """'4.6' -> (4, 6)"""
    return tuple(int(x) for x in re.findall(r"\d+", m)[:3]) or (0,)


class Guncelleme:
    """GitHub'daki son sürümü bulur, indirir, programı kendisiyle değiştirir"""

    ADRES = f"https://api.github.com/repos/{DEPO}/releases/latest"

    @staticmethod
    def son():
        """(sürüm, indirme adresi, boy, sha256) ya da None"""
        try:
            c = requests.get(Guncelleme.ADRES, timeout=20, headers={"Accept": "application/vnd.github+json"})
            c.raise_for_status()
            v = c.json()
            etiket = str(v.get("tag_name") or "").lstrip("vV")
            for d in v.get("assets") or []:
                if str(d.get("name") or "").lower().endswith(".exe") and d.get("browser_download_url"):
                    ozet = str(d.get("digest") or "")
                    return etiket, d["browser_download_url"], int(d.get("size") or 0), ozet[7:] if ozet.startswith("sha256:") else ""
        except Exception as e:
            LOG.warning("güncelleme bakılamadı: %s", e)
        return None

    @staticmethod
    def yeni_var():
        """Daha yeni sürüm varsa son() sonucu"""
        s = Guncelleme.son()
        return s if s and surum_sayi(s[0]) > surum_sayi(SURUM) else None

    @staticmethod
    def indir(surum, ilerleme=None):
        """Yeni exe'yi geçici klasöre indir, eksiksiz indiğini doğrula, yolunu döndür"""
        _, adres, boy, ozet = surum
        hedef = os.path.join(tempfile.gettempdir(), "Alfa2Panel.yeni.exe")
        n, h = 0, hashlib.sha256()
        with requests.get(adres, stream=True, timeout=120) as c:
            c.raise_for_status()
            top = boy or int(c.headers.get("Content-Length") or 0)
            with open(hedef, "wb") as f:
                for parca in c.iter_content(1 << 16):
                    f.write(parca)
                    h.update(parca)
                    n += len(parca)
                    if ilerleme and top:
                        ilerleme(min(1, n / top))
        if n < 1_000_000 or (boy and n != boy) or (ozet and h.hexdigest() != ozet):
            raise OSError("dosya eksik ya da bozuk indi")
        return hedef

    # Yollar ortam değişkeniyle geçer, Türkçe karakterli klasörde de çalışır.
    # copy dosyayı silmeden üzerine yazar; olmazsa eski sürüm geri konup açılır.
    BETIK = "\r\n".join((
        "@echo off", "set N=0",
        'copy /y /b "%ALFA_EXE%" "%ALFA_EXE%.yedek" >nul 2>&1',
        ":bekle", "ping -n 2 127.0.0.1 >nul",
        'copy /y /b "%ALFA_YENI%" "%ALFA_EXE%" >nul 2>&1',
        "if errorlevel 1 goto olmadi",
        'fc /b "%ALFA_YENI%" "%ALFA_EXE%" >nul 2>&1',
        "if not errorlevel 1 goto tamam",
        ":olmadi", "set /a N+=1", "if %N% lss 30 goto bekle",
        'if exist "%ALFA_EXE%.yedek" copy /y /b "%ALFA_EXE%.yedek" "%ALFA_EXE%" >nul 2>&1',
        ":tamam",
        'del /q "%ALFA_YENI%" "%ALFA_EXE%.yedek" >nul 2>&1',
        'start "" "%ALFA_EXE%" %ALFA_ARG%', 'del "%~f0"', ""))

    @staticmethod
    def degistir(yeni, exe=None, gizli=False):
        """Program kapanır kapanmaz yerine yenisini koyup açan betiği başlat"""
        bat = os.path.join(tempfile.gettempdir(), "alfa2_guncelle.bat")
        with open(bat, "w", encoding="ascii", newline="") as f:
            f.write(Guncelleme.BETIK)
        # Yeni kopya, kapanan programın geçici klasörünü aramasın
        ortam = {a: v for a, v in os.environ.items() if not a.startswith(("_PYI", "_MEI", "TCL_", "TK_"))}
        ortam.update(ALFA_YENI=yeni, ALFA_EXE=exe or os.path.abspath(sys.executable), ALFA_ARG="--gizli" if gizli else "")
        return subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000, close_fds=True,
                                cwd=tempfile.gettempdir(), env=ortam)


def dolphin_hazir(bitis, iptal):
    """Dolphin Anty'nin yerel API'si cevap verene kadar bekle"""
    while time.time() < bitis and not iptal.is_set():
        try:
            requests.get(f"{DOLPHIN_API}/browser_profiles", timeout=4)
            return True
        except Exception:
            time.sleep(2)
    return False


def dolphin_baslat(kapali, iptal, isaret=lambda: None):
    """Verilen (ad, kimlik) profillerini Dolphin'in yerel API'sinden başlat"""
    if not kapali:
        LOG.info("dolphin: bütün profillerin penceresi zaten açık")
        return 0
    if not dolphin_hazir(time.time() + 90, iptal):
        LOG.warning("dolphin: yerel API cevap vermedi, profiller elle başlatılmalı")
        return 0
    for ad, kimlik in kapali:
        if iptal.is_set():
            LOG.info("dolphin: açma bırakıldı")
            return 0
        for deneme in range(3):
            isaret()
            try:
                c = requests.get(f"{DOLPHIN_API}/browser_profiles/{kimlik}/start", params={"automation": 0}, timeout=180)
                LOG.info("dolphin %s (%s): %s %s", ad, kimlik, c.status_code, c.text[:160].replace("\n", " "))
                if c.ok and '"success":false' not in c.text.replace(" ", ""):
                    break
            except Exception as e:
                LOG.warning("dolphin %s başlatılamadı: %s", ad, e)
            if iptal.wait(5):           # az önce kapanan profil hâlâ kaydediliyor olabilir
                return 0
        isaret()
        iptal.wait(3)
    return len(kapali)


def veri(ad):
    """Programla gelen dosyanın yolu"""
    return os.path.join(KOK, "veri", ad)


def log_kur():
    """Kayıt dosyasını hazırla"""
    os.makedirs(KAYIT, exist_ok=True)
    LOG.setLevel(logging.INFO)
    d = RotatingFileHandler(LOG_YOLU, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    d.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOG.addHandler(d)


class Ayar(dict):
    """Kalıcı ayarlar"""

    @classmethod
    def yukle(cls):
        """Ayar dosyasını oku, yoksa eski sürümden taşı"""
        a = cls(json.loads(json.dumps(VARSAYILAN)))
        okunan = _json_oku(AYAR_YOLU)
        if okunan:
            a.update({k: v for k, v in okunan.items() if k in VARSAYILAN and isinstance(v, type(VARSAYILAN[k]))})
            if okunan.get("uyutma") is False and "uyanik" not in okunan:
                a["uyanik"] = 0
        if not kopru.kod_gecerli(a["kod"]):
            a["kod"], a["telefon"], a["itme_adres"] = kopru.kod_uret(), "", ""
        if not a["itme_anahtar"]:
            a["itme_anahtar"], a["itme_adres"] = kopru.Itici.uret(), ""
        a.kaydet()
        return a

    def kaydet(self):
        """Ayarları güvenli biçimde yaz"""
        try:
            os.makedirs(VERI, exist_ok=True)
            gecici = AYAR_YOLU + ".yeni"
            with open(gecici, "w", encoding="utf-8") as f:
                json.dump(self, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(gecici, AYAR_YOLU)
        except OSError as e:
            LOG.error("ayar yazılamadı: %s", e)
        acilis_kaydi(self["acilista"])


def acilis_kaydi(acik, komut=None, ad="Alfa2 Panel"):
    """Windows oturumu açılınca program simge olarak başlasın ya da başlamasın"""
    if not NT or not (komut or getattr(sys, "frozen", False)):
        return
    import winreg
    komut = komut or f'"{os.path.abspath(sys.executable)}" --gizli'
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
            try:
                var = winreg.QueryValueEx(k, ad)[0]
            except FileNotFoundError:
                var = None
            if acik and var != komut:
                winreg.SetValueEx(k, ad, 0, winreg.REG_SZ, komut)
                LOG.info("Windows açılışına eklendi")
            elif not acik and var is not None:
                winreg.DeleteValue(k, ad)
                LOG.info("Windows açılışından çıkarıldı")
    except OSError as e:
        LOG.warning("Windows açılış kaydı yazılamadı: %s", e)


def kota_bitis(kota, an):
    """Bütün hesapların bugünkü süresi dolduysa yenileneceği an (gece yarısı), yoksa 0"""
    t = time.localtime(an)
    if any(kota.get(ad) != time.strftime("%Y-%m-%d", t) for ad in Duzen.HEDEF):
        return 0
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, 0, 0, 0, 0, 0, -1))


def _json_oku(yol):
    try:
        with open(yol, "r", encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


class _BaslikBilgi(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
    ]


class _Flas(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
        ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD),
    ]


class Ekran:
    """Windows pencereleri: bakmak, bir de üsttekini saydamlaştırmak"""

    SINIFLAR = {"Chrome_WidgetWin_1", "MozillaWindowClass", "ApplicationFrameWindow"}
    KABUK = {
        "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow",
        "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow", "TopLevelWindowForOverflowXamlIsland",
    }
    BASKA = {
        "discord.exe", "claude.exe", "spotify.exe", "slack.exe", "whatsapp.exe", "telegram.exe", "code.exe",
        "teams.exe", "ms-teams.exe", "steamwebhelper.exe", "notion.exe", "obsidian.exe", "kendisi",
    }

    def __init__(self):
        self.u = u = ctypes.WinDLL("user32", use_last_error=True)
        self.g = g = ctypes.WinDLL("gdi32", use_last_error=True)
        self.k = k = ctypes.WinDLL("kernel32", use_last_error=True)
        H, B, I, D = wintypes.HWND, wintypes.BOOL, ctypes.c_int, wintypes.HDC
        self.CB = ctypes.WINFUNCTYPE(B, H, wintypes.LPARAM)
        for f, don, arg in (
            (u.EnumWindows, B, [self.CB, wintypes.LPARAM]),
            (u.IsWindow, B, [H]), (u.IsWindowVisible, B, [H]), (u.IsIconic, B, [H]), (u.IsHungAppWindow, B, [H]),
            (u.GetWindowTextW, I, [H, wintypes.LPWSTR, I]), (u.GetClassNameW, I, [H, wintypes.LPWSTR, I]),
            (u.GetWindowThreadProcessId, wintypes.DWORD, [H, ctypes.POINTER(wintypes.DWORD)]),
            (u.GetClientRect, B, [H, ctypes.POINTER(wintypes.RECT)]),
            (u.ClientToScreen, B, [H, ctypes.POINTER(wintypes.POINT)]),
            (u.WindowFromPoint, H, [wintypes.POINT]), (u.GetAncestor, H, [H, wintypes.UINT]),
            (u.GetDC, D, [H]), (u.ReleaseDC, I, [H, D]), (u.PrintWindow, B, [H, D, wintypes.UINT]),
            (u.GetWindowLongW, ctypes.c_long, [H, I]), (u.SetWindowLongW, ctypes.c_long, [H, I, ctypes.c_long]),
            (u.SetLayeredWindowAttributes, B, [H, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD]),
            (u.GetLayeredWindowAttributes, B, [H, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.BYTE), ctypes.POINTER(wintypes.DWORD)]),
            (u.FlashWindowEx, B, [ctypes.POINTER(_Flas)]),
            (u.OpenInputDesktop, wintypes.HANDLE, [wintypes.DWORD, B, wintypes.DWORD]),
            (u.CloseDesktop, B, [wintypes.HANDLE]),
            (u.GetUserObjectInformationW, B, [wintypes.HANDLE, I, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]),
            (g.CreateCompatibleDC, D, [D]), (g.CreateCompatibleBitmap, wintypes.HBITMAP, [D, I, I]),
            (g.SelectObject, wintypes.HGDIOBJ, [D, wintypes.HGDIOBJ]), (g.DeleteObject, B, [wintypes.HGDIOBJ]),
            (g.DeleteDC, B, [D]), (g.BitBlt, B, [D, I, I, I, I, D, I, I, wintypes.DWORD]),
            (g.GetDIBits, I, [D, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]),
            (k.OpenProcess, wintypes.HANDLE, [wintypes.DWORD, B, wintypes.DWORD]),
            (k.QueryFullProcessImageNameW, B, [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]),
            (k.CloseHandle, B, [wintypes.HANDLE]), (k.SetThreadExecutionState, wintypes.DWORD, [wintypes.DWORD]),
        ):
            f.restype, f.argtypes = don, arg

    def baslik(self, h):
        """Pencerenin adı"""
        t = ctypes.create_unicode_buffer(300)
        self.u.GetWindowTextW(h, t, 300)
        return t.value

    def sinif(self, h):
        """Pencerenin sınıf adı"""
        s = ctypes.create_unicode_buffer(120)
        self.u.GetClassNameW(h, s, 120)
        return s.value

    def program(self, h):
        """Pencereyi açan programın dosya adı"""
        pid = wintypes.DWORD()
        self.u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value == os.getpid():
            return "kendisi"
        p = self.k.OpenProcess(0x1000, False, pid.value)
        if not p:
            return ""
        try:
            n = wintypes.DWORD(600)
            t = ctypes.create_unicode_buffer(600)
            return os.path.basename(t.value).lower() if self.k.QueryFullProcessImageNameW(p, 0, t, ctypes.byref(n)) else ""
        finally:
            self.k.CloseHandle(p)

    def pencereler(self, anahtar):
        """Adında anahtar geçen tarayıcı pencereleri: [(kimlik, ad)]"""
        sonuc = []

        def bak(h, _):
            if self.u.IsWindowVisible(h):
                b = self.baslik(h)
                if anahtar in kucult(b):
                    s = ctypes.create_unicode_buffer(120)
                    self.u.GetClassNameW(h, s, 120)
                    if s.value in self.SINIFLAR and self.program(h) not in self.BASKA:
                        sonuc.append((h, b))
            return True

        self.u.EnumWindows(self.CB(bak), 0)
        return sonuc

    def var(self, h):
        """Pencere hâlâ açık mı"""
        return bool(self.u.IsWindow(h) and self.u.IsWindowVisible(h))

    def kucuk(self, h):
        """Pencere simge durumunda mı"""
        return bool(self.u.IsIconic(h))

    def donuk(self, h):
        """Windows pencereyi yanıt vermiyor sayıyor mu"""
        return bool(self.u.IsHungAppWindow(h))

    def kutu(self, h):
        """İçerik alanının ekrandaki yeri: x, y, genişlik, yükseklik"""
        r, p = wintypes.RECT(), wintypes.POINT(0, 0)
        self.u.GetClientRect(h, ctypes.byref(r))
        self.u.ClientToScreen(h, ctypes.byref(p))
        return p.x, p.y, r.right, r.bottom

    def gorunen(self, h, x, y, w, yk):
        """Verilen alanın ne kadarı başka pencereyle örtülmeden görünüyor (0-1)"""
        var = top = 0
        for i in range(6):
            for j in range(5):
                p = wintypes.POINT(int(x + w * (i + .5) / 6), int(y + yk * (j + .5) / 5))
                top += 1
                var += self.u.GetAncestor(self.u.WindowFromPoint(p), 2) == h
        return var / top

    def ustteki(self, h, x, y, w, yk):
        """Verilen alanın üstünü kapatan, başka programlara ait pencereler"""
        bulunan = []
        for i in range(6):
            for j in range(5):
                p = wintypes.POINT(int(x + w * (i + .5) / 6), int(y + yk * (j + .5) / 5))
                u = self.u.GetAncestor(self.u.WindowFromPoint(p), 2)
                if u and u != h and u not in bulunan and self.program(u) not in ("", "kendisi") and self.sinif(u) not in self.KABUK:
                    bulunan.append(u)
        return bulunan

    def saydam(self, h):
        """Pencereyi gözle görünmeyecek kadar saydam yap (tarayıcılar tam opak olmayan pencereyi örtme saymaz)"""
        KATMAN, STIL, ALFA = 0x00080000, -20, 2
        ex = self.u.GetWindowLongW(h, STIL)
        if ex & KATMAN:
            renk, a, bayrak = wintypes.DWORD(), wintypes.BYTE(), wintypes.DWORD()
            if not self.u.GetLayeredWindowAttributes(h, ctypes.byref(renk), ctypes.byref(a), ctypes.byref(bayrak)):
                return False                      # kendi çizimini yapıyor, karışma
            if not bayrak.value & ALFA or a.value < 255:
                return False                      # zaten saydam ya da renk anahtarı kullanıyor
        else:
            self.u.SetWindowLongW(h, STIL, ex | KATMAN)
        return bool(self.u.SetLayeredWindowAttributes(h, 0, 254, ALFA))

    def yakala(self, h, kutu, pencereden):
        """Pencerenin görüntüsü (RGB) ya da None"""
        x, y, w, yk = kutu
        e = self.u.GetDC(None)
        d = self.g.CreateCompatibleDC(e)
        b = self.g.CreateCompatibleBitmap(e, w, yk)
        try:
            eski = self.g.SelectObject(d, b)
            ok = self.u.PrintWindow(h, d, 3) if pencereden else self.g.BitBlt(d, 0, 0, w, yk, e, x, y, 0x00CC0020)
            self.g.SelectObject(d, eski)
            if not ok:
                return None
            i = _BaslikBilgi(biSize=ctypes.sizeof(_BaslikBilgi), biWidth=w, biHeight=-yk, biPlanes=1, biBitCount=32)
            t = ctypes.create_string_buffer(w * yk * 4)
            if self.g.GetDIBits(d, b, 0, yk, t, ctypes.byref(i), 0) != yk:
                return None
            return Image.frombuffer("RGB", (w, yk), t, "raw", "BGRX", 0, 1)
        finally:
            self.g.DeleteObject(b)
            self.g.DeleteDC(d)
            self.u.ReleaseDC(None, e)

    def kilitli(self):
        """Oturum kilitli ya da ekran koruyucu açık mı"""
        m = self.u.OpenInputDesktop(0, False, 0x0001)
        if not m:
            return True
        try:
            t, n = ctypes.create_unicode_buffer(64), wintypes.DWORD()
            if not self.u.GetUserObjectInformationW(m, 2, t, 128, ctypes.byref(n)):
                return False
            return t.value.lower() != "default"
        finally:
            self.u.CloseDesktop(m)

    def uyutma(self, acik):
        """Bu iş parçacığı sürdükçe bilgisayarın uyumasını engelle ya da serbest bırak"""
        self.k.SetThreadExecutionState(0x80000001 if acik else 0x80000000)

    def ekrani_ac(self):
        """Uykudaki ekranı aç; kapalı ekranda tarayıcı oyunu çizmeyebilir"""
        self.u.mouse_event(0x0001, 1, 0, 0, 0)
        self.u.mouse_event(0x0001, 0xFFFFFFFF, 0, 0, 0)

    def dikkat(self, h):
        """Görev çubuğunda yanıp sön"""
        self.u.FlashWindowEx(ctypes.byref(_Flas(ctypes.sizeof(_Flas), h, 0x0000000E, 6, 0)))


def kucult(m):
    """Türkçe harfleri bozmadan küçük harfe çevir"""
    return m.replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")


def parlak(im):
    """En parlak kanala göre gri resim"""
    r, g, b = im.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def gri(im):
    """En parlak kanala göre gri dizi"""
    return np.asarray(parlak(im), dtype=np.float32)


def _birim(h):
    h = h - h.mean()
    return h / max(float(np.sqrt((h * h).sum())), 1e-6)


def _fft_boy(n):
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0:
                m //= p
        if m == 1:
            return n
        n += 1


class PanelBulucu:
    """Balık Botu panelini yeri ve boyu ne olursa olsun bulur"""

    W, H, KABA = 478, 279, 176
    DEGISKEN = (
        (404, 29, 473, 45), (261, 51, 467, 74), (361, 73, 466, 95), (259, 121, 467, 145), (150, 58, 242, 152),
        (21, 63, 32, 74), (21, 98, 32, 109), (21, 134, 32, 145), (21, 198, 32, 209), (21, 222, 32, 233),
        (21, 247, 32, 258), (259, 147, 467, 240), (257, 239, 469, 269),
    )

    def __init__(self, ornek):
        self.ornek = parlak(ornek.convert("RGB"))
        m = np.full((self.H, self.W), 255, np.uint8)
        for x0, y0, x1, y1 in self.DEGISKEN:
            m[y0:y1, x0:x1] = 0
        self.maske = Image.fromarray(m)
        self.kaba = {}
        self.dw, self.dh = self.W // 2, self.H // 2
        self.dt, self.dtn, self.dm = self._sablon(self.dw, self.dh, .95)
        self.dn = float(self.dm.sum())

    def _sablon(self, w, h, sinir):
        t = np.asarray(self.ornek.resize((w, h), Image.BOX), np.float32)
        m = np.asarray(self.maske.resize((w, h), Image.BOX), np.float32) / 255
        m = np.where(m > sinir, 1.0, 0.0).astype(np.float32)
        d = (t - (t * m).sum() / m.sum()) * m
        return d, float(np.sqrt((d * d).sum())), m

    def skor(self, g, x, y, s):
        """Panelin verilen yerde olma benzerliği (0-1)"""
        k = (x, y, x + self.W * s, y + self.H * s)
        if k[0] < 0 or k[1] < 0 or k[2] > g.width or k[3] > g.height:
            return 0.0
        a = np.asarray(g.resize((self.dw, self.dh), Image.BOX if s > .5 else Image.BICUBIC, box=k), np.float32)
        ort = float((a * self.dm).sum()) / self.dn
        v = float((a * a * self.dm).sum()) - self.dn * ort * ort
        return float((a * self.dt).sum() / (np.sqrt(v) * self.dtn)) if v > 1e-3 else 0.0

    def bul(self, g, esik=.55, yakin=None):
        """(x, y, ölçek, benzerlik) ya da None; yakin verilirse yalnızca o ölçeğin çevresine bakar"""
        W, H = g.size
        if W < 160 or H < 110:
            return None
        k = min(1.0, self.KABA / H)
        kw, kh = max(16, round(W * k)), max(16, round(H * k))
        kx, ky = W / kw, H / kh
        a = np.asarray(g.resize((kw, kh), Image.BOX), np.float32)
        a = a - a.mean()
        if yakin:
            olcekler = np.array([yakin * 2 / (kx + ky) * o for o in (.97, .985, 1.0, 1.015, 1.03)])
        else:
            olcekler = np.geomspace(.22 * kh / self.H, .985 * kh / self.H, 48)
        fs = (_fft_boy(kh + int(self.H * olcekler[-1]) + 2), _fft_boy(kw + int(min(self.W * olcekler[-1], kw)) + 2))
        F, F2 = rfft2(a, fs), rfft2(a * a, fs)
        aday = []
        for sk in olcekler:
            w, h = max(8, round(self.W * sk)), max(8, round(self.H * sk))
            if h > kh or w > kw:
                continue
            if (w, h) not in self.kaba:
                self.kaba[(w, h)] = self._sablon(w, h, .9)
            d, n, m = self.kaba[(w, h)]
            tm = np.conj(rfft2(m, fs))
            yk, xk = kh - h + 1, kw - w + 1
            c = irfft2(F * np.conj(rfft2(d, fs)), fs)[:yk, :xk]
            s1 = irfft2(F * tm, fs)[:yk, :xk]
            s2 = irfft2(F2 * tm, fs)[:yk, :xk]
            alan = float(m.sum())
            v = s2 - s1 * s1 / alan
            r = np.where(v > 4 * alan, c / (np.sqrt(np.maximum(v, 1e-3)) * n), 0)     # düz renkli yer aday olamaz
            yy, xx = divmod(int(r.argmax()), r.shape[1])
            aday.append((float(r[yy, xx]), xx * kx, yy * ky, float(sk) * (kx + ky) / 2))
        en = None
        for _, x, y, s in sorted(aday, reverse=True)[:4]:
            r = self._ince(g, x, y, s)
            if en is None or r[3] > en[3]:
                en = r
        return en if en and en[3] >= esik else None

    def _ince(self, g, x, y, s):
        en = (self.skor(g, x, y, s), x, y, s)
        cx, cy = self.W / 2, self.H / 2
        for dp, ds in ((3.0, .03), (1.5, .015), (.8, .008), (.4, .004), (.2, .002)):
            yon = ((dp, 0, 0), (-dp, 0, 0), (0, dp, 0), (0, -dp, 0), (0, 0, ds), (0, 0, -ds),
                   (dp, dp, 0), (-dp, -dp, 0), (dp, -dp, 0), (-dp, dp, 0))
            for _ in range(6):
                _, x0, y0, s0 = once = en
                mx, my = x0 + cx * s0, y0 + cy * s0
                for dx, dy, o in yon:
                    s1 = s0 * (1 + o)
                    x1, y1 = mx + dx - cx * s1, my + dy - cy * s1
                    k = self.skor(g, x1, y1, s1)
                    if k > en[0]:
                        en = (k, x1, y1, s1)
                if en is once:
                    break
        return float(en[1]), float(en[2]), float(en[3]), float(en[0])


class PanelOkuyucu:
    """Paneldeki sayıları ve durum yazısını okur"""

    K, KT, HH = 4.0, 4.0 / 1.17, 36
    EN = {"d": 21.5, ":": 13.7, ".": 10.6}
    GEN = {"d": 22, ":": 14, ".": 11}
    ALAN = {
        "kalan": (366, 78, 461, 91, "sure"), "yem1": (156, 62, 213.6, 75, "yem"), "yem2": (156, 98, 213.6, 111, "yem"),
        "yem3": (156, 133.5, 213.6, 146.5, "yem"), "atis": (264, 125, 324, 142, "tablo"),
        "tutulan": (331, 125, 394, 142, "tablo"), "kacan": (400, 125, 463, 142, "tablo"),
    }
    KALIP = {
        "sure": ("d:dd:dd", "dd:dd:dd", "dd:dd", "d:dd"),
        "yem": ("d", "dd", "ddd", "d.ddd", "dd.ddd", "ddd.ddd"),
        "tablo": ("d", "dd", "ddd", "dddd", "d.ddd", "dd.ddd"),
    }
    ISARET = ((22, 64.5, 31, 73), (22, 99.5, 31, 108), (22, 135.5, 31, 144))
    YAZI = {"durum": (408, 31, 471, 43.5), "dugme": (318, 247.5, 407, 261)}
    MESAJ = (279, 56, 464, 70)
    GUVEN, YAZI_ESIK = {"sure": .58, "yem": .68, "tablo": .68}, {"durum": .80, "dugme": .87}

    def __init__(self, rakam, yazi):
        s = sorted({k.split("_")[0] for k in rakam})
        al = lambda i, c: _birim(np.asarray(rakam[f"{i}_{c}"], np.float32)).ravel()
        self.R = np.stack([al(i, str(d)) for i in s for d in range(10)])
        self.C = {":": np.stack([al(i, "iki") for i in s]), ".": np.stack([al(i, "nokta") for i in s])}
        self.Y = {}
        for ad in self.YAZI:
            self.Y[ad] = [_birim(np.asarray(yazi[k], np.float32)[4:-4, 4:-4]) for k in sorted(yazi) if k.startswith(ad)]

    def kirp(self, im, p, k, x0, y0, x1, y1):
        """Panel biriminde verilen alanı sabit boyda kes"""
        x, y, s = p[:3]
        return im.resize((round((x1 - x0) * k), round((y1 - y0) * k)), Image.BICUBIC,
                         box=(x + x0 * s, y + y0 * s, x + x1 * s, y + y1 * s))

    @staticmethod
    def norm(a):
        """Arka planı 0, yazıyı 1 yap"""
        lo, hi = float(np.median(a)), float(a.max())
        return np.clip((a - lo) / max(18.0, hi - lo), 0, 1)

    def sayi(self, a, tur, ip=None):
        """Rakamları oku: (metin, güven, yer). Önce bir önceki bakıştaki yeri dener"""
        a = np.pad(a, 14)
        xs, ys = np.where(a.max(axis=0) > .35)[0], np.where(a.max(axis=1) > .45)[0]
        if not len(xs) or not len(ys):
            return "", 0.0, None
        x0, x1, cy, en = int(xs[0]), int(xs[-1]) + 1, (ys[0] + ys[-1] + 1) / 2, ("", 0.0, None)
        if ip and x0 >= ip[1] - sum(self.EN[c] for c in ip[0]) - 3 and x1 <= ip[1] + 4:
            m, g = self._dizi(a, *ip)
            if g >= .84:
                return m, g, ip
        for kalip in self.KALIP[tur]:
            gen = sum(self.EN[c] for c in kalip)
            if not gen - 9 <= x1 - x0 <= gen + 4:
                continue
            for xr in range(x1 - 1, x1 + 5):
                for dy in (-2, -1, 0, 1, 2):
                    y = int(round(cy - self.HH / 2 + dy))
                    if 0 <= y <= a.shape[0] - self.HH:
                        m, g = self._dizi(a, kalip, xr, y)
                        if g > en[1]:
                            en = (m, g, (kalip, xr, y))
        return en

    def _dizi(self, a, kalip, xr, y):
        """Verilen yerde verilen kalıba göre oku"""
        x, puan, cik = float(xr), [], []
        for c in reversed(kalip):
            x -= self.EN[c]
            xi = int(round(x))
            if xi < 0:
                return "", 0.0
            h = _birim(a[y:y + self.HH, xi:xi + self.GEN[c]]).ravel()
            if c == "d":
                r = (self.R @ h).reshape(-1, 10).max(axis=0)
                j = int(r.argmax())
                t, r[j] = float(r[j]), -1
                puan.append(t if t - r.max() > .03 else t * .5)
                cik.append(str(j))
            else:
                puan.append(float((self.C[c] @ h).max()))
                cik.append(c)
        return "".join(reversed(cik)), (sum(puan) / len(puan) + min(puan)) / 2

    def yazi_skoru(self, a, ad, ip=None):
        """Yazının beklenen kelimeye benzerliği: (benzerlik, yer)"""
        en = (0.0, None)
        if ip:
            n, dy, dx = ip
            h, w = self.Y[ad][n].shape
            g = float((_birim(a[dy:dy + h, dx:dx + w]) * self.Y[ad][n]).sum())
            if g >= self.YAZI_ESIK[ad] + .05:
                return g, ip
        for n, t in enumerate(self.Y[ad]):
            h, w = t.shape
            for dy in range(a.shape[0] - h + 1):
                for dx in range(a.shape[1] - w + 1):
                    g = float((_birim(a[dy:dy + h, dx:dx + w]) * t).sum())
                    if g > en[0]:
                        en = (g, (n, dy, dx))
        return en


def sureye(m):
    """'5:23:20' -> saniye"""
    t = 0
    for p in m.split(":"):
        t = t * 60 + int(p)
    return t


@dataclass
class Okuma:
    """Bir pencereye tek bakışın sonucu"""
    an: float
    olgu: str
    calisiyor: bool = None
    kalan: int = None
    yem: int = None
    atis: int = None
    tutulan: int = None
    kacan: int = None
    yazi: str = ""
    ortulu: bool = False
    ufak: bool = False
    kirmizi: bool = False


class SablonBulucu(PanelBulucu):
    """Herhangi bir şablonu pencerede, yeri ve ölçeği ne olursa olsun arar"""

    def __init__(self, ornek, degisken=()):
        self.W, self.H = ornek.size
        self.DEGISKEN = degisken
        super().__init__(ornek)


class DugmeBulucu(SablonBulucu):
    """Küçük bir düğmeyi tam çözünürlükte arar; ölçeği pencere genişliğinden tahmin eder"""

    KABA = 4000
    REF = 951                 # şablonun kesildiği oyun genişliği

    def __init__(self, ornek, aralik=(1.0, .9, 1.1, .8, 1.25), degisken=(), esik=.85, nokta=None):
        self.aralik, self.esik = aralik, esik
        self.nokta = nokta or (ornek.size[0] / 2, ornek.size[1] / 2)      # tıklanacak yer
        super().__init__(ornek, degisken)

    def ara(self, g, esik=None):
        """(x, y, ölçek, benzerlik) ya da None"""
        esik = self.esik if esik is None else esik
        tahmin, en = g.size[0] / self.REF, None
        for c in self.aralik:
            r = self.bul(g, esik=0, yakin=tahmin * c)
            if r and (en is None or r[3] > en[3]):
                en = r
                if r[3] >= max(.9, esik):
                    break
        return en if en and en[3] >= esik else None


class KutuBulucu:
    """Oyunun açtığı bilgi pencerelerini (Sürüm Notları, Günlük Giriş Ödülü) bulur; verdiği yer çarpı düğmesinin ortasıdır.
    Yer ve boy ezberlenmez: önce kırmızı başlık çubuğu, sonra içindeki yazı, sonra aynı çubuğun sağındaki çarpı aranır"""

    ADLAR = {"surum": "Sürüm Notları", "odul": "Günlük Giriş Ödülü"}
    CUBUK = 23                # şablonların kesildiği ekranda başlık çubuğunun kalınlığı
    ESIK, CARPI = .74, .74

    def __init__(self):
        ac = lambda ad: SablonBulucu(Image.open(veri(ad + ".png")))
        self.carpi, self.yazi = ac("carpi"), {ad: ac(ad) for ad in self.ADLAR}
        for b in (self.carpi, *self.yazi.values()):
            b.KABA = 4000

    def _cubuklar(self, kirmizi):
        """[(üst, alt)]: enine uzanan kırmızı çubuklar"""
        dolu = np.flatnonzero(kirmizi.mean(axis=1) > .07)
        if not len(dolu):
            return []
        grup = np.split(dolu, np.flatnonzero(np.diff(dolu) > 2) + 1)
        return [(int(s[0]), int(s[-1]) + 1) for s in grup if 7 <= len(s) <= .05 * len(kirmizi)]       # daha kalını düğme ya da manzaradır

    @staticmethod
    def _tara(b, g, olcek):
        """Tahmini ölçeğin çevresinde en benzeyen yer"""
        en = None
        for c in (1.0, .92, 1.08):
            r = b.bul(g, esik=0, yakin=olcek * c)
            if r and (en is None or r[3] > en[3]):
                en = r
            if en and en[3] >= .84:
                break
        return en

    def bul(self, im):
        """[(ad, x, y)]: açık bilgi pencereleri ve çarpılarının ortası"""
        a = np.asarray(im, np.int16)
        r, y, m = a[..., 0], a[..., 1], a[..., 2]
        kirmizi, g, sonuc = (r > 45) & (r > 2 * y) & (r > 2.5 * m), None, []
        for ust, alt in self._cubuklar(kirmizi):
            g = g or parlak(im)
            h, orta = alt - ust, (ust + alt) / 2
            pay = max(h, (112 - h) // 2 + 1)             # bulucu bundan alçak resme bakmaz
            y0 = max(0, min(ust - pay, im.height - h - 2 * pay))
            serit = g.crop((0, y0, im.width, min(im.height, y0 + h + 2 * pay)))
            for ad, b in self.yazi.items():
                t = self._tara(b, serit, h / self.CUBUK)
                if not t or t[3] < self.ESIK or abs(t[1] + y0 + b.H * t[2] / 2 - orta) > .3 * h:
                    continue
                sag, s = int(t[0] + b.W * t[2]), t[2]
                kalan = Image.new("L", serit.size)       # çarpıyı yalnız yazının sağında ara
                kalan.paste(serit.crop((sag, 0, serit.width, serit.height)), (sag, 0))
                while True:
                    c = self._tara(self.carpi, kalan, s)
                    if not c or c[3] < self.CARPI:
                        break
                    cx, cy = c[0] + self.carpi.W * c[2] / 2, c[1] + self.carpi.H * c[2] / 2
                    ara = kirmizi[int(orta - h / 4):int(orta + h / 4) + 1, sag + 2:int(c[0]) - 1]
                    if abs(cy + y0 - orta) <= .3 * h and ara.size and ara.mean() > .6:
                        sonuc.append((ad, cx, cy + y0))
                        break
                    kalan.paste(0, (int(c[0]), int(c[1]), int(cx * 2 - c[0]) + 1, int(cy * 2 - c[1]) + 1))
        return sonuc


# karakter kutusunda hesaba göre değişen yerler: portre, krallık/lonca, isim, seviye, süre, statlar
KARAKTER_DEGISKEN = ((18, 12, 76, 50), (88, 12, 170, 45), (46, 59, 155, 71), (40, 80, 155, 93), (75, 100, 155, 114), (30, 122, 155, 210))
_giris_bulucu = {}


def panel_bulucu():
    """Oyundaki Balık Botu panelini arayan bulucu"""
    if "panel" not in _giris_bulucu:
        _giris_bulucu["panel"] = PanelBulucu(Image.open(veri("panel.png")))
    return _giris_bulucu["panel"]


def kutu_bulucu():
    """Sürüm Notları ve Günlük Giriş Ödülü pencerelerini arayan bulucu"""
    if "kutu" not in _giris_bulucu:
        _giris_bulucu["kutu"] = KutuBulucu()
    return _giris_bulucu["kutu"]


def giris_bulucu(ad):
    """Giriş ekranlarını arayan bulucular (ilk istendiğinde kurulur)"""
    if ad not in _giris_bulucu:
        im = Image.open(veri(ad + ".png"))
        if ad == "balikbotu":
            _giris_bulucu[ad] = DugmeBulucu(im)
        elif ad == "legal":
            # kısayolun yazısı hesaba göre değişir: yalnız çerçeve, elmas, F1 rozeti ve × eşleşir
            # "Kayıtlı Hesaplar" başlığı + kısayol; hesap adı yazısı maskeli, tıklama kısayolun ortasına
            _giris_bulucu[ad] = DugmeBulucu(im, (1.0, .9, 1.1, .75, 1.25, .6, 1.5), ((38, 42, 146, 62),), .80, (111, 51))
        else:
            _giris_bulucu[ad] = SablonBulucu(im, KARAKTER_DEGISKEN if ad == "karakter" else ())
    return _giris_bulucu[ad]


class Goz:
    """Pencereye bakar, paneli bulur, okur"""

    ENAZ = .58

    def __init__(self, ekran):
        self.ekran = ekran
        self.bulucu = PanelBulucu(Image.open(veri("panel.png")))
        with np.load(veri("rakam.npz")) as r, np.load(veri("yazi.npz")) as y:
            self.oku = PanelOkuyucu({k: r[k] for k in r}, {k: y[k] for k in y})
        self.bellek = {}
        self.tesseract = next((t for t in (
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe") if os.path.exists(t)), "")

    def yoklama(self):
        """Okuyucuyu programla gelen örnek panelde dene, sonucu kayda yaz"""
        im = Image.open(veri("panel.png")).convert("RGB")
        o = self._oku(im, (0.0, 0.0, 1.0), {"alan": {}}, 0)
        LOG.info("yoklama: çalışıyor %s, kalan %s, yem %s, atış %s, yazı %r", o.calisiyor, o.kalan, o.yem, o.atis, self._yazi(im, (0.0, 0.0, 1.0), {"alan": {}}))

    def unut(self, h):
        """Kapanan pencerenin izini sil"""
        self.bellek.pop(h, None)

    def hemen_ara(self, h):
        """Panelin yeni açıldığı biliniyor: sıradaki bakışta beklemeden ara"""
        b = self.bellek.get(h)
        if b:
            b.update(arama=0.0, tam=0.0, bos=0)

    def bak(self, h, an, kilitli=False):
        """(Okuma, panelin resmi ya da None)"""
        e = self.ekran
        if not e.var(h):
            return Okuma(an, "yok"), None
        if e.kucuk(h):
            return Okuma(an, "kucuk"), None
        k = e.kutu(h)
        if k[2] < 160 or k[3] < 110:
            return Okuma(an, "kucuk"), None
        b = self.bellek.setdefault(h, {"yer": None, "boy": None, "arama": 0.0, "tam": 0.0, "bos": 0, "olcek": None, "alan": {}})
        if b["boy"] != k[2:]:
            b.update(yer=None, boy=k[2:], arama=0.0, tam=0.0, bos=0, olcek=None)
        y = b["yer"]
        alan = k if y is None else (k[0] + y[0], k[1] + y[1], PanelBulucu.W * y[2], PanelBulucu.H * y[2])
        gorunen = 0.0 if kilitli else e.gorunen(h, *alan)
        im = e.yakala(h, k, False) if gorunen > .99 else None
        if im is None or im.convert("L").getextrema()[1] < 8:
            im = None if e.donuk(h) else e.yakala(h, k, True)
        ortulu = gorunen < .01 and (y is None or kilitli or e.gorunen(h, *k) < .01)
        if im is None or im.convert("L").getextrema()[1] < 8:
            return Okuma(an, "gizli", ortulu=True), None
        p = self._yer(im, b, an)
        if p is None:
            return Okuma(an, "panelsiz", ortulu=ortulu), None
        o = self._oku(im, p, b, an)
        o.ortulu = ortulu
        w, yk = PanelBulucu.W * p[2], PanelBulucu.H * p[2]
        return o, im.crop((int(p[0]), int(p[1]), int(p[0] + w) + 1, int(p[1] + yk) + 1))

    def _yer(self, im, b, an):
        y = b["yer"]
        if y is not None:
            x0, y0 = max(0, int(y[0]) - 2), max(0, int(y[1]) - 2)
            x1, y1 = min(im.width, int(y[0] + PanelBulucu.W * y[2]) + 3), min(im.height, int(y[1] + PanelBulucu.H * y[2]) + 3)
            g = parlak(im.crop((x0, y0, x1, y1)))
            if self.bulucu.skor(g, y[0] - x0, y[1] - y0, y[2]) >= .6:
                return y
        if an - b["arama"] < 4:
            return None
        b["arama"] = an
        g, yer = parlak(im), None
        if b["olcek"]:
            yer = self.bulucu.bul(g, yakin=b["olcek"])
        if yer is None and an - b["tam"] >= min(20, 4 * b["bos"]):
            yer = self.bulucu.bul(g)
            b["tam"], b["bos"] = an, 0 if yer else b["bos"] + 1
        b["yer"] = yer
        b["alan"].clear()
        if yer:
            b["olcek"] = yer[2]
        return yer

    def _oku(self, im, p, b, an):
        ok, sayi = self.oku, {}
        for ad, (x0, y0, x1, y1, tur) in ok.ALAN.items():
            a = gri(ok.kirp(im, p, ok.KT if tur == "tablo" else ok.K, x0, y0, x1, y1))
            iz = a.astype(np.uint8).tobytes()
            onceki = b["alan"].get(ad)
            if onceki is None or onceki[0] != iz:
                m, g, ip = ok.sayi(ok.norm(a), tur, onceki and onceki[2])
                onceki = b["alan"][ad] = (iz, m if g >= ok.GUVEN[tur] and p[2] >= self.ENAZ else "", ip or (onceki and onceki[2]))
            sayi[ad] = onceki[1]
        yazilar = {}
        for ad, k in ok.YAZI.items():
            a = gri(ok.kirp(im, p, ok.K, *k))
            iz = (a // 8).astype(np.uint8).tobytes()
            onceki = b["alan"].get(ad)
            if onceki is None or onceki[0] != iz:
                g, ip = ok.yazi_skoru(ok.norm(a), ad, onceki and onceki[2])
                onceki = b["alan"][ad] = (iz, g, ip or (onceki and onceki[2]))
            yazilar[ad] = onceki[1]
        o = Okuma(an, "okundu", calisiyor=any(g >= ok.YAZI_ESIK[ad] for ad, g in yazilar.items()), ufak=p[2] < self.ENAZ)
        o.kalan = sureye(sayi["kalan"]) if sayi["kalan"] else None
        for ad in ("atis", "tutulan", "kacan"):
            setattr(o, ad, int(sayi[ad].replace(".", "")) if sayi[ad] else None)
        yem = []
        for i, k in enumerate(ok.ISARET, 1):
            if float((gri(ok.kirp(im, p, ok.K, *k)) > 120).mean()) > .06:
                yem.append(int(sayi[f"yem{i}"].replace(".", "")) if sayi[f"yem{i}"] else None)
        o.yem = sum(yem) if yem and None not in yem else None
        if not o.calisiyor:
            o.yazi = self._yazi(im, p, b)
            o.kirmizi = self._kirmizi(im, p)
        return o

    def _kirmizi(self, im, p):
        """Kalan süre kırmızı mı yazılmış (oyun süre bitince kırmızıya çeviriyor)"""
        a = np.asarray(self.oku.kirp(im, p, 4.0, *self.oku.ALAN["kalan"][:4]), np.float32)
        t = a.max(axis=2)
        y = a[t > max(60.0, .55 * float(t.max()))]
        return len(y) > 40 and float(y[:, 0].mean()) > 1.7 * float(y[:, 1].mean())

    def _yazi(self, im, p, b):
        """Bot dururken panelde yazan açıklama"""
        if not self.tesseract:
            return ""
        a = gri(self.oku.kirp(im, p, 5.0, *self.oku.MESAJ))
        iz = (a // 24).astype(np.uint8).tobytes()
        onceki = b["alan"].get("mesaj")
        if onceki is None or onceki[0] != iz:
            r = Image.fromarray((255 * (1 - self.oku.norm(a))).astype(np.uint8))
            t = Image.new("L", (r.width + 40, r.height + 40), 255)
            t.paste(r, (20, 20))
            s = io.BytesIO()
            t.save(s, "PNG")
            onceki = b["alan"]["mesaj"] = (iz, self._tesseract(s.getvalue()))
        return onceki[1]

    def _tesseract(self, png):
        try:
            r = subprocess.run(
                [self.tesseract, "stdin", "stdout", "-l", "tur", "--psm", "7", "--tessdata-dir", os.path.join(KOK, "veri"),
                 "-c", "tessedit_create_tsv=1"],
                input=png, capture_output=True, timeout=10, creationflags=0x08004000 if NT else 0)
            kel = []
            for s in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
                p = s.split("\t")
                if len(p) == 12 and p[11].strip() and float(p[10]) >= 0:
                    kel.append((float(p[10]), p[11].strip()))
            metin = " ".join(k for _, k in kel)
            iyi = kel and sum(g for g, _ in kel) / len(kel) >= 70 and len(re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü]", "", metin)) >= 4
            return metin if iyi else ""
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            LOG.warning("yazı okunamadı: %s", e)
            return ""


SORUN = {"durdu", "yem_bitti", "takildi", "dondu", "panelsiz", "okunamiyor", "ufak", "kapandi", "kucuk"}
ONAY = {
    "calisiyor": (3, 2), "durdu": (8, 3), "yem_bitti": (8, 3), "sure_doldu": (8, 3), "takildi": (0, 1), "dondu": (0, 1),
    "gizli": (6, 2), "panelsiz": (90, 2), "okunamiyor": (90, 2), "ufak": (60, 2), "kapandi": (6, 2), "kucuk": (20, 2),
}
DURUM_YAZI = {
    "araniyor": "Bakılıyor", "kapali": "Bot kapalı", "calisiyor": "Çalışıyor", "durdu": "Durdu", "yem_bitti": "Yem bitti",
    "sure_doldu": "Süre doldu", "takildi": "Olta atmıyor", "dondu": "Sayfa dondu", "gizli": "Üstü kapalı",
    "panelsiz": "Panel yok", "okunamiyor": "Okunamıyor", "ufak": "Pencere ufak", "kapandi": "Pencere kapandı", "kucuk": "Küçültülmüş",
}


@dataclass
class Olay:
    """Telefona ya da listeye gidecek haber"""
    tur: str
    ad: str
    an: float
    durum: str = ""
    baslangic: float = 0.0
    yazi: str = ""
    kalan: int = None
    yem: int = None
    dakika: int = 0
    foto: object = None
    hedef: str = ""


class BotTakip:
    """Tek bir botun durumunu izler, haber gerektiğinde Olay üretir"""

    HATIRLAT, AYNI = (600, 1800), 600
    BOSLUK, DONMA, ORTULU, BAYAT = 20, 60, 300, 40

    def __init__(self, ad, ayar, an, sessiz_bitis):
        self.ad, self.ayar, self.sessiz_bitis = ad, ayar, sessiz_bitis
        self.durum, self.durum_an = "araniyor", an
        self.aday, self.aday_an, self.aday_no = None, an, 0
        self.son = None
        self.son_an = an
        self.kalan = self.yem = self.atis = self.tutulan = self.kacan = self.sayac = None
        self.kalan_an = an
        self.yazi = ""
        self.bekleyen, self.gorulme = {}, {}
        self.ilerleme_an = self.sayac_an = an
        self.calisti = False
        self.alarm_an = 0.0
        self.son_alarm = {}
        self.hatirlatma = 0
        self.gizli_haber = self.yem_haber = self.sure_haber = self.basta_haber = False
        self.sure_bol_an = 0.0
        self.tut = False                # panel düşen botu kendisi geri getiriyor, haberi beklet
        self.yem_izi = collections.deque(maxlen=240)
        self.foto = None

    def _kesin(self, ad, v):
        """Sayıyı ancak üst üste iki kez aynı okununca kabul et"""
        if v is None:
            return False
        if v == getattr(self, ad):
            self.bekleyen.pop(ad, None)
            return False
        if self.bekleyen.get(ad) != v:
            self.bekleyen[ad] = v
            return False
        self.bekleyen.pop(ad)
        setattr(self, ad, v)
        return True

    def isle(self, o, foto=None):
        """Yeni bakışı değerlendir, çıkan olayları döndür"""
        an, olay = o.an, []
        if an - self.son_an > self.BOSLUK or self.son is None:
            self.ilerleme_an = self.sayac_an = an
            self.aday = None
        self.son, self.son_an = o, an
        if foto is not None:
            self.foto = foto
        aday = self._degerlendir(o, an)
        if aday != self.aday:
            self.aday, self.aday_an, self.aday_no = aday, an, 0
        self.aday_no += 1
        if aday and aday != self.durum:
            sure, sayi = ONAY[aday]
            if an - self.aday_an >= sure and self.aday_no >= sayi:
                olay += self._gec(aday, an)
        return olay + self._haberler(an)

    def _degerlendir(self, o, an):
        if o.olgu == "yok":
            return "kapandi"
        if o.olgu == "kucuk":
            return "kucuk"
        if o.olgu == "gizli":
            return "gizli"
        if o.olgu == "panelsiz":
            self.ilerleme_an = self.sayac_an = an
            return "gizli" if o.ortulu else "panelsiz"
        if o.ufak:
            self.ilerleme_an = self.sayac_an = an
            return "ufak"
        if o.kalan is None:
            self.sayac_an = an
        else:
            if o.kalan != self.sayac:
                self.sayac, self.sayac_an = o.kalan, an
            beklenen = None if self.kalan is None else self.kalan - (an - self.kalan_an)
            if beklenen is None or abs(o.kalan - beklenen) <= 6 or self._kalan_yeni(o.kalan, an):
                self.kalan, self.kalan_an = o.kalan, an
        ilerledi = [self._kesin(k, getattr(o, k)) for k in ("yem", "atis", "tutulan", "kacan")]
        for k in ("kalan", "yem", "atis", "tutulan", "kacan"):
            if getattr(o, k) is not None:
                self.gorulme[k] = an
            elif getattr(self, k) is not None and an - self.gorulme.get(k, 0) > self.BAYAT:
                setattr(self, k, None)
        if ilerledi[0]:
            self.yem_izi.append((an, self.yem))
        if any(ilerledi) or (o.atis is None and o.yem is None and o.tutulan is None):
            self.ilerleme_an = an
        if not o.calisiyor:
            self.ilerleme_an = an
            if o.yazi and not kucult(o.yazi).startswith("bot durdu"):
                self.yazi = o.yazi
            if o.kirmizi or (self.kalan is not None and self.kalan <= 90):
                self.kalan, self.kalan_an = min(self.kalan or 0, 90) if not o.kirmizi else 0, an
                return "sure_doldu"
            if o.kalan is None and o.yem is None and o.atis is None:
                return "okunamiyor"
            return "yem_bitti" if self.yem == 0 else "durdu"
        self.yazi = ""
        if self.kalan is not None and self.kalan <= 3:
            return "sure_doldu"
        if an - self.sayac_an >= self.DONMA:
            return "gizli" if o.ortulu else "dondu"
        if an - self.ilerleme_an >= max(2, self.ayar["takilma_dk"]) * 60:
            return "yem_bitti" if self.yem == 0 else "takildi"
        return "calisiyor"

    def _kalan_yeni(self, v, an):
        """Sayaç beklenmedik yere atladıysa üç tutarlı okuma iste"""
        b = self.bekleyen.get("kalan")
        if b and abs(v - (b[0] - (an - b[1]))) <= 6:
            if b[2] >= 2:
                self.bekleyen.pop("kalan")
                return True
            self.bekleyen["kalan"] = (v, an, b[2] + 1)
        else:
            self.bekleyen["kalan"] = (v, an, 1)
        return False

    def _gec(self, yeni, an):
        onceki, self.durum = self.durum, yeni
        onceki_an, self.durum_an = self.durum_an, self.aday_an
        if yeni == "takildi":
            self.durum_an = self.ilerleme_an
        elif yeni == "dondu":
            self.durum_an = self.sayac_an
        LOG.info("%s: %s -> %s | kalan %s yem %s atış %s %s", self.ad, onceki, yeni, self.kalan, self.yem, self.atis, self.yazi)
        olay = []
        if yeni == "calisiyor":
            if self.alarm_an:
                olay.append(self._olay("iyi", an, dakika=max(1, round((an - onceki_an) / 60)) if onceki in SORUN else 0))
            self.calisti = True
            self.alarm_an, self.hatirlatma, self.gizli_haber = 0.0, 0, False
        elif yeni == "sure_doldu" and self.calisti:
            olay.append(self._olay("sure_doldu", an))
            self.alarm_an, self.hatirlatma, self.calisti = 0.0, 0, False
        return olay

    def _haberler(self, an):
        olay = []
        if self.durum in SORUN and self.calisti and an >= self.sessiz_bitis and not self.tut:
            if not self.alarm_an:
                if an - self.son_alarm.get(self.durum, 0) >= self.AYNI:
                    self.alarm_an = self.son_alarm[self.durum] = an
                    olay.append(self._olay("alarm", an))
            elif self.durum != "kapandi" and self.hatirlatma < len(self.HATIRLAT) and an - self.alarm_an >= self.HATIRLAT[self.hatirlatma]:
                self.hatirlatma += 1
                olay.append(self._olay("hatirlatma", an, dakika=round((an - self.durum_an) / 60)))
        if self.calisti or self.durum == "sure_doldu":
            self.basta_haber = True
        elif self.durum in ("durdu", "yem_bitti") and not self.basta_haber and an >= self.sessiz_bitis:
            self.basta_haber = True
            olay.append(self._olay("basta", an))
        if self.durum == "gizli" and self.calisti and not self.gizli_haber and not self.alarm_an and an - self.durum_an >= self.ORTULU:
            self.gizli_haber = True
            olay.append(self._olay("gizli", an, dakika=round((an - self.durum_an) / 60)))
        if self.durum == "calisiyor" and an >= self.sessiz_bitis:
            esik, uyari = self.ayar["yem_esik"], self.ayar["sure_uyari_dk"] * 60
            if self.yem is not None and esik:
                if self.yem <= esik and not self.yem_haber:
                    self.yem_haber = True
                    olay.append(self._olay("yem_az", an))
                elif self.yem > esik * 1.2:
                    self.yem_haber = False
            if self.kalan is not None and uyari:
                if self.kalan <= uyari and not self.sure_haber:
                    self.sure_haber = True
                    olay.append(self._olay("sure_az", an, dakika=max(1, round(self.kalan / 60))))
                # Bir anlık yanlış okuma uyarıyı baştan kurmasın: süre ancak 3 dakika boyunca bol görünürse yenilenmiş say
                if self.kalan <= uyari + 600:
                    self.sure_bol_an = 0.0
                elif not self.sure_bol_an:
                    self.sure_bol_an = an
                elif an - self.sure_bol_an > 180:
                    self.sure_haber = False
        return olay

    def _olay(self, tur, an, dakika=0):
        return Olay(tur, self.ad, an, self.durum, self.durum_an, self.yazi, self.kalan, self.yem, dakika, self.foto)

    @property
    def gorunen_durum(self):
        """Ekranda gösterilecek durum"""
        return "kapali" if self.durum in ("durdu", "yem_bitti") and not self.calisti else self.durum

    def yem_bitis(self, an):
        """Yemin tahmini biteceği an, tahmin edilemiyorsa None"""
        iz = [t for t in self.yem_izi if an - t[0] <= 3600]
        dusus = sum(a[1] - b[1] for a, b in zip(iz, iz[1:]) if b[1] - a[1] <= 5)
        if len(iz) < 6 or iz[-1][0] - iz[0][0] < 300 or dusus < 3 or not self.yem:
            return None
        return an + self.yem * (iz[-1][0] - iz[0][0]) / dusus

    def ozet(self, an):
        """Ekran için kopya"""
        return {
            "ad": self.ad, "durum": self.gorunen_durum, "durum_an": self.durum_an, "kalan": self.kalan, "yem": self.yem,
            "atis": self.atis, "tutulan": self.tutulan, "yazi": self.yazi, "yem_bitis": self.yem_bitis(an),
            "calisti": self.calisti, "bakildi": self.son_an,
        }


def dizi(adlar):
    """'Alfa 1, Alfa 2 ve Firefox'"""
    a = list(adlar)
    return a[0] if len(a) == 1 else ", ".join(a[:-1]) + " ve " + a[-1]


def saat(an):
    """Saat ve dakika"""
    return time.strftime("%H:%M", time.localtime(an))


def sure_yaz(sn):
    """'5 sa 22 dk'"""
    d = int(sn) // 60
    return f"{d // 60} sa {d % 60} dk" if d >= 60 else f"{d} dk" if d else f"{int(sn)} sn"


def binlik(n):
    """4543 -> 4.543"""
    return f"{n:,}".replace(",", ".")


ANLATIM = {
    "durdu": "Bot durdu.", "yem_bitti": "Yem bitti, bot durdu.",
    "takildi": "Çalışıyor görünüyor ama {dk} dakikadır olta atmıyor.",
    "dondu": "Sayaç ilerlemiyor. Sayfa donmuş ya da bağlantı kopmuş olabilir.",
    "panelsiz": "Balık Botu paneli görünmüyor. Oyundan düşmüş olabilirsin.",
    "okunamiyor": "Panelin üstü oyunda başka bir şeyle kapanmış, okunamıyor.",
    "ufak": "Pencere çok ufak kaldı, yazılar okunamıyor. Biraz büyütmek gerekiyor.",
    "kapandi": "Oyun penceresi kapandı.",
    "kucuk": "Pencere küçültülmüş. Oyun ekranda kalmazsa bot durabilir.",
    "gizli": "Pencerenin üstü kapalı, bot görünmüyor.",
}
KISA = {
    "durdu": "durdu", "yem_bitti": "yemi bitti", "takildi": "olta atmıyor", "dondu": "dondu", "panelsiz": "paneli görünmüyor",
    "okunamiyor": "okunamıyor", "ufak": "çok ufak", "kapandi": "kapandı", "kucuk": "küçültülmüş",
    "gizli": "üstü kapalı",
}


def alarm_basligi(durum, ad):
    """Tek pencerelik alarmın başlığı"""
    return {
        "durdu": f"{ad} durdu", "yem_bitti": f"{ad}: yem bitti", "takildi": f"{ad} takıldı", "dondu": f"{ad} dondu",
        "panelsiz": f"{ad}: panel görünmüyor", "okunamiyor": f"{ad} okunamıyor", "ufak": f"{ad} okunamıyor", "kapandi": f"{ad} kapandı",
        "kucuk": f"{ad} küçültülmüş", "gizli": f"{ad} görünmüyor",
    }[durum]


def haber_yaz(olaylar):
    """Aynı türden olayları tek bildirime çevir: (başlık, metin, öncelik, etiket)"""
    olaylar = sorted(olaylar, key=lambda o: dogal(o.ad))
    tur, tek, n = olaylar[0].tur, olaylar[0], len(olaylar)
    adlar = dizi(o.ad for o in olaylar)
    if tur in ("alarm", "hatirlatma"):
        ek = lambda o: " ".join(x for x in (
            f"Oyundaki yazı: “{o.yazi}”" if o.yazi else "",
            f"Yem {binlik(o.yem)}." if o.yem else "", f"Kalan süre {sure_yaz(o.kalan)}." if o.kalan else "") if x)
        if n == 1:
            dk = max(1, round((tek.an - tek.baslangic) / 60))
            if tur == "hatirlatma":
                return f"{tek.ad} hâlâ çalışmıyor", f"{dk} dakikadır bekliyor. {ANLATIM[tek.durum].format(dk=dk)}", 4, "warning"
            return alarm_basligi(tek.durum, tek.ad), f"Saat {saat(tek.baslangic)}. {ANLATIM[tek.durum].format(dk=dk)} {ek(tek)}".strip(), 4, "rotating_light"
        satir = "\n".join(f"{o.ad}: {KISA[o.durum]} ({saat(o.baslangic)})" for o in olaylar)
        return (f"{n} bot hâlâ çalışmıyor" if tur == "hatirlatma" else f"{n} bot durdu"), satir, 4, "warning" if tur == "hatirlatma" else "rotating_light"
    if tur == "basta":
        return f"{adlar} çalışmıyor", f"Saat {saat(tek.an)}. Nöbet başladığında bot zaten durmuştu.", 3, "zzz"
    if tur == "iyi":
        return f"{adlar} yeniden çalışıyor", f"{tek.dakika} dakika durmuştu." if n == 1 and tek.dakika else "Balık tutmaya devam ediyor.", 2, "white_check_mark"
    if tur == "sure_doldu":
        return "Günlük süre doldu", f"{adlar} bugünkü süresini bitirdi. Süre gece yarısı yenilenir.", 2, "hourglass"
    if tur == "sure_az":
        return "Günlük süre bitiyor", f"{adlar}: yaklaşık {max(o.dakika for o in olaylar)} dakika kaldı.", 2, "hourglass_flowing_sand"
    if tur == "yem_az":
        return "Yem azaldı", "\n".join(f"{o.ad}: {binlik(o.yem)} yem kaldı." for o in olaylar), 3, "fish"
    return f"{adlar} görünmüyor", f"{tek.dakika} dakikadır pencerenin üstü kapalı, bota bakılamıyor.", 3, "see_no_evil"


def olay_satiri(olaylar):
    """Listede gösterilecek kısa cümle: (metin, renk adı)"""
    o = olaylar[0]
    if len(olaylar) > 1:
        o = replace(o, ad=dizi(sorted((x.ad for x in olaylar), key=dogal)))
    if o.tur == "alarm":
        return alarm_basligi(o.durum, o.ad) + (f": “{o.yazi}”" if o.yazi else ""), "kotu"
    if o.tur == "hatirlatma":
        return f"{o.ad} {o.dakika} dakikadır çalışmıyor, yeniden haber verildi", "kotu"
    return {
        "basta": (f"{o.ad} zaten durmuş, bot kapalı", "uyari"),
        "iyi": (f"{o.ad} yeniden çalışıyor", "iyi"), "sure_doldu": (f"{o.ad}: günlük süre doldu", "uyari"),
        "sure_az": (f"{o.ad}: sürenin bitmesine {o.dakika} dakika var", "uyari"),
        "yem_az": (f"{o.ad}: {binlik(o.yem or 0)} yem kaldı", "uyari"),
        "gizli": (f"{o.ad}: {o.dakika} dakikadır üstü kapalı", "uyari"),
    }[o.tur]


def foto_birlestir(resimler):
    """[(ad, panel resmi)] -> adlarıyla yan yana JPEG"""
    r = [(a, i) for a, i in resimler if i is not None][:6]
    if not r:
        return None
    w = 760 if len(r) == 1 else 620
    yk, ust, sutun = round(w * PanelBulucu.H / PanelBulucu.W), 34, 1 if len(r) == 1 else 2
    satir = (len(r) + sutun - 1) // sutun
    t = Image.new("RGB", (sutun * (w + 10) + 10, satir * (yk + ust + 10) + 10), "#0C252D")
    c = ImageDraw.Draw(t)
    try:
        f = ImageFont.truetype("segoeuib.ttf" if NT else "DejaVuSans-Bold.ttf", 20)
    except OSError:
        f = ImageFont.load_default()
    for n, (ad, im) in enumerate(r):
        x, y = 10 + (n % sutun) * (w + 10), 10 + (n // sutun) * (yk + ust + 10)
        c.text((x + 2, y + 3), ad, font=f, fill="#EAF0F0")
        t.paste(im.resize((w, yk), Image.LANCZOS), (x, y + ust))
    s = io.BytesIO()
    t.save(s, "JPEG", quality=86)
    return s.getvalue()


class Bildirici(threading.Thread):
    """Yakın zamandaki haberleri birleştirip telefona verir"""

    BEKLE = {"alarm": 6, "hatirlatma": 6, "iyi": 8, "gizli": 10}

    def __init__(self, ayar, telefon):
        super().__init__(daemon=True, name="bildirici")
        self.ayar, self.telefon = ayar, telefon
        self.kilit, self.gelen = threading.Lock(), []

    def ekle(self, olay):
        """Olayı sıraya koy; yakın zamandakilerle birleşir"""
        with self.kilit:
            self.gelen.append((time.time() + self.BEKLE.get(olay.tur, 25), olay))

    def run(self):
        """Ana döngü"""
        while True:
            time.sleep(.4)
            try:
                self._birlestir()
            except Exception:
                LOG.exception("bildirici hatası")
                time.sleep(2)

    def _birlestir(self):
        an, grup = time.time(), collections.OrderedDict()
        with self.kilit:
            hazir = {o.tur for z, o in self.gelen if z <= an}
            for z, o in self.gelen:
                if o.tur in hazir:
                    grup.setdefault(o.tur, []).append(o)
            self.gelen = [t for t in self.gelen if t[1].tur not in hazir]
        for tur, olaylar in grup.items():
            b, m, o, _ = haber_yaz(olaylar)
            f = foto_birlestir([(x.ad, x.foto) for x in olaylar if x.durum not in ("panelsiz", "kapandi", "kucuk", "gizli")]) if self.ayar["foto"] and tur in ("alarm", "hatirlatma", "yem_az") else None
            hedef = [x.hedef for x in olaylar if x.hedef and x.durum != "yem_bitti"] if tur in ("alarm", "hatirlatma", "basta") else []
            # Telefondaki bildirimin düğmesi: panel duruyorsa botu başlat, yoksa pencereyi yeniden aç
            duran = hedef and all(x.durum == "durdu" for x in olaylar)
            durumlar = {x.durum for x in olaylar}
            # Telefon simgeyi buna göre seçer; ayrı ayrı sorunlar tek haberde toplandıysa genel uyarı simgesi
            self.telefon.haber("durdu" if duran else tur, b, m, o, f, hedef, cesit=durumlar.pop() if len(durumlar) == 1 else "karisik")


TARAYICI = (("firefox", "Firefox"), ("google chrome", "Chrome"), ("edge", "Edge"), ("opera", "Opera"), ("brave", "Brave"), ("yandex", "Yandex"), ("vivaldi", "Vivaldi"))


def pencere_adi(baslik):
    """Pencere başlığından kısa ad çıkar"""
    k = kucult(baslik)
    parca = re.split(r"\s[—–-]\s", k)
    if len(parca) > 1:
        for iz, ad in TARAYICI:
            if iz in parca[-1]:
                return ad
    return re.sub(r"\s+", " ", baslik).strip()[:20] or "Pencere"


class Nobetci(threading.Thread):
    """Pencereleri dolaşır, olayları dağıtır"""

    ARA, SESSIZ = 2.0, 120
    DUSEN = {"panelsiz", "okunamiyor", "dondu", "kapandi", "durdu"}
    ARALIK = (15, 60, 120, 300, 600, 900)        # denemeler arası bekleme (sunucu bakımda olabilir)
    HABER, VAZGEC = 600, 8 * 3600

    def __init__(self, ayar, ekran, bildirici, cikti, duzen):
        super().__init__(daemon=True, name="nobetci")
        self.ayar, self.ekran, self.bildirici, self.cikti, self.duzen = ayar, ekran, bildirici, cikti, duzen
        self.goz = None
        self.hesap = str((_json_oku(os.path.join(KAYIT, "hedefler.json")) or {}).get("ad") or "")[:18]
        self.takip, self.ad_ver = collections.OrderedDict(), {}
        self.hedef = {}                 # görünen ad -> hesap (Firefox, Alfa 1...)
        self.acik = threading.Event()
        self.acik.set()
        self.dur = threading.Event()
        self.uyutmuyor = False
        self.baslangic = time.time()
        self.istekler = queue.Queue()
        self.toparla = {}               # hesap -> düşen botu geri getirme işi

    def run(self):
        """Ana döngü"""
        try:
            self.goz = Goz(self.ekran)
            self.goz.yoklama()
        except Exception:
            LOG.exception("okuyucu kurulamadı")
            self.cikti.put(("hata", "Program dosyaları eksik, yeniden indirmek gerekiyor."))
            return
        while not self.dur.is_set():
            t = time.time()
            try:
                if self.acik.is_set():
                    self._tur(t)
                    self.cikti.put(("ozet", [k.ozet(t) for k in self.takip.values()]))
                self._calisan_ayari()
                self._istekler()
            except Exception:
                LOG.exception("tur hatası")
            self.dur.wait(max(.2, self.ARA - (time.time() - t)))
        if self.uyutmuyor:
            self.ekran.uyutma(False)

    def duraklat(self, durakla):
        """Nöbeti durdur ya da yeniden başlat"""
        if durakla:
            self.acik.clear()
        else:
            self.istekler.put(self._bastan)
            self.acik.set()

    def _bastan(self):
        self.takip.clear()
        self.toparla.clear()
        self.baslangic = time.time()

    def kaldir(self, ad):
        """Kapanan pencereyi listeden çıkar"""
        self.istekler.put(lambda: self.takip.pop(ad, None))

    def _tur(self, an):
        anahtar = kucult(self.ayar["baslik_anahtari"]) or "alfa"
        for h, b in self.ekran.pencereler(anahtar):
            if h not in self.ad_ver:
                kok, ad, n = pencere_adi(b), None, 1
                kim = self.duzen.hedef_adi(h)
                if kim == "Firefox":
                    kok = self.hesap if self.hesap and kok not in self.ayar["adlar"] else kok
                elif kim:
                    kok = kim
                while ad is None or any(self.ad_ver.get(x) == ad and self.ekran.var(x) for x in self.ad_ver):
                    ad, n = kok if n == 1 else f"{kok} {n}", n + 1
                self.ad_ver[h], self.hedef[ad] = ad, kim
                LOG.info("pencere bulundu: %s (%s)", ad, b)
        kilitli = self.ekran.kilitli()
        canli = {}
        for h, ad in list(self.ad_ver.items()):
            if self.ekran.var(h):
                canli[ad] = h
            else:
                self.goz.unut(h)
                if h in self.duzen.kapatilan:
                    self.duzen.kapatilan.discard(h)
                    self.ad_ver.pop(h)
                    if ad not in canli:
                        self.takip.pop(ad, None)
                    continue
                if ad not in canli and ad not in self.takip:
                    self.ad_ver.pop(h)
        olaylar, ortenler = [], set()
        for ad, h in canli.items():
            t = self.takip.get(ad)
            if t is None:
                t = self.takip[ad] = BotTakip(ad, self.ayar, an, self.baslangic + self.SESSIZ)
                if self.hedef.get(ad) in self.toparla:
                    t.calisti = t.tut = True           # yenilenen pencere: toparlanamazsa haberi verilsin
            if h in self.duzen.panel_ipucu:
                self.duzen.panel_ipucu.discard(h)
                self.goz.hemen_ara(h)
            if self.duzen.giriste(h):
                t.sessiz_bitis = max(t.sessiz_bitis, an + 20)      # açılışı panel yapıyor, "durmuş" haberi yanlış olur
            o, foto = self.goz.bak(h, time.time(), kilitli)
            if o.kalan is not None and not o.ufak:
                self.duzen.panel_durum.setdefault(h, collections.deque(maxlen=4)).append((bool(o.calisiyor), o.kalan, o.an))
            if o.ortulu and not kilitli and self.ayar["saydam"]:
                ortenler.update(self.ekran.ustteki(h, *self.ekran.kutu(h)))
            olaylar += t.isle(o, foto)
        for u in ortenler - set(canli.values()):
            if self.ekran.saydam(u):
                LOG.info("üstteki pencere saydamlaştırıldı: %r", self.ekran.baslik(u))
        for ad, t in list(self.takip.items()):
            if ad not in canli:
                if not t.calisti and not t.alarm_an and t.durum != "sure_doldu":
                    self.takip.pop(ad)
                else:
                    olaylar += t.isle(Okuma(time.time(), "yok"))
        olaylar += self._toparla(an, kilitli)
        self._kota_isle()
        self._yay(olaylar)
        self.takip = collections.OrderedDict(sorted(self.takip.items(), key=lambda k: dogal(k[0])))

    def _toparla(self, an, kilitli=False):
        """Çalışırken düşen botu geri getir: önce yerinde, olmazsa pencereyi kapatıp açarak. Çıkan haberleri döndürür"""
        acik, olay = self.ayar["toparla"] and self.acik.is_set(), []
        if not acik:
            self.toparla.clear()
        goren = {}
        for ad, t in self.takip.items():
            kim = self.hedef.get(ad)
            if kim not in Duzen.HEDEF:
                continue
            goren[kim] = t
            j = self.toparla.get(kim)
            if j and t.durum in ("calisiyor", "sure_doldu", "yem_bitti"):
                self.toparla.pop(kim, None)
                if t.durum == "calisiyor" and j["no"]:
                    self.cikti.put(("duzen_olay", f"{j['ad']} düşmüştü, geri getirildi ({max(1, round((an - j['bas']) / 60))} dk)", "iyi"))
            elif not j and acik and t.calisti and t.durum in self.DUSEN and self._kendi_dustu(kim, t, an):
                j = self.toparla[kim] = {"bas": t.durum_an, "no": 0, "sonra": 0.0, "neden": t.durum, "haber": False,
                                         "ad": self.ayar["adlar"].get(ad) or ad, "takip": ad}
                LOG.info("%s: %s, geri getirilecek", ad, t.durum)
                self.cikti.put(("duzen_olay", f"{j['ad']} düştü ({KISA[t.durum]}), geri getiriliyor", "uyari"))
        for kim, j in list(self.toparla.items()):
            t = goren.get(kim)
            if t and t.durum == "kapandi" and j["no"] and self.duzen.kullanici_sn() < 30 and kim not in self.duzen.sefer.suren:
                self.toparla.pop(kim, None)                  # kullanıcı pencereyi kendisi kapattı
                continue
            if an - j["bas"] > self.HABER and not j["haber"]:
                j["haber"] = True
                if t is None:
                    olay.append(Olay("alarm", j["takip"], an, "kapandi", j["bas"]))
            if an - j["bas"] > self.VAZGEC or (j["neden"] == "durdu" and j["no"] >= 2 and an > j["sonra"]):
                LOG.warning("%s: geri getirilemedi, bırakıldı", kim)
                self.toparla.pop(kim, None)
                continue
            if kim in self.duzen.sefer.suren:
                j["sonra"] = max(j["sonra"], an + 20)        # giriş sürüyor, bitince durumu görelim
            elif an >= j["sonra"] and not kilitli:
                yerinde = kim in self.duzen.acik and (j["neden"] == "durdu" or (j["no"] == 0 and j["neden"] != "dondu"))
                if yerinde:
                    self.duzen.kisa.add(kim)
                j["sonra"] = an + self.ARALIK[min(j["no"], len(self.ARALIK) - 1)]
                j["no"] += 1
                LOG.info("%s: geri getirme %s. deneme (%s)", kim, j["no"], "yerinde" if yerinde else "pencere yenilenerek")
                self.duzen.isler.put(("ac" if yerinde or kim not in self.duzen.acik else "yenile", kim, 4))
        for ad, t in self.takip.items():
            j = self.toparla.get(self.hedef.get(ad))
            # Yeni düşen botun haberi bir tur bekler: toparlama başlarsa susar, başlamazsa hemen verilir
            t.tut = bool(acik and self.hedef.get(ad) in Duzen.HEDEF and (an - j["bas"] < self.HABER if j else t.durum not in self.DUSEN))
        return olay

    def _kendi_dustu(self, kim, t, an):
        """Bunu kullanıcı mı yaptı, oyun mu düştü"""
        bos = self.duzen.kullanici_sn()
        if t.durum in ("kapandi", "durdu"):
            return bos > an - t.durum_an + 60                # o sırada bilgisayara dokunan yoktu
        return bos > 60 or not self.duzen.onde(kim)          # paneli kapatıp oynuyor olabilir

    def birak(self, ad=None):
        """Kullanıcı pencereyi kapattı ya da botu durdurdu: geri getirme"""
        if ad:
            self.toparla.pop(ad, None)
        else:
            self.toparla.clear()

    def _kota_isle(self):
        """Hangi hesabın günlük süresi hangi gün doldu; pencere kapansa da hatırlanır"""
        for ad, t in self.takip.items():
            kim, k = self.hedef.get(ad), self.ayar["kota"]
            if kim not in Duzen.HEDEF:
                continue
            if t.durum == "sure_doldu":
                # Dolduğu an yazılır: gece yarısından sonra ekranda kalan eski yazı yeni güne sayılmaz
                gun = time.strftime("%Y-%m-%d", time.localtime(t.durum_an))
                if k.get(kim, "") < gun:
                    self._kota_yaz(kim, gun)
            elif t.durum == "calisiyor" and (t.kalan or 0) > 120 and kim in k:
                self._kota_yaz(kim, None)

    def _kota_yaz(self, kim, gun):
        def yaz():
            k = {**self.ayar["kota"], kim: gun}
            self.ayar["kota"] = {a: v for a, v in k.items() if v}
            self.ayar.kaydet()
        self.cikti.put(("is", yaz))

    def _yay(self, olaylar):
        grup = collections.OrderedDict()
        for o in olaylar:
            sessiz, o.hedef = o.ad in self.ayar["sessiz"], self.hedef.get(o.ad) or ""
            o.ad = self.ayar["adlar"].get(o.ad) or o.ad
            ayri = o.ad if o.tur in ("yem_az", "hatirlatma") or o.yazi else ""
            grup.setdefault((o.tur, o.durum, sessiz, ayri), []).append(o)
            if not sessiz:
                self.bildirici.ekle(o)
        for (_, _, sessiz, _), g in grup.items():
            self.cikti.put(("olay", g, sessiz))

    def _calisan_ayari(self):
        calisan = [t for t in self.takip.values() if t.durum == "calisiyor"] if self.acik.is_set() else []
        istek = self.ayar["uyanik"] == 2 or bool((calisan or self.toparla) and self.ayar["uyanik"])
        if istek != self.uyutmuyor:
            self.ekran.uyutma(istek)
            self.uyutmuyor = istek

    def _istekler(self):
        while True:
            try:
                f = self.istekler.get_nowait()
            except queue.Empty:
                return
            f()

    def bilerek(self, ad, bitti):
        """Bot telefondan durduruluyor: 'durdu' alarmı verilmesin"""
        self.birak(ad)
        def yap():
            for a, t in self.takip.items():
                if self.hedef.get(a) == ad:
                    t.sessiz_bitis = max(t.sessiz_bitis, time.time() + 30)
                    if bitti:
                        t.calisti, t.alarm_an, t.basta_haber = False, 0.0, True
        self.istekler.put(yap)

    def deneme(self):
        """Şu anki durumu fotoğrafıyla telefona yolla"""
        def yap():
            t = list(self.takip.values())
            ad = lambda k: self.ayar["adlar"].get(k.ad) or k.ad
            satir = [f"{ad(k)}: {DURUM_YAZI[k.gorunen_durum].lower()}" + (
                f", kalan {sure_yaz(k.kalan)}, yem {binlik(k.yem)}" if k.durum == "calisiyor" and k.kalan and k.yem is not None else "") for k in t]
            foto = foto_birlestir([(ad(k), k.foto) for k in t if k.son and k.son.olgu == "okundu"]) if self.ayar["foto"] else None
            self.bildirici.telefon.haber("deneme", "Deneme: botların durumu", "\n".join(satir) or "Açık oyun penceresi yok.", 3, foto)
        self.istekler.put(yap)


def dogal(m):
    """'Alfa 2' < 'Alfa 10' sıralaması"""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", kucult(m))]


GOK, SU, DIP, CIZGI = "#1C2A3D", "#113641", "#0C2831", "#1F4A56"
YAZI, SOLUK, IYI, KOTU, UYARI = "#EAF0F0", "#93ADB5", "#A9D65C", "#FF7F6B", "#F5C542"
RENK = {"iyi": IYI, "kotu": KOTU, "uyari": UYARI, "soluk": SOLUK, "yazi": YAZI}
DURUM_RENK = {"calisiyor": IYI, "sure_doldu": UYARI, "gizli": UYARI, "araniyor": SOLUK, "kapali": SOLUK}


def samandira(boy, tur, cizgi=1.0):
    """Şamandıra resmi: 'dik' çalışıyor, 'yatik' sorun var, 'soluk' beklemede"""
    k, w, h = 4, boy, round(boy * 1.7)
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    c = ImageDraw.Draw(im)
    ust, kusak, alt, cubuk = {
        "dik": ("#F5C542", "#FFFFFF", "#6FAEB3", "#EAF0F0"), "yatik": ("#FF6A55", "#FFFFFF", "#B9423A", "#EAF0F0"),
        "soluk": ("#5F7884", "#8FA5AD", "#2F5963", "#6E8791")}[tur]
    x, r = w * k / 2, w * k * .30
    y0, y1 = h * k * .27, h * k * .80
    c.line((x, k * 2, x, y0 + k * 4), fill=cubuk, width=round(k * 1.6 * cizgi))
    c.ellipse((x - k * 2.2 * cizgi, 0, x + k * 2.2 * cizgi, k * 4.4 * cizgi), fill=ust)
    c.line((x, y1 - k * 4, x, h * k - k), fill=cubuk, width=round(k * 1.4 * cizgi))
    govde = Image.new("L", im.size, 0)
    ImageDraw.Draw(govde).ellipse((x - r, y0, x + r, y1), fill=255)
    boya = Image.new("RGBA", im.size, alt)
    b = ImageDraw.Draw(boya)
    orta = y0 + (y1 - y0) * .50
    b.rectangle((0, 0, w * k, orta), fill=ust)
    b.rectangle((0, orta - k * 3, w * k, orta + k), fill=kusak)
    im.paste(boya, (0, 0), govde)
    if tur == "yatik":
        im = im.rotate(-78, Image.BICUBIC, expand=True)
    return im.resize((round(im.width / k), round(im.height / k)), Image.LANCZOS)


def ikon(tur, renk):
    """Düğme simgesi: duraklat, baslat, cark"""
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    c = ImageDraw.Draw(im)
    if tur == "duraklat":
        c.rounded_rectangle((44, 24, 104, 232), 14, fill=renk)
        c.rounded_rectangle((152, 24, 212, 232), 14, fill=renk)
    elif tur == "baslat":
        c.polygon(((56, 20), (232, 128), (56, 236)), fill=renk)
    else:
        for n in range(8):
            a, k = np.pi * n / 4, []
            for r, d in ((80, .30), (122, .19), (122, -.19), (80, -.30)):
                k.append((128 + r * np.cos(a + d), 128 + r * np.sin(a + d)))
            c.polygon(k, fill=renk)
        c.ellipse((40, 40, 216, 216), fill=renk)
        c.ellipse((90, 90, 166, 166), fill=(0, 0, 0, 0))
    return im


def sahne(w, h, su):
    """Gökyüzü ve su arka planı"""
    k = 2
    im = Image.new("RGB", (w * k, h * k), GOK)
    c = ImageDraw.Draw(im)
    dalga = lambda genlik, boy, kay, y: [(x, (y + genlik * np.sin((x / k + kay) * 2 * np.pi / boy)) * k) for x in range(0, w * k + 4, 4)]
    for renk, genlik, boy, kay, y in (("#28505E", 2.2, 92, 10, su - 4), ("#1A4350", 2.0, 128, 60, su + 1), (SU, 1.6, 74, 0, su + 6)):
        c.polygon(dalga(genlik, boy, kay, y) + [(w * k, h * k), (0, h * k)], fill=renk)
    return im.resize((w, h), Image.LANCZOS)


def koyu_baslik(t):
    """Pencerenin başlık çubuğunu koyu yap"""
    if NT:
        try:
            v = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(t.wm_frame(), 16)), 20, ctypes.byref(v), 4)
        except (OSError, AttributeError, ValueError, tk.TclError):
            pass


class Sefer:
    """Bir 'Hepsini aç' işi: iptali ve giriş sırası kendine ait, eskisi yenisine karışmaz"""

    KIRA = 8        # öndeki pencere bu kadar süre iş yapmazsa (yükleniyorsa) sıradaki geçer

    def __init__(self, adlar=()):
        self.iptal, self.kilit = threading.Event(), threading.Lock()
        self.sahip, self.sahip_an, self.isteyen = None, 0.0, {}
        self.suren, self.isci = set(adlar), set()
        self.birakilan = set()          # tek başına kapatılan pencereler: işçisi bıraksın
        self.adim = {}                  # yalnız bu pencere için farklı son adım

    def uyu(self, sn):
        """Bekle; iptal gelirse erken dön ve False ver"""
        return not self.iptal.wait(sn)

    @staticmethod
    def oncelik(ad):
        """Firefox en hızlı yüklendiği için önce o"""
        return (0 if ad == "Firefox" else 1, dogal(ad))

    def sira_al(self, ad):
        """Sıra bizdeyse, boşsa ya da öndeki yükleme bekliyorsa al"""
        with self.kilit:
            an = time.time()
            if self.sahip != ad:
                self.isteyen[ad] = an
                taze = [a for a, t in self.isteyen.items() if an - t < 6]
                if (self.sahip and an - self.sahip_an < self.KIRA) or min(taze, key=self.oncelik) != ad:
                    return False
            self.isteyen.pop(ad, None)
            self.sahip, self.sahip_an = ad, an
            return True

    def sira_birak(self, ad):
        """Sırayı bırak"""
        with self.kilit:
            self.isteyen.pop(ad, None)
            if self.sahip == ad:
                self.sahip = None


class _SonGirdi(ctypes.Structure):
    """LASTINPUTINFO"""
    _fields_ = [("boy", wintypes.UINT), ("an", wintypes.DWORD)]


class Duzen(threading.Thread):
    """Alfa pencerelerini açar, kayıtlı yerlerine koyar, yerlerini kaydeder"""

    HEDEF = {"Firefox": r"firefox ip\firefox.exe", "Alfa 1": "909167158", "Alfa 2": "909167250", "Alfa 3": "909167323"}
    BEKLE = 600
    BASLAT = (363, 253)      # Başlat/Durdur düğmesinin panel içindeki yeri
    GIRIS = 300          # son başarılı adımdan sonra en çok bu kadar bekler
    GIRIS_TOPLAM = 900   # toplam sınır
    # görülen son ekrandan sonra hangileri gelebilir: her bakışta yalnız bunlar aranır
    ARA = {"giris": ("legal", "sunucu", "karakter"), "legal": ("sunucu", "karakter", "legal"), "sunucu": ("karakter", "sunucu"),
           "karakter": ("kutu", "panel", "balikbotu", "karakter"), "balikbotu": ("kutu", "panel", "balikbotu"), "panel": ("kutu", "panel")}
    HEPSI = ("kutu", "panel", "sunucu", "karakter", "balikbotu", "legal")
    ADIM = {"legal": "Giriş ekranında", "sunucu": "Sunucu seçiminde", "karakter": "Karakter seçiminde",
            "balikbotu": "Oyunda, panel açılıyor", "kutu": "Bilgi penceresi kapatılıyor", "basla": "Bot başlatılıyor"}
    BEKLEYEN = {"giris": "Sayfa yükleniyor", "legal": "Oyun yükleniyor", "sunucu": "Bağlanıyor", "karakter": "Oyun yükleniyor",
                "balikbotu": "Panel açılıyor", "panel": "Süreye bakılıyor"}
    SOGUMA = {"legal": 15, "sunucu": 4, "karakter": 4, "balikbotu": 10, "basla": 20, "kutu": 3}      # aynı işi bu kadar saniye yineleme
    BITIS = {"dur": ("istenen adıma gelindi", "yazi"), "bitti": ("oyuna girdi", "iyi"),
             "calisiyor": ("botu çalışıyor", "iyi"), "suresiz": ("günlük süresi dolmuş", "uyari")}

    def __init__(self, ekran, cikti, ayar):
        super().__init__(daemon=True, name="duzen")
        self.ekran, self.cikti, self.ayar, self.isler = ekran, cikti, ayar, queue.Queue()
        self.kimlik, self.kapatilan = {}, set()
        self.eylem, self.sefer = threading.Lock(), Sefer()
        self.panel_durum = {}                   # pencere -> son okumalar (bot çalışıyor mu, kalan süre, ne zaman)
        self.acik, self.durduruluyor = set(), lambda ad, bitti: None
        self.panel_ipucu = set()                # panelin yeni açıldığı pencereler
        self.konan = {}                         # pencere -> panelin koyduğu yer
        self.kisa, self.vazgec = set(), lambda ad=None: None      # toparlanan pencereler; kullanıcı kapatınca toparlamayı bırak
        self.dolphin_an, self.dolphin_is, self.kendi_tik = 0.0, None, 0
        u, k, n = ekran.u, ekran.k, ctypes.WinDLL("ntdll")
        H, B, I = wintypes.HWND, wintypes.BOOL, ctypes.c_int
        for f, don, arg in (
            (u.GetWindow, H, [H, wintypes.UINT]), (u.IsZoomed, B, [H]), (u.ShowWindow, B, [H, I]),
            (u.GetWindowRect, B, [H, ctypes.POINTER(wintypes.RECT)]),
            (u.SetWindowPos, B, [H, H, I, I, I, I, wintypes.UINT]),
            (u.MonitorFromWindow, wintypes.HANDLE, [H, wintypes.DWORD]), (u.GetMonitorInfoW, B, [wintypes.HANDLE, ctypes.c_void_p]),
            (u.PostMessageW, B, [H, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]),
            (u.SetForegroundWindow, B, [H]), (u.GetForegroundWindow, H, []), (u.GetLastActivePopup, H, [H]),
            (u.keybd_event, None, [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]),
            (u.mouse_event, None, [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]),
            (u.GetLastInputInfo, B, [ctypes.POINTER(_SonGirdi)]), (k.GetTickCount, wintypes.DWORD, []),
            (u.SetCursorPos, B, [I, I]), (u.GetCursorPos, B, [ctypes.POINTER(wintypes.POINT)]),
            (k.SetDllDirectoryW, B, [wintypes.LPCWSTR]),
            (n.NtQueryInformationProcess, wintypes.LONG, [wintypes.HANDLE, I, ctypes.c_void_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG)]),
        ):
            f.restype, f.argtypes = don, arg
        self.nt = n
        self.kendi_tik = k.GetTickCount()

    def _surec_yazisi(self, pid):
        """Sürecin exe yolu ve komut satırı, küçük harf"""
        k = self.ekran.k
        p = k.OpenProcess(0x1000, False, pid)
        if not p:
            return ""
        try:
            n, t = wintypes.DWORD(600), ctypes.create_unicode_buffer(600)
            yol = t.value if k.QueryFullProcessImageNameW(p, 0, t, ctypes.byref(n)) else ""
            komut, boy = "", wintypes.ULONG()
            self.nt.NtQueryInformationProcess(p, 60, None, 0, ctypes.byref(boy))
            if 16 <= boy.value <= 1 << 20:
                b = ctypes.create_string_buffer(boy.value)
                if self.nt.NtQueryInformationProcess(p, 60, b, boy.value, ctypes.byref(boy)) == 0:
                    uz = ctypes.c_ushort.from_buffer(b).value
                    adres = ctypes.c_void_p.from_buffer(b, ctypes.sizeof(ctypes.c_void_p)).value
                    if adres and uz:
                        komut = ctypes.wstring_at(adres, uz // 2)
            return f"{yol} {komut}".lower()
        finally:
            k.CloseHandle(p)

    def hedef_adi(self, h):
        """Pencere hangi hesabın: Firefox, Alfa 1, Alfa 2, Alfa 3 ya da boş"""
        pid = wintypes.DWORD()
        self.ekran.u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if (h, pid.value) not in self.kimlik:
            if len(self.kimlik) > 500:
                self.kimlik.clear()
            y = self._surec_yazisi(pid.value)
            if not y:
                return ""
            self.kimlik[h, pid.value] = next((ad for ad, iz in self.HEDEF.items() if iz in y), "")
        return self.kimlik[h, pid.value]

    def _hepsi(self, dolphin=False):
        """[(hesap adı, pencere)]; dolphin verilirse Dolphin Anty'nin kendi pencereleri"""
        u, sonuc = self.ekran.u, []

        def bak(h, _):
            if u.IsWindowVisible(h) and not u.GetWindow(h, 4) and self.ekran.baslik(h):
                s = ctypes.create_unicode_buffer(120)
                u.GetClassNameW(h, s, 120)
                if s.value in self.ekran.SINIFLAR:
                    ad = self.hedef_adi(h)
                    if dolphin and not ad and self.ekran.program(h) == "dolphin anty.exe":
                        sonuc.append(("Dolphin Anty", h))
                    elif ad and not dolphin:
                        sonuc.append((ad, h))
            return True

        u.EnumWindows(self.ekran.CB(bak), 0)
        return sonuc

    def bul(self):
        """{hesap adı: pencere}"""
        sonuc = {}
        for ad, h in self._hepsi():
            sonuc.setdefault(ad, h)
        return sonuc

    def _kapat_bekle(self, pencereler, sure):
        """Pencerelere kapan de, süre içinde kapanmayanları döndür"""
        for _, h in pencereler:
            self.ekran.u.PostMessageW(h, 0x0010, 0, 0)
        son = time.time() + sure
        while pencereler and time.time() < son:
            time.sleep(.3)
            pencereler = [(ad, h) for ad, h in pencereler if self.ekran.var(h)]
        return pencereler

    def _cik_de(self, h):
        """'Siteden çıkılsın mı?' sorusunda seçili duran Çık düğmesine Enter ile bas"""
        u = self.ekran.u
        u.keybd_event(0xFC, 0, 0, 0)        # boş tuş: Windows pencereyi öne getirmemize izin versin
        u.keybd_event(0xFC, 0, 2, 0)
        u.SetForegroundWindow(u.GetLastActivePopup(h) or h)
        time.sleep(.25)
        if u.GetAncestor(u.GetForegroundWindow(), 3) != h:
            return
        u.keybd_event(0x0D, 0x1C, 0, 0)
        u.keybd_event(0x0D, 0x1C, 2, 0)
        son = time.time() + 2
        while self.ekran.var(h) and time.time() < son:
            time.sleep(.1)

    def giriste(self, h):
        """Bu pencereyi şu an panel mi açıyor"""
        s = self.sefer
        return bool(s.suren) and not s.iptal.is_set() and self.hedef_adi(h) in s.suren

    def _goruntu(self, h):
        """Pencerenin içerik görüntüsü (üstü kapalı olsa da), yoksa None"""
        e = self.ekran
        if not e.var(h) or e.kucuk(h):
            return None
        kutu = e.kutu(h)
        if kutu[2] < 160 or kutu[3] < 110:
            return None
        im = e.yakala(h, kutu, True)
        if im is None or im.convert("L").getextrema()[1] < 8:
            return None
        g = parlak(im)
        g.renkli = im                               # bilgi pencerelerinin başlığı renginden tanınır
        return g

    def _yer_bul(self, g, ad):
        """Görüntüde şablonu bul, tıklanacak noktayı ver"""
        b = giris_bulucu(ad)
        r = b.ara(g)
        return (r[0] + b.nokta[0] * r[2], r[1] + b.nokta[1] * r[2]) if r else None

    def _girdi_yasi(self, tik):
        """Son klavye/fare hareketi verilen andan kaç ms sonra (eksi: önce)"""
        g = _SonGirdi(ctypes.sizeof(_SonGirdi))
        self.ekran.u.GetLastInputInfo(ctypes.byref(g))
        return ctypes.c_int32((g.an - tik) & 0xFFFFFFFF).value

    def kullanici_sn(self):
        """Kullanıcı kaç saniyedir klavyeye ve fareye dokunmuyor (panelin kendi tıklamaları sayılmaz)"""
        if self._girdi_yasi(self.kendi_tik) <= 0:
            return float("inf")
        return max(0, -self._girdi_yasi(self.ekran.k.GetTickCount())) / 1000

    def onde(self, ad):
        """Bu hesabın penceresi şu an kullanılan pencere mi"""
        u = self.ekran.u
        return self.hedef_adi(u.GetAncestor(u.GetForegroundWindow(), 3)) == ad

    def _bosta(self, sn):
        """Kullanıcı en az sn saniyedir klavyeye ve fareye dokunmuyor mu; kısa bir süre fırsat kollar"""
        son = time.time() + 1.5
        while time.time() < son:
            if self._girdi_yasi(self.kendi_tik) <= 0 or -self._girdi_yasi(self.ekran.k.GetTickCount()) >= sn * 1000:
                return True
            time.sleep(.1)
        return False

    def _one_alip(self, h, yap):
        """Pencereyi öne al, işi yap, önceki pencereyi geri getir. Kullanıcı araya girerse hiçbir şey yapma"""
        u, k = self.ekran.u, self.ekran.k
        onceki, bas = u.GetForegroundWindow(), k.GetTickCount()
        u.keybd_event(0xFC, 0, 0, 0)        # boş tuş: Windows pencereyi öne getirmemize izin versin
        u.keybd_event(0xFC, 0, 2, 0)
        u.SetForegroundWindow(u.GetLastActivePopup(h) or h)
        try:
            for _ in range(12):
                time.sleep(.05)
                if u.GetAncestor(u.GetForegroundWindow(), 3) == h:
                    break
            time.sleep(.12)
            if u.GetAncestor(u.GetForegroundWindow(), 3) != h or self._girdi_yasi(bas) > 80:
                return False
            return yap()
        finally:
            self.kendi_tik = (k.GetTickCount() + 30) & 0xFFFFFFFF
            if onceki and onceki != h and self.ekran.var(onceki):
                u.SetForegroundWindow(onceki)

    def _tikla(self, h, x, y):
        """İçerik alanındaki noktaya tıkla, imleci yerine bırak"""
        u = self.ekran.u

        def yap():
            kutu, eski = self.ekran.kutu(h), wintypes.POINT()
            p = wintypes.POINT(int(kutu[0] + x), int(kutu[1] + y))
            if u.GetAncestor(u.WindowFromPoint(p), 2) != h:
                LOG.info("tıklanacak yerin üstünde başka pencere var: %r", self.ekran.baslik(u.GetAncestor(u.WindowFromPoint(p), 2)))
                return False
            u.GetCursorPos(ctypes.byref(eski))
            u.SetCursorPos(p.x, p.y)
            time.sleep(.12)
            simdi = wintypes.POINT()
            u.GetCursorPos(ctypes.byref(simdi))
            if abs(simdi.x - p.x) > 2 or abs(simdi.y - p.y) > 2:
                return False                        # kullanıcı fareyi oynattı
            u.mouse_event(0x0002, 0, 0, 0, 0)       # sol tuş bas
            time.sleep(.06)
            u.mouse_event(0x0004, 0, 0, 0, 0)       # sol tuş bırak
            time.sleep(.15)
            u.SetCursorPos(eski.x, eski.y)
            return True
        return self._one_alip(h, yap)

    def _enter(self, h):
        """Pencereye Enter yolla"""
        def yap():
            self.ekran.u.keybd_event(0x0D, 0x1C, 0, 0)
            self.ekran.u.keybd_event(0x0D, 0x1C, 2, 0)
            time.sleep(.1)
            return True
        return self._one_alip(h, yap)

    def _isci_baslat(self, ad):
        """Pencerenin giriş işçisini bir kez başlat"""
        s = self.sefer
        if s.adim.get(ad, self.ayar["oto_adim"]) and ad not in s.isci and not s.iptal.is_set():
            s.isci.add(ad)
            threading.Thread(target=self._giris_tek, args=(ad, s), daemon=True, name=f"giris-{ad}").start()

    def _gor(self, g, ad):
        """Görüntüde bu ekran var mı"""
        if ad == "panel":
            return panel_bulucu().bul(g, esik=.58)
        if ad == "kutu":
            im = getattr(g, "renkli", None)
            return next(iter(kutu_bulucu().bul(im)), None) if im is not None else None
        if ad in ("legal", "balikbotu"):
            return self._yer_bul(g, ad)
        return giris_bulucu(ad).bul(g, esik=.75)

    def _panel_hali(self, h, sonra):
        """'calisiyor', 'duruyor', 'suresiz' ya da None (emin değil).
        Durdu demek için iki taze okuma, ikisinde de aynı kalan süre ister: çalışan botun süresi azalır"""
        an = time.time()
        d = [x for x in list(self.panel_durum.get(h, ())) if x[2] > sonra and an - x[2] < 12]
        if not d:
            return None
        if d[-1][0]:
            return "calisiyor"
        if len(d) < 2:
            return None
        (c0, k0, t0), (_, k1, t1) = d[-2:]
        if t1 - t0 < 1.5:
            return None
        if not c0 and k0 == k1:
            return "duruyor" if k1 else "suresiz"
        return "calisiyor" if 0 < k0 - k1 <= t1 - t0 + 2 else None

    def _karar(self, gorulen, h, yapilan, adim):
        """Görülen ekrana göre ne yapılacak; tanımadığı ekranda hiçbir şey yapmaz"""
        if gorulen is None:
            return None
        if gorulen == "panel":
            if adim < 4:
                return "bitti"
            hal = self._panel_hali(h, yapilan.get("basla", 0))
            if hal != "duruyor":
                return hal
            karar = "basla"
        elif adim < {"legal": 1, "sunucu": 2, "karakter": 2, "kutu": 2, "balikbotu": 3}[gorulen]:
            return "dur"
        else:
            karar = gorulen
        return karar if time.time() - yapilan.get(karar, 0) >= self.SOGUMA[karar] else None

    def _uygula(self, ad, h, karar, yapilan, sefer):
        """Kararı uygula; beklerken ekran değişmiş olabilir diye önce yeniden bak"""
        g = self._goruntu(h)
        if g is None or sefer.iptal.is_set():
            return False
        if karar in ("sunucu", "karakter"):
            oldu = bool(self._gor(g, karar)) and self._enter(h)
        elif karar == "basla":
            p = self._gor(g, "panel")
            if not p or self._panel_hali(h, yapilan.get("basla", 0)) != "duruyor":
                return False
            if "basla" in yapilan and self.ekran.gorunen(h, *self.ekran.kutu(h)) < .5:
                return False                        # örtülü pencerenin görüntüsü eski olabilir, ikinci kez basma
            oldu = self._tikla(h, p[0] + self.BASLAT[0] * p[2], p[1] + self.BASLAT[1] * p[2])
        elif karar == "kutu":
            k = self._gor(g, "kutu")
            oldu = bool(k) and self._tikla(h, k[1], k[2])
            if oldu:
                yapilan["kutu_no"] = yapilan.get("kutu_no", 0) + 1
                LOG.info("%s: %s penceresi kapatıldı", ad, KutuBulucu.ADLAR[k[0]])
        else:
            if karar == "balikbotu" and self._gor(g, "panel"):
                return False                        # panel bu arada açılmış, tıklarsak kapanır
            yer = self._gor(g, karar)
            oldu = bool(yer) and self._tikla(h, *yer)
        if oldu and karar != "kutu":
            LOG.info("%s: %s", ad, {"legal": "giriş kısayolu tıklandı", "sunucu": "sunucu seçiminde Enter", "karakter": "karakter seçiminde Enter",
                                    "balikbotu": "Balık Botu düğmesi tıklandı", "basla": "Balık Botu panelinde Başlat tıklandı"}[karar])
        return oldu

    def _giris_tek(self, ad, sefer):
        """Bir pencerenin giriş işçisi: her turda önce bakar, sonra gerekeni yapar"""
        try:
            self._giris_dongu(ad, sefer)
        except Exception:
            LOG.exception("%s: giriş hatası", ad)
            self._soyle(f"{ad} oyuna giremedi", "uyari")
        finally:
            sefer.sira_birak(ad)
            sefer.suren.discard(ad)
            sefer.birakilan.discard(ad)
            self.cikti.put(("adim", ad, None))

    def _giris_dongu(self, ad, sefer):
        bas, asama, yapilan, tur, mesgul = time.time(), "giris", {}, 0, 0.0
        ilk = 90 if ad in self.kisa else self.GIRIS         # toparlarken tanınmayan ekranda uzun bekleme, pencere yenilensin
        self.kisa.discard(ad)
        son, sinir = bas + ilk, bas + self.GIRIS_TOPLAM
        while time.time() < min(son, sinir) and not sefer.iptal.is_set() and ad not in sefer.birakilan:
            tur_an = time.time()
            h = self.bul().get(ad)
            g = self._goruntu(h) if h else None
            metin = self.BEKLEYEN[asama]
            if g is not None:
                aranan = self.HEPSI if tur % 6 == 0 else self.ARA[asama]
                gorulen = next((e for e in aranan if (e != "kutu" or yapilan.get("kutu_no", 0) < 8) and self._gor(g, e)), None)
                tur += 1
                if gorulen == "kutu":
                    asama = asama if asama in ("balikbotu", "panel") else "karakter"
                elif gorulen:
                    if gorulen == "panel" and asama != "panel":
                        self.panel_ipucu.add(h)
                    asama = gorulen
                karar = self._karar(gorulen, h, yapilan, sefer.adim.get(ad, self.ayar["oto_adim"]))
                metin = self.BEKLEYEN[asama]
                if karar in self.BITIS:
                    m, renk = self.BITIS[karar]
                    LOG.info("%s: %s", ad, m)
                    self._soyle(f"{ad}: {m}" if karar == "dur" else f"{ad} {m}", renk)
                    return
                if karar:
                    metin, bekledi = self.ADIM[karar], 0.0
                    if self.ayar["giris_sirayla"] and karar in ("legal", "sunucu", "karakter") and not sefer.sira_al(ad):
                        metin, bekledi = "Sırada bekliyor", time.time() - tur_an + 1.5
                    else:
                        mesgul = mesgul or time.time()
                        self.cikti.put(("adim", ad, metin))
                        with self.eylem:
                            bos = self._bosta(1.2 if time.time() - mesgul < 20 else .4)
                            oldu = bos and self._uygula(ad, h, karar, yapilan, sefer)
                        if oldu:
                            yapilan[karar], mesgul, son = time.time(), 0.0, time.time() + self.GIRIS
                            if karar == "karakter":
                                sefer.sira_birak(ad)
                        elif not bos:
                            metin, bekledi = "Sen çalışırken bekliyor", time.time() - tur_an + 1.5
                    son, sinir = son + bekledi, sinir + bekledi      # beklemek süreden saymasın
            self.cikti.put(("adim", ad, metin))
            sefer.uyu(1.5)
        if not sefer.iptal.is_set() and ad not in sefer.birakilan:
            LOG.warning("%s: giriş tamamlanamadı (son görülen: %s)", ad, asama)
            self._soyle(f"{ad} oyuna giremedi", "uyari")

    def _hepsini_kapat(self):
        """Önce oyun pencereleri, hepsi kapanınca Dolphin Anty; hiçbir programı zorla sonlandırmaz"""
        oyun = self._hepsi()
        self.kapatilan.update(h for _, h in oyun)      # bilerek kapatılıyor, alarm verilmesin
        kalan = self._kapat_bekle(oyun, 1.5)
        for _ in range(3):
            for _, h in kalan:
                if self.ekran.var(h):
                    self._cik_de(h)
            kalan = [(ad, h) for ad, h in kalan if self.ekran.var(h)]
            if not kalan:
                break
            kalan = self._kapat_bekle(kalan, 1.5)
        # Dolphin'e az önce giden başlatma isteği geri alınamaz: geç açılan pencereyi de kapat
        while (self.dolphin_is and self.dolphin_is.is_alive()) or time.time() - self.dolphin_an < 12:
            gec = [(ad, h) for ad, h in self._hepsi() if (ad, h) not in kalan]
            if gec:
                LOG.info("geç açılan pencere kapatılıyor: %s", dizi(dict.fromkeys(ad for ad, _ in gec)))
                self.kapatilan.update(h for _, h in gec)
                oyun += gec
                for _, h in self._kapat_bekle(gec, 1.5):
                    self._cik_de(h)
            time.sleep(1)
        kalan = [(ad, h) for ad, h in dict.fromkeys(oyun) if self.ekran.var(h)]
        self.kapatilan.difference_update(h for _, h in kalan)
        dolphin = self._hepsi(True)
        if dolphin and not kalan:
            if any(ad != "Firefox" for ad, _ in oyun):
                time.sleep(8)       # Dolphin kapanan profillerin oturumunu kaydetsin
            self._kapat_bekle(dolphin, 8)
        if not oyun and not dolphin:
            self._soyle("Kapatılacak pencere bulunamadı", "uyari")
        elif kalan:
            self._soyle(f"Kapanmadı, elle kapat: {dizi(dict.fromkeys(ad for ad, _ in kalan))}", "kotu")
        else:
            self._soyle("Bütün oyun pencereleri kapatıldı", "iyi")

    @classmethod
    def oku(cls):
        """Kayıtlı düzen: {hesap adı: [x, y, genişlik, yükseklik]}"""
        d = _json_oku(DUZEN_YOLU) or {}
        return {ad: [int(x) for x in y] for ad, y in d.items()
                if ad in cls.HEDEF and isinstance(y, list) and len(y) == 4 and all(isinstance(x, (int, float)) for x in y)}

    def yerler(self, pencere):
        """Pencerelerin duracağı yerler: dörtlü düzende seçili ekranın dört köşesi, değilse kayıtlı yerler"""
        d = self.oku()
        if (d and not self.ayar["dortlu"]) or not pencere:
            return d
        e = ekranlar.monitorler()
        dolu = list(d.values()) or [y for y in map(self._pencere_yeri, pencere.values()) if y]
        m = ekranlar.ekran_sec(e, dolu, self.ayar["dortlu_ekran"])
        if m and self.ayar["dortlu"] and not self.ayar["dortlu_ekran"]:
            self._ekran_yaz(m)
        m = m or ekranlar.ekran_sec(e, dolu)              # seçili ekran şu an kapalı: açılana dek öbüründe dursun
        return ekranlar.dorde_bol(m["calisma"]) if m else d

    def _ekran_yaz(self, m):
        LOG.info("dörtlünün ekranı: %s %s", m["ad"], m["yer"])
        self.ayar["dortlu_ekran"] = m["no"]
        self.cikti.put(("is", self.ayar.kaydet))

    def _pencere_yeri(self, h):
        """[x, y, genişlik, yükseklik]"""
        r = wintypes.RECT()
        return [r.left, r.top, r.right - r.left, r.bottom - r.top] if self.ekran.u.GetWindowRect(h, ctypes.byref(r)) else None

    def _kenarlik(self, h):
        """Pencerenin görünmeyen kenar payı: sol, üst, sağ, alt"""
        r, p = wintypes.RECT(), wintypes.RECT()
        if not self.ekran.u.GetWindowRect(h, ctypes.byref(r)) or ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 9, ctypes.byref(p), 16):
            return 0, 0, 0, 0
        k = p.left - r.left, p.top - r.top, r.right - p.right, r.bottom - p.bottom
        return k if all(0 <= x <= 30 for x in k) else (0, 0, 0, 0)

    def koy(self, h, yer):
        """Pencereyi yerine koy"""
        u = self.ekran.u
        if u.IsIconic(h) or u.IsZoomed(h):
            u.ShowWindow(h, 9)
            time.sleep(.3)
        for _ in range(2 if self.ayar["dortlu"] else 1):          # ekran değişince ölçek de değişebilir, ikinci kez ölç
            sol, ust, sag, alt = self._kenarlik(h) if self.ayar["dortlu"] else (0, 0, 0, 0)
            x, y, w, yk = yer
            u.SetWindowPos(h, None, x - sol, y - ust, w + sol + sag, yk + ust + alt, 0x0054)     # sırasını ve etkin pencereyi değiştirme
            time.sleep(.1)
        self.konan[h] = self._pencere_yeri(h)

    def _ac(self, yol, *arg):
        if not os.path.exists(yol):
            return False
        # Açılan program, exe'nin geçici klasöründeki dosyaları kullanmasın
        self.ekran.k.SetDllDirectoryW(None)
        try:
            ortam = {a: v for a, v in os.environ.items() if not a.startswith(("_PYI", "_MEI", "TCL_", "TK_"))}
            subprocess.Popen([yol, *arg], cwd=os.path.dirname(yol), env=ortam, close_fds=True)
            return True
        except OSError as e:
            LOG.warning("açılamadı: %s: %s", yol, e)
            return False
        finally:
            if getattr(sys, "_MEIPASS", None):
                self.ekran.k.SetDllDirectoryW(sys._MEIPASS)

    def _tek_kapat(self, ad):
        """Yalnız bu hesabın penceresini kapat"""
        if ad in self.sefer.suren:
            self.sefer.birakilan.add(ad)
        p = [(a, h) for a, h in self._hepsi() if a == ad]
        if not p:
            self._soyle(f"{ad} zaten kapalı", "uyari")
            return True
        self.kapatilan.update(h for _, h in p)
        kalan = self._kapat_bekle(p, 1.5)
        for _ in range(3):
            for _, h in kalan:
                if self.ekran.var(h):
                    self._cik_de(h)
            kalan = [(a, h) for a, h in kalan if self.ekran.var(h)]
            if not kalan:
                break
            time.sleep(1)
        self.kapatilan.difference_update(h for _, h in kalan)
        self._soyle(f"{ad} kapanmadı" if kalan else f"{ad} kapatıldı", "kotu" if kalan else "yazi")
        return not kalan

    def _durdur(self, ad):
        """Botu panelindeki Durdur düğmesiyle durdur; yalnız çalıştığından eminken basar"""
        h, son, basti = self.bul().get(ad), time.time() + 40, 0.0
        if ad in self.sefer.suren:
            self.sefer.birakilan.add(ad)
        while h and time.time() < son:
            hal = self._panel_hali(h, basti)
            if hal in ("duruyor", "suresiz"):
                if basti:
                    LOG.info("%s: bot durduruldu", ad)
                    self.durduruluyor(ad, True)
                self._soyle(f"{ad} botu durduruldu" if basti else f"{ad} botu zaten duruyor", "uyari")
                return
            if hal == "calisiyor" and (not basti or (time.time() - basti > 8 and self.ekran.gorunen(h, *self.ekran.kutu(h)) >= .5)):
                with self.eylem:
                    g = self._goruntu(h) if self._bosta(1.2) else None
                    p = self._gor(g, "panel") if g is not None else None
                    if p:
                        self.durduruluyor(ad, False)
                        if self._tikla(h, p[0] + self.BASLAT[0] * p[2], p[1] + self.BASLAT[1] * p[2]):
                            basti = time.time()
                            LOG.info("%s: Balık Botu panelinde Durdur tıklandı", ad)
            time.sleep(.7)
        self._soyle(f"{ad} botu durdurulamadı, paneli görünmüyor olabilir" if h else f"{ad} penceresi açık değil", "kotu")

    def _hepsini_ac(self, adlar):
        # Firefox zaten açıksa ikinci sekme açıp oyunu arkaya atma
        profil, yok, acik = [ad for ad in adlar if ad != "Firefox"], [], self.bul()
        if "Firefox" in adlar and "Firefox" not in acik and not self._ac(FIREFOX_YOLU, "https://play.alfa2.org/"):
            yok.append("Firefox IP")
        if profil and (len(adlar) > 1 or any(ad not in acik for ad in profil)):
            if not self._ac(DOLPHIN_YOLU):
                yok.append("Dolphin Anty")
            elif self.ayar["dolphin_oto"] or len(adlar) == 1:
                self.dolphin_is = threading.Thread(target=self._dolphin, args=(self.sefer, profil), daemon=True, name="dolphin")
                self.dolphin_is.start()
        if yok:
            self._soyle(f"{dizi(yok)} açılamadı", "kotu")
        if yok and len(yok) == ("Firefox" in adlar) + bool(profil):
            return None
        self._soyle("Pencereler açılıyor, açıldıkça yerine konacak" if len(adlar) > 1 else f"{adlar[0]} açılıyor")
        return {"son": time.time() + self.BEKLE, "ilk": {}, "bitti": set(), "adlar": set(adlar)}

    def _dolphin_isaret(self):
        self.dolphin_an = time.time()

    def _dolphin(self, sefer, adlar):
        """Profilleri başlat, sonra Dolphin Anty penceresini küçült"""
        try:
            acik = {ad for ad, _ in self._hepsi()}
            kapali = [(ad, k) for ad, k in sorted(self.HEDEF.items(), key=lambda z: dogal(z[0]))
                      if ad in adlar and ad not in acik]
            if not dolphin_baslat(kapali, sefer.iptal, self._dolphin_isaret):
                return
            if not sefer.uyu(6):
                return
            for _, h in self._hepsi(True):
                if not self.ekran.kucuk(h):
                    self.ekran.u.ShowWindow(h, 6)
                    LOG.info("dolphin anty küçültüldü")
        except Exception:
            LOG.exception("dolphin başlatma hatası")

    def _yerlestir(self):
        p = self.bul()
        y = self.yerler(p)
        konan = [ad for ad in self.HEDEF if ad in p and ad in y]
        for ad in konan:
            self.koy(p[ad], y[ad])
        self._soyle(f"Yerleştirildi: {dizi(konan)}" if konan else "Açık Alfa penceresi bulunamadı", "iyi" if konan else "uyari")

    def _kaydet(self):
        u, yeni, atlanan = self.ekran.u, {}, []
        if self.ayar["dortlu"]:
            yer = [y for h in self.bul().values() if not u.IsIconic(h) for y in [self._pencere_yeri(h)] if y]
            e = ekranlar.monitorler()
            pay = lambda m: sum(m["yer"][0] <= x + w / 2 < m["yer"][2] and m["yer"][1] <= y + yk / 2 < m["yer"][3] for x, y, w, yk in yer)
            m = max(e, key=pay, default=None)
            if not yer or not m:
                self._soyle("Kaydedilecek açık pencere bulunamadı", "uyari")
                return
            self._ekran_yaz(m)
            self._yerlestir()
            self._soyle(f"Dörtlü artık şu ekranda duracak: {m['ad']}", "iyi")
            return
        for ad, h in self.bul().items():
            if u.IsIconic(h):
                atlanan.append(ad)
                continue
            r = wintypes.RECT()
            if u.GetWindowRect(h, ctypes.byref(r)):
                yeni[ad] = [r.left, r.top, r.right - r.left, r.bottom - r.top]
        if yeni:
            try:
                os.makedirs(os.path.dirname(DUZEN_YOLU), exist_ok=True)
                with open(DUZEN_YOLU + ".yeni", "w", encoding="ascii") as f:
                    json.dump({**self.oku(), **yeni}, f, indent=2)
                os.replace(DUZEN_YOLU + ".yeni", DUZEN_YOLU)
            except OSError as e:
                LOG.error("düzen yazılamadı: %s", e)
                self._soyle("Düzen kaydedilemedi", "kotu")
                return
        ek = f" ({dizi(atlanan)} küçültülmüş, atlandı)" if atlanan else ""
        self._soyle((f"Düzen kaydedildi: {dizi(ad for ad in self.HEDEF if ad in yeni)}" if yeni else "Kaydedilecek açık pencere bulunamadı") + ek,
                    "iyi" if yeni else "uyari")

    def _soyle(self, metin, renk="yazi"):
        self.cikti.put(("duzen_olay", metin, renk))

    def _bekle_tur(self, b):
        """Açılan her pencereyi yerine koy, 4 saniye sonra bir kez daha koy; iş bitince None"""
        an, p = time.time(), self.bul()
        self.acik = set(p)
        y = self.yerler(p)
        for ad, h in p.items():
            if ad not in b["adlar"] or ad in b["bitti"] or ad not in y:
                continue
            if b["ilk"].get(ad, (None,))[0] != h:
                b["ilk"][ad] = (h, an)
                self.koy(h, y[ad])
            elif an - b["ilk"][ad][1] >= 4:
                self.koy(h, y[ad])
                b["bitti"].add(ad)
                self._isci_baslat(ad)               # yerleşen pencere diğerlerini beklemesin
        self.cikti.put(("duzen", f"Yerleşen: {len(b['bitti'])}/{len(b['adlar'])}"))
        if b["bitti"] >= b["adlar"] or an > b["son"]:
            konan = [ad for ad in self.HEDEF if ad in b["bitti"]]
            self._soyle(f"Yerleştirildi: {dizi(konan)}" if konan else "Pencere açılmadı, beklemeyi bıraktım", "iyi" if konan else "uyari")
            self.sefer.suren.intersection_update(self.sefer.isci)
            return None
        return b

    def run(self):
        """Ana döngü"""
        bekle, son = None, 0.0
        LOG.info("komut satırı okunabiliyor: %s", len(self._surec_yazisi(os.getpid()).split(".exe")) > 2)
        while True:
            try:
                istek = self.isler.get(timeout=2)
            except queue.Empty:
                istek = None
            try:
                istek, tek, adim = istek if isinstance(istek, tuple) else (istek, None, None)
                if istek and -self._girdi_yasi(self.ekran.k.GetTickCount()) > 30_000:
                    self.ekran.ekrani_ac()
                    time.sleep(1)
                    self.kendi_tik = self.ekran.k.GetTickCount()
                if istek == "yenile":
                    if self._tek_kapat(tek):
                        time.sleep(1 if tek == "Firefox" else 6)      # Dolphin profili kaydetsin
                        istek = "ac"
                if istek == "ac" and tek:
                    if not bekle and not self.sefer.suren:
                        self.sefer.iptal.set()
                        self.sefer = Sefer()
                    son_isci = time.time() + 5
                    while tek in self.sefer.birakilan and tek in self.sefer.suren and time.time() < son_isci:
                        time.sleep(.2)              # kapatılan pencerenin işçisi çıksın
                    if tek in self.sefer.birakilan:
                        self.sefer.birakilan.discard(tek)
                        self.sefer.suren.discard(tek)
                    if tek in self.sefer.suren:
                        self._soyle(f"{tek} zaten açılıyor")
                    else:
                        self.sefer.isci.discard(tek)
                        self.sefer.suren.add(tek)
                        self.sefer.adim.pop(tek, None)
                        if adim:
                            self.sefer.adim[tek] = adim
                        yeni = self._hepsini_ac([tek])
                        if yeni and bekle:
                            bekle["adlar"].add(tek)
                            bekle["bitti"].discard(tek)
                            bekle["ilk"].pop(tek, None)
                            bekle["son"] = yeni["son"]
                        elif yeni:
                            bekle = yeni
                        else:
                            self.sefer.suren.discard(tek)
                elif istek == "ac":
                    self.sefer.iptal.set()          # süren eski açılış varsa bıraksın
                    self.sefer = Sefer(self.HEDEF if self.ayar["oto_adim"] else ())
                    bekle = self._hepsini_ac(list(self.HEDEF))
                elif istek == "kapat" and tek:
                    if bekle:
                        bekle["adlar"].discard(tek)
                    self.vazgec(tek)
                    self._tek_kapat(tek)
                elif istek == "durdur":
                    self._durdur(tek)
                elif istek == "kapat":
                    self.vazgec()
                    self.sefer.iptal.set()
                    bekle = None
                    self.cikti.put(("duzen", "Kapatılıyor"))
                    self._hepsini_kapat()
                elif istek == "pckapat":
                    self.vazgec()
                    self.sefer.iptal.set()
                    bekle = None
                    self._hepsini_kapat()
                    self.cikti.put(("pckapat",))
                elif istek in ("yerlestir", "kaydet"):
                    {"yerlestir": self._yerlestir, "kaydet": self._kaydet}[istek]()
                if bekle:
                    bekle = self._bekle_tur(bekle)
                elif istek or time.time() - son >= 6:
                    son, p = time.time(), self.bul()
                    self.acik = set(p)
                    self.cikti.put(("duzen", f"Açık: {len(p)}/{len(self.HEDEF)}"))
            except Exception:
                LOG.exception("düzen hatası")


class Bekci(threading.Thread):
    """Dört pencereyi bir arada tutar: birlikte öne gelirler; monitör gidip gelince eski yerlerine dönerler"""

    def __init__(self, duzen, calisan):
        super().__init__(daemon=True, name="bekci")
        self.duzen, self.calisan = duzen, calisan
        self.son_on, self.kucukler = None, {}
        self.ekranlar, self.eksik_an, self.degisim = None, 0.0, 0.0
        self.aday, self.aday_an = None, 0.0
        self.iz, self.eski, self.elle = collections.deque(maxlen=3), {}, {}

    def run(self):
        """Ana döngü"""
        son = 0.0
        while True:
            time.sleep(.4)
            try:
                if not self.duzen.eylem.acquire(blocking=False):
                    self.son_on = None
                    continue
                try:
                    p = self.duzen.bul()
                    if self.duzen.ayar["dortlu"]:
                        self._birlikte(p)
                    if time.time() - son >= 2:
                        son = time.time()
                        self._ekran_bak(p, ekranlar.monitorler(), son)
                finally:
                    self.duzen.eylem.release()
            except Exception:
                LOG.exception("bekçi hatası")
                time.sleep(5)

    def _birlikte(self, p):
        """Biri öne gelince öbürleri de gelsin; bot çalışmıyorsa birlikte küçülsünler"""
        u = self.duzen.ekran.u
        kucuk = {ad: bool(u.IsIconic(h)) for ad, h in p.items()}
        for ad, k in kucuk.items():
            if k != self.kucukler.get(ad, k):
                for b, h in p.items():
                    if b != ad and kucuk[b] != k and (not k or not self.calisan()):      # küçülen pencerede bot durabilir
                        u.ShowWindow(h, 7 if k else 4)
                kucuk = {b: bool(u.IsIconic(h)) for b, h in p.items()}
                break
        self.kucukler = kucuk
        on = u.GetAncestor(u.GetForegroundWindow(), 3)
        if on != self.son_on and on in p.values():
            for h in p.values():
                if h != on and not u.IsIconic(h):
                    u.SetWindowPos(h, on, 0, 0, 0, 0, 0x0013)
        self.son_on = on

    def _ekran_bak(self, p, simdi, an):
        """Monitör düzeni değişti mi, pencereler kendiliğinden kaydı mı"""
        d, u = self.duzen, self.duzen.ekran.u
        yer = lambda: {h: y for h in p.values() if not u.IsIconic(h) and not u.IsZoomed(h) for y in [d._pencere_yeri(h)] if y}
        imza = {m["no"]: m["yer"] for m in simdi}
        if self.ekranlar is None:
            self.ekranlar = imza
        if imza != self.ekranlar:
            if not self.eksik_an:
                self.eksik_an, self.eski = an, dict(self.iz[0]) if self.iz else {}
                LOG.info("monitör düzeni değişti: %s -> %s", self.ekranlar, imza)
            self.degisim = 0.0
            if imza != self.aday:
                self.aday, self.aday_an = imza, an
            elif an - self.aday_an >= 8 and (self.ekranlar.keys() <= imza.keys() or an - self.aday_an > 12 * 3600):
                # Kalıcı yeni düzen: çözünürlük değişti ya da monitör eklendi
                LOG.info("yeni monitör düzeni kabul edildi")
                self.ekranlar, self.eksik_an, self.aday = imza, 0.0, None
                self.eski.clear()
                self.iz.clear()
                if d.ayar["dortlu"] and d.konan:
                    d.isler.put("yerlestir")
            return
        self.aday = None
        if self.eksik_an:
            self.degisim = self.degisim or an
            if an - self.degisim < 4:                     # Windows pencereleri kendisi de taşıyor, bitirsin
                return
            sure, kayan = self.degisim - self.eksik_an, 0
            for h, y in yer().items():
                hedef = self.eski.get(h) if self.elle.get(h) else d.konan.get(h) or self.eski.get(h)
                if hedef and hedef != y:
                    u.SetWindowPos(h, None, *hedef, 0x0054)
                    kayan += 1
            LOG.info("monitör düzeni geri geldi, %d sn sürdü, yerine konan pencere: %d", sure, kayan)
            d._soyle(f"Bir monitör {sure_yaz(max(1, sure))} kapanıp açıldı" + (", pencereler yerine kondu" if kayan else ""), "yazi")
            self.eksik_an = self.degisim = 0.0
            self.iz.clear()
            return
        y = yer()
        for h, x in y.items():
            k = d.konan.get(h)
            if not d.ayar["dortlu"] or not k or x == k:
                self.elle.pop(h, None)
            elif h not in self.elle:
                self.elle[h] = d.kullanici_sn() < 6         # o sırada fare oynuyorsa kullanıcı taşımıştır, dokunma
                if not self.elle[h]:
                    LOG.info("kendiliğinden kayan pencere yerine konuyor: %s -> %s", x, k)
                    u.SetWindowPos(h, None, *k, 0x0054)
        self.iz.append(y)


class Arayuz:
    """Tek pencerelik panel"""

    EN, SAHNE, SU = 680, 392, 140
    SATIR = (("durum", 62), ("kalan", 101), ("yem", 143), ("tutulan", 185), ("haber", 227))
    SATIR_AD = {"durum": "Durum", "kalan": "Kalan süre", "yem": "Yem", "tutulan": "Tutulan", "haber": "Haber ver"}

    def __init__(self, ayar, ekran, gizli=False):
        self.ayar, self.ekran = ayar, ekran
        self.tepsi = None
        self.gelen = queue.Queue()
        self.telefon = kopru.Kopru(ayar["kod"], self._komut, lambda: self.gelen.put(("telefon",)),
                                   itici=kopru.Itici(ayar["itme_anahtar"]) if ayar["itme_anahtar"] else None, itme_adres=ayar["itme_adres"],
                                   itme_kaydet=lambda adres: self.gelen.put(("is", lambda: (ayar.update(itme_adres=adres), ayar.kaydet()))))
        self.telefon.telefon = ayar["telefon"]
        self.telefon.sabit = {"ayar_listesi": [
            {"ad": ad, "metin": m, "aciklama": a, "secenek": [list(s) for s in sec] if sec else None} for ad, m, a, sec in AYARLAR], "olaylar": []}
        self.bildirici = Bildirici(ayar, self.telefon)
        self.duzen = Duzen(ekran, self.gelen, ayar)
        self.nobetci = Nobetci(ayar, ekran, self.bildirici, self.gelen, self.duzen)
        self.bekci = Bekci(self.duzen, lambda: any(z["durum"] == "calisiyor" for z in self.ozetler))
        kara, ayar["kara"] = ayar["kara"], []
        # Güncelleme programı yeniden açtıysa siyah ekranlar siyah kalsın
        self.karartma = ekranlar.Karartma(lambda: self.gelen.put(("ekranlar",)), kara[1:] if kara and time.time() - kara[0] < 180 else (), self._fare_durt)
        self.duzen.durduruluyor, self.duzen.vazgec = self.nobetci.bilerek, self.nobetci.birak
        self.baslik_su, self.duzen_su, self.yeni_surum, self.son_kare = ("Pencerelere bakılıyor", "", "yazi"), "", "", 0.0
        self.durak, self.ozetler, self.sutun = False, [], {}
        self.sorunlu, self.sallanan, self.son_bakis, self.olay_no = False, {}, 0.0, 0
        self.adim = {}
        ctk.set_appearance_mode("dark")
        self.kok = k = ctk.CTk(fg_color=DIP)
        if gizli and ayar["telefon"]:
            k.withdraw()              # telefon bağlı değilse pencere açılır ki eşleştirilebilsin
        self.o = o = max(1.0, k.winfo_fpixels("1i") / 96) if NT else 1.0
        k.title(UYGULAMA)
        k.minsize(round(600 * o), round(650 * o))
        k.geometry(self._konum())
        self._simge(k)
        aile = set(__import__("tkinter.font").font.families(k))
        self.F1 = next((f for f in ("Bahnschrift SemiBold", "Poppins Medium", "Segoe UI Semibold") if f in aile), "Segoe UI")
        self.F2 = next((f for f in ("Segoe UI", "Selawik", "DejaVu Sans") if f in aile), "TkDefaultFont")
        self._kur()
        k.protocol("WM_DELETE_WINDOW", self._simgeye_in)
        k.report_callback_exception = lambda *a: LOG.error("arayüz hatası", exc_info=a)
        self.gecmis = collections.deque(maxlen=50)
        for z in (_json_oku(OLAY_YOLU) or {}).get("olaylar") or []:
            if isinstance(z, list) and len(z) == 3:
                self.gecmis.append(z)
                self._satir(*z)
        self.listeye("Nöbet başladı")
        self.bilinen = set()
        for t in (self.telefon, self.bildirici, self.nobetci, self.duzen, self.bekci, self.karartma):
            t.start()
        threading.Thread(target=self._surum_bak, daemon=True, name="surum").start()
        if NT:
            threading.Thread(target=self._tepsi_kur, daemon=True, name="tepsi").start()
        k.after(150, self._bak)
        k.after(1000, self._saniye)

    def _tepsi_kur(self):
        """Saatin yanındaki simge"""
        try:
            import pystray
            ui = lambda f: lambda *_: self.gelen.put(("is", f))
            self.tepsi_resim = {a: Image.open(veri(d)).convert("RGBA") for a, d in ((False, "simge.ico"), (True, "simge_alarm.ico"))}
            menu = pystray.Menu(pystray.MenuItem("Aç", ui(self.one_gel), default=True), pystray.MenuItem(f"Ekranları karart / aç ({ekranlar.KISAYOL})", ui(self.karartma.degistir)), pystray.Menu.SEPARATOR, pystray.MenuItem("Çıkış", ui(self._kapat_sor)))
            t = pystray.Icon("alfa2panel", self.tepsi_resim[False], "Alfa2 Panel", menu)

            def hazir(_):
                for _ in range(60):         # Windows yeni açılırken görev çubuğu henüz hazır olmayabilir
                    try:
                        t.visible = True
                        self.tepsi = t
                        LOG.info("simge hazır")
                        return
                    except Exception:
                        time.sleep(2)
            t.run(hazir)
        except Exception:
            LOG.exception("simge kurulamadı")

    def _simgeye_in(self):
        """X: program kapanmaz, saatin yanındaki simgeye iner"""
        if not self.tepsi:
            self._kapat_sor()
            return
        if self.kok.state() == "normal":
            self.ayar["konum"] = self.kok.geometry()
        self.kok.withdraw()
        if not self.ayar["ipucu"]:
            self.ayar["ipucu"] = True
            self.tepsi.notify("Panel burada çalışmaya devam ediyor. Açmak için simgeye tıkla.", "Alfa2 Panel")
        self.ayar.kaydet()

    def _konum(self):
        o, w, h = self.o, round(self.EN * self.o), round(710 * self.o)
        m = re.fullmatch(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)", self.ayar["konum"])
        if m:
            x, y = int(m[3].lstrip("+")), int(m[4].lstrip("+"))
            sx, sy = self.kok.winfo_vrootx(), self.kok.winfo_vrooty()
            if sx <= x <= sx + self.kok.winfo_vrootwidth() - 200 and sy <= y <= sy + self.kok.winfo_vrootheight() - 200:
                return f"{max(round(560 * o), int(m[1]))}x{max(round(600 * o), int(m[2]))}+{x}+{y}"
        return f"{w}x{h}+{max(0, (self.kok.winfo_screenwidth() - w) // 2)}+{max(0, (self.kok.winfo_screenheight() - h) // 3)}"

    def _simge(self, k, alarm=False):
        yol = veri("simge_alarm.ico" if alarm else "simge.ico")
        try:
            k.iconbitmap(yol)
        except tk.TclError:
            pass

    def yazi(self, boy, kalin=False):
        """Ölçekli yazı tipi"""
        return (self.F1 if kalin else self.F2, -round(boy * self.o))

    def dugme(self, ana, metin, komut, w=110, asil=False, zemin=GOK):
        """Tek tip düğme"""
        o = self.o
        return ctk.CTkButton(
            ana, text=metin, command=komut, width=round(w * o), height=round(32 * o), corner_radius=round(8 * o), bg_color=zemin,
            font=ctk.CTkFont(self.F2, round(13 * o)), fg_color=UYARI if asil else "#27405A" if zemin == GOK else "#1D4B58",
            hover_color="#FFD766" if asil else "#33516F" if zemin == GOK else "#286070", text_color="#22200F" if asil else YAZI)

    def _anahtar(self, ana, komut, acik, zemin):
        """Aç kapa düğmesi"""
        o = self.o
        m = ctk.CTkSwitch(ana, text="", width=round(38 * o), switch_width=round(38 * o), switch_height=round(20 * o), border_width=round(2 * o), bg_color=zemin,
                          fg_color="#2F5662", progress_color="#6FA83A", button_color=YAZI, button_hover_color="#FFFFFF", command=komut)
        (m.select if acik else m.deselect)()
        return m

    def _kur(self):
        o, k = self.o, self.kok
        self.res = {t: ImageTk.PhotoImage(samandira(round(30 * o), t), master=k) for t in ("dik", "yatik", "soluk")}
        self.tuval = c = tk.Canvas(k, height=round(self.SAHNE * o), bg=GOK, highlightthickness=0, bd=0)
        c.pack(fill="x")
        self.arka = c.create_image(0, 0, anchor="nw")
        self.baslik = c.create_text(round(24 * o), round(20 * o), anchor="nw", fill=YAZI, font=self.yazi(27, True), text="Pencerelere bakılıyor")
        self.alt = c.create_text(round(25 * o), round(58 * o), anchor="nw", fill=SOLUK, font=self.yazi(14), text="Oyundaki Balık Botu paneli aranıyor.")
        # Sağ üst: büyük AnyDesk, altında duraklat/başlat ve ayar çarkı
        self.iko = {t: ctk.CTkImage(ikon(t, renk), size=(round(b * o),) * 2) for t, renk, b in (
            ("duraklat", YAZI, 13), ("baslat", "#22200F", 13), ("cark", YAZI, 18))}
        self.any_dugme = self.dugme(c, "AnyDesk", self._anydesk, 156)
        self.any_dugme.configure(height=round(46 * o), fg_color="#EF443B", hover_color="#FF6259", text_color="#FFFFFF",
                                 font=ctk.CTkFont(self.F2, round(18 * o), "bold"))
        self.dur_dugme = self.dugme(c, "Duraklat", self._duraklat, 112)
        self.dur_dugme.configure(image=self.iko["duraklat"], compound="left")
        self.ayar_dugme = self.dugme(c, "", self._ayarlar, 34)
        self.ayar_dugme.configure(image=self.iko["cark"])
        self.sag = [(c.create_window(0, round(y * o), anchor="ne", window=d), x) for d, x, y in (
            (self.any_dugme, 24, 18), (self.ayar_dugme, 24, 72), (self.dur_dugme, 68, 72))]
        self.satir = {ad: c.create_text(round(24 * o), round((self.SU + y) * o), anchor="w", fill=SOLUK, font=self.yazi(13), text=self.SATIR_AD[ad], state="hidden") for ad, y in self.SATIR}
        self.bos = c.create_text(0, round((self.SU + 110) * o), anchor="center", fill=SOLUK, font=self.yazi(14), justify="center", text="", state="hidden")
        c.bind("<Configure>", lambda e: self._yerlestir(e.width))
        self.genislik = 0
        alt = tk.Frame(k, bg=DIP)
        alt.pack(fill="both", expand=True, padx=round(24 * o), pady=(round(14 * o), round(14 * o)))
        t = tk.Frame(alt, bg=DIP)
        t.pack(fill="x")
        tk.Label(t, text="Telefon", bg=DIP, fg=SOLUK, font=self.yazi(13), width=0, anchor="w").pack(side="left")
        self.tel = tk.Label(t, bg=DIP, fg=YAZI, font=self.yazi(14), anchor="w", justify="left")
        self.tel.pack(side="left", padx=(round(14 * o), 8), fill="x", expand=True)
        self.tel_bagla = self.dugme(t, "Telefonu bağla", self._telefon, 124, zemin=DIP)
        self.tel_dene = self.dugme(t, "Deneme gönder", self._dene, 124, zemin=DIP)
        self.tel_dene.pack(side="right")
        self.tel_bagla.pack(side="right", padx=(0, round(8 * o)))
        t = tk.Frame(alt, bg=DIP)
        t.pack(fill="x", pady=(round(10 * o), 0))
        tk.Label(t, text="Pencereler", bg=DIP, fg=SOLUK, font=self.yazi(13), anchor="w").pack(side="left")
        for n, (metin, istek, w) in enumerate((("Düzeni kaydet", "kaydet", 112), ("Yerleştir", "yerlestir", 84), ("Hepsini kapat", "kapat", 108), ("Hepsini aç", "ac", 94))):
            self.dugme(t, metin, self._oyunlari_kapat if istek == "kapat" else lambda i=istek: self.duzen.isler.put(i), w, zemin=DIP).pack(side="right", padx=(0, round(8 * o) if n else 0))
        self.duz = tk.Label(t, bg=DIP, fg=YAZI, font=self.yazi(14), anchor="w", justify="left", wraplength=round(140 * o))
        self.duz.pack(side="left", padx=(round(14 * o), 8), fill="x", expand=True)
        self.ekran_satir, self.ekran_dugme = tk.Frame(alt, bg=DIP), None
        self.ekran_satir.pack(fill="x", pady=(round(10 * o), 0))
        tk.Frame(alt, bg=CIZGI, height=1).pack(fill="x", pady=round(12 * o))
        self.liste = tk.Text(alt, bg=DIP, fg=YAZI, font=self.yazi(13), bd=0, highlightthickness=0, wrap="word", cursor="arrow",
                             state="disabled", height=4, spacing1=round(3 * o), spacing3=round(3 * o), tabs=(round(56 * o),))
        kaydir = ctk.CTkScrollbar(alt, command=self.liste.yview, width=round(12 * o), fg_color=DIP, button_color="#24515E", button_hover_color="#2F6675")
        self.liste.configure(yscrollcommand=kaydir.set)
        kaydir.pack(side="right", fill="y")
        self.liste.pack(side="left", fill="both", expand=True)
        for ad, r in RENK.items():
            self.liste.tag_configure(ad, foreground=r)
        self.liste.tag_configure("satir", lmargin2=round(56 * o))
        self._telefon_yaz()

    def _ekranlar_yaz(self):
        """Her monitör için 'karart / aç' düğmesi"""
        o, durum = self.o, self.karartma.durum()
        if durum == self.ekran_dugme:
            return
        self.ekran_dugme = durum
        for c in self.ekran_satir.winfo_children():
            c.destroy()
        if not durum:
            return
        tk.Label(self.ekran_satir, text="Siyah ekran", bg=DIP, fg=SOLUK, font=self.yazi(13), anchor="w").pack(side="left")
        siyah = sum(k for _, _, k in durum)
        if len(durum) > 1:
            self.dugme(self.ekran_satir, "Hepsini aç" if siyah == len(durum) else "Hepsini karart",
                       lambda: self.karartma.ayarla("hepsi", siyah < len(durum)), 112, zemin=DIP).pack(side="right")
        for n, (no, ad, k) in enumerate(reversed(durum)):
            self.dugme(self.ekran_satir, f"{ad[:18]}: siyah" if k else ad[:18], lambda no=no, k=k: self.karartma.ayarla(no, not k), 112, k, DIP).pack(
                side="right", padx=(0, round(8 * o) if n or len(durum) > 1 else 0))
        tk.Label(self.ekran_satir, text=f"Geri açma: {ekranlar.KISAYOL}" if siyah else "", bg=DIP, fg=YAZI, font=self.yazi(13), anchor="w").pack(side="left", padx=(round(14 * o), 0))

    def _fare_durt(self):
        """Fareyi görünmeyecek kadar kıpırdat; kullanıcı dokunmuş sayılmasın"""
        self.ekran.ekrani_ac()
        self.duzen.kendi_tik = self.ekran.k.GetTickCount()

    def _ayar_degisti(self, ad):
        """Ayarın hemen etkisi olsun"""
        if ad == "dortlu":
            self.duzen.konan.clear()
            if self.duzen.acik and not self.ekran.kilitli():
                self.duzen.isler.put("yerlestir")

    def _yerlestir(self, w):
        if w < 200 or w == self.genislik:
            return
        self.genislik, o, c = w, self.o, self.tuval
        self.arka_res = ImageTk.PhotoImage(sahne(w, round(self.SAHNE * o), round(self.SU * o)), master=self.kok)
        c.itemconfigure(self.arka, image=self.arka_res)
        for i, x in self.sag:
            c.coords(i, w - round(x * o), c.coords(i)[1])
        c.coords(self.bos, w / 2, round((self.SU + 110) * o))
        c.itemconfigure(self.alt, width=w - round(222 * o))
        c.itemconfigure(self.bos, width=w - round(120 * o))
        self._sutunlar(True)
        self._basliklar(time.time())

    def _sigdir(self, metin):
        """Başlığı düğmelere değmeyecek boyda yaz"""
        yer = self.genislik - round(222 * self.o)
        for boy in range(27, 14, -1):
            f = self.yazi(boy, True)
            if tkfont.Font(root=self.kok, font=f).measure(metin) <= yer:
                break
        self.tuval.itemconfigure(self.baslik, font=f)

    def _sutunlar(self, zorla=False):
        """Her pencere için bir sütun kur"""
        o, c, adlar = self.o, self.tuval, [z["ad"] for z in self.ozetler]
        if self.genislik < 200 or (not zorla and list(self.sutun) == adlar):
            return
        for s in self.sutun.values():
            for i in s["ogeler"]:
                c.delete(i)
            s["haber"].destroy()
            s["kaldir"].destroy()
        self.sutun = {}
        for i in self.satir.values():
            c.itemconfigure(i, state="normal" if adlar else "hidden")
        sol = round(112 * o)
        en = (self.genislik - sol - round(10 * o)) / max(1, len(adlar))
        for n, ad in enumerate(adlar):
            x = sol + en * (n + .5)
            y = lambda d: round((self.SU + d) * o)
            s = {"x": x, "ad": c.create_text(x, y(38), anchor="center", fill=YAZI, font=self.yazi(16, True), text=self._ad(ad), width=en - 6, justify="center")}
            s["ip"] = c.create_line(x, y(12), x, y(27), fill="#3B6B76")
            s["res"] = c.create_image(x, round((self.SU - 4) * o), anchor="center", image=self.res["soluk"])
            for r, d in self.SATIR[:4]:
                if r == "durum":
                    s[r] = c.create_text(x, y(d - 9), anchor="n", fill=YAZI, text="", width=en - 4, justify="center", font=self.yazi(14))
                else:
                    s[r] = c.create_text(x, y(d), anchor="center", fill=YAZI, text="", width=en - 4, justify="center", font=self.yazi(17, True))
                    s[r + "_not"] = c.create_text(x, y(d + 17), anchor="center", fill=SOLUK, text="", width=en, justify="center", font=self.yazi(11.5))
            s["haber"] = self._anahtar(c, lambda a=ad: self._sustur(a), ad not in self.ayar["sessiz"], SU)
            s["kaldir"] = self.dugme(c, "Kaldır", lambda a=ad: self.nobetci.kaldir(a), 70, zemin=SU)
            s["kaldir"].configure(height=round(24 * o))
            s["haber_yer"] = c.create_window(x, y(227), anchor="center", window=s["haber"])
            s["ogeler"] = [v for a, v in s.items() if a not in ("x", "haber", "kaldir", "ogeler")]
            self.sutun[ad] = s
        self._doldur()

    def _ad(self, ad):
        a = self.ayar["adlar"].get(ad) or ad
        return a if len(a) <= 15 else a[:14] + "…"

    def _doldur(self):
        """Sütunlardaki yazıları güncelle"""
        c, an = self.tuval, time.time()
        for z in self.ozetler:
            s = self.sutun.get(z["ad"])
            if not s:
                continue
            d = z["durum"]
            sorun = d in SORUN and z["calisti"]
            renk = SOLUK if self.durak else DURUM_RENK.get(d, KOTU if sorun else SOLUK)
            metin = DURUM_YAZI[d]
            if sorun and an - z["durum_an"] >= 60:
                metin += f"\n{sure_yaz(an - z['durum_an'])}"
            giris = self.adim.get(z["ad"])
            if giris and an - giris[1] < 12 and d != "calisiyor":
                metin, renk, sorun = giris[0], SOLUK, False      # oyun açılıyor: hangi adımda olduğunu yaz
            c.itemconfigure(s["durum"], text=metin, fill=renk)
            c.itemconfigure(s["ad"], text=self._ad(z["ad"]))
            c.itemconfigure(s["haber_yer"], window=s["kaldir" if d == "kapandi" else "haber"])
            c.itemconfigure(s["res"], image=self.res["soluk" if self.durak else "dik" if d == "calisiyor" else "yatik" if sorun else "soluk"])
            canli = YAZI if d == "calisiyor" and not self.durak else SOLUK
            kalan, yem = z["kalan"], z["yem"]
            c.itemconfigure(s["kalan"], text="-" if kalan is None else "bitti" if kalan < 1 else sure_yaz(kalan), fill=canli)
            c.itemconfigure(s["kalan_not"], text=f"bitiş {saat(z['bakildi'] + kalan)}" if kalan and d == "calisiyor" else "")
            c.itemconfigure(s["yem"], text="-" if yem is None else binlik(yem), fill=canli)
            bitis = z["yem_bitis"]
            yetmez = bool(bitis and kalan and bitis < z["bakildi"] + kalan)
            c.itemconfigure(s["yem_not"], text="" if d != "calisiyor" or not bitis else f"bitiş {saat(bitis)}" if yetmez else "süreye yeter", fill=UYARI if yetmez else SOLUK)
            c.itemconfigure(s["tutulan"], text="-" if z["tutulan"] is None else binlik(z["tutulan"]), fill=canli)
            c.itemconfigure(s["tutulan_not"], text="" if z["atis"] is None else f"{binlik(z['atis'])} atışta")
        self._basliklar(an)

    def _basliklar(self, an):
        c, z = self.tuval, self.ozetler
        sorun = [t for t in z if t["durum"] in SORUN and t["calisti"]]
        calisan = [t for t in z if t["durum"] == "calisiyor"]
        renk, bakis = YAZI, "az önce" if an - self.son_bakis < 5 else f"{sure_yaz(an - self.son_bakis)} önce"
        if self.durak:
            b, a = "Nöbet duraklatıldı", "Bot durursa telefonuna haber gelmez."
        elif not z:
            if self.son_bakis and not self.duzen.acik:
                b, a = ("Bugünkü süreler doldu", "Süre gece yarısı yenilenir.") if kota_bitis(self.ayar["kota"], an) else (
                    "Oyunlar kapalı", "Hepsini aç dersen dört pencere açılır.")
            else:
                b, a = "Oyun penceresi bulunamadı" if self.son_bakis else "Pencerelere bakılıyor", "Oyundaki Balık Botu paneli aranıyor."
        elif len(sorun) == 1:
            t = sorun[0]
            dk = max(1, round((an - t["durum_an"]) / 60))
            b, renk = alarm_basligi(t["durum"], self._ad(t["ad"])), KOTU
            a = f"Saat {saat(t['durum_an'])}. " + (f"Oyundaki yazı: “{t['yazi']}”" if t["yazi"] else ANLATIM[t["durum"]].format(dk=dk))
        elif sorun:
            b, renk = f"{len(sorun)} bot çalışmıyor", KOTU
            a = ", ".join(f"{self._ad(t['ad'])} {KISA[t['durum']]}" for t in sorun) + "."
        elif calisan and len(calisan) == len(z):
            b, a = f"{len(z)} bot da çalışıyor" if len(z) > 1 else "Bot çalışıyor", f"Son bakış {bakis}."
        elif calisan:
            gizli = [self._ad(t["ad"]) for t in z if t["durum"] == "gizli"]
            diger = [t for t in z if t["durum"] not in ("calisiyor", "gizli")]
            b = f"{len(calisan)} bot çalışıyor"
            a = " ".join(x for x in (
                ", ".join(f"{self._ad(t['ad'])}: {DURUM_YAZI[t['durum']].lower()}" for t in diger) + "." if diger else "",
                f"{dizi(gizli)} başka bir pencerenin arkasında, bakılamıyor." if gizli else "") if x)
        elif any(t["durum"] == "araniyor" for t in z):
            b, a = "Pencerelere bakılıyor", "Oyundaki Balık Botu paneli aranıyor."
        elif all(t["durum"] == "sure_doldu" for t in z):
            b, a = "Günlük süre doldu", "Süre gece yarısı yenilenir."
        else:
            b, a = "Çalışan bot yok", ", ".join(f"{self._ad(t['ad'])}: {DURUM_YAZI[t['durum']].lower()}" for t in z) + "."
        self.baslik_su = (b, a, "kotu" if renk == KOTU else "yazi")
        self._sigdir(b)
        c.itemconfigure(self.baslik, text=b, fill=renk)
        c.itemconfigure(self.alt, text=a)
        bos = "" if z or self.durak or not self.son_bakis else "Oyunu tarayıcıda aç ve Balık Botu paneli ekranda görünsün.\nPencere kendiliğinden buraya eklenir."
        c.itemconfigure(self.bos, text=bos, state="normal" if bos else "hidden")
        if bool(sorun) != self.sorunlu:
            self.sorunlu = bool(sorun)
            self._simge(self.kok, self.sorunlu)
            if self.tepsi:
                self.tepsi.icon = self.tepsi_resim[self.sorunlu]
        self.kok.title(f"{b} – {UYGULAMA}")
        if self.tepsi and self.tepsi.title != f"Alfa2 Panel: {b}"[:120]:
            self.tepsi.title = f"Alfa2 Panel: {b}"[:120]

    def _bak(self):
        """İş parçacıklarından gelenleri işle"""
        yeni = False
        try:
            while True:
                m = self.gelen.get_nowait()
                if m[0] == "ozet":
                    if not self.durak:
                        self.ozetler, self.son_bakis, yeni = m[1], time.time(), True
                elif m[0] == "olay":
                    self._olay(m[1], m[2])
                elif m[0] == "duzen":
                    self.duzen_su = m[1]
                    self.duz.configure(text=m[1])
                elif m[0] == "adim":
                    if m[2]:
                        self.adim[m[1]] = (m[2], time.time())
                    else:
                        self.adim.pop(m[1], None)
                    yeni = True
                elif m[0] == "duzen_olay":
                    self.listeye(m[1], m[2])
                elif m[0] == "telefon":
                    self._telefon_yaz()
                elif m[0] == "hata":
                    self.tuval.itemconfigure(self.baslik, text="Program açılamadı", fill=KOTU)
                    self.tuval.itemconfigure(self.alt, text=m[1])
                elif m[0] == "pckapat":
                    self.listeye("Bilgisayar kapatılıyor", "uyari")
                    # Zorlamadan kapat: kaydedilmemiş iş varsa Windows kullanıcıya sorar
                    subprocess.Popen(["shutdown", "/s", "/t", "0"], creationflags=0x08000000)
                    self.kok.after(300, self.kapat)
                elif m[0] == "ekranlar":
                    self._ekranlar_yaz()
                    self._telefona()
                elif m[0] == "is":
                    m[1]()
        except queue.Empty:
            pass
        if yeni:
            gorulen = {z["ad"] for z in self.ozetler if z["durum"] != "araniyor"}
            if gorulen - self.bilinen and not any(z["durum"] == "araniyor" for z in self.ozetler):
                self.listeye(f"Bakılan pencereler: {dizi(self._ad(a) for a in sorted(gorulen, key=dogal))}")
                self.bilinen = gorulen
            self._sutunlar()
            self._doldur()
            if self.kok.state() == "normal":
                self._salla(0)
            self._telefona()
        self.kok.after(150, self._bak)

    def _salla(self, n):
        """Her bakışta çalışan şamandıralar bir kez batıp çıkar"""
        o, calisan = self.o, {z["ad"] for z in self.ozetler if z["durum"] == "calisiyor"} if not self.durak else set()
        en = 0
        for i, (ad, s) in enumerate(self.sutun.items()):
            t = n - i
            d = 3.2 * np.sin(np.pi * t / 7) if ad in calisan and 0 < t < 7 else 0
            self.tuval.coords(s["res"], s["x"], round((self.SU - (4 if ad in calisan or self.durak else 2)) * o + d * o))
            en = max(en, i)
        if n < 7 + en:
            self.kok.after(45, lambda: self._salla(n + 1))

    def _saniye(self):
        if self.ozetler and not self.durak:
            self._basliklar(time.time())
        if time.time() - self.son_kare > 2.5:
            self._telefona()            # duraklatılmışken de telefon doğru durumu görsün
        self._telefon_yaz()
        self.kok.after(1000, self._saniye)

    def _telefona(self):
        """Telefon uygulamasının göstereceği durum"""
        an, hesaplar, a = time.time(), [], self.ayar
        self.son_kare = an
        ozet = {self.nobetci.hedef.get(z["ad"]) or z["ad"]: z for z in self.ozetler}
        for ad in [*self.duzen.HEDEF, *(k for k in ozet if k not in self.duzen.HEDEF)]:
            z, sahip = ozet.get(ad), ad in self.duzen.HEDEF
            h = {"ad": z["ad"] if z else ad, "gorunen": self._ad(z["ad"] if z else ad), "hedef": ad if sahip else "", "acik": bool(z) and z["durum"] != "kapandi" or ad in self.duzen.acik,
                 "durum": "yok", "yazi": "Kapalı", "renk": "soluk", "sorun": False, "sessiz": (z["ad"] if z else ad) in a["sessiz"]}
            if z:
                d = z["durum"]
                sorun = d in SORUN and z["calisti"]
                h.update(durum=d, yazi=DURUM_YAZI[d], sorun=sorun, renk="kotu" if sorun else {IYI: "iyi", UYARI: "uyari"}.get(DURUM_RENK.get(d), "soluk"),
                         **{k: z[k] for k in ("durum_an", "kalan", "yem", "tutulan", "atis", "yem_bitis", "bakildi")}, not_=z["yazi"])
            elif h["acik"]:
                h.update(yazi="Bakılıyor")
            giris = self.adim.get(ad)
            if giris and an - giris[1] < 12 and h["durum"] != "calisiyor":
                h.update(yazi=giris[0], renk="soluk", sorun=False, aciliyor=True)
            hesaplar.append(h)
        b, alt, renk = ("Nöbet duraklatıldı", "Bot durursa telefonuna haber gelmez.", "uyari") if self.durak else self.baslik_su
        if any(h.get("aciliyor") for h in hesaplar) and not self.durak and renk != "kotu":
            b, alt = "Oyunlar açılıyor", self.duzen_su
        kilitli = self.ekran.kilitli()
        ayar, kota = {ad: a[ad] for ad, *_ in AYARLAR}, kota_bitis(a["kota"], an)
        durum = {"kota_bitis": kota, "surum": SURUM, "yeni_surum": self.yeni_surum, "durak": self.durak, "kilitli": kilitli, "baslik": b, "alt": alt, "renk": renk,
                 "pencere": self.duzen_su, "calisan": 0 if self.durak else sum(h["durum"] == "calisiyor" for h in hesaplar),
                 "ekranlar": [{"no": no, "ad": e, "kara": k} for no, e, k in self.karartma.durum()], "hesaplar": hesaplar, "ayar": ayar, "son_olaylar": list(self.gecmis)[-8:]}
        self.telefon.durum_ver(durum, [self.durak, kilitli, kota, self.yeni_surum, ayar, durum["ekranlar"], [(h["gorunen"], h["durum"], h["acik"], h["sessiz"]) for h in hesaplar]])

    def _komut(self, k):
        """Telefondan gelen komutu işle: (oldu mu, telefonda yazacak cümle[, fotoğraf]). Köprünün iş parçacığında çalışır"""
        ad, hedef, ui = k.get("k"), k.get("hedef"), lambda f: self.gelen.put(("is", f))
        isim = self.ayar["adlar"].get(hedef) or hedef
        if hedef is not None and hedef not in self.duzen.HEDEF and ad in ("ac", "kapat", "yenile", "baslat", "durdur", "goster"):
            return False, "Bu pencere telefondan yönetilemiyor"
        if ad in ("ac", "kapat", "yenile", "baslat", "durdur", "yerlestir") and self.ekran.kilitli():
            return False, "Bilgisayarın ekranı kilitli, önce kilidi açılmalı"
        if ad in ("ac", "kapat"):
            self.duzen.isler.put((ad, hedef, None) if hedef else ad)
            return True, {"ac": "açılıyor", "kapat": "kapatılıyor"}[ad].join((f"{isim} " if hedef else "Bütün pencereler ", ""))
        if ad in ("yenile", "baslat", "durdur") and hedef:
            self.duzen.isler.put({"yenile": ("yenile", hedef, None), "baslat": ("ac", hedef, 4), "durdur": ("durdur", hedef, None)}[ad])
            return True, isim + {"yenile": " kapatılıp yeniden açılıyor", "baslat": " botu başlatılıyor", "durdur": " botu durduruluyor"}[ad]
        if ad in ("yerlestir", "kaydet"):
            self.duzen.isler.put(ad)
            return True, "Pencereler yerine konuyor" if ad == "yerlestir" else "Pencerelerin yeri kaydediliyor"
        if ad == "pckapat":
            self.duzen.isler.put(ad)
            return True, "Oyunlar kapanınca bilgisayar da kapanacak"
        if ad == "kara":
            no, kara = str(k.get("ekran") or ""), bool(k.get("deger"))
            isimler = {"hepsi": "Bütün ekranlar", **{n: e for n, e, _ in self.karartma.durum()}}
            if no not in isimler:
                return False, "Bu ekran şu an bağlı değil"
            if not self.karartma.ayarla(no, kara)():
                return False, isimler[no] + " kararmadı, yeniden dene"
            return True, isimler[no] + (" siyah, kontrol edildi" if kara else " geri açıldı")
        if ad == "nobet":
            durak = not k.get("deger")
            ui(lambda: self.durak != durak and self._duraklat())
            return True, "Nöbet duraklatıldı" if durak else "Nöbet yeniden başladı"
        if ad == "sessiz":
            kim, sus = str(k.get("hesap") or ""), bool(k.get("deger"))
            ui(lambda: (kim in self.ayar["sessiz"]) != sus and self._sustur(kim, True))
            return True, "Bu hesap için haber gelmeyecek" if sus else "Bu hesap için haber gelecek"
        if ad == "kaldir":
            self.nobetci.kaldir(str(k.get("hesap") or ""))
            return True, "Listeden kaldırıldı"
        if ad == "isim":
            ui(lambda: self._adlandir(str(k.get("hesap") or ""), str(k.get("deger") or "")))
            return True, "Ad değiştirildi"
        if ad == "ayar":
            sec = {a: s for a, _, _, s in AYARLAR}
            a, v = k.get("ad"), k.get("deger")
            if a not in sec or (v not in [x for _, x in sec[a]] if sec[a] else not isinstance(v, bool)):
                return False, "Bu ayar tanınmadı"
            v = int(v) if sec[a] else v

            def yaz():
                eski, self.ayar[a] = self.ayar[a], v
                self.ayar.kaydet()
                if eski != v:
                    self._ayar_degisti(a)
                self._telefona()
            ui(yaz)
            return True, "Ayar kaydedildi"
        if ad == "goster":
            h = self.duzen.bul().get(hedef)
            if not h or self.ekran.kucuk(h):
                return False, "Pencere küçültülmüş" if h else "Pencere açık değil"
            im = self.ekran.yakala(h, self.ekran.kutu(h), True)
            if im is None:
                return False, "Görüntü alınamadı"
            im = im.convert("RGB")
            im.thumbnail((1280, 1280), Image.LANCZOS)
            b = io.BytesIO()
            im.save(b, "JPEG", quality=74)
            return True, "", b.getvalue()
        if ad == "deneme":
            self.nobetci.deneme()
            return True, "Deneme bildirimi geliyor"
        if ad == "anydesk":
            ui(self._anydesk)
            return True, "Bilgisayarda AnyDesk açılıyor"
        if ad == "guncelle":
            son = [""]

            def soyle(baslik, alt):
                if baslik != son[0]:
                    son[0] = baslik
                    ui(lambda: self.listeye(f"Güncelleme: {baslik}. {alt}"))
            threading.Thread(target=self._guncelle_isi, args=(soyle,), daemon=True, name="guncelleme").start()
            return True, "Yeni sürüme bakılıyor"
        return False, "Bilgisayardaki panel bu komutu bilmiyor, güncellemen gerekebilir"

    def _adlandir(self, ad, yeni):
        yeni = yeni.strip()[:18]
        if yeni and yeni != ad:
            self.ayar["adlar"][ad] = yeni
        else:
            self.ayar["adlar"].pop(ad, None)
        self.ayar.kaydet()
        self._doldur()
        self._telefona()

    def _olay(self, olaylar, sessiz):
        o, (metin, renk) = olaylar[0], olay_satiri(olaylar)
        if sessiz:
            metin += " (haber verme kapalı)"
        self.listeye(metin, renk, o.an)
        if o.tur == "alarm" and NT:
            self.ekran.dikkat(int(self.kok.wm_frame(), 16))
            if self.ayar["ses"] and not sessiz:
                __import__("winsound").PlaySound("SystemExclamation", 0x00010001)

    def listeye(self, metin, renk="yazi", an=None):
        """Son olaylara satır ekle"""
        LOG.info("olay: %s", metin)
        z = [metin, renk, an or time.time()]
        self.gecmis.append(z)
        self.telefon.sabit["olaylar"] = list(self.gecmis)
        self._satir(*z)
        try:
            with open(OLAY_YOLU + ".yeni", "w", encoding="utf-8") as f:
                json.dump({"olaylar": list(self.gecmis)}, f, ensure_ascii=False)
            os.replace(OLAY_YOLU + ".yeni", OLAY_YOLU)
        except OSError as e:
            LOG.warning("olaylar yazılamadı: %s", e)

    def _satir(self, metin, renk, an):
        t = self.liste
        bugun = time.localtime(an)[:3] == time.localtime()[:3]
        t.configure(state="normal")
        t.insert("1.0", f"{saat(an) if bugun else time.strftime('%d.%m', time.localtime(an))}\t", ("soluk", "satir"), metin + "\n", (renk, "satir"))
        if int(t.index("end-1c").split(".")[0]) > 51:
            t.delete("51.0", "end")
        t.configure(state="disabled")

    def _telefon_yaz(self):
        t, an = self.telefon, time.time()
        if t.telefon != self.ayar["telefon"]:
            if t.telefon:
                self.listeye(f"Telefon bağlandı: {t.telefon}", "iyi")
            self.ayar["telefon"] = t.telefon
            self.ayar.kaydet()
        asil = not t.telefon
        if asil:
            yazi, renk = "Bağlı telefon yok, haber gitmez", UYARI
        elif not t.bagli:
            yazi, renk = "İnternet yok, gelince bağlanacak", KOTU
        elif not t.telefon_an and not (t.dinliyor and t.itme_adres):
            yazi, renk = f"{t.telefon} bekleniyor", SOLUK
        elif t.dinliyor and t.itme_adres:
            yazi, renk = f"{t.telefon} hazır, gerekince uyandırılacak", YAZI
        elif an - t.telefon_an > 2 * t.SEYREK + 60:
            yazi, renk = f"{t.telefon} {sure_yaz(an - t.telefon_an)} önce görüldü", UYARI
        else:
            yazi, renk = f"Bağlı: {t.telefon}" + (f", son haber {saat(t.onay_an)}" if t.onay_an else ""), YAZI
        if (yazi, renk) != getattr(self, "tel_su", None):
            self.tel_su = (yazi, renk)
            self.tel.configure(text=yazi, fg=renk)
            self.tel_bagla.configure(fg_color=UYARI if asil else "#1D4B58", hover_color="#FFD766" if asil else "#286070", text_color="#22200F" if asil else YAZI)

    def _dene(self):
        self.nobetci.deneme()
        self.listeye("Deneme haberi telefona yollandı")

    def _duraklat(self):
        self.durak = not self.durak
        self.nobetci.duraklat(self.durak)
        self.dur_dugme.configure(text="Başlat" if self.durak else "Duraklat", image=self.iko["baslat" if self.durak else "duraklat"], fg_color=UYARI if self.durak else "#27405A",
                                 hover_color="#FFD766" if self.durak else "#33516F", text_color="#22200F" if self.durak else YAZI)
        self.listeye("Nöbet duraklatıldı" if self.durak else "Nöbet yeniden başladı", "uyari" if self.durak else "yazi")
        self._doldur()

    def _anydesk(self):
        try:
            os.startfile(ANYDESK)
        except (OSError, AttributeError):
            self.listeye("AnyDesk bulunamadı: " + ANYDESK, "kotu")

    def _sustur(self, ad, uzaktan=False):
        s = set(self.ayar["sessiz"])
        s.symmetric_difference_update({ad})
        self.ayar["sessiz"] = sorted(s)
        self.ayar.kaydet()
        if uzaktan and ad in self.sutun:
            getattr(self.sutun[ad]["haber"], "deselect" if ad in s else "select")()
        self.listeye(f"{self._ad(ad)} için haber verme {'kapatıldı' if ad in s else 'açıldı'}")

    def _pencere(self, baslik, w):
        """Ortalanmış küçük pencere"""
        t = tk.Toplevel(self.kok, bg=DIP)
        t.withdraw()
        t.title(baslik)
        t.resizable(False, False)
        t.transient(self.kok)
        g = tk.Frame(t, bg=DIP)
        g.pack(fill="both", expand=True, padx=round(26 * self.o), pady=round(22 * self.o))
        g.columnconfigure(0, minsize=round((w - 52) * self.o))

        def ac():
            t.update_idletasks()
            gw, gh = t.winfo_reqwidth(), t.winfo_reqheight()
            x = self.kok.winfo_rootx() + (self.kok.winfo_width() - gw) // 2
            y = self.kok.winfo_rooty() + max(20, (self.kok.winfo_height() - gh) // 2)
            t.geometry(f"+{x}+{max(0, y)}")
            self._simge(t)
            koyu_baslik(t)
            t.deiconify()
            t.lift()
            t.focus_force()
            t.grab_set()
        t.bind("<Escape>", lambda e: t.destroy())
        return t, g, ac

    def _metin(self, ana, metin, boy=14, renk=YAZI, kalin=False, w=0):
        return tk.Label(ana, text=metin, bg=ana["bg"], fg=renk, font=self.yazi(boy, kalin), justify="left", anchor="w", wraplength=round(w * self.o) if w else 0)

    def _telefon(self):
        o, a, k = self.o, self.ayar, self.telefon
        t, g, ac = self._pencere("Telefonu bağla", 560)
        self._metin(g, "Telefonu bağla", 22, YAZI, True).grid(row=0, column=0, sticky="w")
        self._metin(g, "Alfa2 Panel uygulamasıyla botları telefondan görür ve yönetirsin.", 14, SOLUK, w=500).grid(row=1, column=0, sticky="w", pady=(round(4 * o), round(18 * o)))
        adimlar = (
            ("1. Uygulamayı kur", "Kareyi telefonun kamerasıyla okut. Açılan sayfada ⋯ düğmesine, sonra Download'a bas ve inen dosyayı kur.", UYGULAMA_SAYFASI),
            ("2. Telefonla eşleştir", "Uygulamayı aç, “Kareyi okut”a bas ve bu kareyi okut. Olmazsa aşağıdaki kodu yaz.", kopru.BAGLANTI + a["kod"]),
        )
        t.kareler = kareler = []
        surum = max(segno.make_qr(ic, error="m").version for _, _, ic in adimlar)
        for n, (b, m, ic) in enumerate(adimlar):
            s = tk.Frame(g, bg=DIP)
            s.grid(row=2 + n, column=0, sticky="ew", pady=(0, round(16 * o)))
            s.columnconfigure(1, weight=1)
            kare = io.BytesIO()
            segno.make_qr(ic, error="m", version=surum).save(kare, kind="png", scale=max(2, round(3 * o)), border=3)
            r = ImageTk.PhotoImage(Image.open(kare), master=self.kok)
            kareler.append(r)
            tk.Label(s, image=r, bg=DIP, bd=0).grid(row=0, column=0, sticky="n")
            s = tk.Frame(s, bg=DIP)
            s.grid(row=0, column=1, sticky="nw")
            self._metin(s, b, 16, YAZI, True).grid(row=0, column=0, sticky="w", padx=(round(16 * o), 0))
            self._metin(s, m, 13, SOLUK, w=350).grid(row=1, column=0, sticky="w", padx=(round(16 * o), 0), pady=(round(4 * o), 0))
            if n == 1:
                f = tk.Frame(s, bg=DIP)
                f.grid(row=2, column=0, sticky="w", padx=(round(16 * o), 0), pady=(round(8 * o), 0))
                e = ctk.CTkEntry(f, width=round(262 * o), height=round(32 * o), fg_color="#143C48", border_color=CIZGI, text_color=YAZI, font=ctk.CTkFont(self.F2, round(13 * o)))
                e.insert(0, " ".join(a["kod"][i:i + 5] for i in range(0, 26, 5)))
                e.configure(state="readonly")
                e.pack(side="left")

                def kopyala():
                    self.kok.clipboard_clear()
                    self.kok.clipboard_append(a["kod"])
                    kop.configure(text="Kopyalandı")
                    t.after(1500, lambda: kop.winfo_exists() and kop.configure(text="Kopyala"))
                kop = self.dugme(f, "Kopyala", kopyala, 84, zemin=DIP)
                kop.pack(side="left", padx=round(8 * o))
        durum = self._metin(g, "", 14, SOLUK, w=500)
        durum.grid(row=4, column=0, sticky="w", pady=(0, round(12 * o)))

        def bak():
            if not t.winfo_exists():
                return
            yeni = k.telefon and time.time() - k.telefon_an < 2 * k.SEYREK
            durum.configure(text=f"Bağlandı: {k.telefon}" if yeni else "Telefon bekleniyor" if k.bagli else "Bilgisayar internete bağlanamıyor", fg=IYI if yeni else SOLUK if k.bagli else KOTU)
            t.after(700, bak)

        def ayir():
            a["kod"], a["telefon"] = kopru.kod_uret(), ""
            a.kaydet()
            k.telefon = ""
            threading.Thread(target=k.kod_degis, args=(a["kod"],), daemon=True).start()
            self.listeye("Eşleştirme kodu yenilendi, eski telefonun bağı koptu", "uyari")
            t.destroy()
            self._telefon()
        alt = tk.Frame(g, bg=DIP)
        alt.grid(row=6, column=0, sticky="ew")
        self.dugme(alt, "Deneme gönder", self._dene, 130, zemin=DIP).pack(side="left")
        self.dugme(alt, "Kodu yenile", ayir, 110, zemin=DIP).pack(side="left", padx=round(8 * o))
        self.dugme(alt, "Kapat", t.destroy, 80, True, DIP).pack(side="right")
        bak()
        ac()

    def _ayarlar(self):
        o, a = self.o, self.ayar
        t, g, ac = self._pencere("Ayarlar", 520)
        self._metin(g, "Ayarlar", 22, YAZI, True).grid(row=0, column=0, sticky="w", pady=(0, round(12 * o)))
        satir = [1]

        def yeni(metin, aciklama=""):
            s = tk.Frame(g, bg=DIP)
            s.grid(row=satir[0], column=0, sticky="ew", pady=round(5 * o))
            s.columnconfigure(0, weight=1)
            satir[0] += 1
            self._metin(s, metin, 14).grid(row=0, column=0, sticky="w")
            if aciklama:
                self._metin(s, aciklama, 12, SOLUK, w=350).grid(row=1, column=0, sticky="w")
            return s

        def secim(metin, ad, sec, aciklama=""):
            s = yeni(metin, aciklama)
            ters = {v: k for k, v in sec.items()}
            m = ctk.CTkOptionMenu(s, values=list(sec), width=round(116 * o), height=round(30 * o), fg_color="#1D4B58", button_color="#286070", button_hover_color="#33788B",
                                  dropdown_fg_color="#143C48", dropdown_hover_color="#286070", text_color=YAZI, font=ctk.CTkFont(self.F2, round(13 * o)), dropdown_font=ctk.CTkFont(self.F2, round(13 * o)),
                                  command=lambda v: (a.__setitem__(ad, sec[v]), a.kaydet(), self._ayar_degisti(ad)))
            m.set(ters.get(a[ad], str(a[ad])))
            m.grid(row=0, column=1, rowspan=2, sticky="e")

        def anahtar(metin, ad, aciklama=""):
            s = yeni(metin, aciklama)
            m = self._anahtar(s, lambda: (a.__setitem__(ad, not a[ad]), a.kaydet(), self._ayar_degisti(ad)), a[ad], DIP)
            m.grid(row=0, column=1, rowspan=2, sticky="e")

        for ad, metin, aciklama, sec in AYARLAR:
            if sec:
                secim(metin, ad, dict(sec), aciklama)
            else:
                anahtar(metin, ad, aciklama)
        s = yeni(f"Sürüm {SURUM}", "Yeni sürüm varsa indirip kendini değiştirir")
        self.dugme(s, "Güncelle", self._guncelle, 110, False, DIP).grid(row=0, column=1, rowspan=2, sticky="e")
        adlar = [z["ad"] for z in self.ozetler]
        kutular = {}
        if adlar:
            self._metin(g, "Pencere adları", 14).grid(row=satir[0], column=0, sticky="w", pady=(round(12 * o), round(4 * o)))
            s = tk.Frame(g, bg=DIP)
            s.grid(row=satir[0] + 1, column=0, sticky="ew")
            satir[0] += 2
            for n, ad in enumerate(adlar):
                e = ctk.CTkEntry(s, width=round(112 * o), height=round(30 * o), fg_color="#143C48", border_color=CIZGI, text_color=YAZI, font=ctk.CTkFont(self.F2, round(13 * o)))
                e.insert(0, self._ad(ad))
                e.grid(row=n // 4, column=n % 4, padx=(0, round(6 * o)), pady=round(3 * o))
                kutular[ad] = e

        def kapat():
            for ad, e in kutular.items():
                v = e.get().strip()[:18]
                if v and v != ad:
                    a["adlar"][ad] = v
                else:
                    a["adlar"].pop(ad, None)
            a.kaydet()
            t.destroy()
            self._doldur()
        t.protocol("WM_DELETE_WINDOW", kapat)
        t.bind("<Escape>", lambda e: kapat())
        self.dugme(g, "Tamam", kapat, 96, True, DIP).grid(row=satir[0], column=0, sticky="e", pady=(round(18 * o), 0))
        ac()

    def _guncelle(self):
        """Güncellemeye bak, varsa indir ve programı yenisiyle değiştir"""
        o = self.o
        t, g, ac = self._pencere("Güncelleme", 420)
        b = self._metin(g, "Bakılıyor...", 20, YAZI, True)
        b.grid(row=0, column=0, sticky="w")
        a = self._metin(g, f"Şu anki sürüm {SURUM}", 13, SOLUK, w=340)
        a.grid(row=1, column=0, sticky="w", pady=(round(8 * o), 0))
        kapali = []
        t.protocol("WM_DELETE_WINDOW", lambda: (kapali.append(1), t.destroy()))
        t.bind("<Escape>", lambda e: (kapali.append(1), t.destroy()))

        def yaz(baslik, alt):
            def uygula():
                if not kapali:
                    b.configure(text=baslik)
                    a.configure(text=alt)
            self.gelen.put(("is", uygula))

        threading.Thread(target=self._guncelle_isi, args=(yaz,), daemon=True, name="guncelleme").start()
        ac()

    def _guncelle_isi(self, yaz):
        """Yeni sürüm varsa indir, programı değiştir; ne yaptığını yaz(başlık, alt) ile söyle"""
        if not getattr(sys, "frozen", False):
            yaz("Güncellenemiyor", "Bu, kaynaktan çalışan bir kopya.")
            return
        y = Guncelleme.yeni_var()
        if not y:
            yaz("Güncel", f"Sürüm {SURUM} en son sürüm.")
            return
        yaz(f"Yeni sürüm {y[0]}", "İndiriliyor...")
        try:
            dosya = Guncelleme.indir(y, lambda p: yaz(f"Yeni sürüm {y[0]}", f"İndiriliyor, %{int(p * 100)}"))
        except Exception as e:
            LOG.warning("güncelleme inmedi: %s", e)
            yaz("İndirilemedi", "İnternet bağlantısını kontrol edip tekrar dene.")
            return
        LOG.info("güncelleme indirildi: %s -> %s", SURUM, y[0])
        yaz("Hazır", "Program kapanıp yeni sürümle açılıyor.")
        self.gelen.put(("is", lambda: self.kok.after(1500, lambda: (
            self.ayar.update(kara=[time.time(), *self.karartma.siyah] if self.karartma.siyah else []),
            Guncelleme.degistir(dosya, gizli=self.kok.state() == "withdrawn"), self.kapat("guncelleniyor")))))

    def _surum_bak(self):
        """Açılışta sessizce yeni sürüm var mı diye bak"""
        time.sleep(20)
        while getattr(sys, "frozen", False):
            y = Guncelleme.yeni_var()
            if y and y[0] != self.yeni_surum:
                self.yeni_surum = y[0]
                self.gelen.put(("is", lambda: self.listeye(f"Yeni sürüm {self.yeni_surum} çıktı, Ayarlar'dan güncelleyebilirsin", "uyari")))
            time.sleep(6 * 3600)

    def _oyunlari_kapat(self):
        o, n = self.o, sum(z["durum"] == "calisiyor" for z in self.ozetler)
        t, g, ac = self._pencere("Hepsini kapat", 420)
        self._metin(g, "Bütün oyunlar kapansın mı?", 20, YAZI, True).grid(row=0, column=0, sticky="w")
        self._metin(g, "Firefox IP, açık Dolphin profilleri ve Dolphin Anty kapanır." + (f" Şu an {n} bot çalışıyor, onlar da durur." if n else ""),
                    14, SOLUK, w=368).grid(row=1, column=0, sticky="w", pady=(round(6 * o), round(18 * o)))
        s = tk.Frame(g, bg=DIP)
        s.grid(row=2, column=0, sticky="e")
        self.dugme(s, "Hepsini kapat", lambda: (t.destroy(), self.duzen.isler.put("kapat")), 116, True, DIP).pack(side="right")
        self.dugme(s, "Vazgeç", t.destroy, 90, zemin=DIP).pack(side="right", padx=round(8 * o))
        ac()

    def _kapat_sor(self):
        if self.durak or not any(z["durum"] == "calisiyor" for z in self.ozetler):
            self.kapat()
            return
        self.one_gel()
        o = self.o
        t, g, ac = self._pencere("Paneli kapat", 420)
        self._metin(g, "Panel kapansın mı?", 20, YAZI, True).grid(row=0, column=0, sticky="w")
        self._metin(g, "Kapatırsan telefonuna haber gelmez ve telefondan yönetemezsin. Simgeye inerse çalışmaya devam eder.", 14, SOLUK, w=368).grid(row=1, column=0, sticky="w", pady=(round(6 * o), round(18 * o)))
        s = tk.Frame(g, bg=DIP)
        s.grid(row=2, column=0, sticky="e")
        self.dugme(s, "Simgeye in", lambda: (t.destroy(), self._simgeye_in()), 100, True, DIP).pack(side="right")
        self.dugme(s, "Kapat", lambda: (t.destroy(), self.kapat()), 90, zemin=DIP).pack(side="right", padx=round(8 * o))
        ac()

    def kapat(self, neden="kapandi"):
        """Temiz çıkış"""
        if self.kok.state() == "normal":
            self.ayar["konum"] = self.kok.geometry()
        self.ayar.kaydet()
        self.kok.withdraw()
        self.nobetci.dur.set()
        self.telefon.kapat(neden)
        if self.tepsi:
            self.tepsi.stop()
        LOG.info("program kapandı")
        self.kok.destroy()

    def one_gel(self):
        """Pencereyi öne getir"""
        self.kok.deiconify()
        self.kok.lift()
        self.kok.attributes("-topmost", True)
        self.kok.after(300, lambda: self.kok.attributes("-topmost", False))
        self.kok.focus_force()


def tek_kopya():
    """İlk kopyaysa bekleme olayını, değilse None döndür ve ilk kopyayı öne getirt"""
    k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    k.CreateEventW.restype = wintypes.HANDLE
    k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    k.SetEvent.argtypes = [wintypes.HANDLE]
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    e = k.CreateEventW(None, False, False, "BalikBotuNobeti_goster")
    if ctypes.get_last_error() == 183:
        u.AllowSetForegroundWindow(-1)
        k.SetEvent(e)
        return None
    return k, e


def dpi_ayarla():
    """Ekran ölçeğini Windows'a bırakma, gerçek pikselleri kullan"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        ctypes.windll.user32.SetProcessDPIAware()


def main():
    """Programı başlat"""
    log_kur()
    dpi_ayarla()
    tek = tek_kopya()
    if tek is None:
        return
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BalikBotuNobeti")
    ctk.deactivate_automatic_dpi_awareness()
    LOG.info("program açıldı, sürüm %s", SURUM)
    sys.excepthook = lambda *a: LOG.critical("beklenmeyen hata", exc_info=a)
    threading.excepthook = lambda a: LOG.critical("iş parçacığı hatası", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    a = Arayuz(Ayar.yukle(), Ekran(), "--gizli" in sys.argv)

    def bekle():
        while tek[0].WaitForSingleObject(tek[1], 0xFFFFFFFF) == 0:
            a.gelen.put(("is", a.one_gel))
    threading.Thread(target=bekle, daemon=True).start()
    a.kok.mainloop()


if __name__ == "__main__":
    main()
