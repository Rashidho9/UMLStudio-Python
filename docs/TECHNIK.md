# UMLStudio – Technische Dokumentation

## Architektur

| Schicht | Modul | Aufgabe |
|---|---|---|
| Modell (ohne Qt) | `umlstudio/model/elements.py` | `Project`, `Diagram`, `Node`, `Edge` mit stabilen IDs; `to_dict/from_dict`; unbekannte Felder in `extra` |
| | `umlstudio/model/catalog.py` | Zentrale Definition aller Diagrammtypen, Element- und Verbindungsarten, Standardgrößen, bearbeitbaren Eigenschaften, Linien-/Pfeilstil |
| | `umlstudio/model/validation.py` | Prüfregeln („Modell prüfen“) |
| Persistenz | `umlstudio/persistence/storage.py` | JSON lesen/schreiben, Formatprüfung, atomares Speichern |
| | `umlstudio/persistence/autosave.py` | Automatische Sicherung mit `QLockFile` je Sitzung |
| Befehle | `umlstudio/commands.py` | `QUndoCommand`-Klassen (Snapshot vorher/nachher) |
| Steuerung | `umlstudio/controller.py` | `DocumentController`: alle Änderungen, Verschachtelung, Zwischenablage, Ausrichten |
| Darstellung | `umlstudio/scene/items.py` | `NodeItem`/`EdgeItem`: UML-Notation zeichnen, Routen, Beschriftungen |
| | `umlstudio/scene/diagram_scene.py` | Maus-Bedienung (Einfügen, Verbinden, Ziehen, Größe, Nachrichten) |
| | `umlstudio/scene/view.py` | Zoom, Pan, Raster |
| Export | `umlstudio/export.py` | PNG (`QImage`), SVG (`QSvgGenerator`), PDF (`QPdfWriter`, Seitengröße = Diagramm) |
| Oberfläche | `umlstudio/ui/*` | Hauptfenster, Palette, Eigenschaften, Dialoge, Hintergrundbild |

**Grundsatz:** Fachliche Daten liegen nur im Modell. Die Grafik-Items lesen das Modell und
zeichnen es. Jede Änderung läuft über den Controller und wird als Befehl auf **einen**
gemeinsamen `QUndoStack` gelegt (auch Diagramm anlegen/löschen/umbenennen/verschieben,
Projektname, Hintergrundbild). Der Snapshot-Befehl speichert pro betroffenem Element den
Zustand vorher/nachher sowie die Reihenfolge; Undo stellt den Ausgangszustand inhaltlich
exakt wieder her (gleiches `to_dict()`-Ergebnis, im Test geprüft).

## Dateiformat `.umls` (JSON, UTF-8)

```json
{
  "format": "UMLStudio-Projekt",
  "version": 1,
  "app_version": "1.4.0",
  "saved_at": "2026-11-10T08:00:00",
  "project": {
    "name": "Projekt",
    "props": {},
    "diagrams": [
      {
        "id": "d_…", "type": "class", "name": "Klassendiagramm 1", "props": {},
        "nodes": [
          {"id": "n_…", "kind": "class", "x": 40, "y": 40, "w": 160, "h": 90,
           "name": "Kunde", "parent": null, "z": 1,
           "props": {"attributes": "- name : String", "operations": "+ getName() : String"}}
        ],
        "edges": [
          {"id": "c_…", "kind": "association", "source": "n_…", "target": "n_…",
           "name": "", "props": {"source_mult": "1", "target_mult": "0..*"}}
        ]
      }
    ]
  }
}
```

* `type`: `class, object, package, composite, component, deployment, usecase, sequence, activity, state,
  communication, timing, interaction_overview` (communication/timing seit 1.3.0,
  interaction_overview seit 1.4.0; das Dateiformat bleibt Version 1, ältere Programmversionen
  lehnen Dateien mit neueren Typen mit einer Meldung ab; alle älteren Dateien öffnen
  unverändert).
* `kind` (Elemente/Verbindungen): siehe `catalog.py` (49 Element-, 35 Verbindungsarten).
* `parent`: ID des Containers (Verschachtelung). Koordinaten sind immer absolut.
* Sequenznachrichten haben `props.y` (senkrechte Position).
* Verbindungen: `props.routing = "orthogonal"` für rechtwinklige Führung.
* **Assoziationsklasse** (seit 1.1.0): Verbindung `kind = "assoc_class_link"`; `source` ist eine
  Klasse, `target` ist die **ID einer Verbindung** (association, directed_association,
  aggregation oder composition). Nur diese Verbindungsart darf auf eine Verbindung zeigen;
  beim Laden wird das geprüft. Die Linie endet in der Mitte der Assoziation.
* **Pins** (`pin`): `parent` = Aktion, Signal senden oder Ereignis annehmen; Mittelpunkt liegt auf
  dem Rand des Elternelements (wie Ports). Aktionen sind trotzdem keine Container.
* **Regionen** (`region`): `parent` = zusammengesetzter Zustand; Regionen liegen in voller Breite
  lückenlos untereinander (Reihenfolge nach y). Unterzustände haben die Region als `parent`.
