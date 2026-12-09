@echo off
rem ================================================================
rem  OPTIONAL: Windows-Programmpaket mit PyInstaller bauen.
rem  Ergebnis: dist\UMLStudio\UMLStudio.exe (Ordner-Modus wegen LGPL)
rem  Voraussetzung: Setup_Windows.bat wurde ausgefuehrt. Internet noetig.
rem  Nutzt python\python.exe (portabel), sonst .venv.
rem  HINWEIS: Dieses Skript wurde NICHT auf Windows getestet.
rem ================================================================
setlocal EnableExtensions
cd /d "%~dp0"
set "PYEXE="
if exist "%~dp0python\python.exe" set "PYEXE=%~dp0python\python.exe"
if not defined PYEXE if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if not defined PYEXE (
    echo Bitte zuerst Setup_Windows.bat ausfuehren.
    pause
    exit /b 1
)
"%PYEXE%" -m pip install -r requirements-build.txt
if errorlevel 1 goto fail
"%PYEXE%" -m PyInstaller --noconfirm --clean --windowed --onedir ^
    --name UMLStudio ^
    --add-data "examples;examples" ^
    --add-data "licenses;licenses" ^
    --add-data "THIRD_PARTY_NOTICES.md;." ^
    run.py
if errorlevel 1 goto fail
echo.
echo Fertig: dist\UMLStudio\UMLStudio.exe
pause
exit /b 0
:fail
echo FEHLER beim Bauen. Meldungen siehe oben.
pause
exit /b 1
