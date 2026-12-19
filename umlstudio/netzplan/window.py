"""Fenster „Netzplan“: Vorgänge in einer Tabelle eingeben/korrigieren, Netzplan
berechnen und zeichnen, speichern (.netz.json) und exportieren (PNG/SVG/PDF).

Hinweis: Dieser Teil wurde von einem KI-Assistenten geschrieben.
"""
from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QGraphicsView, QHBoxLayout,
                               QHeaderView, QLabel, QMainWindow, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from umlstudio.export import ExportError, export_pdf, export_png, export_svg
from umlstudio.netzplan.model import (FILE_EXTENSION, Netzplan, NetzplanFehler, Vorgang,
                                      beispiel, fmt, lade, speichere, vorgaenger_liste, zahl)
from umlstudio.netzplan.scene import NetzplanScene
from umlstudio.netzplan.navigation import (NAV_HILFE, NavigationsLeiste, NavigationsView,
                                                wenn_nicht_tippt)
from umlstudio.ui import dialogs

FILTER = f"Netzplan (*{FILE_EXTENSION});;Alle Dateien (*)"
SPALTEN = ["Nr", "Name", "Dauer", "Vorgänger"]

HILFE = """Netzplan (Vorgangsknoten-Netzplan)

1. Links in der Tabelle die Vorgänge eintragen:
   Nr (z. B. A), Name, Dauer (Zahl, z. B. Tage) und Vorgänger (mit Komma getrennt, z. B. „B, C“).
   Ein Vorgang ohne Vorgänger beginnt am Projektstart.
2. Jede Änderung wird sofort neu berechnet und gezeichnet.
   Fehler (unbekannter Vorgänger, Kreis, negative Dauer) stehen rot unter der Tabelle.
3. Knoten kann man mit der Maus verschieben. „Automatisch anordnen“ setzt alles zurück.

Felder eines Knotens:
   oben links FAZ (frühester Anfang), oben rechts FEZ (frühestes Ende)
   Kopfzeile: Nr | Vorgangsname
   Mitte: Dauer | GP (Gesamtpuffer) | FP (freier Puffer)
   unten links SAZ (spätester Anfang), unten rechts SEZ (spätestes Ende)

Rechnung:
   FAZ = größter FEZ der Vorgänger, FEZ = FAZ + Dauer
   SEZ = kleinster SAZ der Nachfolger (Ende: Projektdauer), SAZ = SEZ − Dauer
   GP = SAZ − FAZ, FP = kleinster FAZ der Nachfolger − FEZ
   Kritischer Pfad (rot): alle Vorgänge mit GP = 0
""" + NAV_HILFE.format(tabelle="Tabelle")


class NetzplanView(NavigationsView):
    """Zeichenfläche des Tabellen-Modus (Navigation siehe navigation.py)."""


