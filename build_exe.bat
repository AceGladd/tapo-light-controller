@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [*] PyInstaller ile tek dosya TapoLightController.exe olusturuluyor...
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [HATA] Bagimliliklar kurulamadi.
    pause
    exit /b 1
)

python -m PyInstaller --noconfirm --onefile --windowed --name "TapoLightController" --collect-all customtkinter app.py
if errorlevel 1 (
    echo [HATA] EXE derleme basarisiz oldu.
    pause
    exit /b 1
)

echo.
echo [+] Tamamlandi! Tek dosyalik uygulama burada:
echo     dist\TapoLightController.exe
echo.
pause
