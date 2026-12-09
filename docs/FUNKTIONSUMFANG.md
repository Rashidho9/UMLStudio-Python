# Funktionsumfang und ehrliche Lücken (Version 1.4.0)

Legende: ✅ umgesetzt und automatisch getestet · 🟡 umgesetzt, eingeschränkt · ❌ nicht umgesetzt

## Allgemein

| Anforderung | Status | Bemerkung |
|---|---|---|
| Python 3 + PySide6, offline, deutsche Oberfläche | ✅ | Menüs, Dialoge, Meldungen deutsch; Qt-Standardtexte über `qtbase_de` |
| Projekt mit mehreren Diagrammen (anlegen, umbenennen, duplizieren, löschen, sortieren) | ✅ | alles mit Undo |
| JSON-Dateiformat mit Version, Prüfung, stabile IDs | ✅ | siehe TECHNIK.md |
| Atomares Speichern, Fehler → Projekt bleibt „geändert“ | ✅ | |
| Nachfrage bei ungespeicherten Änderungen (Neu/Öffnen/Beenden) | ✅ | Speichern / Nicht speichern / Abbrechen |
| Automatische Sicherung + Wiederherstellung | ✅ | Intervall 60 s fest eingestellt |
| Export PNG / SVG / PDF | ✅ | ohne Auswahlmarkierung und Raster; Hintergrundbild optional |
| Undo/Redo für alle Bearbeitungen | ✅ | ein gemeinsamer Stack für das ganze Projekt |
| Einfügen, Verschieben, Größe ändern, Mehrfachauswahl, Gummiband | ✅ | Größe nur über **einen** Griff unten rechts |
| Kopieren/Ausschneiden/Einfügen (auch zwischen Diagrammen), Duplizieren, Löschen | ✅ | System-Zwischenablage mit eigenem MIME-Typ |
| Verbindungen bleiben beim Verschieben angeschlossen | ✅ | |
| Zoom, Einpassen, Pan, Raster, Am Raster ausrichten | ✅ | |
| Ausrichten, Verteilen, gleiche Größe, Vorder-/Hintergrund | ✅ | |
| Eigenschaften bearbeiten (Bereich rechts + Doppelklick-Dialog) | ✅ | |
| Text direkt auf der Zeichenfläche tippen (Inline-Editor) | ❌ | Text wird im Eigenschaftsbereich oder Dialog bearbeitet |
| Verschachtelte Container, Ports am Rand | ✅ | Zuordnung automatisch beim Ablegen (Mittelpunkt im Container); Pins rasten am Rand von Aktionen ein; Regionen nur in zusammengesetzten Zuständen |
| Modell prüfen | ✅ | Hinweise/Warnungen/Fehler, Doppelklick wählt Element |
| Linienführung | 🟡 | gerade oder automatisch rechtwinklig; **keine frei setzbaren Knickpunkte** |
| Hintergrundbild zum Nachzeichnen | 🟡 | Bilddateien; PDF nur mit `requirements-pdf.txt`; Position nur über Datei/Größe-%, nicht per Maus |
| Beispiel je Diagrammtyp | ✅ | `examples/` |
| Windows-Start / -Einrichtung | 🟡 | `.bat`-Dateien (inkl. portablem `python\python.exe`) geschrieben, **nicht auf Windows ausgeführt** |
| Installierbares Windows-Paket (EXE) | ❌ | nur `Build_EXE.bat` (PyInstaller 6.22.3, auf Linux probegebaut) vorbereitet, **unter Windows nicht gebaut, nicht getestet** |
| Automatische Erkennung aus Fotos/PDF (OCR), Codegenerierung, Cloud, Mehrbenutzer | ❌ | laut Auftrag nicht enthalten |
| Import fremder UML-Formate (XMI, draw.io …) | ❌ | laut Auftrag nicht enthalten |
| Vollständige UML-Spezifikation | ❌ | laut Auftrag nicht verlangt |

## Je Diagrammtyp

