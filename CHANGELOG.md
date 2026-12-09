# Änderungen

## 1.4.0 – Testkorrektur 1 (2026-11-10, Programm unverändert)

* Test `test_recursion_guard_with_manipulated_files` schlug unter Windows fehl, weil Qt
  umbrochene Textzeilen als einzelne SVG-Textelemente schreibt und Windows nach jedem Wort
  umbricht. Tests lesen SVG-Texte jetzt plattformunabhängig und prüfen den Rekursionsschutz
  zusätzlich strukturell (gezeichnete Ebenen, Tiefe, nie aufgebautes Diagramm).
  Neue Prüfdatei `tests/data/windows-1.4.0-recursion.svg`.

## 1.4.0 – 2026-11-10

Dateiformat bleibt Version 1; alle Dateien aus 1.0–1.3 öffnen unverändert.

* **Interaktionsübersichtsdiagramm** (13. Diagrammtyp): Interaktionsrahmen `sd Name`,
  Interaktionsreferenz `ref` und Inline-Interaktion (echter, verkleinerter Inhalt eines
  Sequenz-, Kommunikations- oder Timingdiagramms des Projekts), Kontrollknoten und
  Kontrollfluss mit Guards wie im Aktivitätsdiagramm; Rücksprünge mit rechtwinkliger
  Linienführung laufen rechts außen herum.
* Eigenschaftsbereich: Kasten „Interaktion“ mit „Ziel-Diagramm“ (Auswahl über stabile ID),
  „Status“ und „Ziel-Diagramm öffnen“; Doppelklick auf ref/Inline öffnet das Ziel.
* Umbenennen des Ziels ändert die Beschriftung; gelöschtes Ziel → rot „(fehlt)“ und Warnung,
  Undo stellt die Verknüpfung wieder her. Freie Namen (extern) werden nur angezeigt.
* „Modell prüfen“: fehlende/ungültige Ziele, externe Referenzen (Hinweis), Inline ohne Ziel,
  Knoten ohne Ein-/Ausgang, Verzweigungen ohne Guards, fehlender Start-/Endknoten.
* Beispiel `13_interaction_overview.umls` (Bestellabwicklung mit 5 Zieldiagrammen);
  `00_alle_diagrammtypen.umls` mit allen 13 Typen; Bildschirmfoto
  `docs/screenshot_interaktionsuebersicht.png`. Beispiele 01–12 unverändert aus 1.3.0.

## 1.3.0 – 2026-11-10

Enthält 1.2.0 (Kommunikationsdiagramm) und das Timingdiagramm. Dateiformat bleibt Version 1;
alle Dateien aus 1.0/1.1 öffnen unverändert.

* **Timingdiagramm** (12. Diagrammtyp): Timing-Rahmen mit linearer Zeitachse (von/bis,
  Achsenmarken, Einheit, relative Zeitmarken), Zustands-Lebenslinie (Stufenverlauf, senkrechte
  oder schräge Wechsel, Ereignisse an Wechseln), Wertverlauf-Lebenslinie (gekreuzte Linien,
  Wert im Abschnitt), Wechseltabelle „Verlauf (Wechsel)“ im Eigenschaftsbereich,
  Zeitnachricht (Latenz schräg), Dauerschranke mit Mindest-/Höchstdauer (rot bei Verletzung),
  Zeitpunktschranke. Neue Prüfregeln (doppelte Zeitpunkte, unbekannte Zustände, negative
  Latenz, Mindest- > Höchstdauer, verletzte Schranken, Werte außerhalb der Achse, ungültige
  Achse). Strenge Prüfung von Zahlen beim Laden (kein NaN/Infinity).
* Neue Zahlenfelder im Eigenschaftsbereich/Dialog: ungültige Eingaben werden verworfen.
* Beispiel `12_timing.umls` (Ampel, Mikrowelle, Datenbus); `00_alle_diagrammtypen.umls` mit
  allen 12 Typen.
