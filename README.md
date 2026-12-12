# DeadSky Client (v2)

Minecraft-Java-Launcher im modernen Look (Lunar/NoRisk-Stil) mit Mod-Manager (Modrinth + CurseForge),
eigenem Fabric-Client-Mod (Ingame-Menü, Rainbow-Features) und Freundesliste mit Fake-LAN.

## Download (eine Datei)
Im Repo unter **Releases** liegt nach jedem Build `DeadSky-Client.exe`. Nur diese eine Datei herunterladen und starten:
1. Beim ersten Start wählst du den Speicherort (C:, D:, E: ...) und ob eine Desktop-Verknüpfung entstehen soll.
2. Der Launcher legt dort den Ordner `DeadSky` an und kopiert sich selbst hinein. Dort liegt alles: Minecraft, Java, Mods, Einstellungen.
3. Fehlende Windows-Komponenten (WebView2) und Minecraft samt Java, Fabric und DeadSky-Mod werden automatisch installiert, mit Fortschrittsanzeige.
Danach kannst du die heruntergeladene `.exe` löschen und über die Verknüpfung oder die `.exe` im `DeadSky`-Ordner starten.

## Schnellstart (Skript)
1. Zip entpacken.
2. Windows: `Start-Windows.bat` doppelklicken (installiert Python beim ersten Mal selbst, danach nochmal doppelklicken).
   Mac/Linux: `Start-Mac-Linux.command` ausführen. Oder direkt: `python launcher.py` (Python 3.9+, **kein tkinter nötig**).
3. Die fertige `DeadSky-Client.exe` ist ein einzelnes, eigenständiges Programm mit eigenem Fenster (kein Browser, kein Fallback; bei einem Problem zeigt sie eine Fehlermeldung). Beim Skript-Start (`python launcher.py`) öffnet der Launcher ein eigenes App-Fenster (pywebview/WebView2, richtet die `.bat` beim ersten Start selbst ein). Fehlt das, wird Edge/Chrome/Brave im App-Modus oder der Standardbrowser genutzt. Die fertige `.exe` aus dem GitHub-Build hat das Fenster schon eingebaut.

## Für Spieler
- **Home**: Version wählen, **SPIELEN**. Beim ersten Start lädt der Launcher Minecraft, Java und Fabric (+ Fabric API) selbst.
- **Mods**: Tabs Modrinth / CurseForge / Installiert. Abhängigkeiten werden mitinstalliert.
- **Freunde**, **Konsole**, **Einstellungen** (RAM, Java, Name, Hub, CurseForge-Key).

Beim ersten Start fragt der Launcher, auf welchem Laufwerk/Ordner alles gespeichert wird (C:, D:, E: ...). Die Wahl merkt er sich in `%APPDATA%\DeadSky-Ort.txt`; mit `--setup` (z. B. `DeadSky-Client.exe --setup`) kann man den Ort neu wählen (vorhandene Daten werden nicht verschoben).
Standard-Ort ohne Auswahl: `%APPDATA%\.deadsky` (Windows), `~/Library/Application Support/deadsky` (macOS), `~/.deadsky` (Linux).

### Im Spiel (DeadSky-Mod, Fabric 1.20 bis 1.21.4)
Jar-Dateien werden für 1.20.1, 1.20.4, 1.20.6, 1.21.1, 1.21.3 und 1.21.4 gebaut und decken jeweils die Nachbarversionen mit ab (1.20-1.21.4 komplett; Zuordnung: `MOD_COVERS` in `launcher.py`). 1.21.5 und neuer sind noch nicht portiert.
- **Rechts-Shift** öffnet das DeadSky-Menü (Kategorien HUD / Info / Bauen / Render / Bewegung, mit Seitenwechsel unten):
  FPS, Koordinaten, CPS, Ping, Tasten-Anzeige, **Rüstungs-HUD** (mit Haltbarkeit), **Item-HUD** (Totems, Pfeile, Item in der Hand),
  **Info-Anzeigen** (Uhrzeit, Sitzung, RAM, Speed, Server, Weltzeit, Lichtstufe, Block-Info, Todespunkt, Rüstungs-Warnung),
  **Fast Place**, **Fast Break** (nur Kreativ), Auto-Sprint, Zoom (C), Fullbright, Kein View-Bobbing, Kein Schaden-Wackeln,
  HUD-Hintergrund, **Rainbow HUD-Text**,
  **Rainbow Block Outline**, **Rainbow GUI**, **Rainbow Playernames**.