* Waagerechte Swimlane = `partition_h`, Kollaboration = `collaboration` (beides Container).
* **Kommunikationsdiagramm** (seit 1.3.0): Element `comm_object` (`name`, `props.classifier`,
  `props.multi`), Verbindung `comm_link`. Die Nachrichten liegen **am Link** in
  `props.messages` (Liste, Reihenfolge = Anzeigereihenfolge):
  `{"id": "m_…", "direction": "forward"|"backward", "kind": "sync"|"async", "number": "1.2",
  "iteration": true, "condition": "i := 1..N", "result": "status", "operation": "pruefe",
  "arguments": "daten", "text": "freier Text"}` – nur `id`, `direction`, `kind` sind Pflicht.
  `forward` = von `source` nach `target`. Beim Laden geprüft: Liste aus Objekten, eindeutige
  IDs, gültige Richtung/Aufrufart, Textfelder als Text, `iteration` wahr/falsch. Beim
  Einfügen/Duplizieren bekommen Nachrichten neue IDs, beim Speichern/Laden bleiben sie gleich.
  Beschriftung: freier Text, sonst `nummer[*] [bedingung]: [rückgabe := ]operation(argumente)`.
* **Timingdiagramm** (seit 1.3.0, Modul `umlstudio/model/timing.py`, ohne Qt):
  * `timing_frame` (Container): `props.t_start`, `t_end`, `tick`, `label_width` (Zahlen),
    `unit` (Text), `markers` (Zeilen `t1 = 100`). Ungültige Werte werden beim Zeichnen ersetzt
    und von „Modell prüfen“ gemeldet; höchstens 400 Achsenmarken werden gezeichnet.
  * `timing_state_lane` / `timing_value_lane`: `parent` = Rahmen; liegen in voller
    Rahmenbreite lückenlos untereinander (Reihenfolge nach y). `props.states` (Zeilen,
    nur Zustandslinie), `props.slope` (Dauer eines Wechsels in Zeiteinheiten),
    `props.changes = [{"id": "w_…", "t": 6, "value": "GELB", "event": "timer"}]`
    (nach `t` sortiert gespeichert; Wert gilt bis zum nächsten Wechsel).
  * Verbindungen (alle zwischen Lebenslinien, damit Löschen/Kopieren normal funktioniert):
    `timing_msg` (`props.send`, `props.receive`; Quelle = Sender), `timing_duration`
    (Quelle = Ziel = Lebenslinie; `t1`, `t2`, optional `min`, `max`, `text`),
    `timing_time` (Quelle = Ziel; `t`, `text`).
  * Beim Laden geprüft: alle Zeit-/Zahlenfelder endliche Zahlen (kein Text, kein
    `true/false`, kein `NaN/Infinity`), Wechsel als Liste von Objekten mit eindeutiger `id`,
    endlichem `t` und Text-Werten. Gespeichert wird mit `allow_nan=False`.
  * Schranken-Prüfung: nur numerisch `min ≤ t2 − t1 ≤ max` (Grenzen inklusive).
* **Interaktionsübersicht** (seit 1.4.0, Modul `umlstudio/model/overview.py`, ohne Qt):
  `io_frame` (Container, Kopf `sd Name`), `io_ref`, `io_inline`; Kontrollknoten und
  `control_flow` sind dieselben Arten wie im Aktivitätsdiagramm. ref-/Inline-Knoten:
  `props.target` = **ID** eines Diagramms des Projekts (`sequence`, `communication`, `timing`),
  `props.target_name` = Name beim Verknüpfen (nur für die Meldung, falls das Ziel fehlt),
  `props.ref_name` = freier Name (gilt nur ohne `target`). Die Beschriftung kommt immer aus dem
  aktuellen Namen des Ziels. Beim Laden geprüft: die drei Felder sind Text; ein Verweis auf eine
  nicht vorhandene ID ist **kein** Ladefehler, sondern eine Warnung bei „Modell prüfen“.
  Kopieren/Einfügen/Duplizieren behalten `target` (Diagramm-IDs werden nicht umgeschrieben).
  Inline-Vorschau: `umlstudio/scene/preview.py` hält je Ziel eine unsichtbare Zeichenfläche
  (Export-Modus), die bei jeder inhaltlichen Änderung neu aufgebaut wird, und zeichnet sie mit
  `QGraphicsScene.render` in den Knoten (Vektor in SVG/PDF). Rekursionsschutz: erlaubte Zieltypen
  enthalten keine Inline-Knoten; zusätzlich wird während einer Vorschau keine weitere Vorschau
  gezeichnet.
* Hintergrundbild: `diagram.props.background = {png_base64, x, y, scale, opacity, visible, source}`.
* **Prüfung beim Laden:** Formatkennung, Version (neuere Version → Meldung), bekannte Typen,
  Zahlen/Größen, doppelte IDs, fehlende Verweise (Verbindungsenden, Container),
  zyklische Verschachtelung. Fehler → deutsche Meldung, keine Abstürze.
* **Unbekannte Felder** (z. B. aus späteren Versionen) bleiben beim erneuten Speichern erhalten.
* **Atomar:** Schreiben in temporäre Datei im Zielordner, `fsync`, dann `os.replace`.
  Bei Fehler bleibt die alte Datei unverändert und das Projekt bleibt als „geändert“ markiert.

## Automatische Sicherung

* Ordner: `QStandardPaths.AppDataLocation/autosave` (Windows:
  `%APPDATA%\UMLStudio\UMLStudio\autosave`).
* Alle 60 s, nur wenn ungespeicherte Änderungen vorliegen.
* Jede Sitzung hält eine Sperrdatei. Beim Start werden nur Sicherungen ohne aktive Sperre
  (= abgestürzte Sitzung) angeboten: „Wiederherstellen“ oder „Verwerfen“.
* Nach Speichern und beim normalen Beenden wird die Sicherung gelöscht.

## Entwicklung

* Tests: `python -m pytest` (headless möglich mit `QT_QPA_PLATFORM=offscreen`).
* Beispiele neu erzeugen: `python tools/make_examples.py --png`.
* Neue Element-/Verbindungsart: Eintrag in `catalog.py` (+ Zeichenmethode `_paint_<shape>`
  in `items.py`, falls neue Form).
