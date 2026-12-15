@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Baut die Ergebnisseite aus allen fertigen Transkripten und oeffnet sie (laeuft offline, auch parallel zu Start.bat)
set "PYTHONUTF8=1"
".venv\Scripts\python.exe" transkribieren.py --nur-html || pause
