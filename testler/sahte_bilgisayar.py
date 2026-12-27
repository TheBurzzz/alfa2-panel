"""Uçtan uca deneme için bilgisayar yerine geçer: gerçek Kopru, gerçek aktarıcılar, örnek durum.
Kullanım: sahte_bilgisayar.py KOD KAYIT. Standart girişten: haber <tur> <onem> <hedef|-> <foto 0/1> <başlık>"""
import io
import json
import logging
import os
import sys
import threading
import time

from PIL import Image, ImageDraw

BURA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURA, "..", "src"))
import kopru  # noqa: E402

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
kod, kayit = sys.argv[1:3]
d = json.load(open(os.path.join(BURA, "..", "telefon", "app", "src", "test", "resources", "durumlar.json"), encoding="utf-8"))["calisan"]
kay = time.time() - d["an"]
for h in d["hesaplar"]:
    for a in ("durum_an", "bakildi", "yem_bitis"):
        h[a] += kay
d["olaylar"] = [[m, r, a + kay] for m, r, a in d["olaylar"]]
d["son_olaylar"] = d["olaylar"][-8:]


def resim():
    im = Image.new("RGB", (640, 420), "#0C252D")
    ImageDraw.Draw(im).text((40, 40), "Balik Botu", fill="#EAF0F0")
    b = io.BytesIO()
    im.save(b, "JPEG")
    return b.getvalue()


def islet(k):
    with open(kayit, "a", encoding="utf-8") as f:
        f.write(json.dumps({a: k.get(a) for a in ("k", "hedef", "ad", "deger")}) + "\n")
    if k["k"] == "ayar":
        d["ayar"][k["ad"]] = k["deger"]
        ver()
    return (True, "", resim()) if k["k"] == "goster" else (True, f"Alındı: {k['k']}")


def ver():
    for h in d["hesaplar"]:
        h["kalan"] -= time.time() - 1 - h["bakildi"]
        h["bakildi"] = time.time() - 1
    b.durum_ver({k: v for k, v in d.items() if k not in ("ayar_listesi", "olaylar", "haberler")}, d["ayar"])


def akit():
    while True:
        ver()
        time.sleep(2)


b = kopru.Kopru(kod, islet)
b.sabit = {"ayar_listesi": d["ayar_listesi"], "olaylar": d["olaylar"]}
ver()
b.start()
threading.Thread(target=akit, daemon=True).start()
for s in sys.stdin:
    p = s.split(maxsplit=5)
    if p and p[0] == "haber":
        b.haber(p[1], p[5].strip(), "Saat 02:00. Deneme metni.", int(p[2]), resim() if p[4] == "1" else None, [] if p[3] == "-" else p[3].replace("_", " ").split(","))
    elif p and p[0] in ("bosalt", "calistir"):
        if p[0] == "bosalt":
            dolu = json.loads(json.dumps(d))
            d.update(calisan=0, baslik="Oyunlar kapalı", alt="")
            for h in d["hesaplar"]:
                h.update(acik=False, durum="yok", yazi="Kapalı", renk="soluk")
        else:
            d.update(dolu)
        ver()
        b.zorla = True
    elif p and p[0] == "kapat":
        b.kapat("kapandi")
        break
