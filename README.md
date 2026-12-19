# UMLStudio (Python)

UMLStudio ist ein Desktop-Programm zum **Erstellen, Bearbeiten, Speichern und Exportieren von UML-Diagrammen**.
Es läuft vollständig **offline** und hat eine deutsche Oberfläche.

- Sprache: **Python** (3.11 oder neuer, empfohlen 3.12/3.13)
- Oberfläche: **PySide6** (Qt for Python)
- Version im Projekt: **1.5.0**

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
- **Netzplan** (Projektmanagement) als Registerkarte (Tab) im Hauptfenster – siehe Abschnitt „Netzplan“ unten
- **Netzplan üben** (Übungsmodus): selbst zeichnen, selbst rechnen, prüfen lassen – siehe unten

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

Mit dem portablen Python im Projektordner (siehe [README_DE.md](README_DE.md)): `.\python\python.exe run.py`.

> Die EXE **1.5.0** in `dist\1.5.0\UMLStudio\UMLStudio.exe` enthält den **Netzplan**, den Übungsmodus
> und die Navigation. `Start_UMLStudio.bat` startet diese EXE zuerst (portable ZIP: `dist\UMLStudio-1.5.0-portable.zip`).
Ein Projekt direkt öffnen: `run.py examples\01_class.umls`.

Hilfe im Programm: **F1**.

