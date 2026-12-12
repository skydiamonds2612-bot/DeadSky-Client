#!/usr/bin/env python3
"""Baut DeadSky Client zu einer einzelnen Programmdatei (Python wird eingebettet).

Voraussetzung (einmalig):   pip install pyinstaller certifi
Aufruf:                     python build.py
Ergebnis:                   dist/DeadSky-Client.exe  (Windows)
                            dist/DeadSky-Client      (Linux)
                            dist/DeadSky-Client.app  (macOS)

Gebaut wird immer für das System, auf dem build.py läuft. Für alle drei Systeme
siehe .github/workflows/build.yml (baut automatisch auf Windows, macOS und Linux).
"""
import os
import subprocess
import sys
from pathlib import Path

cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
       "--name", "DeadSky-Client", "launcher.py"]
try:
    import certifi  # noqa: F401
    cmd[-1:-1] = ["--collect-data", "certifi"]
except ImportError:
    print("Hinweis: 'certifi' fehlt - unter macOS können HTTPS-Zertifikate fehlen. pip install certifi")

sep = os.pathsep
try:
    import webview  # noqa: F401
    cmd[-1:-1] = ["--collect-all", "webview"]
    if sys.platform == "win32":
        cmd[-1:-1] = ["--hidden-import", "clr"]
    if sys.platform == "win32":
        cmd[-1:-1] = ["--collect-all", "pythonnet", "--collect-all", "clr_loader"]
except ImportError:
    if sys.platform in ("win32", "darwin"):
        sys.exit("FEHLER: 'pywebview' fehlt (pip install pywebview). Ohne das hätte das Programm kein eigenes Fenster.")
    print("Hinweis: 'pywebview' fehlt - dieser Linux-Build nutzt den Browser.")
cmd[-1:-1] = ["--add-data", f"ui{sep}ui"]
if list(Path("bundled_mods").glob("*.jar")):
    cmd[-1:-1] = ["--add-data", f"bundled_mods{sep}bundled_mods"]
else:
    print("Hinweis: bundled_mods/ enthält keine .jar - der DeadSky-Mod wird NICHT eingebaut "
          "(erst 'gradle build' in mod/ ausführen und die Jar dorthin kopieren).")

if Path("ms_client_id.txt").exists():
    cmd[-1:-1] = ["--add-data", f"ms_client_id.txt{sep}."]
else:
    print("Hinweis: ms_client_id.txt fehlt - Microsoft-Login braucht dann eine eigene Client-ID in den Einstellungen.")

subprocess.check_call(cmd)
print("\nFertig: siehe Ordner dist/")
