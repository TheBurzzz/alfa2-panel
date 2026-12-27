"""Bildirimsiz dinlenme ve Google üzerinden uyandırma denemesi. telefon_deneme.py'den bağımsız, birkaç Android sürümünde koşar"""
import re
import sys
import time

import telefon_deneme as t
from telefon_deneme import PAKET, adb, bekle, bildirim, bul, dokun, kabuk, resim

servis = lambda: "NobetServisi" in kabuk(f"dumpsys activity services {PAKET}")
satir = lambda no=1: re.findall(r"NotificationRecord\([^)]*pkg=" + PAKET + rf"[^)]* id={no} ", kabuk("dumpsys notification"))
hicbiri = lambda: not servis() and not satir() and not satir(4)
kayit = lambda: adb("logcat", "-d", "-s", "Alfa2:*")
pclog = lambda: open(f"{t.CIKTI}/pc.log").read()
pc = t.Pc()


def de(m):
    pc.s.stdin.write(m + "\n")
    pc.s.stdin.flush()


def dinlendi(tur, sn=60):
    once = pclog().count("dinlenmeye geçti")
    return lambda: hicbiri() and pclog().count("dinlenmeye geçti") > once or None


print(adb("install", "-r", t.os.path.join(t.KOK, "telefon", "Alfa2-Panel.apk"), sure=180))
kabuk("settings put global hide_error_dialogs 1")
kabuk(f"pm grant {PAKET} android.permission.POST_NOTIFICATIONS; cmd deviceidle whitelist +{PAKET}")
kabuk(f"am start -W -a android.intent.action.VIEW -d {t.kopru.BAGLANTI}{t.KOD} {PAKET}")
bekle("canlı", lambda: bul("Canlı"), 60)
if not bekle("uyandırma yolu kuruldu", lambda: "telefon uyandırılabiliyor" in pclog(), 240, 2):
    print(kayit()[-3000:])
kabuk("input keyevent HOME")
print("Oyunlar kapanınca")
f = dinlendi("ITMELI")
de("bosalt")
bekle("satır kalktı, telefon dinleniyor", f, 60)
time.sleep(20)
bekle("satır kendiliğinden gelmiyor", hicbiri, 3)
de("calistir")
bekle("bilgisayardan başlayınca satır geldi", lambda: satir(), 40, .3)
print("Derin uykuda")
f = dinlendi("ITMELI")
de("bosalt")
bekle("yine dinleniyor", f, 60)
kabuk("input keyevent SLEEP; dumpsys battery unplug; dumpsys deviceidle enable; dumpsys deviceidle force-idle")
time.sleep(60)
print("  hâl:", kabuk("dumpsys deviceidle get deep").strip())
de("calistir")
bekle("derin uykuda satır geldi", lambda: satir(), 40, .3)
kabuk("dumpsys deviceidle unforce; dumpsys battery reset; input keyevent WAKEUP; wm dismiss-keyguard")
print("Sistem uygulamayı kapatmış")
f = dinlendi("ITMELI")
de("bosalt")
bekle("dinleniyor", f, 60)
adb("root")
time.sleep(3)
adb("wait-for-device")
kabuk(f"kill -9 $(pidof {PAKET})")
time.sleep(5)
print("  süreç:", repr(kabuk(f"pidof {PAKET}").strip()))
pc.haber("alarm", 4, "-", 0, "Dinlenirken haber")
bekle("dinlenirken haber anında", lambda: bildirim("Dinlenirken haber"), 40, .5)
time.sleep(12)
bekle("haberden sonra yine satırsız", hicbiri, 30)
de("calistir")
bekle("bot başlayınca satır geldi", lambda: satir(), 40, .3)
print("Günlük süreler dolunca")
f = dinlendi("NADIR")
de("kota 150")
bekle("bağlantı bırakıldı", f, 60)
time.sleep(3)
print("  ", kayit().rstrip().splitlines()[-3:])
bag = len(re.findall("bağlandı:", kayit()))
time.sleep(60)
bekle("arada hiç bağlanmadı", lambda: len(re.findall("bağlandı:", kayit())) == bag, 2)
kabuk(f"am start -W -n {PAKET}/.MainActivity")
bekle("uygulama açılınca hemen canlı", lambda: bul("Canlı"), 20)
resim("10-kota")
dokun("Ayarlar")
time.sleep(1)
for _ in range(5):
    if bul("Oyunlar kapalı bildirimini gösterme"):
        break
    kabuk("input swipe 500 1700 500 700 300")
    time.sleep(1)
resim("11-ayar")
kabuk("input keyevent HOME")
time.sleep(100)
bekle("yeni gün satırsız", hicbiri, 10)
de("calistir")
bekle("yeni günde bot başlayınca satır geldi", lambda: satir(), 40, .3)
print("\n".join(s[:170] for s in kayit().splitlines()[-60:]))
print("\n".join(s for s in pclog().splitlines() if re.search("itme|uyan|dinlen|telefon bağ", s)))
kotu = [n for n, o, _ in t.sonuc if not o]
print(f"\n{len(t.sonuc) - len(kotu)}/{len(t.sonuc)} tamam; olmayanlar: {kotu}")
sys.exit(bool(kotu))