## Tests

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
```
Stand 09.12.2026 unter Windows (Python 3.13.9): **175 Tests bestanden, 1 übersprungen**.
Stand 15.12.2026, Branch `netzplan`, unter Windows (portables Python 3.13.9): **290 Tests bestanden, 1 übersprungen** (davon 30 für den Netzplan, 57 für den Übungsmodus und 28 für die Navigation).
Weitere Prüfberichte: [docs/TESTBERICHT.md](docs/TESTBERICHT.md).

## Beispiele

Im Ordner `examples/` liegt je Diagrammtyp ein Beispiel (`01_class.umls` … `13_interaction_overview.umls`)
und `00_alle_diagrammtypen.umls`, dazu `netzplan_beispiel.netz.json` (Netzplan-Beispiel).
Vorschaubilder: `docs/beispiele/*.png`.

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
    netzplan/               Netzplan (Projektmanagement)
    netzplan/navigation.py  Navigation für beide Netzplan-Fenster
  tests/                    automatische Tests (pytest)
  examples/                 Beispielprojekte
  docs/                     Technik, Funktionsumfang, Testbericht, Bilder
  licenses/                 Lizenztexte der Drittanbieter (LGPL/GPL)
```

## Netzplan (Projektmanagement)

**Registerkarten (Tabs, Stand 19**.12.2026): Netzplan (**Diagramm → Netzplan**, Strg+Umschalt+P) und Übungsmodus (**Diagramm → Netzplan üben**, Strg+Umschalt+U) öffnen sich nicht mehr in separaten Fenstern, sondern als schließbare **Tabs im selben Hauptfenster** neben dem festen Tab **„UML“**. Ist ein Tab schon offen, wird nur dorthin gewechselt. Auf einem Netzplan- oder Übungs-Tab werden die UML-Seitenleisten automatisch ausgeblendet und beim Wechsel zurück zu „UML“ wieder gezeigt. Tastenkürzel (z. B. Strg+S, Strg+O, Strg+W) wirken nur im gerade aktiven Tab. Speicherschutz: Ungespeicherte Änderungen zeigen ein * im Tab-Titel; beim Schließen des Tabs oder des Hauptfensters kommt eine Nachfrage. Tests: tests/test_netzplan_tabs.py (6 Tests). Hinweis: Die EXE 1.5.0 enthält die Tabs noch nicht – zum Testen run.py starten. (Mit KI-Assistent erstellt.)

Menü **Diagramm → Netzplan (Projektmanagement) …** (Strg+Umschalt+P) öffnet ein eigenes Fenster
für einen **Vorgangsknoten-Netzplan** (englisch: *activity-on-node network diagram*, wie im
Modul Projektmanagement).

**Start mit dem Netzplan:** Die EXE **1.5.0** enthält den Netzplan, den Übungsmodus und die Navigation:
`dist\1.5.0\UMLStudio\UMLStudio.exe`. `Start_UMLStudio.bat` startet diese EXE zuerst; die alte
`dist\1.4.0\UMLStudio\UMLStudio.exe` (ohne Netzplan) wird nur noch gestartet, wenn 1.5.0 fehlt.
Aus dem Quellcode starten, z. B. in der Eingabeaufforderung im Projektordner:

```bat
.\python\python.exe run.py
```

(oder in PyCharm `run.py` starten).

**Bedienung:**

* Links in der Tabelle die Vorgänge eintragen und korrigieren: **Nr, Name, Dauer, Vorgänger**
  (Vorgänger mit Komma getrennt, z. B. „E, H, 6a“). Jede Änderung wird sofort neu berechnet
  und gezeichnet. Mit „Vorgang hinzufügen“ und „Vorgang löschen“ ergänzt oder entfernt man
  Vorgänge. Wird eine Nr umbenannt, werden die Verweise darauf angepasst; beim Löschen werden
  Verweise auf den gelöschten Vorgang entfernt.
* Fehler (unbekannter Vorgänger, Kreis/Zyklus, negative Dauer, doppelte Nr, Vorgang als eigener
  Vorgänger, keine Zahl) erscheinen rot und auf Deutsch unter der Tabelle.
* **Speichern/Öffnen** als eigene Datei `.netz.json` (Datei → Speichern / Speichern unter … / Öffnen …).
* **Export** als PNG, SVG und PDF (Datei → Exportieren).

**Berechnung:**

* Vorwärtsrechnung: FAZ (frühester Anfang) = größter FEZ aller Vorgänger (ohne Vorgänger: 0),
  FEZ (frühestes Ende) = FAZ + Dauer
* Rückwärtsrechnung: SEZ (spätestes Ende) = kleinster SAZ aller Nachfolger (ohne Nachfolger:
  Projektende), SAZ (spätester Anfang) = SEZ − Dauer
* Gesamtpuffer GP = SAZ − FAZ
* Freier Puffer FP = kleinster FAZ aller Nachfolger − FEZ (ohne Nachfolger: Projektende − FEZ)
* **Kritischer Pfad** = alle Vorgänge mit GP = 0; er wird rot gezeichnet, alles andere dunkelblau.
  Unter der Zeichnung steht eine Legende mit kritischem Pfad und **Projektdauer**.

**Darstellung:** Jeder Knoten hat die 7 Felder wie im Schulbuch: oben links FAZ, oben rechts FEZ;
Kopfzeile Nr | Vorgangsname; Mitte Dauer | GP | FP; unten links SAZ, unten rechts SEZ.
Pfeile führen vom Vorgänger zum Nachfolger. Die Knoten werden automatisch in Spalten angeordnet
(nach der Länge des längsten Weges vom Start) und lassen sich mit der Maus verschieben;
„Automatisch anordnen“ setzt die Positionen zurück. Strg+Mausrad zoomt, F1 zeigt eine kurze Erklärung.

**Beispiel:** Datei → „Beispiel laden (Unterricht, 33 Tage)“ oder
`examples/netzplan_beispiel.netz.json` (Projektdauer 33, kritischer Pfad A → B → C → D → G → H → I).

**Tests:** `tests/test_netzplan.py` (30 Tests, Stand 15.12.2026 alle bestanden).
Code: `umlstudio/netzplan/` (`model.py` ohne Qt, `scene.py`, `window.py`).

**Bekannte Grenzen:**

* Kein Rückgängig/Wiederholen (Undo/Redo) im Netzplan-Fenster.
* Ein Netzplan wird als eigene `.netz.json`-Datei gespeichert, nicht in der `.umls`-Projektdatei.
* Die Pfeile sind gerade Linien; sie können Zahlen neben den Knoten berühren.
* Das Fenster wurde nur automatisch (ohne sichtbares Fenster, „offscreen“) getestet,
  noch nicht von Hand mit der Maus durchgeklickt.

Hinweis: Die Netzplan-Funktion (Code, Tests und dieser Abschnitt) wurde von einem
KI-Assistenten geschrieben.

## Netzplan üben (Übungsmodus)

Im Übungsmodus rechnet das Programm **nichts vor**. Man zeichnet und rechnet alles selbst und lässt
es danach prüfen – zum Lernen für die Klausur. Der Tabellen-Modus (Abschnitt „Netzplan“) bleibt
unverändert.

**Öffnen:** Hauptfenster → Menü **Diagramm → Netzplan üben (Übungsmodus) …** (Strg+Umschalt+U),
oder im Netzplan-Fenster **Datei → Übungsmodus: selbst zeichnen und rechnen …** (Strg+Umschalt+U,
übernimmt die Aufgabe aus der Tabelle). Start aus dem Quellcode (`.\python\python.exe run.py`), die
alte EXE enthält den Übungsmodus nicht.

**So geht es:**

1. **Aufgabe:** Links steht nur die Aufgabenliste (Nr, Name, Dauer, Vorgänger) wie in der Klausur.
   Datei → **Beispiel-Aufgabe (Unterricht, 33 Tage)**, **Zufallsaufgabe** (Strg+R: 6–10 Vorgänge,
   ein Start, ein Ende, mindestens eine Verzweigung, Dauer 1–10, garantiert ohne Kreis) oder
   **Neue leere Aufgabe** und selbst eintippen („Zeile hinzufügen“).
2. **Selbst zeichnen:** Die Zeichenfläche ist leer. Knoten setzen mit „Knoten setzen“ (markierter
   oder nächster Vorgang), **Doppelklick** auf eine freie Stelle oder **Rechtsklick → „Knoten hier
   setzen“**. Knoten mit der Maus verschieben. **Pfeile** am blauen Punkt rechts am Knoten ziehen
   und auf dem Nachfolger loslassen (oder Rechtsklick → „Pfeil zu …“). Löschen: anklicken und
   **Entf** oder Rechtsklick.
3. **Selbst rechnen:** Jeder Knoten zeigt Nr, Name und Dauer und hat leere Felder: FAZ, FEZ (oben),
   GP, FP (Mitte), SAZ, SEZ (unten). „krit.“ anhaken, wenn der Vorgang auf dem kritischen Pfad liegt.
4. **Prüfen** (F5): grün = richtig, rot = falsch, grau = leer, gelb = Lösung angezeigt.
   Beim **1. Fehlversuch** eines Feldes gibt es nur einen **Hinweis** zur Rechenregel (z. B.
   „FEZ = FAZ + Dauer“, bei FAZ mit den Vorgängern, bei SEZ/FP mit den Nachfolgern). Beim
   **2. Fehlversuch** (ein anderer falscher Wert) wird die **richtige Lösung** eingetragen.
   Mehrmals „Prüfen“ mit demselben Fehler zählt nur einmal. Fehlende, zu viele (rot gestrichelt)
   und richtige (grün) Pfeile werden gemeldet, ebenso falsche „krit.“-Markierungen (erst, wenn
   im Knoten GP eingetragen oder „krit.“ angehakt ist). Oben steht eine Zusammenfassung, z. B.
   „Felder: 40 von 60 richtig · Pfeile: 9 von 11 richtig · …“.
5. **Lösung anzeigen …** (mit Rückfrage) zeichnet alles und trägt alle Werte ein;
   **Eingaben löschen …** setzt die Werte zurück, die Zeichnung bleibt.
6. **Speichern/Öffnen** als eigene Datei `.netzuebung.json` (mit Eingaben, Fehlversuchen,
   Prüfergebnissen und Positionen), **Export** als PNG, SVG und PDF.

**Tests:** `tests/test_netzplan_uebung.py` (57 Tests, Stand 15.12.2026 alle bestanden).
Code: `umlstudio/netzplan/uebung.py` (Prüflogik ohne Qt, nutzt die Berechnung aus `model.py`) und
`umlstudio/netzplan/uebung_window.py` (Fenster).

**Bekannte Grenzen:** kein Rückgängig/Wiederholen; Pfeile sind gerade Linien; das Fenster wurde nur
automatisch (offscreen) getestet, Mausbedienung (Ziehen von Pfeilen, Doppelklick, Rechtsklick-Menüs)
wurde noch nicht von Hand ausprobiert.

Hinweis: Der Übungsmodus (Code, Tests und dieser Abschnitt) wurde von einem KI-Assistenten geschrieben.

## Netzplan: Ansicht und Navigation

Beide Netzplan-Fenster (Tabelle und Übungsmodus) haben dieselbe Navigation. Oben gibt es eine
Leiste mit den Knöpfen, alles steht auch im Menü **Ansicht**.

| Was | Wie |
|---|---|
| Alles anzeigen | Taste **F**, Knopf „Alles anzeigen“ oder Strg+Umschalt+F |
| Vergrößern / verkleinern | Knöpfe **+** / **−**, Strg+Plus / Strg+Minus, **Strg+Mausrad** (zoomt an der Mausposition); Grenzen 10 % bis 400 % |
| Zoom-Anzeige | neben den Knöpfen, z. B. „100 %“ |
| Originalgröße | Knopf „100 %“ oder Strg+0 |
| Verschieben | **Leertaste gedrückt halten + ziehen**, **mittlere Maustaste** ziehen oder mit der **linken Maustaste auf einer freien Stelle** ziehen |
| Scrollen | Mausrad = hoch/runter, Umschalt+Mausrad = links/rechts |
| Anfang / Ende der Zeichnung | **Pos1** / **Ende** oder Knöpfe „Anfang“ / „Ende“ |
| Übersichtskarte | kleine Karte unten rechts mit rotem Rahmen für den sichtbaren Bereich; Klick oder Ziehen springt dorthin; Knopf „Übersicht“ blendet sie ein/aus |
| Tabelle bzw. Aufgabenliste aus-/einblenden | Taste **F9**, Knopf „Tabelle ausblenden“ / „Aufgabenliste ausblenden“ oder Menü Ansicht; die Zeichnung bekommt dann die ganze Breite |

Knoten ziehen, Pfeile zeichnen (blauer Punkt im Übungsmodus) und Tippen in die Felder funktionieren
weiter wie vorher. Die Tasten F, Pos1 und Ende wirken nicht, während man in ein Feld oder eine
Tabellenzelle tippt. Ob die Tabelle ausgeblendet ist, merkt sich das Fenster nur, solange es offen ist.

Code: `umlstudio/netzplan/navigation.py` (gemeinsame Ansicht, Übersichtskarte, Leiste).
Tests: `tests/test_netzplan_navigation.py` (28 Tests, Stand 15.12.2026 alle bestanden).

**Bekannte Grenzen:** Die Übersichtskarte liegt über der Zeichenfläche und kann einen Knoten
verdecken (dann ausblenden). Die Gummiband-Auswahl auf freier Fläche im Tabellen-Modus gibt es
nicht mehr, weil Ziehen dort jetzt verschiebt. Die Bedienung wurde nur automatisch (offscreen)
getestet, noch nicht von Hand mit der Maus.

Hinweis: Die Navigation (Code, Tests und dieser Abschnitt) wurde von einem KI-Assistenten geschrieben.

## Lizenz

Drittanbieter (PySide6/Qt): siehe [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) und `licenses/`.
Für den Projektcode selbst liegt keine eigene Lizenzdatei bei.

## Entstehung

Rashid Hosseini hat das Projekt begonnen. Ein Teil des Codes ist mit KI-Unterstützung entstanden.
Die README für GitHub wurde mit KI-Unterstützung erstellt.
Die Netzplan-Funktion (umlstudio/netzplan/) wurde von einem KI-Assistenten geschrieben.
Der Netzplan-Übungsmodus (uebung.py, uebung_window.py) wurde ebenfalls von einem KI-Assistenten geschrieben.
Die Navigation der Netzplan-Fenster (navigation.py) wurde ebenfalls von einem KI-Assistenten geschrieben.
