# Tapo Light Studio

A compact desktop controller for Tapo L530 and L535E bulbs. Build a light sequence by arranging colors, brightness changes and pauses, then play it on demand or on a schedule.

## Run on Windows

1. Install Python 3.10 or later with Tcl/Tk. [Download Python](https://www.python.org/downloads/)
2. Extract the project and double-click **TapoController.bat**. The first launch downloads dependencies into a private Python environment under `%LOCALAPPDATA%/TapoLightStudio`. Later launches reuse it.
3. Choose **Cihaz bağla**, select the bulb model and enter your Tapo account details and the bulb’s local IPv4 address. You can find the address under **Device Info** in the Tapo app. Keep the bulb and computer on the same local network.

The interface is in Turkish. With **Bu bilgisayarda hatırla ve otomatik bağlan** selected, the app reconnects at startup. Windows protects the saved credentials with DPAPI. Turn automatic startup off or erase the saved login under **Ayarlar**.

## Create a sequence

Open **Zamanlayıcılar → Yeni program**. Choose manual playback, a specific date and time, a weekly schedule or a countdown. Add color, brightness, wait or power steps. Drag a row to reorder it, or use the up and down buttons to move it between pages.

A color step sets a target brightness and a transition time in seconds. The first color is applied immediately. Later colors fade from the preceding color. Add a wait step to hold the current light. Set the repeat count to **0** for continuous playback. **Şimdi çalıştır** starts the sequence and **Durdur** stops it.

Keep the computer awake and the app connected for scheduled playback. Minimizing the window keeps programs running. Schedules use local time and are stored per account, bulb model and IP address outside the project directory.

## Run on macOS or Linux

Install Python 3.10 or later with Tk. Saving a login requires macOS Keychain or a Secret Service keyring on Linux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B app.py
```

Independent project. Tapo and TP-Link are trademarks of their respective owners. [MIT license](LICENSE)
