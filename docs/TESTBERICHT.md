

## Verifizierter Windows-Nachtest

175 Tests bestanden, 1 optionaler QtPdf-Test uebersprungen, keine Fehler. Windows-EXE gebaut; Quellcode und EXE mit allen drei neuen Diagrammbeispielen nativ gestartet. Details: WINDOWS_ABSCHLUSSPRUEFUNG_1.4.md.
# Testbericht UMLStudio 1.4.0 (mit Testkorrektur 1)

Datum: 2026-11-10, 09:13 (Europe/Berlin, MEZ). Ausgeführt auf einem Linux-Rechner (Debian),
ohne Bildschirm mit `QT_QPA_PLATFORM=offscreen`. **Nicht auf Windows ausgeführt.**

## Windows-Lauf 1.4.0: ein Testfehler (gefunden, korrigiert, Nachtest offen)

Gemeldet vom Einrichtungslauf auf dem Windows-PC (Python 3.13.9 eingebettet, PySide6-Essentials
6.12, `QT_QPA_PLATFORM=offscreen`): **170 bestanden, 1 übersprungen, 1 fehlgeschlagen** –
`tests/test_interaction_overview.py::test_recursion_guard_with_manipulated_files`
(`assert "Verschachtelte Vorschau" in svg`). Dieses Ergebnis stammt aus dem Bericht des
Windows-Laufs, nicht aus einem eigenen Lauf.

**Ursache (am Windows-SVG nachgeprüft):** Der Rekursionsschutz hat auch unter Windows
funktioniert – der Platzhalter „Verschachtelte Vorschau wird nicht gezeichnet.“ steht vollständig
im SVG, die Diagramm-Inhalte sind dieselben wie unter Linux. Der Text wird mit Zeilenumbruch in
einen schmalen Knoten geschrieben, und Qt legt **jede umbrochene Zeile als eigenes
`<text>`-Element** ab. Unter Windows sind die Schriftbreiten größer (anderer Ersatz für
„Sans Serif“ im offscreen-Betrieb), deshalb wird dort nach fast jedem Wort umbrochen
(„Verschachtelte“ / „Vorschau wird“ / „nicht“ / „gezeichnet.“); unter Linux nur einmal
(„Verschachtelte Vorschau wird nicht“ / „gezeichnet.“). Der Test suchte die zwei Wörter
zusammenhängend im SVG-Quelltext – das ist plattformabhängig. Warum die Schrift unter Windows
breiter ausfällt, lässt sich von hier aus nicht genau feststellen (vermutlich eine andere
Ersatzschrift); für das Ergebnis spielt es keine Rolle. **Kein Programmfehler.** Das
Programm wurde nicht geändert (Version bleibt 1.4.0).

**Korrektur (nur Tests):** Die Texte werden jetzt aus dem SVG gelesen (alle `<text>`-Elemente,
XML-Entitäten aufgelöst) und zu einem Fließtext verbunden. Der vollständige Satz muss darin
stehen. Zusätzlich wird der Schutz **strukturell** geprüft: Ein Spion auf `render_into` zeigt,
dass genau eine Ebene gezeichnet wird, der verschachtelte Aufruf auf Tiefe 1 abgewiesen wird,
das zweite Diagramm nie aufgebaut wird und die Tiefe danach wieder 0 ist. Ein Einzeltest prüft,
dass bei Tiefe > 0 nichts aufgebaut wird und dass die Tiefe auch nach einem Fehler zurückgesetzt
wird. Der Windows-Umbruch wird unter Linux mit größerer Schrift (26 px) nachgestellt, und das
echte Windows-SVG liegt als Prüfdatei in `tests/data/windows-1.4.0-recursion.svg`. Auch die
übrigen Textprüfungen der Interaktionsübersicht nutzen jetzt diesen Fließtext. Die alte
Prüfung schlägt mit 26 px auch unter Linux fehl; die neue besteht.

**Nachtest unter Windows: noch ausstehend.** Erwartet werden 175 bestanden, 1 übersprungen.

## Umgebungen und Ergebnisse

