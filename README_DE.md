# UMLStudio

UMLStudio ist ein Desktopprogramm zum **Erstellen, Bearbeiten, Speichern und Exportieren
von UML-Diagrammen**. Es arbeitet vollständig **offline**. Sprache: Python 3, Oberfläche:
PySide6 (Qt). Die Oberfläche ist deutsch.

![Hauptfenster](docs/screenshot_hauptfenster.png)

Kommunikations- und Timingdiagramm (Fenster offscreen unter Linux aufgenommen):
[docs/screenshot_kommunikation.png](docs/screenshot_kommunikation.png),
[docs/screenshot_timing.png](docs/screenshot_timing.png),
[docs/screenshot_interaktionsuebersicht.png](docs/screenshot_interaktionsuebersicht.png)

## 1. Was kann das Programm?

* **13 Diagrammtypen:** Klassen-, Objekt-, Paket-, Kompositionsstruktur-, Komponenten-,
  Verteilungs-, Anwendungsfall-, Sequenz-, Aktivitäts-, Zustands-, **Kommunikations-**,
  **Timing-** (neu in 1.3.0) und **Interaktionsübersichtsdiagramm** (neu in 1.4.0).
* **Interaktionsübersichtsdiagramm:** Kontrollfluss wie im Aktivitätsdiagramm (Start-/Endknoten,
  Ablaufende, Verzweigung/Zusammenführung, Gabelung/Vereinigung waagerecht oder senkrecht,
  `[Guard]` am Kontrollfluss, Schleifen über Rücksprung) im äußeren Rahmen `sd Name`; statt
  Aktionen **Interaktionsreferenzen** (`ref` + Name eines Diagramms) und **Inline-Interaktionen**,
  die den **echten Inhalt** eines Sequenz-, Kommunikations- oder Timingdiagramms des Projekts
  verkleinert zeigen. Verknüpft wird über die stabile Diagramm-ID (Umbenennen ändert die
  Beschriftung mit); gelöschte Ziele werden als „fehlt“ gemeldet.
* **Kommunikationsdiagramm:** Objekte/Rollen (`objekt : Klasse` unterstrichen, anonym
  `: Klasse`, Multiobjekt gestapelt), Links ohne Pfeilspitzen, beliebig viele nummerierte
  Nachrichten je Link (z. B. `1`, `1.2.1`, `1a`/`1b`, `1.2* [i := 1..N]`, `[Wächter]`), jede mit
  eigener Richtung und synchron (gefüllte Spitze) / asynchron (offene Spitze), als kleine Pfeile
  parallel zum Link. Bearbeitung im Eigenschaftsbereich unter **„Nachrichten an diesem Link“**.
* **Timingdiagramm:** gemeinsame lineare Zeitachse im **Timing-Rahmen** (Einheit, Achsenmarken,
  relative Zeitmarken wie `t1 = 100`), **Zustands-Lebenslinien** (Zustände links, Verlauf als
  Stufenlinie, senkrechte oder schräge Wechsel) und **Wertverlauf-Lebenslinien** (zwei Linien,
  die sich bei Wertwechseln kreuzen, Wert im Abschnitt). Wechsel in der Tabelle
  **„Verlauf (Wechsel)“** (Zeit | Zustand/Wert | Ereignis). **Zeitnachricht** von Sendezeit zu
  Empfangszeit (schräg = Latenz), **Dauerschranke** `{d ≤ 2 s}` mit Mindest-/Höchstdauer (rot,
  wenn verletzt) und **Zeitpunktschranke** `{t = …}`.
* **Ein Projekt = mehrere Diagramme** in einer Datei (`.umls`, JSON-Format).
* Elemente mit **UML-typischer Darstellung**: Klassen mit Abteilungen, Sichtbarkeit,
  `{static}` (unterstrichen) und `{abstract}` (kursiv); Pakete mit Reiter; Komponenten mit
  Symbol; Ports, Ball/Socket-Schnittstellen; 3D-Knoten; Akteure; Lebenslinien mit
  gestrichelter Linie, Aktivierungsbalken, kombinierte Fragmente (alt/opt/loop …);
  senkrechte und waagerechte Swimlanes, **Pins** an Aktionen; Start-/End-/Ablaufende-Knoten,
  Verzweigung, Gabelung; Zustände mit entry/do/exit, zusammengesetzte Zustände mit
  **orthogonalen Regionen**, Historie, Auswahl; **Kollaboration** (gestrichelte Ellipse);
  **Assoziationsklasse**.
