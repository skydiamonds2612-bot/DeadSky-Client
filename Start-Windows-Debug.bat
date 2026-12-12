@echo off
cd /d "%~dp0"
echo DeadSky Client Start (mit Fehleranzeige) ...
where py >nul 2>nul && (py -3 launcher.py & goto :end)
where python >nul 2>nul && (python launcher.py & goto :end)
echo Python wurde nicht gefunden. Bitte Start-Windows.bat benutzen oder Python von python.org installieren.
:end
echo.
echo Beendet. Falls oben ein Fehler steht, bitte den Text schicken.
pause
