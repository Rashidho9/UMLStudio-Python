@echo off
rem ================================================================
rem  Einmalige Einrichtung: virtuelle Umgebung .venv + PySide6
rem  (benoetigt Internetverbindung fuer pip)
rem ================================================================
setlocal EnableExtensions
cd /d "%~dp0"

rem --- Variante A: portables Python im Unterordner "python" (kein venv) ---
if exist "%~dp0python\python.exe" goto portable

set "PYEXE="
set "PYARGS="
where py >nul 2>nul
if not errorlevel 1 (
    set "PYEXE=py"
    set "PYARGS=-3"
)
if not defined PYEXE (
    where python >nul 2>nul
    if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE (
    echo FEHLER: Python nicht gefunden. Bitte Python 3.12+ von https://www.python.org installieren.
    pause
    exit /b 1
)
"%PYEXE%" %PYARGS% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo FEHLER: Python 3.11 oder neuer wird benoetigt.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Erstelle virtuelle Umgebung .venv ...
    "%PYEXE%" %PYARGS% -m venv .venv
    if errorlevel 1 (
        echo FEHLER: .venv konnte nicht erstellt werden.
        pause
        exit /b 1
    )
)
echo Installiere Abhaengigkeiten ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 (
    echo FEHLER: Installation fehlgeschlagen. Internetverbindung pruefen.
    pause
    exit /b 1
)
echo.
echo Fertig. Starten mit Start_UMLStudio.bat
echo Tests ausfuehren mit:  .venv\Scripts\python.exe -m pytest
pause
exit /b 0

:portable
set "PP=%~dp0python\python.exe"
echo Portables Python gefunden: %PP%
"%PP%" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo FEHLER: Das portable Python ist zu alt oder defekt.
    pause
    exit /b 1
)
"%PP%" -c "import sys; sys.exit(0 if any(p.endswith('site-packages') for p in sys.path) else 1)" >nul 2>nul
if errorlevel 1 (
    echo FEHLER: In python\python313._pth fehlt die Zeile "import site".
    pause
    exit /b 1
)
"%PP%" -m pip --version >nul 2>nul
if errorlevel 1 (
    echo FEHLER: pip fehlt im portablen Python.
    echo Einmalig get-pip.py von https://bootstrap.pypa.io/get-pip.py laden und
    echo   "%PP%" get-pip.py
    echo ausfuehren. Danach dieses Skript erneut starten.
    pause
    exit /b 1
)
echo Installiere Abhaengigkeiten in das portable Python ...
"%PP%" -m pip install -r requirements-dev.txt
if errorlevel 1 (
    echo FEHLER: Installation fehlgeschlagen. Internetverbindung pruefen.
    pause
    exit /b 1
)
echo.
echo Fertig. Starten mit Start_UMLStudio.bat
echo Tests ausfuehren mit:  python\python.exe -m pytest
pause
exit /b 0