* **Verbindungen** mit richtiger Notation: Vererbung (Dreieck), Realisierung (gestrichelt +
  Dreieck), Aggregation (leere Raute), Komposition (gefüllte Raute), Abhängigkeit
  (gestrichelt + offener Pfeil), «include»/«extend», synchrone/asynchrone Nachricht,
  Antwort, Erzeugung, Kontroll-/Objektfluss mit [Guard], Transition `Ereignis [Guard] / Effekt`,
  Multiplizitäten und Rollen an beiden Enden; Aggregation/Komposition auch zwischen Objekten;
  «deploy» (Artefakt → Knoten) und «manifest» (Artefakt → Komponente).
* Bearbeiten: Einfügen, Verschieben (Maus/Pfeiltasten), Größe ändern, Mehrfachauswahl
  (Gummiband, Strg+Klick), Kopieren/Ausschneiden/Einfügen, Duplizieren, Löschen,
  Ausrichten, Verteilen, gleiche Größe, Vorder-/Hintergrund, **Rückgängig/Wiederholen für
  alle Änderungen**.
* Container: Elemente in Pakete, Komponenten, Knoten, Systemgrenzen, Swimlanes,
  Fragmente, zusammengesetzte Zustände usw. ziehen – sie bewegen sich mit. Ports rasten am
  Rand ein, Pins am Rand von Aktionen, Aktivierungsbalken auf der Lebenslinie.
* Ansicht: Zoom, Einpassen, Verschieben mit mittlerer Maustaste, Raster, Am Raster ausrichten.
* **Export als PNG, SVG und PDF.**
* **Modell prüfen** (z. B. zyklische Vererbung, fehlende Guards, Kanten vom Endknoten).
* **Hintergrundbild zum Nachzeichnen** (z. B. Foto/Scan aus dem Unterricht), halbtransparent;
  PDF-Seiten nur mit Zusatzpaket (siehe unten).
* Sicherheit: Atomares Speichern, Nachfrage bei ungespeicherten Änderungen,
  automatische Sicherung jede Minute und Wiederherstellung nach Absturz.

* **Netzplan** (Projektmanagement) als Registerkarte (Tab) im Hauptfenster – siehe Abschnitt 9.
* **Netzplan üben** (Übungsmodus): selbst zeichnen, selbst rechnen, prüfen lassen – siehe Abschnitt 10.

Was **nicht** enthalten ist, steht ehrlich in [docs/FUNKTIONSUMFANG.md](docs/FUNKTIONSUMFANG.md).

## 2. Installation unter Windows (Ordner `C:\Users\rashi\PycharmProjects\UMLStudio`)

### 2a. Mit dem portablen Python im Unterordner `python` (empfohlen, kein venv)

Liegt im Projektordner ein eingebettetes („embeddable“) Python, z. B. 3.13.9, unter
`C:\Users\rashi\PycharmProjects\UMLStudio\python\python.exe`, wird **kein** venv benötigt.

1. Die Datei `python\python313._pth` muss genau diese Zeilen enthalten:
   ```text
   python313.zip
   .
   ..
   import site
   ```
   `..` macht den Projektordner (mit dem Paket `umlstudio` und `tests`) importierbar,
   `import site` aktiviert `python\Lib\site-packages` für pip-Pakete.
   Wichtig: Mit einer `._pth`-Datei ignoriert Python die Umgebungsvariable `PYTHONPATH`.
2. pip einmalig nachrüsten (das eingebettete Python bringt kein pip mit), in der
   Eingabeaufforderung:
   ```bat
   cd C:\Users\rashi\PycharmProjects\UMLStudio
   curl -o get-pip.py https://bootstrap.pypa.io/get-pip.py
   python\python.exe get-pip.py
   ```
3. Abhängigkeiten installieren – doppelt auf **`Setup_Windows.bat`** klicken (erkennt
   `python\python.exe` automatisch) oder:
   ```bat
   python\python.exe -m pip install -r requirements-dev.txt
   ```
