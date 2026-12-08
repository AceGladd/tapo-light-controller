# Tapo Light Studio

[Türkçe](#türkçe) · [English](#english)

## Türkçe

Tapo L530 ve L535E ampuller için masaüstü ışık paneli. Renk, parlaklık, bekleme ve güç adımlarını sıralayıp elle veya zamanlayıcıyla çalıştırabilirsiniz.

### Windows’ta çalıştırma

1. Tcl/Tk içeren Python 3.10 veya üzerini kurun. [Python indir](https://www.python.org/downloads/)
2. Projeyi klasöre çıkarıp **TapoController.bat** dosyasına çift tıklayın. İlk açılışta paketler `%LOCALAPPDATA%/TapoLightStudio` altında kurulur.
3. **Cihaz bağla** ekranında model, Tapo e-postası, parola ve ampulün yerel IPv4 adresini girin. Adresi Tapo uygulamasında **Cihaz Bilgisi** ekranında bulabilirsiniz. Bilgisayar ve ampul aynı yerel ağda olmalıdır.

Windows’ta uygulama bildirim alanında başlar. Saatin yanındaki ampul simgesine tıklayarak paneli açın. Simge gizliyse **∧** menüsüne bakın. Pencerenin çarpısı paneli gizler ve zamanlayıcılar çalışmaya devam eder. Tamamen kapatmak için simgeye sağ tıklayıp **Çıkış** seçin.

**Ayarlar** ekranından dili değiştirebilir, Windows başlangıcını kapatabilir veya kayıtlı oturumu silebilirsiniz. Hatırlama seçeneği açıkken Windows giriş bilgilerini DPAPI ile korur ve panel sonraki açılışta yeniden bağlanır.

### Işık programları

**Zamanlayıcılar → Yeni program** altında başlangıç saatini, haftanın günlerini veya geri sayımı seçin. Renk adımlarına hedef parlaklık ve saniye cinsinden geçiş süresi verin. İlk renk hemen uygulanır. Bir rengi sabit tutmak için bekleme adımı ekleyin. Adımları sürükleyerek veya oklarla sıralayın. Sürekli oynatma için tekrar sayısını **0** yapın. **Şimdi çalıştır** ile başlatıp **Durdur** ile bitirebilirsiniz.

Bilgisayar uyanık ve panel ampule bağlıyken programlar çalışır. Pencereyi küçültebilirsiniz. Programlar yerel saati kullanır ve projeden ayrı, ampule özel saklanır.

### macOS ve Linux

Tk içeren Python 3.10 veya üzerini kurun ve aşağıdaki komutları çalıştırın. Girişi hatırlamak için macOS Anahtar Zinciri veya Linux Secret Service anahtarlığı gerekir.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B app.py
```

## English

A compact desktop controller for Tapo L530 and L535E bulbs. Build a light sequence by arranging colors, brightness changes and pauses, then play it on demand or on a schedule.

### Run on Windows

1. Install Python 3.10 or later with Tcl/Tk. [Download Python](https://www.python.org/downloads/)
2. Extract the project and double-click **TapoController.bat**. The first launch downloads dependencies into a private Python environment under `%LOCALAPPDATA%/TapoLightStudio`. Later launches reuse it.
3. Choose **Connect device**, select the bulb model and enter your Tapo account details and the bulb’s local IPv4 address. You can find the address under **Device Info** in the Tapo app. Keep the bulb and computer on the same local network.

On Windows the app starts in the notification area. Click the bulb icon next to the clock to open the panel. If hidden, look under **∧**. Closing the window hides it and keeps schedules running. Right-click the icon and choose **Quit** to exit.

Select **Ayarlar → English** to switch languages. Your choice is saved. With **Remember on this computer and reconnect** selected, the app reconnects at startup. Windows protects the saved credentials with DPAPI. Turn automatic startup off or erase the saved login under **Settings**.

### Create a sequence

Open **Schedules → New program**. Choose manual playback, a specific date and time, a weekly schedule or a countdown. Add color, brightness, wait or power steps. Drag a row to reorder it, or use the up and down buttons to move it between pages.

A color step sets a target brightness and a transition time in seconds. The first color is applied immediately. Later colors fade from the preceding color. Add a wait step to hold the current light. Set the repeat count to **0** for continuous playback. **Play now** starts the sequence and **Stop** stops it.

Keep the computer awake and the app connected for scheduled playback. Minimizing the window keeps programs running. Schedules use local time and are stored per account, bulb model and IP address outside the project directory.

### Run on macOS or Linux

Install Python 3.10 or later with Tk. Saving a login requires macOS Keychain or a Secret Service keyring on Linux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B app.py
```

Independent project. Tapo and TP-Link are trademarks of their respective owners. [MIT license](LICENSE)
