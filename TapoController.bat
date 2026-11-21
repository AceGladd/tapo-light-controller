@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [HATA] Python 3.10+ kurulu degil. Lutfen https://www.python.org/downloads/ adresinden kurun.
    pause
    exit /b 1
)

python -c "import customtkinter, tapo" >nul 2>nul
if errorlevel 1 (
    echo [*] Gerekli kutuphaneler ilk kullanim icin kuruluyor...
    python -m pip install --upgrade pip >nul 2>nul
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [HATA] Kutuphane kurulumu basarisiz oldu.
        pause
        exit /b 1
    )
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0app.py"
) else (
    start "" python "%~dp0app.py"
)
exit /b 0