- **HUD-Editor** (Knopf im DeadSky-Menü): alle HUD-Elemente (FPS, Tasten, Rüstung, Items ...) mit der Maus verschieben, Rechtsklick setzt zurück.
- Fast Place und Fast Break sind standardmäßig aus; viele Server verbieten solche Funktionen.
- Im Hauptmenü und Pausemenü oben rechts: **DeadSky Freunde** und **DeadSky Menü**.

### Freunde & Fake-LAN
Ein kleiner Relay-Server („Hub“) verbindet alle Spieler. Der Launcher hält die Verbindung, ein Freund tritt über
einen lokalen Port bei, der im Multiplayer-Menü als LAN-Welt erscheint.
1. Einer hostet den Hub auf einem öffentlich erreichbaren Rechner/VPS: `python hub_server.py`
   (Port 25800; optional `--key GEHEIMNIS` als Registrierungsschlüssel, `--tls-cert/--tls-key` für Verschlüsselung).
2. Alle tragen im Launcher unter **Freunde** die Hub-Adresse ein (`host:25800`, mit TLS `tls://host:25800`).
3. Freundescodes tauschen, Freund hinzufügen. Im Spiel Welt öffnen → **DeadSky Freunde → Einladen**.
   Der Freund klickt **Beitreten** und findet die Welt im Multiplayer-Menü.

Hinweis: Das ist ein Relay, kein echtes VPN. Ohne TLS laufen die Daten unverschlüsselt über den Hub.
Spieler mit Offline-Konto können nur beitreten, wenn in den Einstellungen „Offline-Konten in meine Welt lassen“ nicht auf „Aus“ steht (Standard: automatisch bei Offline-Konto)
(schwächt die Anmeldeprüfung der gehosteten Welt).

### Microsoft-Login (Online-Modus)
Beim allerersten Start (wenn eine App-Kennung eingebaut ist) fragt der Launcher sofort nach der Microsoft-Anmeldung; mit „Später / Offline spielen“ überspringt man das.
Spieler müssen nichts eintragen: Im Launcher unter Einstellungen auf **Microsoft** umstellen, es erscheint ein
Fenster mit einem Code und einem Knopf zur Microsoft-Anmeldeseite. Danach merkt sich der Launcher das Konto.
Damit das ohne Eingabe funktioniert, muss **einmal vom Entwickler** eine Azure-App registriert und ihre
*Application (client) ID* in die Datei `ms_client_id.txt` (neben `launcher.py`, im Repo) eingetragen werden:
1. https://portal.azure.com → App registrations → New registration (Kontotyp: auch persönliche Microsoft-Konten).
2. Authentication → Advanced settings → *Allow public client flows* = Yes.
3. Die *Application (client) ID* kopieren und in `ms_client_id.txt` einfügen (Kommentarzeilen mit `#` bleiben stehen).
4. Die App muss außerdem von Mojang freigeschaltet werden (Formular: https://aka.ms/AppRegInfo), sonst meldet die Anmeldung „Invalid app registration“.
Ohne `ms_client_id.txt` kann jeder Spieler seine eigene ID in den Einstellungen eintragen.

### CurseForge
Kostenloser API-Key von https://console.curseforge.com/, einmal in den Einstellungen eintragen.
Modrinth braucht keinen Key.

## Entwickler
- Mod bauen: am einfachsten über den GitHub-Workflow (baut je eine Jar pro Minecraft-Version, siehe Matrix in `build.yml`). Versionsabhängiger Code liegt in `mod/compat/`.
- Neue Version: Eintrag in der Matrix von `build.yml` ergänzen und ggf. passende `compat`-Ordner wählen oder anlegen.
- Programmdatei: `pip install pyinstaller certifi`, `python build.py`.
- Alle drei Systeme + Mod automatisch: `.github/workflows/build.yml` (Tag `v*` oder „Run workflow“).


## Replay
Im Launcher unter **Replay** installierst du ReplayMod (oder Flashback) mit einem Klick und siehst deine Aufnahmen. Im Spiel: Rechts-Shift → **Replay**. Beim Spielstart zeigt DeadSky einen eigenen Ladebalken, im Hauptmenü steht „DeadSky Client“ über dem Logo.
