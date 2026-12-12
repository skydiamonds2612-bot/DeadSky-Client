@echo off
setlocal
cd /d "%~dp0"

set "PY="
set "PYC="
py -3 -c "import sys" >nul 2>nul && set "PY=pyw -3" & set "PYC=py -3"
if not defined PY (
  python -c "import sys" >nul 2>nul && set "PY=pythonw" & set "PYC=python"
)

if not defined PY (
  echo Python wurde nicht gefunden - wird einmalig installiert, bitte kurz warten ...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo Fertig. Bitte dieses Fenster schliessen und die Datei noch einmal doppelklicken.
  echo Falls winget fehlt: Python 3.12 von https://www.python.org/downloads/ installieren
  echo und dabei "Add python.exe to PATH" anhaken.
  pause
  exit /b 1
)

if not exist launcher.py (
  echo launcher.py fehlt. Bitte das Zip zuerst komplett entpacken ^(Rechtsklick - Alle extrahieren^).
  pause
  exit /b 1
)

%PYC% -c "import webview" >nul 2>nul || (
  echo Eigenes Fenster wird einmalig eingerichtet ...
  %PYC% -m pip install --quiet pywebview
)
start "" %PY% launcher.py