| Umgebung | Installiert aus | Ergebnis |
|---|---|---|
| Python 3.11.17 + PySide6-Essentials 6.11.3 | `requirements-dev.txt` (frische venv) | **175 bestanden, 1 übersprungen** (PDF-Hintergrund: QtPdf nicht installiert), Exit 0 |
| Python 3.12.15 + PySide6-Essentials 6.12.0 | `requirements-dev.txt` (frische venv) | **175 bestanden, 1 übersprungen** (wie oben), Exit 0 |
| Python 3.13.5 + PySide6 6.12.0 (komplett, inkl. Addons/QtPdf) | `pip install PySide6 pytest` | **176 bestanden**, Exit 0 |

Befehl (im Ordner `UMLStudio`):

```
python -m pytest -v
```

## Was wird getestet?

* `tests/test_model.py` – Katalog (13 Diagrammtypen, die ersten 10 in unveränderter Reihenfolge, alle Arten vorhanden), UML-Notation
  (Dreieck/Raute/gestrichelt …), Umwandlung Modell ⇄ JSON, Erhalt unbekannter Felder,
  Verschachtelung.
* `tests/test_persistence.py` – Speichern/Laden, alle Beispiele laden, alle 13 Typen in
  Beispielen, **atomares Speichern** (simulierter Fehler: alte Datei unverändert, Projekt bleibt
  „geändert“, keine Temp-Datei), fehlender Ordner, 10 Arten ungültiger Dateien (falsches
  Format, neuere Version, unbekannte Typen, negative Größe, doppelte IDs, fehlende Verweise …),
  zyklische Verschachtelung, beschädigte Dateien, **Autosave + Wiederherstellung** (laufende
  Sitzung wird nicht angeboten, abgestürzte schon).
* `tests/test_controller.py` – Anlegen/Undo/Redo, Löschen mit Kindern und Verbindungen
  (Undo stellt exakt wieder her), Eigenschaften + automatische Vergrößerung, Verschieben mit
  Kindern und Nachrichten, Container-Zuordnung, Port rastet am Rand ein, Verbindungsregeln,
  Art ändern/Richtung umkehren/rechtwinklig, Kopieren/Einfügen/Duplizieren (neue IDs, auch in
  anderes Diagramm), Ausrichten/Verteilen/Größe/Z-Ordnung, Diagrammverwaltung mit Undo,
  **jede Elementart jedes Diagrammtyps anlegen + vollständig rückgängig/wiederholen**,
  Prüfregeln.
* `tests/test_export.py` – **PNG, SVG und PDF für jedes Diagramm aller Beispiele**
  (Dateisignatur, Inhalt nicht leer, Auswahl danach wiederhergestellt), leeres Diagramm und
  fehlender Zielordner → Fehlermeldung.
* `tests/test_gui.py` – Hauptfenster mit echten Mausereignissen (QTest): Menüs deutsch,
  Element per Palette + Klick, Verbindung ziehen, Verschieben, Größe ändern, 5× Undo/Redo,
  Gummiband-Auswahl, Pfeiltaste, Kopieren/Einfügen/Ausschneiden/Löschen, Sequenznachricht
  ziehen, Eigenschaftsbereich + Bearbeiten-Dialog, alle Beispiele öffnen, Speichern und erneut
  öffnen (identischer Inhalt), Speicherfehler (deutsche Meldung, Titel mit `*`), Schließen
  abbrechen, beschädigte Datei, leeres Projekt (Platzhalter), Modell prüfen, Hintergrundbild +
  Export + Undo, Autosave, PDF-Hintergrund (nur mit QtPdf), **Programmstart über `run.py` als
  eigener Prozess** inklusive Kopieren und Beenden (Exit 0), jede Elementart jedes Typs per
  Maus setzen.

* `tests/test_elements_v11.py` (neu in 1.1.0) – Palette enthält die neuen Elemente;
  **Pin** rastet am Aktionsrand ein, bewegt sich mit, Objektfluss Pin → Pin, Löschen der Aktion
  löscht Pin + Fluss (Undo stellt her), freier Pin → Warnung; **waagerechte Swimlane** nimmt
  Aktionen auf und bewegt sie mit; **orthogonale Regionen**: „Region hinzufügen“ legt den
  bisherigen Inhalt in Region 1 (Verschachtelung bleibt), Regionen volle Breite und lückenlos
  untereinander, neues Element landet in der richtigen Region, Verschieben nimmt alles mit,
  Undo entfernt die Regionen; Region außerhalb → Fehler; **Kollaboration** als Container;
  **Assoziationsklasse**: Regeln (nur Klasse → Assoziation, nur eine je Assoziation), Linie folgt
  der Assoziation, „Richtung umkehren“ ändert nichts, Löschen kaskadiert (auch über Knoten →
  Assoziation → Linie) inkl. Undo, Speichern/Laden, Diagramm duplizieren (neue Ziel-ID),
  ungültiges Ziel in Datei wird abgelehnt; **Objekt-Aggregation/-Komposition**;
  **«deploy»/«manifest»**-Regeln; Export der neuen Formen.