* Bildschirmfotos `docs/screenshot_kommunikation.png`, `docs/screenshot_timing.png`.

## 1.2.0 – 2026-11-10 (in 1.3.0 enthalten, nicht einzeln ausgeliefert)

* **Kommunikationsdiagramm** (11. Diagrammtyp): Objekt / Rolle (auch anonym und als
  Multiobjekt), Kommunikationslink ohne Pfeilspitzen, beliebig viele Nachrichten je Link mit
  eigener Richtung, synchron/asynchron, hierarchischer Nummer, Iteration, Bedingung,
  Rückgabe, Operation, Argumenten oder freiem Text; Editor „Nachrichten an diesem Link“
  (hinzufügen, entfernen, umsortieren, alles mit Undo); Klick auf einen Pfeil wählt die
  Nachricht. Löschen eines Links löscht seine Nachrichten (Undo stellt sie wieder her).
  Prüfregeln: Link nur zwischen Objekten, leere Beschriftung, doppelte Sequenznummern.
* Beispiel `11_communication.umls`.

## 1.1.0 – 2026-11-10

Neu (Dateiformat bleibt Version 1; alte `.umls`-Dateien öffnen unverändert):

* **Aktivität:** Pins (`name : Typ`) rasten am Rand von Aktionen / Signal senden / Ereignis
  annehmen ein, bewegen sich mit und werden mit ihnen gelöscht; Objektfluss zwischen Pins.
  **Waagerechte Swimlanes** (Name senkrecht links) zusätzlich zu den senkrechten.
* **Zustand:** orthogonale **Regionen** in zusammengesetzten Zuständen (Schaltfläche
  „Region hinzufügen (orthogonal)“ im Eigenschaftsbereich oder Element „Region“ aus der
  Palette). Vorhandener Inhalt wird in die erste Region übernommen, Verschachtelung bleibt
  erhalten. Regionen sind gestrichelt getrennt und optional benannt.
* **Kompositionsstruktur:** Kollaboration (gestrichelte Ellipse, Container).
* **Klasse:** Assoziationsklasse (gestrichelte Linie von einer Klasse zur Mitte einer
  Assoziation).
* **Objekt:** Aggregation und Komposition zwischen Objekten.
* **Komponente:** «manifest». **Regeln:** «deploy» nur Artefakt → Knoten/Gerät/
  Ausführungsumgebung, «manifest» nur vom Artefakt aus.
* Modell prüfen: freie Pins (Warnung), Regionen außerhalb eines zusammengesetzten Zustands
  (Fehler), Zustand mit nur einer Region (Hinweis), «deploy» nicht vom Artefakt (Warnung).
* Beispiele erweitert (Assoziationsklasse, Objekt-Komposition, Kollaboration, «manifest»,
  «deploy», Pins, zusätzliches Diagramm mit waagerechten Swimlanes, Zustand mit zwei Regionen);
  Bilder in `docs/beispiele/` neu erzeugt.
* Windows: `Setup_Windows.bat` und `Build_EXE.bat` nutzen ein portables `python\python.exe`
  (eingebettetes Python mit `._pth`), ohne venv. README: Anleitung für das portable Python und
  PyCharm (System Interpreter = `python\python.exe`).
* `requirements-build.txt`: PyInstaller 6.22.3 und pyinstaller-hooks-contrib 2026.10 fest
  eingetragen (nur auf Linux probegebaut; **keine Windows-EXE gebaut**).
* Behoben: Grafik gelöschter Verbindungen wurde nicht in jedem Fall sofort entfernt.
* 12 neue Tests (insgesamt 88).

Weiterhin nicht enthalten (siehe `docs/FUNKTIONSUMFANG.md`): verlorene/gefundene Nachrichten,
Gates, automatische Nummerierung, frei setzbare Knickpunkte, Inline-Texteditor,
Unterbrechungsbereiche, Ein-/Austrittspunkte, nebeneinander liegende Regionen, Windows-EXE.

## 1.0.0 – 2026-11-10

Erste Version.