4. Starten: **`Start_UMLStudio.bat`** (nimmt `python\python.exe` automatisch) oder
   `python\python.exe run.py`.
   Für den **Netzplan** auch `Start_UMLStudio.bat` verwenden: es startet zuerst die EXE 1.5.0
   `dist\1.5.0\UMLStudio\UMLStudio.exe`, die den Netzplan, den Übungsmodus und die Navigation enthält.
5. Tests: `python\python.exe -m pytest`

Das eingebettete Python hat kein `venv`-Modul und kein tkinter; beides braucht UMLStudio nicht.
Der Ordner `python` gehört nicht zum Quellpaket und wird nicht mitgeliefert.

### 2b. Mit installiertem Python und `.venv`

1. **Python installieren** (empfohlen 3.12 oder 3.13) von https://www.python.org/downloads/
   – beim Installieren den Haken **„Add python.exe to PATH“** setzen.
2. Im Ordner `UMLStudio` doppelt auf **`Setup_Windows.bat`** klicken.
   Das erstellt `.venv` und installiert PySide6 (Internet nötig, ca. 100 MB).
3. Zum Starten doppelt auf **`Start_UMLStudio.bat`** klicken.

Alternativ in der Eingabeaufforderung:

```bat
cd C:\Users\rashi\PycharmProjects\UMLStudio
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe run.py
```

`Start_UMLStudio.bat` sucht der Reihe nach: `dist\UMLStudio\UMLStudio.exe` (falls gebaut),
ein portables `python\python.exe`, `.venv`, dann `py -3` oder `python`. Fehlt etwas, erscheint
eine verständliche Fehlermeldung.

**Python 3.11:** funktioniert, aber nur mit PySide6 **6.11.3**. Die Datei `requirements.txt`
wählt diese Version automatisch. (PySide6 6.12.0 stürzt unter Python 3.11 nach kurzer Zeit ab –
im Test nachgewiesen; `run.py` verhindert diese Kombination mit einer Meldung.)

**PDF als Hintergrundbild (optional):** `.venv\Scripts\python.exe -m pip install -r requirements-pdf.txt`
(installiert PySide6-Addons mit QtPdf, ca. 200 MB zusätzlich).

## 3. Arbeiten mit PyCharm

1. PyCharm → **File → Open** → Ordner `C:\Users\rashi\PycharmProjects\UMLStudio`.
2. Interpreter festlegen – **ohne venv**, mit dem portablen Python:
   **Settings → Project: UMLStudio → Python Interpreter → Add Interpreter →
   Add Local Interpreter… → System Interpreter** →
   `C:\Users\rashi\PycharmProjects\UMLStudio\python\python.exe` → OK.
   (Nicht „Virtualenv Environment“ wählen – dafür fehlt dem eingebetteten Python das
   `venv`-Modul.) Vorher Abschnitt 2a, Schritte 1–3, erledigen, damit PySide6 und pytest
   installiert sind.
3. Den Ordner `python` per Rechtsklick → **Mark Directory as → Excluded** ausschließen,
   damit PyCharm ihn nicht indiziert.
4. `run.py` öffnen → grüner Pfeil **Run**. Arbeitsverzeichnis = Projektordner.
5. Tests: **Settings → Tools → Python Integrated Tools → Default test runner: pytest**,
   dann Rechtsklick auf Ordner `tests` → **Run 'pytest in tests'**.
6. Falls PyCharm mit dem eingebetteten Python Probleme meldet (z. B. Debugger oder
   Test-Runner finden ihre Hilfsmodule nicht, weil die `._pth`-Datei `PYTHONPATH`
   abschaltet): Tests im PyCharm-Terminal mit `python\python.exe -m pytest` ausführen.
   Diese PyCharm-Kombination wurde **nicht** auf Windows getestet.

Alternativ (mit installiertem Python): **Add Interpreter → Existing** →
`.venv\Scripts\python.exe` nach Abschnitt 2b.

Das Projekt hängt nicht von PyCharm ab; es läuft auch in jeder anderen Umgebung.

## 4. Bedienung kurz

