# UMLStudio (Python)

UMLStudio ist ein Desktop-Programm zum **Erstellen, Bearbeiten, Speichern und Exportieren von UML-Diagrammen**.
Es läuft vollständig **offline** und hat eine deutsche Oberfläche.

- Sprache: **Python** (3.11 oder neuer, empfohlen 3.12/3.13)
- Oberfläche: **PySide6** (Qt for Python)
- Version im Projekt: **1.4.0**

![Hauptfenster](docs/screenshot_hauptfenster.png)

> Es gibt auch eine **Java-Version** von UMLStudio (Java 21, JavaFX):
> <https://github.com/Rashidho9/UMLStudio>

## Was kann das Programm?

- **13 Diagrammtypen:** Klassen-, Objekt-, Paket-, Kompositionsstruktur-, Komponenten-, Verteilungs-,
  Anwendungsfall-, Sequenz-, Aktivitäts-, Zustands-, Kommunikations-, Timing- und
  Interaktionsübersichtsdiagramm
- **Mehrere Diagramme in einem Projekt**, gespeichert als `.umls` (JSON-Format)
- Elemente mit **UML-typischer Darstellung** und Verbindungen mit richtiger Notation
  (Vererbung, Realisierung, Aggregation, Komposition, Abhängigkeit, «include»/«extend», Nachrichten …)
- **Bearbeiten:** Einfügen, Verschieben, Größe ändern, Mehrfachauswahl, Kopieren/Einfügen,
  Ausrichten, **Rückgängig/Wiederholen**
- **Ansicht:** Zoom, Einpassen, Raster
- **Export** als PNG, SVG und PDF
- **Modell prüfen** (z. B. zyklische Vererbung, fehlende Guards)
- **Hintergrundbild zum Nachzeichnen** (PDF-Seiten nur mit dem optionalen Zusatzpaket)
- **Automatische Sicherung** und Wiederherstellung nach einem Absturz

Ausführlich: [README_DE.md](README_DE.md) (ausführliche Anleitung) und
[docs/FUNKTIONSUMFANG.md](docs/FUNKTIONSUMFANG.md) (Funktionsumfang und Grenzen).

## Installation (Windows)

1. **Python installieren** (3.12 oder 3.13) von <https://www.python.org/downloads/>.
   Beim Installieren den Haken **„Add python.exe to PATH“** setzen.
2. Dieses Repository holen:
   ```bat
   git clone https://github.com/Rashidho9/UMLStudio-Python.git
   cd UMLStudio-Python
   ```
3. Virtuelle Umgebung anlegen und Abhängigkeiten installieren (Internet nötig):
   ```bat
   py -3 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   Oder doppelt auf **`Setup_Windows.bat`** klicken.

**Abhängigkeit:** nur `PySide6-Essentials` (siehe `requirements.txt`).
Optional: `requirements-dev.txt` (pytest für die Tests), `requirements-pdf.txt` (PDF als Hintergrundbild),
`requirements-build.txt` (PyInstaller für eine EXE).

Hinweis: Im ursprünglichen Projektordner liegt zusätzlich ein eingebettetes Python im Unterordner `python\`.
Dieser Ordner (ca. 270 MB) und die gebauten EXE-Dateien in `dist\` sind **nicht** in diesem Repository.

## Start

```bat
.venv\Scripts\python.exe run.py
```
oder doppelt auf **`Start_UMLStudio.bat`** klicken.
Ein Projekt direkt öffnen: `run.py examples\01_class.umls`.

Hilfe im Programm: **F1**.

## Tests

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
```
Stand 09.12.2026 unter Windows (Python 3.13.9): **175 Tests bestanden, 1 übersprungen**.
Weitere Prüfberichte: [docs/TESTBERICHT.md](docs/TESTBERICHT.md).

## Beispiele

Im Ordner `examples/` liegt je Diagrammtyp ein Beispiel (`01_class.umls` … `13_interaction_overview.umls`)
und `00_alle_diagrammtypen.umls`. Vorschaubilder: `docs/beispiele/*.png`.

## Projektstruktur

```
UMLStudio-Python/
  run.py                    Startpunkt
  Start_UMLStudio.bat       Start unter Windows
  Setup_Windows.bat         Einrichtung (.venv + PySide6)
  Build_EXE.bat             optional: EXE bauen (unter Windows nicht getestet)
  requirements*.txt         Abhängigkeiten
  pyproject.toml            Paketbeschreibung
  CHANGELOG.md              Änderungen je Version
  README_DE.md              ausführliche Anleitung
  umlstudio/
    model/                  Datenmodell, Katalog der Diagrammtypen, Prüfregeln (ohne Qt)
    persistence/            Speichern/Laden (JSON), automatische Sicherung
    scene/                  Zeichnen der UML-Elemente, Zeichenfläche, Ansicht
    commands.py             Undo/Redo-Befehle
    controller.py           alle Bearbeitungsaktionen
    export.py               PNG/SVG/PDF
    ui/                     Hauptfenster, Palette, Eigenschaften, Dialoge
  tests/                    automatische Tests (pytest)
  examples/                 Beispielprojekte
  docs/                     Technik, Funktionsumfang, Testbericht, Bilder
  licenses/                 Lizenztexte der Drittanbieter (LGPL/GPL)
```

## Netzplan (Projektmanagement)

Menü **Diagramm → Netzplan (Projektmanagement) …** (Strg+Umschalt+P) öffnet ein eigenes Fenster
für einen **Vorgangsknoten-Netzplan** (wie im Modul Projektmanagement):

* Links in der Tabelle Vorgänge eintragen und korrigieren: **Nr, Name, Dauer, Vorgänger**
  (mit Komma getrennt). Jede Änderung wird sofort neu berechnet.
* Berechnet werden FAZ, FEZ, SAZ, SEZ, Gesamtpuffer (GP), freier Puffer (FP), die
  **Projektdauer** und der **kritische Pfad** (rot). Fehler wie unbekannter Vorgänger, Kreis
  (Zyklus) oder negative Dauer werden rot und auf Deutsch angezeigt.
* Knoten: oben FAZ | FEZ, Kopfzeile Nr | Name, Mitte Dauer | GP | FP, unten SAZ | SEZ.
  Automatisch nach Spalten angeordnet, mit der Maus verschiebbar („Automatisch anordnen“ setzt
  zurück).
* Speichern als eigene Datei **.netz.json**, Export als **PNG, SVG, PDF**.
* Beispiel: **Datei → Beispiel laden** oder examples/netzplan_beispiel.netz.json
  (Projektdauer 33, kritischer Pfad A → B → C → D → G → H → I).
* Code: umlstudio/netzplan/ (model.py ohne Qt, scene.py, window.py), Tests: tests/test_netzplan.py.

Hinweis: Die Netzplan-Funktion (Code, Tests und dieser Abschnitt) wurde von einem
KI-Assistenten geschrieben. Ein Netzplan ist kein UML-Diagramm und wird darum nicht in der
.umls-Projektdatei gespeichert; Rückgängig/Wiederholen gibt es im Netzplan-Fenster noch nicht.

## Lizenz

Drittanbieter (PySide6/Qt): siehe [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) und `licenses/`.
Für den Projektcode selbst liegt keine eigene Lizenzdatei bei.

## Entstehung

Rashid Hosseini hat das Projekt begonnen. Ein Teil des Codes ist mit KI-Unterstützung entstanden.
Die README für GitHub wurde mit KI-Unterstützung erstellt.
Die Netzplan-Funktion (umlstudio/netzplan/) wurde von einem KI-Assistenten geschrieben.
