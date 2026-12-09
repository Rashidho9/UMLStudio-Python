# Windows-Pruefung UMLStudio 1.4.0

- 175 Tests bestanden, 1 uebersprungen, keine Fehler.
- Der uebersprungene Test betrifft den optionalen QtPdf-Hintergrundimport.
- Quellcode und Windows-EXE jeweils mit Kommunikations-, Timing- und Interaktionsuebersichtsbeispiel nativ gestartet: alle Rueckgabecodes 0.
- Start_UMLStudio.bat erfolgreich auf die neue Version umgestellt und ausgefuehrt.
- Vorherige EXE-Versionen bleiben unveraendert; neue EXE: dist/1.4.0/UMLStudio/UMLStudio.exe.
- Benutzereigene Projekte und laufende Fenster wurden nicht geschlossen oder ueberschrieben.

## Benutzung
Neues Diagramm -> Interaktionsuebersichtsdiagramm.
Beispiel: examples/13_interaction_overview.umls (mit verknuepften Detaildiagrammen).
PyCharm: run.py starten, Projektinterpreter python/python.exe.

## Grenzen
Timing nutzt eine lineare Zeitachse. Numerische Dauerschranken werden geprueft, freie Ausdruecke nicht berechnet; keine Echtzeitsimulation.
Ref- und Inline-Knoten verweisen auf Sequenz-, Kommunikations- oder Timingdiagramme desselben Projekts. Inline-Inhalte werden im Zieldiagramm bearbeitet. Keine Simulation oder vollstaendige Beweispruefung des Kontrollflusses.
Die gesamte manuelle Checkliste wurde nicht separat von einem Menschen abgenommen.
