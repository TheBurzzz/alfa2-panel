"""Panel ile telefon uygulaması arasındaki uçtan uca şifreli, sürekli açık bağlantı.

Mesajlar herkese açık iki MQTT aktarıcısından geçer. Aktarıcılar yalnızca rastgele bir konu adı ve
AES-256-GCM ile şifrelenmiş veri görür; anahtar yalnızca bilgisayarda ve eşleşen telefondadır.
Kanallar: d tam durum, c canlı durum, v bilgisayar var/yok, y yanıt (bilgisayar -> telefon); k komut (telefon -> bilgisayar).
Telefondaki Sifre.kt ve Baglanti.kt aynı kuralları kullanır; birini değiştirirsen ötekini de değiştir.
"""
import base64
import collections
import hashlib
import hmac
import json
import logging
import queue
import re
import secrets
import struct
import threading
import time
import zlib

import paho.mqtt.client as mqtt
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

LOG = logging.getLogger("nobet")
SUNUCULAR = (("broker.hivemq.com", 8883), ("broker.emqx.io", 8883))
BAGLANTI = "alfa2panel://bagla/"


def kod_uret():
    """Yeni eşleştirme kodu: 16 rastgele bayt, 26 harf"""
    return base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=")


def kod_gecerli(kod):
    """Kod 26 harflik base32 mi"""
    return bool(re.fullmatch(r"[A-Z2-7]{26}", kod or ""))


class Sifre:
    """Koddan konu adını ve anahtarı türetir, mesajları açar kapatır"""

    def __init__(self, kod):
        gizli = base64.b32decode(kod + "=" * (-len(kod) % 8))
        turet = lambda ad: hmac.new(gizli, ad.encode(), hashlib.sha256).digest()
        self.konu = "a2" + base64.b32encode(turet("konu")).decode()[:26].lower()
        self.kasa = AESGCM(turet("sifre"))

    def kapat(self, kanal, nesne, ham=b""):
        """Sözlüğü (ve varsa ham baytları) şifrele"""
        j = zlib.compress(json.dumps(nesne, ensure_ascii=False, separators=(",", ":")).encode(), 6)
        n = secrets.token_bytes(12)
        return n + self.kasa.encrypt(n, struct.pack(">I", len(j)) + j + ham, b"1" + kanal.encode())

    def ac(self, kanal, veri):
        """(sözlük, ham) ya da bozuksa ValueError"""
        try:
            a = self.kasa.decrypt(veri[:12], veri[12:], b"1" + kanal.encode())
            u = struct.unpack(">I", a[:4])[0]
            c = zlib.decompressobj()
            j = c.decompress(a[4:4 + u], 200_000)
            return json.loads(j), a[4 + u:]
        except (InvalidTag, struct.error, zlib.error, ValueError, IndexError) as e:
            raise ValueError("mesaj açılamadı") from e


