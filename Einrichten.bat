@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Einrichtung (einmalig, braucht Internet) ===

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo Python fehlt - wird installiert ...
  winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
  set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)

if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv || goto fehler
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto fehler
".venv\Scripts\python.exe" modell_laden.py || goto fehler

echo.
echo Fertig eingerichtet. Ab jetzt laeuft alles offline. Starten mit Start.bat
pause
exit /b 0

:fehler
echo.
echo Bei der Einrichtung ist ein Fehler aufgetreten (siehe oben).
pause
exit /b 1
