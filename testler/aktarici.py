"""Testler için küçük MQTT 3.1.1 aktarıcısı: abonelik, QoS 0/1, saklanan mesaj, vasiyet"""
import socket
import socketserver
import struct
import sys
import threading


class Aktarici(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True

    def __init__(self, kapi=0, saklasin=True, adres="127.0.0.1"):
        super().__init__((adres, kapi), Baglanan)
        self.kilit, self.saklasin, self.saklanan, self.baglanan = threading.RLock(), saklasin, {}, set()
        self.kapi = self.server_address[1]
        threading.Thread(target=self.serve_forever, args=(.05,), daemon=True).start()

    def dagit(self, konu, veri, sakla):
        with self.kilit:
            if sakla and self.saklasin:
                self.saklanan.pop(konu, None)
                if veri:
                    self.saklanan[konu] = veri
            for b in list(self.baglanan):
                if konu in b.abone:
                    b.yolla(konu, veri, False)

    def kopar(self, sayi=None):
        """Bağlananları habersiz kopar"""
        with self.kilit:
            for b in list(self.baglanan)[:sayi]:
                try:
                    b.request.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


class Baglanan(socketserver.BaseRequestHandler):
    def setup(self):
        self.abone, self.vasiyet, self.kilit = set(), None, threading.Lock()

    def oku(self, n):
        b = b""
        while len(b) < n:
            p = self.request.recv(n - len(b))
            if not p:
                raise ConnectionError
            b += p
        return b

    def yaz(self, tur, govde):
        n, u = len(govde), bytearray()
        while True:
            u.append(n % 128 | (128 if n > 127 else 0))
            n //= 128
            if not n:
                break
        with self.kilit:
            self.request.sendall(bytes([tur]) + u + govde)

    def yolla(self, konu, veri, sakli):
        try:
            k = konu.encode()
            self.yaz(0x30 | sakli, struct.pack(">H", len(k)) + k + veri)
        except OSError:
            pass

    def handle(self):
        s, temiz = self.server, False
        try:
            while True:
                tur = self.oku(1)[0]
                n = c = 0
                while True:
                    b = self.oku(1)[0]
                    n |= (b & 127) << c
                    c += 7
                    if b < 128:
                        break
                g = self.oku(n)
                al = lambda i: (g[i + 2:i + 2 + (g[i] << 8 | g[i + 1])], i + 2 + (g[i] << 8 | g[i + 1]))
                if tur >> 4 == 1:
                    bayrak = g[7]
                    _, i = al(10)
                    if bayrak & 4:
                        konu, i = al(i)
                        veri, i = al(i)
                        self.vasiyet = konu.decode(), veri, bool(bayrak & 32)
                    self.yaz(0x20, b"\0\0")
                    with s.kilit:
                        s.baglanan.add(self)
                elif tur >> 4 == 8:
                    i, kod = 2, b""
                    with s.kilit:
                        yeni = []
                        while i < len(g):
                            k, i = al(i)
                            i += 1
                            kod += b"\1"
                            yeni.append(k.decode())
                        self.abone.update(yeni)
                        self.yaz(0x90, g[:2] + kod)
                        for k in yeni:
                            if k in s.saklanan:
                                self.yolla(k, s.saklanan[k], True)
                elif tur >> 4 == 3:
                    k, i = al(0)
                    if tur & 6:
                        self.yaz(0x40, g[i:i + 2])
                        i += 2
                    s.dagit(k.decode(), g[i:], bool(tur & 1))
                elif tur >> 4 == 12:
                    self.yaz(0xD0, b"")
                elif tur >> 4 == 14:
                    temiz = True
                    return
        except (ConnectionError, OSError):
            pass
        finally:
            with s.kilit:
                s.baglanan.discard(self)
            if self.vasiyet and not temiz:
                s.dagit(*self.vasiyet)


if __name__ == "__main__":
    a = Aktarici(int(sys.argv[1]), adres="0.0.0.0")
    print("aktarıcı", a.kapi, flush=True)
    threading.Event().wait()
