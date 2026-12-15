@echo off
rem ================================================================
rem  UMLStudio starten (Windows)
rem  Reihenfolge:
rem   1. fertig gebaute EXE   dist\1.5.0\UMLStudio\UMLStudio.exe  (Build_EXE.bat)
rem   2. portables Python     python\python.exe              (neben dieser Datei)
rem   3. virtuelle Umgebung   .venv\Scripts\python.exe        (Setup_Windows.bat)
rem   4. installiertes Python "py -3" oder "python"
rem ================================================================
setlocal EnableExtensions
cd /d "%~dp0"

rem 1.5.0 (mit Netzplan, Uebungsmodus und Navigation) zuerst, sonst die alte 1.4.0
if exist "%~dp0dist\1.5.0\UMLStudio\UMLStudio.exe" (
    start "" "%~dp0dist\1.5.0\UMLStudio\UMLStudio.exe" %*
    exit /b 0
)

if exist "%~dp0dist\1.4.0\UMLStudio\UMLStudio.exe" (
    start "" "%~dp0dist\1.4.0\UMLStudio\UMLStudio.exe" %*
    exit /b 0
)

set "PYEXE="
set "PYARGS="
if exist "%~dp0python\python.exe" set "PYEXE=%~dp0python\python.exe"
if not defined PYEXE if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if not defined PYEXE (
    where py >nul 2>nul
    if not errorlevel 1 (
        set "PYEXE=py"
        set "PYARGS=-3"
    )
)
if not defined PYEXE (
    where python >nul 2>nul
    if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE goto nopython

"%PYEXE%" %PYARGS% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 goto oldpython

"%PYEXE%" %PYARGS% -c "import PySide6" >nul 2>nul
if errorlevel 1 goto nopyside

"%PYEXE%" %PYARGS% "%~dp0run.py" %*
if errorlevel 1 (
    echo.
    echo UMLStudio wurde mit einem Fehler beendet. Meldung siehe oben.
    pause
)
exit /b %errorlevel%

:nopython
echo FEHLER: Es wurde kein Python gefunden.
echo.
echo Moeglichkeiten:
echo  a) Python 3.12 oder neuer von https://www.python.org installieren
echo     (Haken bei "Add python.exe to PATH" setzen), danach Setup_Windows.bat ausfuehren.
echo  b) Ein portables Python in den Unterordner "python" legen.
echo  c) Eine fertige EXE mit Build_EXE.bat erstellen.
pause
exit /b 1

:oldpython
echo FEHLER: Das gefundene Python ist zu alt oder funktioniert nicht.
echo UMLStudio benoetigt Python 3.11 oder neuer (empfohlen: 3.12 oder 3.13).
echo Hinweis: Der Windows-Store-Platzhalter "python" ist kein echtes Python.
pause
exit /b 1

:nopyside
echo FEHLER: Die Bibliothek PySide6 ist nicht installiert.
echo Bitte einmal Setup_Windows.bat ausfuehren (Internet noetig) oder:
echo   "%PYEXE%" %PYARGS% -m pip install -r requirements.txt
pause
exit /b 1