| Diagramm | Elemente | Verbindungen | Einschränkungen |
|---|---|---|---|
| Klasse | Klasse (Stereotyp, abstrakt, Attribute, Methoden, `{static}`/`{abstract}`), Schnittstelle «interface», Aufzählung «enumeration», Notiz | Assoziation, gerichtete Assoziation, Aggregation ◇, Komposition ◆, Generalisierung △, Realisierung (gestrichelt △), Abhängigkeit, Notizverbindung, Assoziationsklassen-Linie; Rollen + Multiplizitäten an beiden Enden | Assoziationsklasse ✅ (Klasse per gestrichelter Linie an die Mitte einer Assoziation/Aggregation/Komposition; je Assoziation eine); keine Template-Parameter, keine N-ären Assoziationen; Sichtbarkeit wird als Text eingegeben |
| Objekt | Objekt (unterstrichen `name : Klasse`, Attributwerte), Notiz | Link (mit Rollen), Aggregation ◇, Komposition ◆, Abhängigkeit | ein Objekt kann nicht Teil von sich selbst sein |
| Paket | Paket (Reiter, Container), Klasse, Schnittstelle, Notiz | Abhängigkeit, «import», «access», «merge» | keine Enthaltensein-Linie (⊕); Verschachtelung nur grafisch |
| Kompositionsstruktur | Strukturierte Klasse, Part (`name : Typ [mult]`), Port, Ball, Socket, Kollaboration (gestrichelte Ellipse, Container für Rollen/Parts), Notiz | Konnektor (mit Multiplizitäten), Delegation «delegate», Assembly, Schnittstellenanbindung | keine Kollaborationsverwendung (Collaboration Use) mit Rollenbindungen |
| Komponente | Komponente (Symbol, Container), Port, Ball, Socket, Artefakt, Notiz | Assembly, Schnittstellenanbindung, Delegation, Abhängigkeit, «use», Realisierung, «manifest» (Artefakt → Komponente) | Ball/Socket sind eigene kleine Elemente (keine kombinierte Ball-Socket-Form) |
| Verteilung | Knoten (3D, Stereotyp), Gerät «device», Ausführungsumgebung «executionEnvironment», Artefakt, Komponente | Kommunikationspfad, «deploy» (nur Artefakt → Knoten/Gerät/Ausführungsumgebung), «manifest» (nur vom Artefakt aus), Abhängigkeit | Verteilung auch grafisch durch Verschachteln |
| Anwendungsfall | Akteur (Strichmännchen), Anwendungsfall (Ellipse, Erweiterungspunkte), Systemgrenze | Assoziation (mit Multiplizitäten), «include», «extend» (Bedingung), Generalisierung | Akteur nur als Strichmännchen |
| Sequenz | Lebenslinie (Kopf + gestrichelte Linie, Länge einstellbar), Akteur-Lebenslinie, Aktivierungsbalken (rasten ein, verschachtelt versetzt), kombiniertes Fragment (alt/opt/loop/par/break/critical/neg/ref/seq/strict, Operanden mit Trennlinien), Zerstörung ✕ | synchron (gefüllte Spitze), asynchron (offen), Antwort (gestrichelt), Erzeugung «create» (endet am Kopf), Selbstnachricht | Nachrichten werden senkrecht per Maus verschoben; **keine** automatische Nummerierung, keine Gates, keine verlorenen/gefundenen Nachrichten, Lebenslinien werden bei Erzeugung nicht automatisch nach unten gesetzt |
| Aktivität | Start, Aktion, Verzweigung/Zusammenführung ◇, Gabelung/Vereinigung (Balken), Objektknoten `[Zustand]`, Signal senden, Ereignis annehmen, Endknoten, Ablaufende ⊗, Swimlane senkrecht und waagerecht, Pin (`name : Typ`, rastet am Rand von Aktion/Signal senden/Ereignis annehmen ein und bewegt sich mit) | Kontrollfluss, Objektfluss mit `[Guard]` (auch Pin → Pin) | keine Unterbrechungsbereiche, keine Aktivitätsrahmen, keine Ein-/Ausgabe-Unterscheidung bei Pins (nur über Flussrichtung), keine mehrdimensionalen (Matrix-)Swimlanes |
| Kommunikation (neu 1.3.0) | Objekt / Rolle (`name : Klasse` unterstrichen, anonym `: Klasse`, „Multiobjekt (gestapelt)“), Notiz | Kommunikationslink (durchgezogen, ohne Pfeilspitzen), Notizverbindung; **Nachrichten am Link**: Liste je Link, je Nachricht Richtung (A → B / B → A), synchron (gefüllte Spitze) / asynchron (offene Spitze), Sequenznummer (frei, z. B. `1.2.1`, `1a`), Iteration `*`, Bedingung `[ ]`, Rückgabe `x :=`, Operation, Argumente oder freier Text; hinzufügen, entfernen, bearbeiten, umsortieren (alles Undo) | Nummern werden **nicht** automatisch umnummeriert (nur Vorschlag beim Hinzufügen, Prüfung auf doppelte Nummern); **keine** Umwandlung Kommunikation ⇄ Sequenz; Nachrichtenblöcke *verschiedener* Links können sich bei engen Layouts überlappen; Beschriftungen nicht frei verschiebbar |
| Timing (neu 1.3.0) | Timing-Rahmen mit **linearer** Zeitachse (von/bis, Achsenmarken, Einheit, relative Zeitmarken `t1 = 100`), Zustands-Lebenslinie (Zustandsliste, Stufenverlauf, Wechseldauer 0 = senkrecht, sonst schräg), Wertverlauf-Lebenslinie (Sechseck-Abschnitte mit Wert), Wechseltabelle Zeit/Zustand-Wert/Ereignis, Notiz | Zeitnachricht (Sende- → Empfangszeit, schräg bei Latenz, senkrecht bei gleicher Zeit), Dauerschranke (Maßpfeil, `{d ≤ …}` automatisch oder eigener Text, Mindest-/Höchstdauer, rot bei Verletzung), Zeitpunktschranke `{t = …}`, Notizverbindung | **nur lineare** Achse (keine Achsenbrüche/logarithmisch); ein Rahmen = eine Achse, Lebenslinien nur untereinander; Prüfung von Schranken **nur numerisch** (Abstand t2 − t1 gegen Mindest-/Höchstdauer) – freie Ausdrücke wie `{d < 2·t1}` werden angezeigt, aber **nicht ausgewertet**; **keine** Echtzeit-Verifikation, keine Simulation, keine Ableitung aus Zustandsautomaten; Zustandsnamen nicht umbenennbar (Wechsel mit altem Namen werden rot und als Fehler gemeldet) |
| Interaktionsübersicht (neu 1.4.0) | Interaktionsrahmen (sd, Container), Startknoten, Interaktionsreferenz (ref), Inline-Interaktion (zeigt den **echten** Inhalt des Ziels verkleinert, auch in PNG/SVG/PDF), Verzweigung / Zusammenführung, Gabelung / Vereinigung (waagerecht oder – durch Größe – senkrecht), Endknoten, Ablaufende, Notiz | Kontrollfluss mit `[Guard]` (Rücksprünge rechtwinklig rechts außen herum), Notizverbindung | Ziele nur **Sequenz-, Kommunikations- und Timingdiagramme desselben Projekts** (Auswahl über stabile ID); freier Name nur als Text (wird nie als Datei/Adresse geöffnet, nicht geprüft); Inline-Inhalt wird nur im Ziel-Diagramm bearbeitet (nicht direkt im Knoten); Vorschau wird nur verkleinert, nie vergrößert, kleine Schrift kann bei großen Zielen unlesbar werden; **keine** Argumente/Gates an `ref`, keine Lebenslinienliste `lifelines …` im Kopf, keine Interaktionsoperanden; Prüfung nur einfach (fehlende/ungültige Ziele, fehlende Ein-/Ausgänge, fehlende Guards an Verzweigungen, fehlende Start-/Endknoten) – **kein** Beweis, dass Guards sich ausschließen, dass jeder Pfad endet oder Gabelungen korrekt vereinigt werden; Gabelung ohne Vereinigung ist erlaubt; Rücksprung-Linienführung ist einfach (kann bei mehreren Schleifen übereinander liegen) |
| Zustand | Start, Zustand (entry/do/exit), zusammengesetzter Zustand mit orthogonalen Regionen (Schaltfläche „Region hinzufügen“; Regionen gestrichelt getrennt, volle Breite, Inhalte bleiben verschachtelt), Auswahl ◇, Gabelung/Vereinigung, Historie H/H*, Endzustand | Transition `Ereignis [Guard] / Effekt`, Selbsttransition | Regionen nur untereinander (nicht nebeneinander); Höhe einzelner Regionen über ihre Größe-Eigenschaft; keine Ein-/Austrittspunkte |

## Bekannte Einschränkungen

* Container (Paket, Swimlane, Fragment …) werden am **Rahmen oder der Kopfzeile** ausgewählt;
  ein Klick ins Innere startet die Gummiband-Auswahl.
* Größe ändern nur am Griff unten rechts; kein proportionales Skalieren.
* Beschriftungen von Verbindungen werden automatisch platziert und können sich bei engen
  Layouts überlappen (nicht frei verschiebbar).
* Kein Drucken direkt aus dem Programm (Umweg: PDF exportieren).
* Getestet nur unter Linux (headless). **Windows wurde nicht getestet**; Schriftart und
  Darstellung können sich leicht unterscheiden.
