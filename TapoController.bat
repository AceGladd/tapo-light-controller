@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -B "studio\launcher.py"
goto result
:python
where python >nul 2>nul
if errorlevel 1 goto missing
python -B "studio\launcher.py"
:result
if not errorlevel 1 exit /b 0
pause
exit /b 1
:missing
echo Python 3.10+ gerekli. https://www.python.org/downloads/
pause
exit /b 1
