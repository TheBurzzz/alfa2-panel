"""Android öykünücüsünde uçtan uca deneme: yayınlanacak APK + gerçek köprü + gerçek aktarıcılar"""
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

BURA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(BURA, "..")
sys.path.insert(0, os.path.join(KOK, "src"))
import kopru  # noqa: E402

PAKET, KAYIT, CIKTI = "com.theburzzz.alfa2panel", "/tmp/komutlar.txt", "/tmp/deneme"
os.makedirs(CIKTI, exist_ok=True)
KOD = kopru.kod_uret()
sonuc = []


def adb(*a, ikili=False, sure=60):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=sure)
    return r.stdout if ikili else r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace")


def kabuk(k, **e):
    return adb("shell", k, **e)


def resim(ad):
    with open(f"{CIKTI}/{ad}.png", "wb") as f:
        f.write(adb("exec-out", "screencap", "-p", ikili=True))


def agac():
    for _ in range(4):
        kabuk("uiautomator dump /sdcard/u.xml")
        try:
            return ET.fromstring(kabuk("cat /sdcard/u.xml"))
        except ET.ParseError:
            time.sleep(1)
    return ET.Element("yok")


def bul(metin):
    for n in agac().iter("node"):
        if metin in (n.get("text"), n.get("content-desc")) or (metin.endswith("*") and (n.get("text") or "").startswith(metin[:-1])):
            x = list(map(int, re.findall(r"\d+", n.get("bounds"))))
            return (x[0] + x[2]) // 2, (x[1] + x[3]) // 2


def bekle(ne, f, sn=30, ara=1):
    bas = time.time()
    while time.time() - bas < sn:
        v = f()
        if v:
            print(f"  TAMAM {ne} ({time.time() - bas:.1f} sn)", flush=True)
            sonuc.append((ne, True, time.time() - bas))
            return v
        time.sleep(ara)
    print(f"  OLMADI {ne}", flush=True)
    sonuc.append((ne, False, sn))
    resim("hata-" + str(len(sonuc)))


def dokun(metin, sn=20):
    y = bekle(f"“{metin}” ekranda", lambda: bul(metin), sn)
    if y:
        kabuk(f"input tap {y[0]} {y[1]}")
    return y


def komut_geldi(**k):
    try:
        return any(all(json.loads(s).get(a) == v for a, v in k.items()) for s in open(KAYIT, encoding="utf-8"))
    except FileNotFoundError:
        return False


def bildirim(metin):
    return metin in kabuk("dumpsys notification --noredact")


class Pc:
    def __init__(self):
        self.gunluk = open(f"{CIKTI}/pc.log", "a")
        self.s = subprocess.Popen([sys.executable, os.path.join(BURA, "sahte_bilgisayar.py"), KOD, KAYIT], stdin=subprocess.PIPE, stderr=self.gunluk, text=True)

    def haber(self, *a):
        self.s.stdin.write("haber " + " ".join(map(str, a)) + "\n")
        self.s.stdin.flush()


