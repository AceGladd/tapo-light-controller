# Tapo Light Controller (L535E & L530) — Unofficial

> **Bağımsız / Resmi Olmayan Proje (Unofficial):** Bu uygulama kişisel ve açık kaynaklı bir yerel ağ (LAN) otomasyon çalışmasıdır; **TP-Link** veya **Tapo** ile herhangi bir resmi bağlantısı, ortaklığı ya da sponsorluğu yoktur.

TP-Link **Tapo L535E** ve **Tapo L530** akıllı ampullerini yerel ağ (LAN) üzerinden doğrudan kontrol eden, modern karanlık temalı, bağımsız masaüstü uygulaması. Sunucu kurulumu veya tarayıcı gerektirmez — tek tıkla açılır ve doğrudan çalışır.

## Özellikler

- **Desteklenen Modeller:** TP-Link Tapo **L535E** ve **L530** (L535E firmware'inde görülen `serde` ayrıştırma hatasından etkilenmeyen doğrudan komut mimarisi)
- **Giriş & Çıkış Ekranı:** Tapo e-posta, şifre, ampul yerel IP adresi ve model seçimiyle güvenli oturum açma, dahili kurulum/IP bulma rehberi ve tek tıkla çıkış yapma
- **Canlı 2D Ampul Önizleme:** Güç, parlaklık ve aktif renge göre gerçek zamanlı parlayan 2D ampul çizimi ve durum göstergesi
- **Parlaklık Kontrolü:** Akıcı `%1 – %100` kaydırıcı + hızlı yüzde butonları (`%10`, `%25`, `%50`, `%75`, `%100`)
- **20 Benzersiz Renk Butonu:** Birbirinden net şekilde ayrılan 20 hazır renk
- **Özel Uzun Dikdörtgen Renk Seçim Paneli:** Tıklama ve sürükleme destekli tam spektrum 2D HSV renk seçici (`0°–360°` Hue + doygunluk)
- **Gizlilik:** Hesap bilgileriniz hiçbir dış sunucuya gönderilmez; isteğe bağlı "Bilgileri Hatırla" seçeneği yalnızca kullanıcının kendi işletim sistemi profil klasöründe (`~/.tapo_light_controller`) saklanır.

## Gereksinimler (İlk Kullanım Öncesi)

1. **Aynı Wi-Fi Ağı:** Bilgisayarınız ve Tapo ampulünüz aynı yerel Wi-Fi ağında olmalıdır.
2. **Üçüncü Taraf Uyumluluğu:** Tapo mobil uygulamasında **Ben (Me) → Üçüncü Taraf Hizmetleri → Üçüncü Taraf Uyumluluğu** seçeneğini **AÇIK** konuma getirin.
3. **Ampul IP Adresini Bulma:** Tapo uygulamasında ampulünüze dokunun → Sağ üst **Ayarlar (⚙)** → **Cihaz Bilgisi (Device Info)** → **IP Adresi** bilgisini not alın (örnek: `192.168.1.50`).

## En Kolay Çalıştırma Yolu

### Yöntem 1: Tek Tıkla Çalıştırma (Windows)
1. [Python 3.10+](https://www.python.org/downloads/) kurulu olduğundan emin olun (*kurulumda "Add Python to PATH" işaretli olsun*).
2. Klasör içindeki **`TapoController.bat`** dosyasına çift tıklayın.
   - İlk çalıştırmada gerekli paketleri (`customtkinter`, `tapo`) otomatik kurar ve uygulamayı siyah konsol penceresi olmadan açar.

### Yöntem 2: Terminalden Çalıştırma (Windows / macOS / Linux)
```bash
pip install -r requirements.txt
python app.py
```

### Yöntem 3: Tek Dosya `.exe` Oluşturma (GitHub Releases İçin)
Python kurulu olmayan kullanıcıların doğrudan indirip çift tıklayabilmesi için **`build_exe.bat`** dosyasını çalıştırabilirsiniz. İşlem sonunda `dist/TapoLightController.exe` üretilir.

## Proje Yapısı

```text
tapo-light-controller/
├── app.py                # Ana masaüstü uygulaması
├── TapoController.bat    # Windows tek tıkla başlatıcı
├── build_exe.bat         # Tek dosya .exe paketleyici (PyInstaller)
├── requirements.txt      # Python bağımlılıkları
├── .gitignore
├── LICENSE
└── README.md
```

## Güvenlik ve Yerel Veri Saklama

- Uygulama **hiçbir telemetri toplamaz** ve giriş bilgilerinizi geliştiriciye ya da herhangi bir üçüncü taraf sunucuya **göndermez**; iletişim yalnızca kendi yerel ağınızdaki (LAN) cihazınızla yapılır.
- Giriş ekranındaki *"Bilgileri bu bilgisayarda hatırla"* seçeneği isteğe bağlıdır. İşaretlendiğinde bilgiler proje klasörü yerine işletim sistemindeki kullanıcı profil klasöründe (`~/.tapo_light_controller/profile.dat`) yerel olarak maskelenmiş biçimde saklanır; **paylaşımlı bilgisayarlarda bu seçeneği kapalı bırakmanız önerilir.**
- **Çıkış Yap** butonuna basıldığında aktif oturum ve RAM üzerindeki geçici kimlik bilgileri temizlenir.

## Yasal Uyarı ve Feragatname

- **Marka Bildirimi (Bağımsızlık):** Bu proje bağımsız, kişisel ve resmi olmayan (*unofficial*) bir açık kaynak çalışmasıdır. **TP-Link Corporation Limited** veya **Tapo** ile herhangi bir resmi bağlantısı, ortaklığı, onayı ya da sponsorluğu bulunmamaktadır. `TP-Link`, `Tapo`, `L535E` ve `L530` adları ilgili hak sahiplerinin tescilli ticari markaları ve ürün adlarıdır; bu depoda yalnızca donanım uyumluluğunu belirtmek amacıyla kullanılmıştır.
- **Telif Hakkı:** Bu depo, resmi TP-Link/Tapo uygulamalarına ait herhangi bir kapalı kaynak kodu, ikili dosya, logo veya tescilli görsel içermez. Arayüz tamamen sıfırdan yazılmış olup yerel cihaz iletişimi açık kaynaklı `tapo` kütüphanesi üzerinden sağlanır.
- **Yetkili Kullanım & Sorumluluk Reddi:** Yazılım yalnızca kişisel kullanım, eğitim ve yerel ev otomasyonu amacıyla, MIT Lisansı kapsamında **"OLDUĞU GİBİ" (AS IS)** ve hiçbir garanti verilmeksizin sunulmaktadır. Uygulamayı yalnızca mülkiyetinizde olan veya kontrol yetkiniz bulunan ağ ve cihazlarda kullanın. Yazılımın kullanımından doğabilecek doğrudan veya dolaylı sonuçlardan geliştirici sorumlu tutulamaz.

## Legal Disclaimer (English)

> **Unofficial Personal Project:** This software is an independent, unofficial open-source project developed for personal and educational local-network (LAN) smart-home control. It is **not affiliated with, endorsed by, sponsored by, or officially connected to TP-Link Corporation Limited or Tapo** in any way.
>
> **Trademarks:** All product names, trademarks, and registered trademarks (`TP-Link`, `Tapo`, `L535E`, `L530`) are the property of their respective owners and are used strictly for nominative compatibility identification.
>
> **Original Work:** This repository contains no proprietary source code, binaries, trademarks, or visual assets extracted from official TP-Link/Tapo applications.
>
> **Warranty & Liability:** Provided **"AS IS"** without warranty of any kind under the MIT License. Use this tool only with smart devices and networks you own or are explicitly authorized to manage.

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
