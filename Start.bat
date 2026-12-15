@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem Beim allerersten Start: einmalige Einrichtung (nur hier wird etwas heruntergeladen)
if not exist ".venv\Scripts\python.exe" call "%~dp0Einrichten.bat"
if not exist "modell\large-v3-turbo\FERTIG" call "%~dp0Einrichten.bat"
if not exist "modell\large-v3-turbo\model.bin" call "%~dp0Einrichten.bat"

rem Ab hier komplett offline
set "HF_HUB_OFFLINE=1"
set "HF_HUB_DISABLE_TELEMETRY=1"
set "PYTHONUTF8=1"
".venv\Scripts\python.exe" transkribieren.py %*
echo.
pause
