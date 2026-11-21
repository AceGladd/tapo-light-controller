# Tapo Light Controller (L535E & L530)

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

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