def main():
    pc = Pc()
    print(adb("install", "-r", os.path.join(KOK, "telefon", "Alfa2-Panel.apk"), sure=180))
    adb("root")
    time.sleep(3)
    adb("wait-for-device")
    kabuk(f"pm grant {PAKET} android.permission.POST_NOTIFICATIONS")
    kabuk("settings put global hide_error_dialogs 1; am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS")
    for d in ("Wait", "Close app"):         # öykünücünün kendi ana ekranı bazen takılıyor
        y = bul(d)
        if y:
            kabuk(f"input tap {y[0]} {y[1]}")
    print("Eşleşme")
    kabuk(f"am start -W -n {PAKET}/.MainActivity")
    bekle("eşleşme ekranı", lambda: bul("Kareyi okut"), 40)
    resim("1-eslesme")
    kabuk(f"am start -W -a android.intent.action.VIEW -d {kopru.BAGLANTI}{KOD} {PAKET}")
    bekle("canlı durum", lambda: bul("Canlı") and bul("4 bot da çalışıyor"), 45)
    time.sleep(2)
    resim("2-canli")
    print("Komutlar")
    dokun("Hepsini aç")
    bekle("ac komutu bilgisayarda", lambda: komut_geldi(k="ac", hedef=None), 10, .3)
    dokun("Alfa 1")
    dokun("Pencereyi göster")
    bekle("pencere görüntüsü istendi", lambda: komut_geldi(k="goster", hedef="Alfa 1"), 10, .3)
    time.sleep(3)
    resim("3-hesap")
    dokun("Botu durdur")
    bekle("önce soruyor", lambda: bul("Alfa 1 botu dursun mu?"), 10)
    dokun("Vazgeç")
    time.sleep(2)
    for _ in range(3):
        if bul("Adını değiştir"):
            kabuk("input keyevent BACK")
            time.sleep(2)
    dokun("Ayarlar")
    dokun("100 kalınca")
    dokun("600 kalınca")
    bekle("ayar bilgisayara gitti", lambda: komut_geldi(k="ayar", ad="yem_esik", deger=600), 10, .3)
    bekle("ayar ekranda değişti", lambda: bul("600 kalınca"), 10)
    resim("4-ayarlar")
    print("Bildirimler, uygulama arkada")
    kabuk("input keyevent HOME")
    time.sleep(3)
    pc.haber("durdu", 4, "Alfa_1", 1, "Alfa 1 durdu")
    bekle("alarm bildirimi", lambda: bildirim("Alfa 1 durdu"), 20, .5)
    bekle("fotoğrafı eklendi", lambda: "android.picture" in kabuk("dumpsys notification --noredact"), 20, .5)
    kabuk("cmd statusbar expand-notifications")
    time.sleep(2)
    resim("5-bildirim")
    if not bul("Botu başlat"):
        y = bul("Expand")
        if y:
            kabuk(f"input tap {y[0]} {y[1]}")
            time.sleep(1)
    dokun("Botu başlat")
    bekle("bildirimdeki düğme çalıştı", lambda: komut_geldi(k="baslat", hedef="Alfa 1"), 15, .3)
    kabuk("cmd statusbar collapse")
    print("Telefon derin uykuda")
    kabuk(f"dumpsys deviceidle whitelist +{PAKET}")
    kabuk("input keyevent SLEEP; dumpsys battery unplug; dumpsys deviceidle enable; dumpsys deviceidle force-idle")
    print("  hâl:", kabuk("dumpsys deviceidle get deep").strip())
    time.sleep(20)
    pc.haber("alarm", 4, "Alfa_2", 0, "Alfa 2 dondu")
    bekle("uykuda alarm", lambda: bildirim("Alfa 2 dondu"), 30, .5)
    kabuk("dumpsys deviceidle unforce; dumpsys battery reset; input keyevent WAKEUP; wm dismiss-keyguard")
    print("Telefonun interneti gidip geliyor")
    kabuk("svc wifi disable; svc data disable")
    time.sleep(8)
    pc.haber("yem_az", 3, "-", 0, "Yem azaldi")
    time.sleep(6)
    kabuk("svc wifi enable; svc data enable")
    bekle("kaçan haber sonradan geldi", lambda: bildirim("Yem azaldi"), 60)
    print("Ekran açıkken pencere görüntüsü, sonra uygulamadan çıkış")
    kabuk(f"am start -W -n {PAKET}/.MainActivity")
    if bul("600 kalınca"):
        kabuk("input keyevent BACK")
        time.sleep(1)
    dokun("Alfa 1")
    dokun("Pencereyi göster")
    time.sleep(5)
    kabuk("input keyevent HOME")
    time.sleep(4)
    say = lambda: open(KAYIT, encoding="utf-8").read().count("goster")
    once = say()
    time.sleep(12)
    bekle("arkada görüntü istemiyor", lambda: say() == once, 2)
    print("Oyunlar kapanınca bildirim satırı")
    servis = lambda: "NobetServisi" in kabuk(f"dumpsys activity services {PAKET}")
    satir = lambda no=1: re.findall(r"NotificationRecord\([^)]*pkg=" + PAKET + rf"[^)]* id={no} ", kabuk("dumpsys notification"))
    guncellenme = lambda: re.findall(r"mUpdateTimeMs=(\d+)", (kabuk("dumpsys notification").split(f"pkg={PAKET} user=UserHandle{{0}} id=1 ") + [""])[1][:9000])[:1]
    durt = lambda: kabuk(f"am broadcast -n {PAKET}/.Uyandirici -a yokla")
    bekle("çalışırken satır var", lambda: servis() and satir(), 10)
    kabuk(f"cmd deviceidle whitelist +{PAKET}")
    once = guncellenme()
    for _ in range(3):
        durt()
        time.sleep(4)
    print("  güncellenme anı:", once, guncellenme())
    bekle("yoklama satırı yeniden göstermiyor", lambda: once and guncellenme() == once, 2)
    pc.s.stdin.write("bosalt\n")
    pc.s.stdin.flush()
    bekle("satır sessizce 'oyunlar kapalı' türüne geçti", lambda: servis() and satir(4) and not satir(), 20)
    kabuk(f"am start -W -n {PAKET}/.MainActivity")
    time.sleep(2)
    if bul("Adını değiştir"):
        kabuk("input keyevent BACK")
        time.sleep(2)
    dokun("Ayarlar")
    time.sleep(1)
    for _ in range(4):
        if bul("Gizle"):
            break
        kabuk("input swipe 500 1700 500 700 300")
        time.sleep(1)
    resim("7-gizle")
    dokun("Gizle")
    time.sleep(2)
    resim("8-android-ayari")
    for n in agac().iter("node"):
        if n.get("checkable") == "true" and "Switch" in n.get("class"):
            x = list(map(int, re.findall(r"\d+", n.get("bounds"))))
            kabuk(f"input tap {(x[0] + x[2]) // 2} {(x[1] + x[3]) // 2}")
            break
    time.sleep(2)
    kabuk("input keyevent HOME")
    time.sleep(1)
    pc.haber("yem_az", 3, "-", 0, "Gizliyken haber")
    bekle("satır gizliyken haber anında", lambda: bildirim("Gizliyken haber"), 10, .5)
    durt()
    time.sleep(6)
    bekle("satır yok ama bağlantı sürüyor", lambda: servis() and not satir(4) and not satir(), 3)
    resim("9-gizli")
    pc.s.stdin.write("calistir\n")
    pc.s.stdin.flush()
    bekle("bilgisayardan başlayınca satır anında geldi", lambda: satir(), 15, .3)
    pc.s.stdin.write("bosalt\n")
    pc.s.stdin.flush()
    bekle("kapanınca yine kayboldu", lambda: servis() and not satir(4) and not satir(), 15)
    pc.s.stdin.write("calistir\n")
    pc.s.stdin.flush()
    time.sleep(5)
    print("Bilgisayar birden gidiyor")
    pc.s.kill()
    bekle("bilgisayar koptu alarmı", lambda: bildirim("Bilgisayara ulaşılamıyor") and bildirim("4 bot çalışıyordu"), 200, 2)
    pc = Pc()
    bekle("bilgisayar geri geldi", lambda: bildirim("Bilgisayar yeniden bağlandı"), 60)
    with open(f"{CIKTI}/telefon-1.log", "w") as f:
        f.write(adb("logcat", "-d", "-s", "Alfa2:*"))
    print("Telefon yeniden başlıyor")
    adb("reboot")
    time.sleep(15)
    adb("wait-for-device", sure=200)
    bekle("telefon açıldı", lambda: "1" in kabuk("getprop sys.boot_completed"), 200, 3)
    kabuk("input keyevent WAKEUP; wm dismiss-keyguard")
    time.sleep(45)
    pc.haber("alarm", 4, "Firefox", 0, "Firefox kapandi")
    bekle("uygulama açılmadan alarm", lambda: bildirim("Firefox kapandi"), 60)
    print("Panel bilerek kapatılıyor")
    kabuk(f"am start -W -n {PAKET}/.MainActivity")
    bekle("canlı", lambda: bul("Canlı"), 40)
    pc.s.stdin.write("kapat\n")
    pc.s.stdin.flush()
    bekle("panel kapalı yazıyor", lambda: bul("Bilgisayardaki panel kapalı*"), 20)
    time.sleep(1)
    resim("6-kapali")
    with open(f"{CIKTI}/telefon.log", "w") as f:
        f.write(adb("logcat", "-d", "-s", "Alfa2:*", "AndroidRuntime:E", "ActivityManager:W"))
    cokme = "FATAL EXCEPTION" in adb("logcat", "-d", "-b", "crash")
    if cokme:
        print(adb("logcat", "-d", "-b", "crash")[-4000:])
    kotu = [n for n, o, _ in sonuc if not o]
    print(f"\n{len(sonuc) - len(kotu)}/{len(sonuc)} tamam; olmayanlar: {kotu}; çökme: {cokme}")
    sys.exit(bool(kotu) or cokme)


if __name__ == "__main__":
    main()
