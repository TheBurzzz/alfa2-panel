# Alfa2 Panel — Balık Botu Nöbeti

Alfa2 oyun pencerelerini izleyen Windows programı. Balık Botu panelindeki kalan süre,
yem ve tutulan sayılarını okur; bot durduğunda, yem azaldığında ya da süre bittiğinde
telefona bildirim yollar. Pencereleri açıp kayıtlı yerlerine de yerleştirir.

## Güncelleme

Program kendini günceller: **Ayarlar → Güncelle**. Buradaki son sürümü indirip
kendi yerine koyar ve yeniden açılır.

## Derleme

Her `src/` değişikliğinde GitHub Actions Windows üzerinde derler ve
`src/balik_botu_nobeti.py` içindeki `SURUM` değerini etiket alarak yeni bir sürüm yayınlar.
Yani yeni sürüm çıkarmak için tek yapılacak: kodu değiştirip `SURUM` değerini artırmak.

## Dosyalar

- `src/balik_botu_nobeti.py` — programın tamamı
- `src/veri/` — panel örneği, rakam ve yazı kalıpları, simgeler
- `src/surum.txt` — exe'nin sürüm bilgisi
- `.github/workflows/derle.yml` — derleme ve yayınlama