* `tests/test_gui.py` zusätzlich: Assoziationsklasse per Maus auf die Assoziationslinie ziehen,
  Pin per Palette + Klick an eine Aktion setzen, Region über die Schaltfläche im
  Eigenschaftsbereich hinzufügen und rückgängig machen.
* Zusätzlich manuell geprüft: Testlauf und Programmstart mit `python -I -P` und nur dem
  Projektordner in `sys.path` (nachgebildet wie das eingebettete Python mit `._pth`) –
  175 bestanden, 1 übersprungen (1.4.0 mit Testkorrektur), Start/Beenden Exit 0. Das echte eingebettete Windows-Python
  wurde **nicht** getestet.
* PyInstaller 6.22.3 + pyinstaller-hooks-contrib 2026.10: Probe-Build auf **Linux**
  (Python 3.12, Ordner-Modus) erfolgreich (für 1.4.0 wiederholt; das gebaute Programm öffnet
  `13_interaction_overview.umls` und beendet sich mit Exit 0). **Unter Windows wurde keine EXE gebaut.**

* `tests/test_communication.py` (neu in 1.2.0/1.3.0) – Beschriftungen (Nummer, `*`,
  `[Bedingung]`, `x :=`, freier Text), Verbindungsregeln (nur Objekt ↔ Objekt), Nachrichten
  hinzufügen/bearbeiten/umsortieren/entfernen jeweils mit Undo/Redo, „Richtung umkehren“ dreht
  die Nachrichtenrichtungen, Löschen des Links bzw. eines Objekts löscht die Nachrichten (Undo
  stellt sie wieder her, keine verwaisten Nachrichten), Kopieren/Duplizieren mit neuen
  Nachrichten-IDs, Speichern/Laden identisch, beschädigte Nachrichtenlisten werden abgelehnt,
  Prüfregeln, Layout: Pfeile parallel zum Link, Richtung → Seite, keine Überlappung innerhalb
  eines Links bei waagerechten, senkrechten und schrägen Links, Export PNG/SVG/PDF, Beispiel.
* `tests/test_timing.py` (neu in 1.3.0) – Typ registriert; Lebenslinien stapeln sich im Rahmen
  (volle Breite, gemeinsame Skala, Breite folgt dem Rahmen, Umsortieren per Verschieben);
  Achse/Abbildung inkl. ungültiger Achsen (t_end ≤ t_start, Achsenmarke 0 oder winzig →
  höchstens 400 Marken) und Zeitmarken; Wechseltabelle: Sortierung, Text/NaN/Infinity und
  unbekannte Zustände werden abgelehnt (nichts geändert), Undo/Redo; Prüfregeln (doppelter
  Zeitpunkt, unbekannter Zustand nach Änderung der Zustandsliste, unsortierte Datei,
  ungültige Achse); Zeitnachricht: Endpunkte an Sende-/Empfangszeit, senkrecht bei gleicher
  Zeit, negative Latenz → Fehler, folgt Achsenänderung, Richtung umkehren; Dauerschranke
  erfüllt/verletzt/Mindest > Höchst/freier Text (nicht ausgewertet); Zeitpunkt außerhalb der
  Achse; Zeiten aus Mauspositionen; Löschen kaskadiert + Undo; Kopieren/Einfügen/Duplizieren;
  Speichern/Laden identisch; 8 Arten beschädigter Dateien + `Infinity`/`NaN` werden
  abgelehnt; Export PNG/SVG/PDF; Beispiele ohne Fehler, Schranken erfüllt.
* `tests/test_gui.py` zusätzlich (1.3.0): Kommunikation über die echte Oberfläche (Objekte per
  Palette, Link ziehen, Nachrichten im Editor eintippen, Richtung/Aufrufart/Iteration,
  Klick auf Pfeil wählt Nachricht, Umsortieren, Undo/Redo); Timing über die echte Oberfläche
  (Rahmen und Lebenslinien per Palette, Zahlenfeld „Zeitachse bis“ mit ungültiger und
  gültiger Eingabe, Wechseltabelle: Zeile hinzufügen, Zeit und Ereignis eintippen, unbekannter
  Zustand → rote Meldung und alter Wert, `nan` abgelehnt, Undo über die Menüaktion;
  Zeitnachricht und Dauerschranke per Maus ziehen).
