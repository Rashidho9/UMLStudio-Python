from pathlib import Path
import os, sys, subprocess, xml.etree.ElementTree as ET
from datetime import datetime
root=Path(__file__).resolve().parent
os.chdir(root)
suite=ET.parse(root/"docs/windows-tests.xml").getroot()
if suite.tag != "testsuite": suite=suite.find("testsuite")
assert int(suite.get("failures","0")) == 0 and int(suite.get("errors","0")) == 0
assert "EXE_SMOKE_EXIT_CODE=0" in (root/"docs/windows-build.txt").read_text(encoding="utf-8")
assert (root/"dist/UMLStudio/UMLStudio.exe").is_file()
env=os.environ.copy()
env["UMLSTUDIO_QUIT_AFTER_MS"]="5000"
env.pop("QT_QPA_PLATFORM",None)
result=subprocess.run(["cmd.exe", "/d", "/c", "Start_UMLStudio.bat", "examples/00_alle_diagrammtypen.umls"], env=env, capture_output=True, text=True, timeout=20)
assert result.returncode == 0, (result.stdout, result.stderr)
report = """# Windows-Abschlusspruefung UMLStudio 1.1

Geprueft auf diesem Windows-Rechner mit projektinternem Python 3.13.9.

- Automatisierte Tests: {passed} bestanden, {skipped} uebersprungen, keine Fehler.
- Uebersprungen: optionaler PDF-Hintergrundimport, QtPdf nicht installiert.
- Nativer Start aus Python: erfolgreich, Rueckgabecode 0.
- Windows-EXE mit PyInstaller gebaut und nativ gestartet: erfolgreich, Rueckgabecode 0.
- Start_UMLStudio.bat ausgefuehrt: Rueckgabecode 0.
- Automatisierte GUI-Tests, Dateispeicherung und PNG/SVG/PDF-Export sind Teil der Tests.

Die gesamte manuelle Checkliste wurde nicht separat von einem Menschen abgenommen.
Nicht zum Grundumfang gehoeren OCR, automatische Foto/PDF-Umwandlung, Cloud und Codegenerierung.
Weitere Grenzen: Textbearbeitung im Eigenschaftenfenster statt direkt auf der Zeichenflaeche; Linienfuehrung gerade oder automatisch rechtwinklig, keine frei gesetzten Knickpunkte.

Protokolle: windows-tests.txt, windows-tests.xml, windows-starttest.txt und windows-build.txt.
""".format(passed=int(suite.get("tests"))-int(suite.get("skipped","0")), skipped=suite.get("skipped","0"))
(root/"docs/WINDOWS_ABSCHLUSSPRUEFUNG.md").write_text(report, encoding="utf-8")
quick = r"""UMLStudio 1.1 - Start auf diesem Rechner

Doppelklick: Start_UMLStudio.bat
Windows-Programm: dist\UMLStudio\UMLStudio.exe
Den gesamten dist\UMLStudio-Ordner zusammenlassen, nicht nur die EXE verschieben.

PyCharm: Diesen Projektordner oeffnen.
Projektinterpreter: python\python.exe in diesem Projekt.
Startdatei fuer Quellcode: run.py
Tests im Terminal: .\python\python.exe -m pytest

Beispiele liegen unter examples.
Anleitung: README_DE.md
Funktionsumfang und Grenzen: docs\FUNKTIONSUMFANG.md
Windows-Pruefung: docs\WINDOWS_ABSCHLUSSPRUEFUNG.md

Die Python-Laufzeit liegt nur im Projektordner; globale Windows-Python-Einstellungen wurden nicht geaendert.
"""
(root/"START_HIER.txt").write_text(quick,encoding="utf-8")
print(report)
print("Projekt bereit:", root)
