# Alfa2 Panel

Alfa2 oyun pencerelerini açan, yerleştiren ve Balık Botu'nu izleyen Windows programı ile onu uzaktan
yöneten telefon uygulaması. Bot durunca, yem azalınca ya da süre bitince telefona haber gelir.

## Telefon uygulaması

1. Telefonun tarayıcısında [Alfa2-Panel.apk sayfasını](telefon/Alfa2-Panel.apk) aç, sağdaki **⋯** düğmesine, sonra **Download**'a bas ve inen dosyayı kur.
2. Bilgisayardaki panelde **Telefonu bağla**'ya bas.
3. Uygulamada **Kareyi okut**'a basıp ikinci kareyi okut.

Sonraki sürümler uygulamanın içinden gelir.

## Bilgisayar programı

Kendini günceller: **Ayarlar → Güncelle**. Telefondan da güncellenebilir.

## Bağlantı

Bilgisayar ile telefon, herkese açık iki MQTT aktarıcısı (HiveMQ ve EMQX) üzerinden konuşur. Her mesaj
AES-256-GCM ile uçtan uca şifrelidir; anahtar yalnızca eşleştirme karesindedir, aktarıcılar içeriği göremez.
Eski ya da başka anahtarla gelen komut işletilmez. Oyunlar kapalıyken telefon bağlı kalmaz;
bot başlayınca bilgisayar onu Google'ın itme sunucusuyla (web push, içeriği yine şifreli) uyandırır. **Kodu yenile** eski telefonun bağını koparır.

## Geliştirme

- `src/balik_botu_nobeti.py` panelin tamamı, `src/kopru.py` telefon bağlantısı, `src/veri/` tanıma kalıpları
- `telefon/` Android uygulaması (Kotlin, Compose). `Sifre.kt` ve `Baglanti.kt`, `kopru.py` ile aynı kuralları kullanır
- `testler/` ekran tanıma, açılış, komut ve bağlantı testleri; `telefon_deneme.py` APK'yı öykünücüde uçtan uca dener

Yeni sürüm: `SURUM` değerini artır, `telefon/yayinla.sh` ile APK'yı derle, `main`'e gönder. GitHub Actions
testleri koşar, programı derleyip dener ve geçerse ikisini birlikte yayınlar. APK'nın imza anahtarı bu depoda değildir.