* `tests/test_interaction_overview.py` (neu in 1.4.0, 26 Tests) – Typ als 13. registriert,
  eigene Bezeichnung, keine globalen Lebenslinien/Aktionen; Knoten im Rahmen bewegen sich mit,
  Größe ändern, Undo; Ziel zuordnen: nur Sequenz/Kommunikation/Timing, unbekannte ID und
  falscher Knoten abgelehnt, Undo/Redo, Entfernen der Zuordnung; Beschriftung folgt dem
  Umbenennen (auch Undo); Ziel löschen → „(fehlt)“ + Warnung, ein neues Diagramm mit gleichem
  Namen wird **nicht** verknüpft, Undo stellt die Verknüpfung her; externer Name → Hinweis,
  Inline extern → Warnung, wird nie geöffnet; „Ziel öffnen“ wechselt nur die Ansicht (keine
  Änderung, ungespeichert bleibt ungespeichert); Kontrollfluss-Regeln (Rahmen, Start, Ende),
  Guards an Verzweigungen, Gabelung ohne Vereinigung ist kein Fehler, senkrechte Gabelung;
  Rücksprung-Linienführung; Kopieren/Einfügen (auch in anderes Diagramm), Löschen + Undo,
  Duplizieren behält Ziele, Duplikat eines Ziels ändert Verweise nicht; Speichern/Laden
  identisch, 3 Arten ungültiger Felder abgelehnt, fehlendes Ziel lädt mit Warnung; **alle
  Beispiele der Typen 1–12 (Dateien aus 1.3.0) laden und speichern inhaltlich unverändert**;
  Inline-Export SVG enthält echte Lebenslinien- und Nachrichtentexte, nach Bearbeiten des Ziels
  die neue Nachricht und den neuen Namen, PNG und PDF; Kommunikations- und Timing-Ziele;
  Rekursionsschutz bei manipulierten Dateien; Beispielprojekt (Verweise, Guards, 2 Schleifen,
  Gabelung/Vereinigung, Inline mit Nachrichten; Gesamtprojekt ohne Fehler).
* `tests/test_gui.py` zusätzlich (1.4.0): ref und Inline per Palette setzen, „Ziel-Diagramm“
  per Tastatur in der Auswahlliste wählen, Status/„Ziel-Diagramm öffnen“, Undo über das Menü,
  Ziel in der Diagrammliste umbenennen → Beschriftung und Auswahl folgen, Doppelklick auf die
  Inline-Interaktion öffnet das Ziel, gelöschtes Ziel → „⚠ fehlt“, Undo → „verknüpft“.
* Bildschirmfotos (offscreen) `docs/screenshot_kommunikation.png`, `docs/screenshot_timing.png`
  , `docs/screenshot_interaktionsuebersicht.png` und alle Beispielbilder wurden angesehen und
  auf Lesbarkeit geprüft.

## Gefundene und behobene Probleme während der Entwicklung

1. **PySide6 6.12.0 unter Python 3.11** stürzt nach kurzer Zeit ab („deallocating None/True“ –
   Referenzzähler-Fehler bei jedem Aufruf ohne Rückgabewert, mit Minimalbeispiel nachgewiesen).
   Lösung: `requirements.txt` installiert für Python 3.11 automatisch PySide6 6.11.3;
   `run.py` blockiert die fehlerhafte Kombination mit verständlicher Meldung.
2. **Absturz beim Beenden**, wenn die System-Zwischenablage noch UMLStudio-Daten hält
   (PySide6, unter Linux/offscreen reproduziert). Lösung: beim Beenden werden nur
   UMLStudio-Daten aus der Zwischenablage entfernt (`release_clipboard`). Folge: Nach dem
   Beenden kann man kopierte UMLStudio-Elemente nicht mehr einfügen.
3. **(1.1.0)** Beim Löschen entfernte die Zeichenfläche die Grafik gelöschter Verbindungen
   nicht in jedem Fall sofort (der Modellzustand war korrekt). Gefunden durch den neuen
   Kaskadentest; behoben in `DocumentController.apply_state`.

