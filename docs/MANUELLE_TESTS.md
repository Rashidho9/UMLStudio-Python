# Manuelle Abnahmetests unter Windows (Checkliste)

Status: **noch nicht durchgeführt** (Entwicklung und automatische Tests erfolgten unter Linux).
Bitte nach der Einrichtung auf dem Windows-PC abhaken.

| Nr. | Test | Erwartung | OK? |
|---|---|---|---|
| 1 | `Setup_Windows.bat` doppelklicken | `.venv` wird erstellt, PySide6 installiert, „Fertig“ | ☐ |
| 2 | `Start_UMLStudio.bat` doppelklicken | Hauptfenster „Neues Projekt – Unbenannt – UMLStudio“, leeres Klassendiagramm | ☐ |
| 3 | Ohne Internet starten | Programm startet normal | ☐ |
| 4 | Palette „Klasse“ → zweimal auf Fläche klicken, „Generalisierung“ ziehen | zwei Klassen, Linie mit leerem Dreieck | ☐ |
| 5 | Klasse verschieben | Linie bleibt angeschlossen | ☐ |
| 6 | Größe am Griff unten rechts ändern | Größe ändert sich, Undo macht es rückgängig | ☐ |
| 7 | Doppelklick → Attribute/Methoden eintragen, `{static}` testen | Text erscheint, statisch unterstrichen | ☐ |
| 8 | Strg+C, Strg+V, Strg+D, Entf, Strg+Z, Strg+Y | funktionieren | ☐ |
| 9 | Jeden der 13 Diagrammtypen anlegen und je 2 Elemente + 1 Verbindung setzen | Elemente in typischer UML-Form | ☐ |
| 10 | Sequenz: Nachricht senkrecht ziehen | Nachricht bewegt sich | ☐ |
| 11 | Klasse in Paket ziehen, Paket verschieben | Klasse wandert mit | ☐ |
| 12 | Speichern unter `C:\Users\rashi\Documents\test.umls`, schließen, öffnen | alles wieder da | ☐ |
| 13 | PNG, SVG, PDF exportieren und öffnen | vollständig, lesbar, ohne Auswahlrahmen | ☐ |
| 14 | Änderung machen, Fenster schließen | Frage „Speichern / Nicht speichern / Abbrechen“ | ☐ |
| 15 | Speichern in schreibgeschützten Ordner (z. B. `C:\Windows`) | deutsche Fehlermeldung, Titel behält `*` | ☐ |
| 16 | Beschädigte Datei öffnen (Textdatei in `.umls` umbenennen) | Meldung „Öffnen fehlgeschlagen“, kein Absturz | ☐ |
| 17 | Änderung machen, 70 s warten, Programm im Task-Manager beenden, neu starten | Frage „Wiederherstellung“ | ☐ |
| 18 | Hintergrundbild (Foto eines Diagramms) laden, nachzeichnen | Bild halbtransparent hinter den Elementen | ☐ |
| 19 | `examples\00_alle_diagrammtypen.umls` öffnen | alle 13 Diagrammtypen sichtbar (21 Diagramme: Aktivität zweimal, Timing dreimal, Interaktionsübersicht mit 5 Zieldiagrammen) | ☐ |
| 20 | `python\python.exe -m pytest` (bzw. `.venv\Scripts\python.exe -m pytest`) | alle Tests bestanden | ☐ |
| 21 | Aktivität: Aktion setzen, „Pin“ wählen und auf den Rand klicken; Aktion verschieben | Pin sitzt am Rand und wandert mit | ☐ |
| 22 | Aktivität: „Aktivitätsbereich waagerecht“ setzen, Aktion hineinlegen, Bereich verschieben | Aktion wandert mit | ☐ |
| 23 | Zustand: zusammengesetzten Zustand mit Unterzustand anlegen, „Region hinzufügen (orthogonal)“ | zwei gestrichelt getrennte Regionen, Unterzustand in Region 1 | ☐ |
| 24 | Klasse: zwei Klassen + Assoziation, dritte Klasse, Werkzeug „Assoziationsklasse“ von der dritten Klasse auf die Linie ziehen | gestrichelte Linie zur Mitte der Assoziation | ☐ |
| 26 | Kommunikation: zwei Objekte + Kommunikationslink, Link wählen, „Nachricht hinzufügen“ zweimal, zweite auf „B → A“ und „asynchron“ | zwei Pfeile auf gegenüberliegenden Seiten des Links, gefüllte bzw. offene Spitze | ☐ |
| 27 | Kommunikation: Link löschen, Strg+Z | Link und Nachrichten wieder da | ☐ |
| 28 | Timing: Timing-Rahmen setzen, zwei Zustands-Lebenslinien hineinklicken | Lebenslinien untereinander in voller Breite, gemeinsame Zeitachse unten | ☐ |
| 29 | Timing: in „Verlauf (Wechsel)“ Zeile hinzufügen, Zeit 40 eintragen; dann Zustand „XYZ“ eintragen | Stufe bei 40; bei „XYZ“ rote Meldung, alter Wert bleibt | ☐ |
| 30 | Timing: „Zeitnachricht“ von Linie 1 bei t≈40 zu Linie 2 bei t≈60 ziehen | schräger Pfeil; Sende-/Empfangszeit in den Eigenschaften | ☐ |
| 31 | Timing: „Dauerschranke“ auf einer Linie ziehen, „Höchstdauer“ kleiner als die Dauer setzen | Maßpfeil wird rot, „Modell prüfen“ meldet „Zeitschranke verletzt“ | ☐ |
| 32 | `examples\13_interaction_overview.umls` öffnen | Rahmen „sd Bestellabwicklung“, ref-Knoten, Inline „sd Beleg senden“ mit Lebenslinien und Pfeilen | ☐ |
| 33 | Doppelklick auf „ref Login“ | Sequenzdiagramm „Login“ wird angezeigt; Titel behält `*`, falls ungespeichert | ☐ |
| 34 | In „Beleg senden“ eine Nachricht hinzufügen, zurück zur Übersicht | Inline-Vorschau zeigt die neue Nachricht | ☐ |
| 35 | Diagramm „Zahlung“ in der Liste umbenennen | ref-Knoten zeigt den neuen Namen | ☐ |
| 36 | Diagramm „Zahlung“ löschen, „Modell prüfen“, dann Strg+Z | Knoten rot „(fehlt)“, Warnung; nach Undo wieder verknüpft | ☐ |
| 37 | Neuen ref-Knoten setzen, rechts „Ziel-Diagramm“ wählen, „Ziel-Diagramm öffnen“ | Zuordnung sichtbar, Ziel wird geöffnet | ☐ |
| 38 | Übersicht als PNG, SVG, PDF exportieren | Inline-Inhalt (Lebenslinien, Nachrichten) ist in allen drei Dateien zu sehen | ☐ |
| 25 | PyCharm: Interpreter = `python\python.exe` (System Interpreter), `run.py` starten | Programm startet | ☐ |