class Kopru(threading.Thread):
    """Durumu yayınlar, haberleri yollar, telefondan gelen komutları işletir"""

    CANLI, IZLE, SIK, SEYREK = 1.5, 25, 240, 480
    TAZE = 60               # bundan eski komut işletilmez

    def __init__(self, kod, islet, bildir=lambda: None, sunucular=SUNUCULAR, tls=True):
        super().__init__(daemon=True, name="kopru")
        self.islet, self.bildir, self.sunucular, self.tls = islet, bildir, sunucular, tls
        self.oturum = secrets.token_hex(6)
        self.kilit = threading.RLock()
        self.dur = threading.Event()
        self.komutlar = queue.Queue()
        self.gorulen = collections.deque(maxlen=300)
        self.haberler = collections.deque(maxlen=40)
        self.fotolar = collections.OrderedDict()
        self.haber_no = 0
        self.durum, self.durum_no, self.giden_no = None, 0, 0
        self.sabit = {}
        self.imza, self.yeni_imza, self.zorla, self.foto_giden = None, None, False, 0
        self.son_tam = self.son_canli = self.izle_bitis = 0.0
        self.telefon, self.telefon_an = "", 0.0
        self.onaylanan, self.onay_an = 0, 0.0
        self.istemciler, self.sifre = [], None
        self._kur(kod)

    # --- dışarıdan çağrılanlar ---------------------------------------------------------------

    @property
    def bagli(self):
        """En az bir aktarıcıya bağlı mı"""
        return any(c.is_connected() for c in self.istemciler)

    def durum_ver(self, durum, imza):
        """Yeni durum. imza değişince telefona hemen gider, değişmezse yalnız izleniyorsa ya da ara dolunca"""
        with self.kilit:
            self.durum, self.durum_no = durum, self.durum_no + 1
            self.yeni_imza = json.dumps(imza, ensure_ascii=False, sort_keys=True)

    def haber(self, tur, baslik, metin, onem=3, foto=None, hedefler=()):
        """Telefona bildirim yolla"""
        with self.kilit:
            self.haber_no = no = max(self.haber_no + 1, int(time.time() * 1000))
            h = {"no": no, "tur": tur, "baslik": baslik, "metin": metin, "onem": onem, "foto": bool(foto), "hedef": list(hedefler)}
            self.haberler.append(h)
            if foto:
                self.fotolar[no] = foto
                while len(self.fotolar) > 12:
                    self.fotolar.popitem(last=False)
            self.zorla = True
        LOG.info("telefona haber: %s | %s", baslik, metin.replace("\n", " / "))
        return no

    def kod_degis(self, kod):
        """Eski telefonun bağını kopar, yeni kodla başla"""
        with self.kilit:
            for k in "dv":
                self._yay(k, None, sakla=True)
            time.sleep(.3)
            self._birak()
            self.telefon, self.telefon_an, self.izle_bitis = "", 0.0, 0.0
            self.oturum = secrets.token_hex(6)
            self._kur(kod)
        self.bildir()

    def kapat(self, neden="kapandi"):
        """Bilerek kapanıyor: telefon 'bilgisayar koptu' demesin"""
        self.dur.set()
        with self.kilit:
            self._yay("v", {"tur": neden, "oturum": self.oturum, "an": time.time()}, qos=1, sakla=True, bekle=1.5)
            self._birak()

    # --- bağlantı -----------------------------------------------------------------------------

    def _kur(self, kod):
        self.sifre, self.istemciler = Sifre(kod), []
        self.imza, self.zorla = None, True
        for adres, kapi in self.sunucular:
            c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="a2" + secrets.token_hex(10))
            if self.tls:
                try:
                    import certifi
                    c.tls_set(ca_certs=certifi.where())
                except ImportError:
                    c.tls_set()
            c.max_queued_messages_set(10)
            c.reconnect_delay_set(2, 60)
            c.connect_timeout = 10
            c.will_set(f"{self.sifre.konu}/v", self.sifre.kapat("v", {"tur": "koptu", "oturum": self.oturum, "an": time.time()}), 1, True)
            c.on_connect = lambda c, u, f, kod, p, s=self.sifre, a=adres: self._baglandi(c, kod, s, a)
            c.on_disconnect = lambda c, u, f, kod, p, a=adres: (LOG.info("aktarıcıdan koptu: %s (%s)", a, kod), self.bildir())
            c.on_message = lambda c, u, m, s=self.sifre: self._geldi(m, s)
            c.connect_async(adres, kapi, 30)
            c.loop_start()
            self.istemciler.append(c)

    def _birak(self):
        for c in self.istemciler:
            c.on_disconnect = None
            c.disconnect()
            c.loop_stop()
        self.istemciler = []

    def _baglandi(self, c, kod, sifre, adres):
        if kod.is_failure:
            LOG.warning("aktarıcı kabul etmedi: %s %s", adres, kod)
            return
        c.subscribe(f"{sifre.konu}/k", 1)
        c.publish(f"{sifre.konu}/v", sifre.kapat("v", {"tur": "burada", "oturum": self.oturum, "an": time.time()}), 1, True)
        self.zorla = True
        LOG.info("aktarıcıya bağlandı: %s", adres)
        self.bildir()

    def _geldi(self, m, sifre):
        try:
            self.komutlar.put(sifre.ac("k", m.payload)[0])
        except ValueError:
            LOG.info("tanınmayan mesaj atlandı")

    def _yay(self, kanal, nesne, ham=b"", qos=0, sakla=False, bekle=0):
        veri = b"" if nesne is None else self.sifre.kapat(kanal, nesne, ham)
        gitti = [c.publish(f"{self.sifre.konu}/{kanal}", veri, qos, sakla) for c in self.istemciler if c.is_connected()]
        for g in gitti if bekle else ():
            try:
                g.wait_for_publish(bekle)
            except (RuntimeError, ValueError):
                pass
        return bool(gitti)

    # --- döngü --------------------------------------------------------------------------------

    def run(self):
        """Ana döngü"""
        while not self.dur.is_set():
            try:
                k = self.komutlar.get(timeout=.25)
            except queue.Empty:
                k = None
            try:
                if k is not None:
                    self._komut(k)
                self._yayinla()
            except Exception:
                LOG.exception("köprü hatası")
                time.sleep(1)

    def _yayinla(self):
        an = time.time()
        with self.kilit:
            if self.durum is None or not self.bagli or self.dur.is_set():
                return
            ara = self.SIK if self.durum.get("calisan") else self.SEYREK
            degisti = self.zorla or self.yeni_imza != self.imza
            if (degisti and an - self.son_tam >= 1) or an - self.son_tam >= ara:
                haberler = list(self.haberler)
                if self._yay("d", {**self.durum, "tur": "durum", "an": an, "oturum": self.oturum, "ara": ara, "haberler": haberler, **self.sabit}, qos=1, sakla=True):
                    self.imza, self.zorla, self.son_tam, self.giden_no = self.yeni_imza, False, an, self.durum_no
                    self._yeni_fotolar()
            elif an < self.izle_bitis and self.durum_no != self.giden_no and an - self.son_canli >= self.CANLI:
                self._yay("c", {**self.durum, "tur": "durum", "an": an, "oturum": self.oturum, "ara": ara})
                self.son_canli, self.giden_no = an, self.durum_no

    def _yeni_fotolar(self):
        """Haberin fotoğrafı, haberin kendisinden hemen sonra gider"""
        for no, f in self.fotolar.items():
            if no > self.foto_giden:
                self._yay("y", {"tur": "foto", "no": no}, f, qos=1)
                self.foto_giden = no

    def _komut(self, k):
        an, kim, ad = time.time(), str(k.get("id") or ""), str(k.get("k") or "")
        if not kim or kim in self.gorulen:
            return
        self.gorulen.append(kim)
        yeni = an - self.telefon_an > 60 or self.telefon != k.get("telefon", self.telefon)
        self.telefon_an, self.telefon = an, str(k.get("telefon") or self.telefon)[:40]
        if yeni:
            self.bildir()
        if ad == "merhaba":
            self.zorla = True
            return
        if ad == "izle":
            if an > self.izle_bitis:
                self.zorla = True
            self.izle_bitis = an + self.IZLE
            return
        if ad == "birak":
            self.izle_bitis = 0.0
            return
        # Geri kalanlar iş yaptırır: yalnız bu oturuma ait ve taze olan işletilir
        if k.get("oturum") != self.oturum or abs(an - float(k.get("an") or 0)) > self.TAZE:
            LOG.warning("eski komut işletilmedi: %s", ad)
            self._yay("y", {"tur": "yanit", "id": kim, "ok": False, "mesaj": "Komut geç ulaştı, yeniden dene"}, qos=1)
            return
        if ad == "aldim":
            self.onaylanan, self.onay_an = int(k.get("no") or 0), an
            self.bildir()
            return
        if ad == "haberfoto":
            f = self.fotolar.get(int(k.get("no") or 0))
            self._yay("y", {"tur": "yanit", "id": kim, "ok": bool(f), "mesaj": "" if f else "Fotoğraf artık yok"}, f or b"", qos=1)
            return
        LOG.info("telefondan komut: %s", {a: v for a, v in k.items() if a not in ("id", "an", "oturum", "telefon")})
        ham = b""
        try:
            ok, mesaj, *ek = self.islet(k)
            ham = ek[0] if ek else b""
        except Exception:
            LOG.exception("komut hatası: %s", ad)
            ok, mesaj = False, "Bilgisayarda bir hata oldu"
        self._yay("y", {"tur": "yanit", "id": kim, "ok": ok, "mesaj": mesaj}, ham, qos=1)


if __name__ == "__main__":
    print(kod_uret())