class NetzplanFenster(QMainWindow):
    def __init__(self, netz: Optional[Netzplan] = None, parent=None, als_tab: bool = False):
        super().__init__(parent)
        self.als_tab = als_tab
        self._titel_callback = None
        self._schliessen_callback = None
        self._uebung_callback = None
        self._aktionen = []
        if als_tab:
            self.setWindowFlags(Qt.Widget)
        else:
            self.setAttribute(Qt.WA_DeleteOnClose)
            self.resize(1300, 760)
        self.netz = netz or Netzplan("Neuer Netzplan")
        self.pfad: Optional[str] = None
        self.berechnung = None
        self._baue_oberflaeche()
        self._baue_menue()
        self.fuelle_tabelle()
        self.neu_berechnen()
        self.setWindowModified(False)
        self._titel()
        QTimer.singleShot(0, self.view.einpassen)  # nach dem Anzeigen einpassen

    # ------------------------------------------------------------ Aufbau
    def _baue_oberflaeche(self):
        links = QWidget()
        lay = QVBoxLayout(links)
        lay.addWidget(QLabel("<b>Vorgänge</b> (Doppelklick zum Ändern)"))
        self.tabelle = QTableWidget(0, len(SPALTEN))
        self.tabelle.setHorizontalHeaderLabels(SPALTEN)
        kopf = self.tabelle.horizontalHeader()
        kopf.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        kopf.setSectionResizeMode(1, QHeaderView.Stretch)
        kopf.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        kopf.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabelle.itemChanged.connect(self._zelle_geaendert)
        lay.addWidget(self.tabelle)
        zeile = QHBoxLayout()
        self.b_neu = QPushButton("Vorgang hinzufügen")
        self.b_weg = QPushButton("Vorgang löschen")
        self.b_anordnen = QPushButton("Automatisch anordnen")
        for b in (self.b_neu, self.b_weg, self.b_anordnen):
            zeile.addWidget(b)
        lay.addLayout(zeile)
        self.b_neu.clicked.connect(self.vorgang_hinzufuegen)
        self.b_weg.clicked.connect(self.vorgang_loeschen)
        self.b_anordnen.clicked.connect(self.automatisch_anordnen)
        self.fehler = QLabel()
        self.fehler.setWordWrap(True)
        self.fehler.setStyleSheet("color:#b00")
        lay.addWidget(self.fehler)
        self.ergebnis = QLabel()
        self.ergebnis.setWordWrap(True)
        lay.addWidget(self.ergebnis)
        hinweis = QLabel("Vorgänger mit Komma trennen, z. B. „B, C“. Dauer als Zahl.")
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet("color:#555")
        lay.addWidget(hinweis)

        self.scene = NetzplanScene(self)
        self.scene.position_geaendert = self._position_geaendert
        self.view = NetzplanView(self.scene)
        self.split = split = QSplitter(Qt.Horizontal)
        self.links = links
        split.addWidget(links)
        split.addWidget(self.view)
        split.setSizes([430, 870])
        self.setCentralWidget(split)
        self.nav = NavigationsLeiste(self, self.view, links, split, "Tabelle")
        self.addToolBar(self.nav)

    def _act(self, text, slot, shortcut=None, checkable=False):
        a = QAction(text, self)
        if shortcut:
            if isinstance(shortcut, (list, tuple)):
                a.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                a.setShortcut(QKeySequence(shortcut))
            a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
            self.addAction(a)
        a.setCheckable(checkable)
        a.triggered.connect(slot)
        self._aktionen.append(a)
        return a

    def setze_aktionen_aktiv(self, aktiv: bool):
        for a in self._aktionen:
            a.setEnabled(aktiv)

    def _baue_menue(self):
        mb = self.menuBar()
        m = mb.addMenu("&Datei")
        m.addAction(self._act("&Neuer Netzplan", self.neu, "Ctrl+N"))
        m.addAction(self._act("Ö&ffnen …", self.oeffnen_dialog, "Ctrl+O"))
        m.addAction(self._act("Beispiel laden (Unterricht, 33 Tage)", self.beispiel_laden))
        m.addAction(self._act("Übungsmodus: selbst zeichnen und rechnen …", self.uebung_oeffnen,
                              None if self.als_tab else "Ctrl+Shift+U"))
        m.addSeparator()
        m.addAction(self._act("&Speichern", self.speichern, "Ctrl+S"))
        m.addAction(self._act("Speichern &unter …", self.speichern_unter, "Ctrl+Shift+S"))
        m.addSeparator()
        exp = m.addMenu("Exportieren")
        exp.addAction(self._act("Als &PNG exportieren …", lambda: self.exportieren("png")))
        exp.addAction(self._act("Als &SVG exportieren …", lambda: self.exportieren("svg")))
        exp.addAction(self._act("Als P&DF exportieren …", lambda: self.exportieren("pdf")))
        m.addSeparator()
        m.addAction(self._act("Tab schließen" if self.als_tab else "Fenster schließen",
                              self.close, "Ctrl+W"))
        m = mb.addMenu("&Bearbeiten")
        m.addAction(self._act("Vorgang hinzufügen", self.vorgang_hinzufuegen, "Ctrl+Ins"))
        m.addAction(self._act("Vorgang löschen", self.vorgang_loeschen, "Ctrl+Del"))
        m.addAction(self._act("Netzplan umbenennen …", self.umbenennen))
        m.addSeparator()
        m.addAction(self._act("Automatisch anordnen", self.automatisch_anordnen, "Ctrl+L"))
        m = mb.addMenu("&Ansicht")
        m.addAction(self._act("Vergrößern", self.view.vergroessern, ["Ctrl++", "Ctrl+="]))
        m.addAction(self._act("Verkleinern", self.view.verkleinern, "Ctrl+-"))
        m.addAction(self._act("Originalgröße (100 %)", self.view.originalgroesse, "Ctrl+0"))
        m.addSeparator()
        self.a_alles = self._act("Alles anzeigen", wenn_nicht_tippt(self.view.einpassen),
                                 ["F", "Ctrl+Shift+F"])
        self.a_anfang = self._act("Zum Anfang der Zeichnung",
                                  wenn_nicht_tippt(self.view.zum_anfang), "Home")
        self.a_ende = self._act("Zum Ende der Zeichnung", wenn_nicht_tippt(self.view.zum_ende),
                                "End")
        for a in (self.a_alles, self.a_anfang, self.a_ende):
            m.addAction(a)
        m.addSeparator()
        self.a_minimap = self._act("Übersichtskarte anzeigen", self.nav.a_minimap.toggle,
                                   checkable=True)
        self.a_minimap.setChecked(True)
        self.nav.a_minimap.toggled.connect(self.a_minimap.setChecked)
        self.a_tabelle_zeigen = self._act("Tabelle ein-/ausblenden", self.nav.tabelle_umschalten, "F9")
        m.addAction(self.a_minimap)
        m.addAction(self.a_tabelle_zeigen)
        m = mb.addMenu("&Hilfe")
        m.addAction(self._act("Netzplan – Erklärung", lambda: dialogs.TextDialog(
            "Netzplan", HILFE, self).exec(), "F1"))

    def tab_titel(self) -> str:
        name = os.path.basename(self.pfad) if self.pfad else self.netz.name
        stern = " *" if self.isWindowModified() else ""
        return f"Netzplan – {name}{stern}"

    def _melde_titel(self):
        if self._titel_callback is not None:
            self._titel_callback(self)

    def setWindowModified(self, modified: bool):
        super().setWindowModified(modified)
        self._melde_titel()

    def _titel(self):
        name = os.path.basename(self.pfad) if self.pfad else self.netz.name
        self.setWindowTitle(f"Netzplan – {name}[*] – UMLStudio")
        self._melde_titel()

    def _geaendert(self):
        self.setWindowModified(True)

    # ------------------------------------------------------------ Tabelle
    def fuelle_tabelle(self):
        self.tabelle.blockSignals(True)
        self.tabelle.setRowCount(len(self.netz.vorgaenge))
        for i, v in enumerate(self.netz.vorgaenge):
            werte = [v.nr, v.name, fmt(v.dauer), ", ".join(v.vorgaenger)]
            for j, t in enumerate(werte):
                it = self.tabelle.item(i, j)
                if it is None:
                    self.tabelle.setItem(i, j, QTableWidgetItem(t))
                elif it.text() != t:
                    it.setText(t)   # vorhandene Zelle nur ändern (nicht ersetzen)
        self.tabelle.blockSignals(False)
        self.b_weg.setEnabled(bool(self.netz.vorgaenge))

    def _zelle_geaendert(self, item: QTableWidgetItem):
        """Eine Zelle wurde geändert: Modell anpassen und neu berechnen."""
        zeile, spalte = item.row(), item.column()
        if not 0 <= zeile < len(self.netz.vorgaenge):
            return
        v = self.netz.vorgaenge[zeile]
        text = item.text().strip()
        if spalte == 0:
            alt = v.nr
            v.nr = text
            if alt and text and alt != text:   # Umbenennen: Verweise der Nachfolger mitändern
                for w in self.netz.vorgaenge:
                    w.vorgaenger = [text if p == alt else p for p in w.vorgaenger]
        elif spalte == 1:
            v.name = text
        elif spalte == 2:
            try:
                v.dauer = zahl(text)
            except NetzplanFehler as exc:
                self.fehler.setText(str(exc))
                self.fuelle_tabelle()   # alten Wert wieder anzeigen
                return
        else:
            v.vorgaenger = vorgaenger_liste(text)
        self._geaendert()
        self.fuelle_tabelle()
        self.neu_berechnen()

    def setze_zelle(self, zeile: int, spalte: int, text: str):
        """Ändert eine Zelle wie bei einer Eingabe (auch für Tests)."""
        self.tabelle.item(zeile, spalte).setText(text)

    def _ausgewaehlte_zeilen(self):
        return sorted({i.row() for i in self.tabelle.selectedIndexes()})

    def vorgang_hinzufuegen(self):
        zeilen = self._ausgewaehlte_zeilen()
        vor = [self.netz.vorgaenge[zeilen[-1]].nr] if zeilen else []   # Vorschlag: markierte Zeile
        v = Vorgang(self.netz.neue_nr(), "Neuer Vorgang", 1, vor)
        self.netz.vorgaenge.append(v)
        self._geaendert()
        self.fuelle_tabelle()
        self.neu_berechnen()
        self.tabelle.selectRow(len(self.netz.vorgaenge) - 1)

    def vorgang_loeschen(self):
        zeilen = self._ausgewaehlte_zeilen()
        if not zeilen and self.netz.vorgaenge:
            zeilen = [len(self.netz.vorgaenge) - 1]
        if not zeilen:
            return
        weg = {self.netz.vorgaenge[i].nr for i in zeilen}
        self.netz.vorgaenge = [v for i, v in enumerate(self.netz.vorgaenge) if i not in zeilen]
        for v in self.netz.vorgaenge:   # Verweise auf gelöschte Vorgänge entfernen
            v.vorgaenger = [p for p in v.vorgaenger if p not in weg]
        self._geaendert()
        self.fuelle_tabelle()
        self.neu_berechnen()
        self.statusBar().showMessage("Gelöscht: " + ", ".join(sorted(weg)), 5000)

    def automatisch_anordnen(self):
        for v in self.netz.vorgaenge:
            v.x = v.y = None
        self._geaendert()
        self.neu_berechnen()
        self.view.einpassen()

    def umbenennen(self):
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Netzplan umbenennen", "Name:", text=self.netz.name)
        if ok and name.strip():
            self.netz.name = name.strip()
            self._geaendert()
            self._titel()
            self.neu_berechnen()

    # ------------------------------------------------------------ Rechnen / Zeichnen
    def neu_berechnen(self) -> bool:
        try:
            b = self.netz.berechne()
        except NetzplanFehler as exc:
            self.berechnung = None
            self.fehler.setText(str(exc))
            self.ergebnis.setText("")
            self.scene.clear()
            self.scene.knoten, self.scene.pfeile = {}, []
            self.scene.legende = self.scene.legende_knoten = None
            return False
        self.berechnung = b
        self.fehler.setText("")
        pfad = " → ".join(b.kritischer_pfad) or "–"
        self.ergebnis.setText(f"<b>Projektdauer:</b> {fmt(b.projektdauer)} &nbsp; "
                              f"<span style='color:#c00000'><b>Kritischer Pfad:</b> {pfad}</span>")
        self.scene.zeige(self.netz, b)
        return True

    def _position_geaendert(self, nr, x, y):
        v = self.netz.finde(nr)
        if v is not None and (v.x != x or v.y != y):
            v.x, v.y = x, y
            self._geaendert()

    # ------------------------------------------------------------ Datei
    def _darf_verwerfen(self) -> bool:
        if not self.isWindowModified():
            return True
        antwort = dialogs.ask_save_changes(self, self.netz.name)
        if antwort == "save":
            return self.speichern()
        return antwort == "discard"

    def setze_netzplan(self, netz: Netzplan, pfad: Optional[str]):
        self.netz, self.pfad = netz, pfad
        self.fuelle_tabelle()
        self.neu_berechnen()
        self.setWindowModified(False)
        self._titel()
        self.view.einpassen()

    def neu(self):
        if self._darf_verwerfen():
            self.setze_netzplan(Netzplan("Neuer Netzplan"), None)

    def beispiel_laden(self):
        if self._darf_verwerfen():
            self.setze_netzplan(beispiel(), None)

    def oeffnen_dialog(self):
        if not self._darf_verwerfen():
            return
        pfad, _ = QFileDialog.getOpenFileName(self, "Netzplan öffnen",
                                              os.path.dirname(self.pfad or ""), FILTER)
        if pfad:
            self.oeffnen(pfad)

    def oeffnen(self, pfad: str) -> bool:
        try:
            netz = lade(pfad)
        except NetzplanFehler as exc:
            dialogs.error(self, "Öffnen fehlgeschlagen", str(exc))
            return False
        self.setze_netzplan(netz, pfad)
        return True

    def speichern(self) -> bool:
        if not self.pfad:
            return self.speichern_unter()
        return self.speichern_nach(self.pfad)

    def speichern_unter(self) -> bool:
        vorschlag = self.pfad or (self.netz.name + FILE_EXTENSION)
        pfad, _ = QFileDialog.getSaveFileName(self, "Netzplan speichern", vorschlag, FILTER)
        if not pfad:
            return False
        if not pfad.lower().endswith(FILE_EXTENSION):
            pfad = os.path.splitext(pfad)[0] + FILE_EXTENSION if pfad.lower().endswith(
                ".json") else pfad + FILE_EXTENSION
        return self.speichern_nach(pfad)

    def speichern_nach(self, pfad: str) -> bool:
        try:
            speichere(self.netz, pfad)
        except NetzplanFehler as exc:
            dialogs.error(self, "Speichern fehlgeschlagen", str(exc))
            return False
        self.pfad = pfad
        self.setWindowModified(False)
        self._titel()
        self.statusBar().showMessage(f"Gespeichert: {pfad}", 5000)
        return True

    def exportieren(self, fmt_: str):
        if self.berechnung is None:
            dialogs.error(self, "Export nicht möglich",
                          "Der Netzplan enthält Fehler. Bitte zuerst die Fehler korrigieren.")
            return
        basis = os.path.splitext(self.pfad)[0].removesuffix(".netz") if self.pfad else self.netz.name
        filter_ = {"png": "PNG-Bild (*.png)", "svg": "SVG-Grafik (*.svg)",
                   "pdf": "PDF-Dokument (*.pdf)"}[fmt_]
        pfad, _ = QFileDialog.getSaveFileName(self, "Netzplan exportieren",
                                              f"{basis}.{fmt_}", filter_)
        if pfad:
            if not pfad.lower().endswith("." + fmt_):
                pfad += "." + fmt_
            self.exportiere_nach(fmt_, pfad)

    def exportiere_nach(self, fmt_: str, pfad: str) -> bool:
        try:
            if fmt_ == "png":
                export_png(self.scene, pfad)
            elif fmt_ == "svg":
                export_svg(self.scene, pfad, title=self.netz.name)
            else:
                export_pdf(self.scene, pfad, title=self.netz.name)
        except ExportError as exc:
            dialogs.error(self, "Export fehlgeschlagen", str(exc))
            return False
        self.statusBar().showMessage(f"Exportiert: {pfad}", 5000)
        return True

    def uebung_oeffnen(self):
        """Öffnet den Übungsmodus mit dieser Aufgabe (ohne Positionen und ohne Ergebnisse)."""
        from umlstudio.netzplan.model import Netzplan
        from umlstudio.netzplan.uebung_window import UebungFenster
        aufgabe = Netzplan.from_dict(self.netz.to_dict())
        for v in aufgabe.vorgaenge:
            v.x = v.y = None
        ziel = aufgabe if aufgabe.vorgaenge else None
        if self._uebung_callback is not None:
            return self._uebung_callback(ziel)
        fenster = UebungFenster(ziel)
        offen = self.__dict__.setdefault("_uebungen", set())  # Referenz halten
        offen.add(fenster)
        fenster.destroyed.connect(lambda _=None, f=fenster: offen.discard(f))
        fenster.show()
        return fenster

    def closeEvent(self, ev):
        if not self._darf_verwerfen():
            ev.ignore()
            return
        ev.accept()
        if self._schliessen_callback is not None:
            self._schliessen_callback(self)