| Aktion | So geht es |
|---|---|
| Neues Diagramm | Menü **Diagramm → Neues Diagramm** (Strg+Umschalt+N), Typ wählen |
| Element einfügen | In der Palette links anklicken, dann auf die Zeichenfläche klicken (Umschalt = mehrfach) |
| Verbindung | Verbindungsart wählen, auf dem Quellelement drücken, zum Ziel ziehen, loslassen |
| Text ändern | Doppelklick (Dialog) oder rechts im Bereich **Eigenschaften** |
| Größe ändern | Element auswählen, am Quadrat unten rechts ziehen |
| Container auswählen | am Rahmen oder an der Kopfzeile anklicken (das Innere bleibt frei für Gummiband-Auswahl) |
| Nachricht (Sequenz) verschieben | Nachricht anklicken und senkrecht ziehen |
| Rückgängig / Wiederholen | Strg+Z / Strg+Y |
| Zoom | Strg+Mausrad, Strg+Plus/Minus, Strg+0, Strg+Umschalt+F (einpassen) |
| Ansicht verschieben | mittlere Maustaste ziehen oder Mausrad / Umschalt+Mausrad |
| Export | **Datei → Exportieren** (PNG, SVG, PDF) |

Klassen-Attribute und -Methoden: **eine Zeile je Eintrag**, z. B. `- name : String`,
`+ getName() : String`, `{static} - anzahl : int`, `{abstract} + flaeche() : double`.

Richtung bei Verbindungen: Vererbung **von Unterklasse zur Oberklasse**, Aggregation/Komposition
**vom Teil zum Ganzen** (Raute am Ganzen), «include» vom Basisfall zum einbezogenen Fall,
«extend» vom erweiternden zum Basisfall. Falsch herum? Eigenschaften → **Richtung umkehren**.

**Kommunikationsdiagramm:** zwei „Objekt / Rolle“ setzen, „Kommunikationslink“ ziehen, Link
auswählen und rechts unter „Nachrichten an diesem Link“ auf **„Nachricht hinzufügen“** klicken.
Felder: „Richtung“ (A → B / B → A), „Aufrufart“ (synchron/asynchron), „Sequenznummer“,
„Iteration (*)“, „Bedingung / Iteration [ ]“, „Rückgabe (variable :=)“, „Operation“,
„Argumente“ oder „Freier Text (ersetzt die Beschriftung)“. Reihenfolge mit „Nach oben“/„Nach
unten“. Ein Klick auf einen Nachrichtenpfeil wählt die Nachricht aus. Die Sequenznummer wird
vorgeschlagen, aber **nicht automatisch neu nummeriert**.

**Timingdiagramm:** erst „Timing-Rahmen (Zeitachse)“ setzen und rechts „Zeitachse von/bis“,
„Achsenmarke alle“ und „Zeiteinheit“ eintragen. Dann „Zustands-Lebenslinie“ bzw.
„Wertverlauf-Lebenslinie“ **in den Rahmen** klicken – sie stapeln sich automatisch in voller
Breite. Zustände: eine Zeile je Zustand unter „Mögliche Zustände“. Wechsel in der Tabelle
„Verlauf (Wechsel)“ mit „Wechsel hinzufügen“/„Wechsel entfernen“ oder direkt in den Zellen
ändern (ungültige Zeit oder unbekannter Zustand → rote Meldung, nichts wird geändert).
„Zeitnachricht“ von einer Lebenslinie zur anderen ziehen: die x-Position beim Drücken ist die
Sendezeit, beim Loslassen die Empfangszeit. „Dauerschranke“ und „Zeitpunktschranke“ werden
auf **einer** Lebenslinie gezogen (von Beginn bis Ende). „Modell prüfen“ meldet verletzte
Mindest-/Höchstdauern, negative Latenz, doppelte Zeitpunkte und unbekannte Zustände.

**Interaktionsübersichtsdiagramm:** „Interaktionsrahmen (sd)“ setzen (Name = Gesamtablauf),
dann „Startknoten“, „Interaktionsreferenz (ref)“, „Inline-Interaktion“, „Verzweigung /
Zusammenführung“, „Gabelung / Vereinigung“, „Endknoten“ hineinsetzen und mit „Kontrollfluss“
verbinden (Bedingung im Feld „Bedingung [Guard]“). Für Rücksprünge „Linienführung“ =
rechtwinklig wählen – die Linie läuft rechts außen herum. Knoten auswählen und rechts im
Kasten **„Interaktion“** unter **„Ziel-Diagramm“** ein Sequenz-, Kommunikations- oder
Timingdiagramm des Projekts wählen (oder „– kein Diagramm (freier Name) –“ und den Namen im
Feld „Freier Name …“ eintragen, z. B. für eine Interaktion außerhalb des Projekts; der Name
wird nur angezeigt, nie geöffnet). **„Ziel-Diagramm öffnen“** oder **Doppelklick** auf den
Knoten wechselt zum Ziel – ungespeicherte Änderungen bleiben erhalten, zurück über die
Diagrammliste. Den Inhalt einer Inline-Interaktion bearbeitet man im Ziel-Diagramm; die
Vorschau folgt sofort (auch im Export).

