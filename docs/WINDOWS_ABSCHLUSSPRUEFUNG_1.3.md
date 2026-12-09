# Windows-Pruefung UMLStudio 1.3.0

- 142 Tests bestanden, 1 uebersprungen, keine Fehler.
- Der uebersprungene Test betrifft den optionalen QtPdf-Hintergrundimport.
- Quellcode und Windows-EXE jeweils mit Kommunikations- und Timingbeispiel nativ gestartet: alle Rueckgabecodes 0.
- Start_UMLStudio.bat erfolgreich auf die neue Version umgestellt und ausgefuehrt.
- Alte EXE bleibt unveraendert in dist/UMLStudio; neue EXE: dist/1.3.0/UMLStudio/UMLStudio.exe.
- Benutzereigene Projekte und laufende Fenster wurden nicht geschlossen oder ueberschrieben.

## Benutzung
Neues Diagramm -> Kommunikationsdiagramm oder Timingdiagramm.
Beispiele: examples/11_communication.umls und examples/12_timing.umls.
PyCharm: run.py starten, Projektinterpreter python/python.exe.

## Grenzen
Timing nutzt eine lineare Zeitachse. Numerische Dauerschranken werden geprueft, freie Ausdruecke nicht berechnet; keine Echtzeitsimulation.
Nachrichtennummern sind manuell bearbeitbar, keine automatische Umnummerierung oder Konvertierung zum Sequenzdiagramm.
Die gesamte manuelle Checkliste wurde nicht separat von einem Menschen abgenommen.