4. **(1.3.0)** Beschriftungen von Dauerschranken überdeckten den Zustandsverlauf → eigener
   Beschriftungsstreifen oben in jeder Lebenslinie. Ungültige Zahlen in Zahlenfeldern hätten
   Werte gelöscht → werden jetzt verworfen. Verschieben per Pfeiltaste ordnete Lebenslinien
   nicht neu an → behoben. Richtungsauswahl zeigte bei anonymen Objekten nur „objekt“ →
   zeigt jetzt `: Klasse`.

## Hinweise

* Die Testmaschine brauchte für Qt eine Bibliothek `libEGL.so.1` (Linux-spezifisch, auf Windows
  nicht relevant).
* Die manuellen Abnahmetests unter Windows stehen als Checkliste in `docs/MANUELLE_TESTS.md`
  und sind **noch nicht durchgeführt**.

## Vollständige Ausgabe (Python 3.13.5, PySide6 6.12.0)

```
============================= test session starts ==============================
platform linux -- Python 3.13.5, pytest-9.2.0, pluggy-1.7.0 -- python
rootdir: UMLStudio
configfile: pyproject.toml
collecting ... collected 176 items

tests/test_communication.py::test_type_registered_and_old_types_unchanged PASSED [  0%]
tests/test_communication.py::test_message_label[m0-1: aktivieren()] PASSED [  1%]
tests/test_communication.py::test_message_label[m1-1.2.1: status := pruefeValiditaet(daten)] PASSED [  1%]
tests/test_communication.py::test_message_label[m2-2* [i := 1..N]: aktualisiereDaten()] PASSED [  2%]
tests/test_communication.py::test_message_label[m3-3*: druckeElement()] PASSED [  2%]
tests/test_communication.py::test_message_label[m4-2 [kontostand >= preis]: bucheBetrag()] PASSED [  3%]
tests/test_communication.py::test_message_label[m5-1a: berechneX()] PASSED [  3%]
tests/test_communication.py::test_message_label[m6-ohneNummer()] PASSED  [  4%]
tests/test_communication.py::test_message_label[m7-frei: beliebiger Text] PASSED [  5%]
tests/test_communication.py::test_link_rules PASSED                      [  5%]
tests/test_communication.py::test_add_edit_reorder_remove_with_undo PASSED [  6%]
tests/test_communication.py::test_reverse_keeps_sender PASSED            [  6%]
tests/test_communication.py::test_delete_cascade_and_undo PASSED         [  7%]
tests/test_communication.py::test_copy_paste_and_duplicate_renew_ids PASSED [  7%]
tests/test_communication.py::test_save_load_roundtrip_keeps_ids PASSED   [  8%]
tests/test_communication.py::test_malformed_messages_rejected[<lambda>-Richtung] PASSED [  9%]
tests/test_communication.py::test_malformed_messages_rejected[<lambda>-Aufrufart] PASSED [  9%]
tests/test_communication.py::test_malformed_messages_rejected[<lambda>-ID fehlt] PASSED [ 10%]
tests/test_communication.py::test_malformed_messages_rejected[<lambda>-kein Text] PASSED [ 10%]
tests/test_communication.py::test_malformed_messages_rejected[<lambda>-wahr/falsch] PASSED [ 11%]
tests/test_communication.py::test_duplicate_message_id_and_bad_list_rejected PASSED [ 11%]
tests/test_communication.py::test_validation_rules PASSED                [ 12%]
tests/test_communication.py::test_layout_parallel_and_sided[500-0] PASSED [ 13%]
tests/test_communication.py::test_layout_parallel_and_sided[0-400] PASSED [ 13%]
tests/test_communication.py::test_layout_parallel_and_sided[400-400] PASSED [ 14%]
tests/test_communication.py::test_layout_parallel_and_sided[-400-300] PASSED [ 14%]
tests/test_communication.py::test_exports_with_messages PASSED           [ 15%]
tests/test_communication.py::test_example_file PASSED                    [ 15%]
tests/test_controller.py::test_new_project_is_sensible PASSED            [ 16%]
tests/test_controller.py::test_create_undo_redo PASSED                   [ 17%]
tests/test_controller.py::test_delete_cascades_and_undo_restores PASSED  [ 17%]
tests/test_controller.py::test_property_edit_and_autogrow PASSED         [ 18%]
tests/test_controller.py::test_move_moves_children_and_messages PASSED   [ 18%]
tests/test_controller.py::test_reparent_on_move_and_port_snaps PASSED    [ 19%]
tests/test_controller.py::test_connect_rules PASSED                      [ 19%]
tests/test_controller.py::test_edge_update_kind_reverse PASSED           [ 20%]
tests/test_controller.py::test_copy_paste_duplicate PASSED               [ 21%]
tests/test_controller.py::test_align_distribute_samesize_z PASSED        [ 21%]
tests/test_controller.py::test_diagram_management_undo PASSED            [ 22%]
tests/test_controller.py::test_every_kind_can_be_created_and_undone PASSED [ 22%]
tests/test_controller.py::test_project_name_undo PASSED                  [ 23%]
tests/test_controller.py::test_validation_rules PASSED                   [ 23%]
tests/test_elements_v11.py::test_palette_contains_new_elements PASSED    [ 24%]
tests/test_elements_v11.py::test_pin_snaps_to_action_border_and_moves_with_it PASSED [ 25%]
tests/test_elements_v11.py::test_horizontal_swimlane_contains_actions PASSED [ 25%]
tests/test_elements_v11.py::test_regions_are_orthogonal_and_preserve_nesting PASSED [ 26%]
tests/test_elements_v11.py::test_region_outside_composite_is_error PASSED [ 26%]
tests/test_elements_v11.py::test_collaboration_is_container PASSED       [ 27%]
tests/test_elements_v11.py::test_association_class_link_rules_and_cascade PASSED [ 27%]
tests/test_elements_v11.py::test_association_class_roundtrip_and_duplicate PASSED [ 28%]
tests/test_elements_v11.py::test_object_aggregation_composition PASSED   [ 28%]
tests/test_elements_v11.py::test_deploy_and_manifest_rules PASSED        [ 29%]
tests/test_elements_v11.py::test_new_shapes_export PASSED                [ 30%]
tests/test_export.py::test_export_all_formats[examples/00_alle_diagrammtypen.umls] PASSED [ 30%]
tests/test_export.py::test_export_all_formats[examples/01_class.umls] PASSED [ 31%]
tests/test_export.py::test_export_all_formats[examples/02_object.umls] PASSED [ 31%]
tests/test_export.py::test_export_all_formats[examples/03_package.umls] PASSED [ 32%]
tests/test_export.py::test_export_all_formats[examples/04_composite.umls] PASSED [ 32%]
tests/test_export.py::test_export_all_formats[examples/05_component.umls] PASSED [ 33%]
tests/test_export.py::test_export_all_formats[examples/06_deployment.umls] PASSED [ 34%]
tests/test_export.py::test_export_all_formats[examples/07_usecase.umls] PASSED [ 34%]
tests/test_export.py::test_export_all_formats[examples/08_sequence.umls] PASSED [ 35%]
tests/test_export.py::test_export_all_formats[examples/09_activity.umls] PASSED [ 35%]
tests/test_export.py::test_export_all_formats[examples/10_state.umls] PASSED [ 36%]
tests/test_export.py::test_export_all_formats[examples/11_communication.umls] PASSED [ 36%]
tests/test_export.py::test_export_all_formats[examples/12_timing.umls] PASSED [ 37%]
tests/test_export.py::test_export_all_formats[examples/13_interaction_overview.umls] PASSED [ 38%]
tests/test_export.py::test_png_content_not_blank PASSED                  [ 38%]
tests/test_export.py::test_empty_diagram_export_error PASSED             [ 39%]
tests/test_gui.py::test_window_starts_german PASSED                      [ 39%]
tests/test_gui.py::test_mouse_create_connect_move_resize_undo PASSED     [ 40%]
tests/test_gui.py::test_rubberband_keyboard_clipboard PASSED             [ 40%]
tests/test_gui.py::test_sequence_message_drag PASSED                     [ 41%]
tests/test_gui.py::test_property_panel_and_element_dialog PASSED         [ 42%]
tests/test_gui.py::test_open_all_examples_and_save_reopen PASSED         [ 42%]
tests/test_gui.py::test_save_failure_keeps_dirty_and_shows_german_error PASSED [ 43%]
tests/test_gui.py::test_close_asks_and_cancel_keeps_window PASSED        [ 43%]
tests/test_gui.py::test_open_corrupt_file_shows_error PASSED             [ 44%]
tests/test_gui.py::test_empty_project_placeholder PASSED                 [ 44%]
tests/test_gui.py::test_check_model_and_background_export PASSED         [ 45%]
tests/test_gui.py::test_autosave_writes_when_dirty PASSED                [ 46%]
tests/test_gui.py::test_screenshot PASSED                                [ 46%]
tests/test_gui.py::test_pdf_background_if_qtpdf_available PASSED         [ 47%]
tests/test_gui.py::test_app_main_starts_and_quits PASSED                 [ 47%]
tests/test_gui.py::test_dialogs_and_palette_per_type PASSED              [ 48%]
tests/test_gui.py::test_mouse_association_class_pin_and_region PASSED    [ 48%]
tests/test_gui.py::test_communication_message_editor_ui PASSED           [ 49%]
tests/test_gui.py::test_timing_ui_palette_table_and_drag PASSED          [ 50%]
tests/test_gui.py::test_interaction_overview_ui PASSED                   [ 50%]
tests/test_interaction_overview.py::test_type_registered_as_13th_and_not_activity PASSED [ 51%]
tests/test_interaction_overview.py::test_nodes_in_frame_move_and_resize PASSED [ 51%]
tests/test_interaction_overview.py::test_set_target_rules_and_undo PASSED [ 52%]
tests/test_interaction_overview.py::test_label_follows_rename_and_dangling_after_delete PASSED [ 52%]
tests/test_interaction_overview.py::test_external_and_empty_references PASSED [ 53%]
tests/test_interaction_overview.py::test_open_target_switches_view_only PASSED [ 53%]
tests/test_interaction_overview.py::test_control_flow_rules_and_graph_hints PASSED [ 54%]
tests/test_interaction_overview.py::test_back_edge_routed_around PASSED  [ 55%]
tests/test_interaction_overview.py::test_copy_paste_delete_duplicate_keep_references PASSED [ 55%]
tests/test_interaction_overview.py::test_save_load_roundtrip_and_malformed PASSED [ 56%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/01_class.umls] PASSED [ 56%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/02_object.umls] PASSED [ 57%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/03_package.umls] PASSED [ 57%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/04_composite.umls] PASSED [ 58%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/05_component.umls] PASSED [ 59%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/06_deployment.umls] PASSED [ 59%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/07_usecase.umls] PASSED [ 60%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/08_sequence.umls] PASSED [ 60%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/09_activity.umls] PASSED [ 61%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/10_state.umls] PASSED [ 61%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/11_communication.umls] PASSED [ 62%]
tests/test_interaction_overview.py::test_older_type_examples_roundtrip_unchanged[examples/12_timing.umls] PASSED [ 63%]
tests/test_interaction_overview.py::test_svg_text_helpers_handle_wrapped_lines PASSED [ 63%]
tests/test_interaction_overview.py::test_inline_renders_real_content_and_updates PASSED [ 64%]
tests/test_interaction_overview.py::test_timing_and_communication_targets_render PASSED [ 64%]
tests/test_interaction_overview.py::test_recursion_guard_with_manipulated_files[None] PASSED [ 65%]
tests/test_interaction_overview.py::test_recursion_guard_with_manipulated_files[26] PASSED [ 65%]
tests/test_interaction_overview.py::test_render_into_guard_unit PASSED   [ 66%]
tests/test_interaction_overview.py::test_example_project PASSED          [ 67%]
tests/test_interaction_overview.py::test_svg_helpers_on_real_windows_output PASSED [ 67%]
tests/test_model.py::test_catalog_consistent PASSED                      [ 68%]
tests/test_model.py::test_semantic_notation PASSED                       [ 68%]
tests/test_model.py::test_roundtrip_and_extra_preserved PASSED           [ 69%]
tests/test_model.py::test_descendants_and_depth PASSED                   [ 69%]
tests/test_persistence.py::test_save_load_roundtrip PASSED               [ 70%]
tests/test_persistence.py::test_examples_load[examples/00_alle_diagrammtypen.umls] PASSED [ 71%]
tests/test_persistence.py::test_examples_load[examples/01_class.umls] PASSED [ 71%]
tests/test_persistence.py::test_examples_load[examples/02_object.umls] PASSED [ 72%]
tests/test_persistence.py::test_examples_load[examples/03_package.umls] PASSED [ 72%]
tests/test_persistence.py::test_examples_load[examples/04_composite.umls] PASSED [ 73%]
tests/test_persistence.py::test_examples_load[examples/05_component.umls] PASSED [ 73%]
tests/test_persistence.py::test_examples_load[examples/06_deployment.umls] PASSED [ 74%]
tests/test_persistence.py::test_examples_load[examples/07_usecase.umls] PASSED [ 75%]
tests/test_persistence.py::test_examples_load[examples/08_sequence.umls] PASSED [ 75%]
tests/test_persistence.py::test_examples_load[examples/09_activity.umls] PASSED [ 76%]
tests/test_persistence.py::test_examples_load[examples/10_state.umls] PASSED [ 76%]
tests/test_persistence.py::test_examples_load[examples/11_communication.umls] PASSED [ 77%]
tests/test_persistence.py::test_examples_load[examples/12_timing.umls] PASSED [ 77%]
tests/test_persistence.py::test_examples_load[examples/13_interaction_overview.umls] PASSED [ 78%]
tests/test_persistence.py::test_examples_cover_all_types PASSED          [ 78%]
tests/test_persistence.py::test_atomic_save_keeps_old_file PASSED        [ 79%]
tests/test_persistence.py::test_save_into_missing_folder_fails PASSED    [ 80%]
tests/test_persistence.py::test_invalid_documents[<lambda>-keine UMLStudio] PASSED [ 80%]
tests/test_persistence.py::test_invalid_documents[<lambda>-neueren Version] PASSED [ 81%]
tests/test_persistence.py::test_invalid_documents[<lambda>-Formatversion] PASSED [ 81%]
tests/test_persistence.py::test_invalid_documents[<lambda>-unbekannter Diagrammtyp] PASSED [ 82%]
tests/test_persistence.py::test_invalid_documents[<lambda>-unbekannte Art] PASSED [ 82%]
tests/test_persistence.py::test_invalid_documents[<lambda>-positive Gr\xf6\xdfe] PASSED [ 83%]
tests/test_persistence.py::test_invalid_documents[<lambda>-Zahl erwartet] PASSED [ 84%]
tests/test_persistence.py::test_invalid_documents[<lambda>-doppelte] PASSED [ 84%]
tests/test_persistence.py::test_invalid_documents[<lambda>-fehlendes] PASSED [ 85%]
tests/test_persistence.py::test_invalid_documents[<lambda>-Container] PASSED [ 85%]
tests/test_persistence.py::test_parent_cycle_rejected PASSED             [ 86%]
tests/test_persistence.py::test_corrupt_files PASSED                     [ 86%]
tests/test_persistence.py::test_unknown_fields_survive_resave PASSED     [ 87%]
tests/test_persistence.py::test_autosave_recovery PASSED                 [ 88%]
tests/test_timing.py::test_type_registered PASSED                        [ 88%]
tests/test_timing.py::test_lanes_stack_in_frame_and_share_axis PASSED    [ 89%]
tests/test_timing.py::test_axis_mapping_and_guards PASSED                [ 89%]
tests/test_timing.py::test_set_changes_sorting_validation_undo PASSED    [ 90%]
tests/test_timing.py::test_semantic_checks PASSED                        [ 90%]
tests/test_timing.py::test_message_latency_and_rules PASSED              [ 91%]
tests/test_timing.py::test_duration_constraint_check PASSED              [ 92%]
tests/test_timing.py::test_edge_props_from_mouse_positions PASSED        [ 92%]
tests/test_timing.py::test_delete_copy_duplicate PASSED                  [ 93%]
tests/test_timing.py::test_save_load_roundtrip PASSED                    [ 93%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-endliche Zahl0] PASSED [ 94%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-endliche Zahl1] PASSED [ 94%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-endliche Zahl2] PASSED [ 95%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-ID fehlt] PASSED [ 96%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-Wechsel] PASSED [ 96%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-Zustandsliste] PASSED [ 97%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-t_end] PASSED [ 97%]
tests/test_timing.py::test_malformed_timing_files_rejected[<lambda>-receive] PASSED [ 98%]
tests/test_timing.py::test_nonfinite_json_rejected PASSED                [ 98%]
tests/test_timing.py::test_exports PASSED                                [ 99%]
tests/test_timing.py::test_examples_are_consistent PASSED                [100%]

============================= 176 passed in 5.90s ==============================
```