Hilfe im Programm: **F1**.

## 5. Beispiele

Im Ordner `examples/` liegt je Diagrammtyp ein Beispiel (`01_class.umls` …
`13_interaction_overview.umls`) und `00_alle_diagrammtypen.umls` mit allen dreizehn Typen in
einem Projekt.
`netzplan_beispiel.netz.json` ist das Netzplan-Beispiel (siehe Abschnitt 9).
`11_communication.umls`: Anmeldung/Bestellung mit `: Benutzeroberflaeche`, `strg : Steuerung`,
`: Datenbank` und Multiobjekt `: Protokolleintrag` (Hierarchie 1.1.1, Wächter, Iteration,
parallele 1a/1b). `12_timing.umls`: Ampelphase GRUEN/GELB/ROT mit Dauerschranken,
Mikrowellen-Sicherheit (Tür öffnen → Magnetron aus in < 50 ms, Nachricht mit Latenz,
Zeitmarke t1) und Datenbus (Wertverlauf mit Hex-Werten). `13_interaction_overview.umls`:
Bestellabwicklung mit `ref Login`, `ref Zahlung` (je eigenes Sequenzdiagramm), Wiederholung bei
fehlgeschlagener Anmeldung und abgelehnter Zahlung, Abbruch nach dem 3. Versuch, parallel
`ref Bestellung erfassen` (Kommunikationsdiagramm) und `ref Lager reservieren`, danach die
Inline-Interaktion „Beleg senden“ mit echten Lebenslinien und Nachrichten. Vorschaubilder:
`docs/beispiele/*.png`. Neu erzeugen: `python tools/make_examples.py --png`.

## 6. Tests

```bat
python\python.exe -m pytest        (portables Python)
.venv\Scripts\python.exe -m pytest  (venv)
```

Getestete Ergebnisse siehe [docs/TESTBERICHT.md](docs/TESTBERICHT.md).

Stand 15.12.2026, Branch `netzplan`, unter Windows (portables Python 3.13.9):
**290 Tests bestanden, 1 übersprungen** (davon 30 für den Netzplan, 57 für den Übungsmodus und 28 für die Navigation).

## 7. Eigene EXE bauen (optional, nicht getestet)

`Build_EXE.bat` baut mit PyInstaller `dist\UMLStudio\UMLStudio.exe` (Ordner-Modus, wegen LGPL).
Es nutzt `python\python.exe`, sonst `.venv`. Danach startet `Start_UMLStudio.bat` automatisch
die EXE. Die Versionen in `requirements-build.txt` (PyInstaller 6.22.3,
pyinstaller-hooks-contrib 2026.10) haben nur auf **Linux** einen Probe-Build erzeugt, der
startet und sich beendet. Unter Windows wurde **keine** EXE gebaut oder getestet.

## 8. Projektaufbau

```
UMLStudio/
  run.py                    Startpunkt
  Start_UMLStudio.bat       Start unter Windows
  Setup_Windows.bat         Einrichtung (portables python\ oder .venv + PySide6)
  Build_EXE.bat             optional: EXE bauen
  requirements*.txt         Abhängigkeiten (exakte Versionen)
  pyproject.toml            Paketbeschreibung
  CHANGELOG.md              Änderungen je Version
  umlstudio/
    model/                  Datenmodell, Katalog der Diagrammtypen, Prüfregeln (ohne Qt)
    persistence/            Speichern/Laden (JSON, atomar), automatische Sicherung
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
```

Technische Details und Dateiformat: [docs/TECHNIK.md](docs/TECHNIK.md).
Lizenzen: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 9. Netzplan (Projektmanagement)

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

## 10. Netzplan üben (Übungsmodus)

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

## 11. Netzplan: Ansicht und Navigation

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
