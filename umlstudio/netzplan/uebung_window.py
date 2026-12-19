"""Fenster „Netzplan üben“: Aufgabe als Liste, Knoten und Pfeile selbst zeichnen,
FAZ/FEZ/SAZ/SEZ/GP/FP selbst eintragen, kritischen Pfad selbst markieren, dann „Prüfen“.

Hinweis: Dieser Teil wurde von einem KI-Assistenten geschrieben.
"""
from __future__ import annotations

import math
import os
from typing import Dict, Optional, Tuple

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QAction, QBrush, QColor, QFont, QFontMetricsF, QKeySequence, QPainter,
                           QPainterPath, QPainterPathStroker, QPen, QPolygonF)
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFileDialog, QGraphicsEllipseItem,
                               QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsProxyWidget, QGraphicsScene, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QListWidget, QMainWindow, QMenu, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from umlstudio.export import ExportError, export_pdf, export_png, export_svg
from umlstudio.netzplan.model import (Netzplan, NetzplanFehler, Vorgang, beispiel, fmt,
                                      vorgaenger_liste, zahl)
from umlstudio.netzplan.uebung import (FALSCH, FELDER, FILE_EXTENSION, LEER, LOESUNG, RICHTIG,
                                       Pruefung, Uebung, lade_uebung, soll_pfeile,
                                       speichere_uebung, zufallsaufgabe)
from umlstudio.netzplan.window import NetzplanView
from umlstudio.netzplan.navigation import (NAV_HILFE, NavigationsLeiste,
                                                wenn_nicht_tippt)
from umlstudio.ui import dialogs

FILTER = f"Netzplan-Übung (*{FILE_EXTENSION});;Alle Dateien (*)"
SPALTEN = ["Nr", "Name", "Dauer", "Vorgänger"]

W = 216.0          # Breite eines Knotens
H_KOPF = 28.0      # Zeile Nr | Name | kritisch
H_MITTE = 28.0     # Zeile Dauer | GP | FP
H_BOX = H_KOPF + H_MITTE
H_AUSSEN = 24.0    # Platz für FAZ/FEZ oben und SAZ/SEZ unten
W_NR = 40.0
FELD_W, FELD_H = 56.0, 20.0
D = W / 3

ROT = QColor("#c00000")
BLAU = QColor("#1f3a68")

STIL = {None: "background:white;", LEER: "background:#eeeeee;", RICHTIG: "background:#c8f2c2;",
        FALSCH: "background:#f7c0c0;", LOESUNG: "background:#fff0a0;"}
STATUS_TEXT = {LEER: "leer", RICHTIG: "richtig", FALSCH: "falsch", LOESUNG: "Lösung angezeigt"}

ANLEITUNG = """Netzplan üben – so geht es

1. Aufgabe wählen: Datei → Beispiel-Aufgabe, Zufallsaufgabe oder links selbst eintippen
   (Nr, Name, Dauer, Vorgänger mit Komma getrennt).
2. Knoten zeichnen: Vorgang in der Liste markieren und „Knoten setzen“, oder Doppelklick auf
   eine freie Stelle, oder Rechtsklick → „Knoten hier setzen“. Knoten mit der Maus verschieben.
3. Pfeile zeichnen: am blauen Punkt rechts am Knoten ziehen und auf dem Nachfolger loslassen
   (oder Rechtsklick auf den Knoten → „Pfeil zu …“).
4. Rechnen: in jedem Knoten FAZ, FEZ (oben), GP, FP (Mitte), SAZ, SEZ (unten) eintragen und
   „krit.“ anhaken, wenn der Vorgang auf dem kritischen Pfad liegt.
5. „Prüfen“ (F5): grün = richtig, rot = falsch, grau = leer, gelb = Lösung angezeigt.
   Beim 1. Fehler eines Feldes gibt es nur einen Hinweis zur Rechenregel,
   beim 2. Fehler (anderer falscher Wert) wird die Lösung eingetragen.
6. Löschen: Knoten oder Pfeil anklicken und Entf drücken (oder Rechtsklick).

Rechenregeln:
   FAZ = größter FEZ aller Vorgänger (ohne Vorgänger: 0)     FEZ = FAZ + Dauer
   SEZ = kleinster SAZ aller Nachfolger (Ende: Projektende)    SAZ = SEZ − Dauer
   GP = SAZ − FAZ          FP = kleinster FAZ der Nachfolger − FEZ
   Kritisch: alle Vorgänge mit GP = 0
""" + NAV_HILFE.format(tabelle="Aufgabenliste") + """"""


def _knoten_von(item) -> Optional["UeKnotenItem"]:
    while item is not None and not isinstance(item, UeKnotenItem):
        item = item.parentItem()
    return item


class AnkerItem(QGraphicsEllipseItem):
    """Blauer Punkt rechts am Knoten: daran ziehen, um einen Pfeil zu zeichnen."""

    def __init__(self, knoten: "UeKnotenItem"):
        super().__init__(-7, -7, 14, 14, knoten)
        self.knoten = knoten
        self.setPos(W, H_BOX / 2)
        self.setBrush(QBrush(QColor("#5b9bd5")))
        self.setPen(QPen(QColor("white"), 1.5))
        self.setCursor(Qt.CrossCursor)
        self.setToolTip("Ziehen und auf dem Nachfolger loslassen: Pfeil zeichnen")
        self.setZValue(5)
        self._linie: Optional[QGraphicsLineItem] = None

    def mousePressEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            ev.ignore()
            return
        start = self.scenePos()
        self._linie = QGraphicsLineItem(QLineF(start, start))
        self._linie.setPen(QPen(QColor("#5b9bd5"), 2, Qt.DashLine))
        self.scene().addItem(self._linie)
        ev.accept()

    def mouseMoveEvent(self, ev):
        if self._linie is not None:
            self._linie.setLine(QLineF(self.scenePos(), ev.scenePos()))

    def mouseReleaseEvent(self, ev):
        sc = self.scene()
        if self._linie is not None:
            sc.removeItem(self._linie)
            self._linie = None
        ziel = None
        for it in sc.items(ev.scenePos()):
            k = _knoten_von(it)
            if k is not None and k is not self.knoten:
                ziel = k
                break
        if ziel is not None:
            von, nach, fenster = self.knoten.nr, ziel.nr, self.knoten.fenster
            QTimer.singleShot(0, lambda: fenster.pfeil_hinzufuegen(von, nach))  # später: Szene wird neu gebaut


class UeKnotenItem(QGraphicsItem):
    """Ein Übungsknoten mit Eingabefeldern."""

    def __init__(self, fenster: "UebungFenster", nr: str):
        super().__init__()
        self.fenster = fenster
        self.nr = nr
        self.export_mode = False
        self.pfeile = []
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
                      | QGraphicsItem.ItemSendsGeometryChanges)
        self.setCursor(Qt.OpenHandCursor)
        self.setZValue(2)
        self.edits: Dict[str, QLineEdit] = {}
        orte = {"faz": QPointF(0, -H_AUSSEN + 2), "fez": QPointF(W - FELD_W, -H_AUSSEN + 2),
                "saz": QPointF(0, H_BOX + 2), "sez": QPointF(W - FELD_W, H_BOX + 2),
                "gp": QPointF(D + (D - FELD_W) / 2, H_KOPF + 4),
                "fp": QPointF(2 * D + (D - FELD_W) / 2, H_KOPF + 4)}
        for feld in FELDER:
            e = QLineEdit()
            e.setFixedSize(int(FELD_W), int(FELD_H))
            e.setAlignment(Qt.AlignCenter)
            e.setPlaceholderText(feld.upper())
            e.setObjectName(f"{nr}_{feld}")
            e.textEdited.connect(lambda t, f=feld: self.fenster.eingabe(self.nr, f, t))
            px = QGraphicsProxyWidget(self)
            px.setWidget(e)
            px.setPos(orte[feld])
            self.edits[feld] = e
        self.krit = QCheckBox("krit.")
        self.krit.setToolTip("Anhaken, wenn der Vorgang auf dem kritischen Pfad liegt")
        self.krit.clicked.connect(lambda an: self.fenster.kritisch_gesetzt(self.nr, an))
        px = QGraphicsProxyWidget(self)
        px.setWidget(self.krit)
        px.setPos(W - 56, 4)
        self.anker = AnkerItem(self)
        self.aktualisiere()

    # Modell-Zugriff
    def _k(self):
        return self.fenster.uebung.knoten[self.nr]

    def _v(self) -> Vorgang:
        return self.fenster.uebung.aufgabe.finde(self.nr)

    def aktualisiere(self):
        """Texte und Farben aus dem Modell übernehmen."""
        k = self._k()
        for feld, e in self.edits.items():
            text = k.werte.get(feld, "")
            if e.text() != text:
                e.setText(text)
            self.setze_stil(feld)
            gesperrt = feld in k.geloest   # angezeigte Lösung nicht mehr ändern
            e.setReadOnly(gesperrt)
        self.krit.setChecked(k.kritisch)
        st = k.status.get("kritisch")
        self.krit.setStyleSheet(STIL.get(st, STIL[None]) if st else "")
        self.krit.setEnabled("kritisch" not in k.geloest)
        self.update()

    def setze_stil(self, feld: str):
        k = self._k()
        st = k.status.get(feld)
        e = self.edits[feld]
        e.setStyleSheet(STIL.get(st, STIL[None]) + "border:1px solid #8890a0;")
        e.setToolTip(f"{feld.upper()}: " + (STATUS_TEXT.get(st, "noch nicht geprüft")))

    def boundingRect(self) -> QRectF:
        return QRectF(-4, -H_AUSSEN - 4, W + 14, H_BOX + 2 * H_AUSSEN + 8)

    def box(self) -> QRectF:
        return QRectF(self.pos(), QPointF(self.pos().x() + W, self.pos().y() + H_BOX))

    def paint(self, p: QPainter, _opt, _w=None):
        k = self._k()
        v = self._v()
        farbe = ROT if k.kritisch else BLAU        # rot = vom Lernenden als kritisch markiert
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(farbe, 2.0 if k.kritisch else 1.4))
        p.setBrush(QBrush(QColor("white")))
        p.drawRect(QRectF(0, 0, W, H_BOX))
        p.drawLine(QPointF(0, H_KOPF), QPointF(W, H_KOPF))
        p.drawLine(QPointF(W_NR, 0), QPointF(W_NR, H_KOPF))
        p.drawLine(QPointF(D, H_KOPF), QPointF(D, H_BOX))
        p.drawLine(QPointF(2 * D, H_KOPF), QPointF(2 * D, H_BOX))
        fett = QFont(p.font())
        fett.setPointSizeF(10)
        fett.setBold(True)
        normal = QFont(p.font())
        normal.setPointSizeF(9.5)
        p.setPen(QColor("black"))
        p.setFont(fett)
        p.drawText(QRectF(0, 0, W_NR, H_KOPF), Qt.AlignCenter, self.nr)
        p.setFont(normal)
        name_w = W - W_NR - 64
        name = QFontMetricsF(normal).elidedText(v.name if v else "", Qt.ElideRight, name_w)
        p.drawText(QRectF(W_NR + 4, 0, name_w, H_KOPF), Qt.AlignVCenter | Qt.AlignLeft, name)
        p.drawText(QRectF(0, H_KOPF, D, H_MITTE), Qt.AlignCenter, fmt(v.dauer) if v else "")
        if self.isSelected() and not self.export_mode:
            p.setPen(QPen(QColor("#2a7ae2"), 1, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(-3, -3, W + 6, H_BOX + 6))

    def set_export_mode(self, on: bool):
        self.export_mode = on
        self.anker.setVisible(not on)
        for feld, e in self.edits.items():
            e.setPlaceholderText("" if on else feld.upper())   # Platzhalter nicht exportieren
        self.update()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for pf in self.pfeile:
                pf.aktualisiere()
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        self.fenster.position(self.nr, self.pos().x(), self.pos().y())

    def contextMenuEvent(self, ev):
        f, nr = self.fenster, self.nr
        menu = QMenu()
        a_krit = menu.addAction("Als kritisch markieren")
        a_krit.setCheckable(True)
        a_krit.setChecked(self._k().kritisch)
        ziele = menu.addMenu("Pfeil zu …")
        aktionen = {}
        for ziel in f.uebung.knoten:
            if ziel != nr:
                aktionen[ziele.addAction(ziel)] = ziel
        ziele.setEnabled(bool(aktionen))
        a_weg = menu.addAction("Knoten entfernen")
        gewaehlt = menu.exec(ev.screenPos())
        if gewaehlt is a_krit:
            an = a_krit.isChecked()
            QTimer.singleShot(0, lambda: f.kritisch_gesetzt(nr, an))
        elif gewaehlt is a_weg:
            QTimer.singleShot(0, lambda: f.knoten_entfernen(nr))
        elif gewaehlt in aktionen:
            ziel = aktionen[gewaehlt]
            QTimer.singleShot(0, lambda: f.pfeil_hinzufuegen(nr, ziel))


class UePfeilItem(QGraphicsPathItem):
    def __init__(self, fenster, von: UeKnotenItem, nach: UeKnotenItem, status: Optional[str]):
        super().__init__()
        self.fenster, self.von, self.nach, self.status = fenster, von, nach, status
        self.export_mode = False
        farbe = {"richtig": QColor("#1b7f2a"), "zuviel": ROT}.get(status, QColor("#333333"))
        pen = QPen(farbe, 1.8)
        if status == "zuviel":
            pen.setStyle(Qt.DashLine)
        self.setPen(pen)
        self.setBrush(QBrush(farbe))
        self.setFlags(QGraphicsItem.ItemIsSelectable)
        self.setZValue(1)
        von.pfeile.append(self)
        nach.pfeile.append(self)
        self.aktualisiere()

    def aktualisiere(self):
        a, b = self.von.box(), self.nach.box()
        if b.left() >= a.right() - 1:
            start = QPointF(a.right() + 7, a.center().y())   # hinter dem blauen Punkt
            ende = QPointF(b.left(), b.center().y())
        else:
            richtung = b.center() - a.center()
            start, ende = _rand(a, richtung), _rand(b, -richtung)
        path = QPainterPath(start)
        path.lineTo(ende)
        winkel = math.atan2(ende.y() - start.y(), ende.x() - start.x())
        basis = QPointF(ende.x() - 11 * math.cos(winkel), ende.y() - 11 * math.sin(winkel))
        quer = QPointF(-math.sin(winkel) * 5, math.cos(winkel) * 5)
        path.addPolygon(QPolygonF([ende, basis + quer, basis - quer, ende]))
        self.setPath(path)

    def shape(self):
        s = QPainterPathStroker()
        s.setWidth(10)   # breiter Klickbereich
        return s.createStroke(self.path())

    def paint(self, p, opt, w=None):
        if self.isSelected() and not self.export_mode:
            p.setPen(QPen(QColor("#2a7ae2"), 5))
            p.drawPath(self.path())
        super().paint(p, opt, w)

    def contextMenuEvent(self, ev):
        menu = QMenu()
        a = menu.addAction(f"Pfeil {self.von.nr} → {self.nach.nr} löschen")
        if menu.exec(ev.screenPos()) is a:
            f, von, nach = self.fenster, self.von.nr, self.nach.nr
            QTimer.singleShot(0, lambda: f.pfeil_entfernen(von, nach))


def _rand(r: QRectF, richtung: QPointF) -> QPointF:
    dx, dy = richtung.x(), richtung.y()
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return r.center()
    tx = (r.width() / 2) / abs(dx) if abs(dx) > 1e-9 else math.inf
    ty = (r.height() / 2) / abs(dy) if abs(dy) > 1e-9 else math.inf
    t = min(tx, ty)
    return QPointF(r.center().x() + dx * t, r.center().y() + dy * t)


class UeScene(QGraphicsScene):
    def __init__(self, fenster: "UebungFenster"):
        super().__init__(fenster)
        self.fenster = fenster
        self.knoten: Dict[str, UeKnotenItem] = {}
        self.pfeile = []

    def baue(self):
        """Zeichnet alles aus dem Modell neu."""
        self.clear()
        self.knoten, self.pfeile = {}, []
        u = self.fenster.uebung
        for nr, k in u.knoten.items():
            it = UeKnotenItem(self.fenster, nr)
            it.setPos(k.x, k.y)
            self.addItem(it)
            self.knoten[nr] = it
        for von, nach in u.pfeile:
            pf = UePfeilItem(self.fenster, self.knoten[von], self.knoten[nach],
                             self.fenster.pfeil_status.get((von, nach)))
            self.addItem(pf)
            self.pfeile.append(pf)
        self.setSceneRect(self.itemsBoundingRect().united(QRectF(0, 0, 1200, 700)))

    def mouseDoubleClickEvent(self, ev):
        if not self.items(ev.scenePos()):
            pos = ev.scenePos()
            QTimer.singleShot(0, lambda: self.fenster.knoten_setzen(None, pos))
            return
        super().mouseDoubleClickEvent(ev)

    def contextMenuEvent(self, ev):
        if self.items(ev.scenePos()):
            super().contextMenuEvent(ev)
            return
        offen = self.fenster.uebung.nicht_gesetzt()
        menu = QMenu()
        sub = menu.addMenu("Knoten hier setzen")
        aktionen = {sub.addAction(nr): nr for nr in offen}
        sub.setEnabled(bool(offen))
        gewaehlt = menu.exec(ev.screenPos())
        if gewaehlt in aktionen:
            nr, pos = aktionen[gewaehlt], ev.scenePos()
            QTimer.singleShot(0, lambda: self.fenster.knoten_setzen(nr, pos))

    def keyPressEvent(self, ev):
        if isinstance(self.focusItem(), QGraphicsProxyWidget):
            super().keyPressEvent(ev)       # Eingabe in ein Feld
            return
        if ev.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            QTimer.singleShot(0, self.fenster.auswahl_loeschen)
            return
        super().keyPressEvent(ev)

    # für umlstudio.export
    def set_export_mode(self, on: bool):
        for it in self.knoten.values():
            it.set_export_mode(on)
        for pf in self.pfeile:
            pf.export_mode = on
            pf.update()

    def background_item(self):
        return None

    def content_rect(self) -> QRectF:
        return self.itemsBoundingRect()


class UebungFenster(QMainWindow):
    def __init__(self, aufgabe: Optional[Netzplan] = None, parent=None, als_tab: bool = False):
        super().__init__(parent)
        self.als_tab = als_tab
        self._titel_callback = None
        self._schliessen_callback = None
        self._aktionen = []
        if als_tab:
            self.setWindowFlags(Qt.Widget)
        else:
            self.setAttribute(Qt.WA_DeleteOnClose)
            self.resize(1400, 820)
        self.uebung = Uebung(aufgabe or beispiel())
        self.pfad: Optional[str] = None
        self.pfeil_status: Dict[Tuple[str, str], str] = {}
        self.letzte_pruefung: Optional[Pruefung] = None
        self._baue_oberflaeche()
        self._baue_menue()
        self._alles_neu()
        self.setWindowModified(False)
        self._titel()

    # ------------------------------------------------------------ Aufbau
    def _baue_oberflaeche(self):
        links = QWidget()
        lay = QVBoxLayout(links)
        lay.addWidget(QLabel("<b>Aufgabe</b> (wie in der Klausur – hier selbst eintippen "
                             "oder über das Menü Datei laden)"))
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
        lay.addWidget(self.tabelle, 3)
        zeile = QHBoxLayout()
        self.b_zeile = QPushButton("Zeile hinzufügen")
        self.b_zeile_weg = QPushButton("Zeile löschen")
        self.b_setzen = QPushButton("Knoten setzen")
        self.b_setzen.setToolTip("Den markierten (oder nächsten) Vorgang als Knoten zeichnen")
        for b in (self.b_zeile, self.b_zeile_weg, self.b_setzen):
            zeile.addWidget(b)
        lay.addLayout(zeile)
        self.b_zeile.clicked.connect(self.zeile_hinzufuegen)
        self.b_zeile_weg.clicked.connect(self.zeile_loeschen)
        self.b_setzen.clicked.connect(lambda: self.knoten_setzen())
        self.aufgabe_fehler = QLabel()
        self.aufgabe_fehler.setWordWrap(True)
        self.aufgabe_fehler.setStyleSheet("color:#b00")
        lay.addWidget(self.aufgabe_fehler)
        hinweis = QLabel("Zeichnen: Doppelklick auf freie Fläche = Knoten setzen · am blauen "
                         "Punkt ziehen = Pfeil · Entf = löschen · F1 = Anleitung")
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet("color:#555")
        lay.addWidget(hinweis)
        zeile2 = QHBoxLayout()
        self.b_pruefen = QPushButton("Prüfen")
        self.b_pruefen.setStyleSheet("font-weight:bold")
        self.b_loesung = QPushButton("Lösung anzeigen …")
        self.b_leeren = QPushButton("Eingaben löschen …")
        for b in (self.b_pruefen, self.b_loesung, self.b_leeren):
            zeile2.addWidget(b)
        lay.addLayout(zeile2)
        self.b_pruefen.clicked.connect(self.pruefen)
        self.b_loesung.clicked.connect(lambda: self.loesung_anzeigen(frage=True))
        self.b_leeren.clicked.connect(lambda: self.eingaben_loeschen(frage=True))
        self.ergebnis = QLabel("Noch nicht geprüft.")
        self.ergebnis.setWordWrap(True)
        lay.addWidget(self.ergebnis)
        self.meldungen = QListWidget()
        self.meldungen.setWordWrap(True)
        lay.addWidget(self.meldungen, 2)

        self.scene = UeScene(self)
        self.view = NetzplanView(self.scene)
        self.split = split = QSplitter(Qt.Horizontal)
        self.links = links
        split.addWidget(links)
        split.addWidget(self.view)
        split.setSizes([440, 960])
        self.setCentralWidget(split)
        self.nav = NavigationsLeiste(self, self.view, links, split, "Aufgabenliste")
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
        m.addAction(self._act("Neue leere Aufgabe", lambda: self.neue_aufgabe(
            Netzplan("Neue Aufgabe")), "Ctrl+N"))
        m.addAction(self._act("Beispiel-Aufgabe (Unterricht, 33 Tage)",
                              lambda: self.neue_aufgabe(beispiel())))
        m.addAction(self._act("Zufallsaufgabe", lambda: self.neue_aufgabe(zufallsaufgabe()),
                              "Ctrl+R"))
        m.addSeparator()
        m.addAction(self._act("Ö&ffnen …", self.oeffnen_dialog, "Ctrl+O"))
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
        m = mb.addMenu("&Übung")
        m.addAction(self._act("Knoten setzen", lambda: self.knoten_setzen(), "Ctrl+K"))
        m.addAction(self._act("Prüfen", self.pruefen, "F5"))
        m.addAction(self._act("Lösung anzeigen …", lambda: self.loesung_anzeigen(frage=True)))
        m.addAction(self._act("Eingaben löschen …", lambda: self.eingaben_loeschen(frage=True)))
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
        self.a_tabelle_zeigen = self._act("Aufgabenliste ein-/ausblenden", self.nav.tabelle_umschalten, "F9")
        m.addAction(self.a_minimap)
        m.addAction(self.a_tabelle_zeigen)
        m = mb.addMenu("&Hilfe")
        m.addAction(self._act("Anleitung Übungsmodus", lambda: dialogs.TextDialog(
            "Netzplan üben", ANLEITUNG, self).exec(), "F1"))

    def tab_titel(self) -> str:
        name = os.path.basename(self.pfad) if self.pfad else self.uebung.aufgabe.name
        stern = " *" if self.isWindowModified() else ""
        return f"Übung – {name}{stern}"

    def _melde_titel(self):
        if self._titel_callback is not None:
            self._titel_callback(self)

    def setWindowModified(self, modified: bool):
        super().setWindowModified(modified)
        self._melde_titel()

    def _titel(self):
        name = os.path.basename(self.pfad) if self.pfad else self.uebung.aufgabe.name
        self.setWindowTitle(f"Netzplan üben – {name}[*] – UMLStudio")
        self._melde_titel()

    def _geaendert(self):
        self.setWindowModified(True)

    def _alles_neu(self):
        self.fuelle_tabelle()
        self._pruefe_aufgabe()
        self.scene.baue()

    # ------------------------------------------------------------ Aufgabe (Tabelle)
    def fuelle_tabelle(self):
        a = self.uebung.aufgabe
        self.tabelle.blockSignals(True)
        self.tabelle.setRowCount(len(a.vorgaenge))
        for i, v in enumerate(a.vorgaenge):
            for j, t in enumerate([v.nr, v.name, fmt(v.dauer), ", ".join(v.vorgaenger)]):
                it = self.tabelle.item(i, j)
                if it is None:
                    self.tabelle.setItem(i, j, QTableWidgetItem(t))
                elif it.text() != t:
                    it.setText(t)
        self.tabelle.blockSignals(False)

    def _pruefe_aufgabe(self) -> bool:
        fehler = self.uebung.aufgabe.pruefe()
        self.aufgabe_fehler.setText("Aufgabe fehlerhaft: " + " ".join(fehler) if fehler else "")
        return not fehler

    def setze_zelle(self, zeile: int, spalte: int, text: str):
        self.tabelle.item(zeile, spalte).setText(text)

    def _zelle_geaendert(self, item: QTableWidgetItem):
        a = self.uebung.aufgabe
        zeile, spalte = item.row(), item.column()
        if not 0 <= zeile < len(a.vorgaenge):
            return
        v = a.vorgaenge[zeile]
        text = item.text().strip()
        umbenannt = None
        if spalte == 0:
            alt = v.nr
            v.nr = text
            if alt and text and alt != text:
                for w in a.vorgaenge:
                    w.vorgaenger = [text if p == alt else p for p in w.vorgaenger]
                umbenannt = (alt, text)
        elif spalte == 1:
            v.name = text
        elif spalte == 2:
            try:
                v.dauer = zahl(text)
            except NetzplanFehler as exc:
                self.aufgabe_fehler.setText(str(exc))
                self.fuelle_tabelle()
                return
        else:
            v.vorgaenger = vorgaenger_liste(text)
        self.uebung.aufgabe_angepasst(umbenannt)
        self.pfeil_status = {}
        self._geaendert()
        self.fuelle_tabelle()
        self._pruefe_aufgabe()
        self.scene.baue()

    def zeile_hinzufuegen(self):
        a = self.uebung.aufgabe
        a.vorgaenge.append(Vorgang(a.neue_nr(), "Neuer Vorgang", 1, []))
        self._geaendert()
        self._alles_neu()
        self.tabelle.selectRow(len(a.vorgaenge) - 1)

    def zeile_loeschen(self):
        a = self.uebung.aufgabe
        zeilen = sorted({i.row() for i in self.tabelle.selectedIndexes()})
        if not zeilen:
            return
        weg = {a.vorgaenge[i].nr for i in zeilen}
        a.vorgaenge = [v for i, v in enumerate(a.vorgaenge) if i not in zeilen]
        for v in a.vorgaenge:
            v.vorgaenger = [p for p in v.vorgaenger if p not in weg]
        self.uebung.aufgabe_angepasst()
        self._geaendert()
        self._alles_neu()

    def neue_aufgabe(self, netz: Netzplan):
        if self._darf_verwerfen():
            self.setze_uebung(Uebung(netz), None)

    # ------------------------------------------------------------ Zeichnen
    def _freie_position(self) -> QPointF:
        i = 0
        belegt = [(k.x, k.y) for k in self.uebung.knoten.values()]
        while True:
            x = 40 + (i % 4) * (W + 90)
            y = 50 + (i // 4) * (H_BOX + 2 * H_AUSSEN + 60)
            if all(abs(x - bx) > W / 2 or abs(y - by) > H_BOX for bx, by in belegt):
                return QPointF(x, y)
            i += 1

    def knoten_setzen(self, nr: Optional[str] = None, pos: Optional[QPointF] = None):
        """Zeichnet einen Knoten. Ohne nr: markierte Zeile, sonst nächster freier Vorgang."""
        offen = self.uebung.nicht_gesetzt()
        if nr is None:
            zeilen = sorted({i.row() for i in self.tabelle.selectedIndexes()})
            gewaehlt = [self.uebung.aufgabe.vorgaenge[z].nr for z in zeilen
                        if z < len(self.uebung.aufgabe.vorgaenge)]
            gewaehlt = [n for n in gewaehlt if n in offen]
            nr = gewaehlt[0] if gewaehlt else (offen[0] if offen else None)
        if nr is None:
            self.statusBar().showMessage("Alle Vorgänge sind schon gezeichnet.", 4000)
            return None
        if pos is None:
            pos = self._freie_position()
        else:
            pos = QPointF(pos.x() - W / 2, pos.y() - H_BOX / 2)   # Mitte an die Klickstelle
        try:
            self.uebung.knoten_setzen(nr, pos.x(), pos.y())
        except NetzplanFehler as exc:
            self.statusBar().showMessage(str(exc), 5000)
            return None
        self._geaendert()
        self.scene.baue()
        return nr

    def knoten_entfernen(self, nr: str):
        self.uebung.knoten_entfernen(nr)
        self.pfeil_status = {p: s for p, s in self.pfeil_status.items() if nr not in p}
        self._geaendert()
        self.scene.baue()

    def pfeil_hinzufuegen(self, von: str, nach: str) -> bool:
        ok = self.uebung.pfeil_hinzufuegen(von, nach)
        if ok:
            self._geaendert()
            self.scene.baue()
        else:
            self.statusBar().showMessage(f"Pfeil {von} → {nach} gibt es schon.", 4000)
        return ok

    def pfeil_entfernen(self, von: str, nach: str):
        self.uebung.pfeil_entfernen(von, nach)
        self.pfeil_status.pop((von, nach), None)
        self._geaendert()
        self.scene.baue()

    def auswahl_loeschen(self):
        knoten = [it.nr for it in self.scene.selectedItems() if isinstance(it, UeKnotenItem)]
        pfeile = [(it.von.nr, it.nach.nr) for it in self.scene.selectedItems()
                  if isinstance(it, UePfeilItem)]
        for p in pfeile:
            self.uebung.pfeil_entfernen(*p)
            self.pfeil_status.pop(p, None)
        for nr in knoten:
            self.uebung.knoten_entfernen(nr)
        if knoten or pfeile:
            self._geaendert()
            self.scene.baue()

    def position(self, nr: str, x: float, y: float):
        k = self.uebung.knoten.get(nr)
        if k is not None and (k.x != x or k.y != y):
            k.x, k.y = x, y
            self._geaendert()

    # ------------------------------------------------------------ Rechnen (Eingaben)
    def eingabe(self, nr: str, feld: str, text: str):
        self.uebung.eingabe(nr, feld, text)
        self._geaendert()
        it = self.scene.knoten.get(nr)
        if it is not None:
            it.setze_stil(feld)

    def setze_eingabe(self, nr: str, feld: str, text: str):
        """Wie eine Eingabe von Hand (auch für Tests)."""
        e = self.scene.knoten[nr].edits[feld]
        e.setText(text)
        self.eingabe(nr, feld, text)

    def kritisch_gesetzt(self, nr: str, an: bool):
        if nr not in self.uebung.knoten:
            return
        self.uebung.setze_kritisch(nr, an)
        self._geaendert()
        it = self.scene.knoten.get(nr)
        if it is not None:
            it.aktualisiere()

    # ------------------------------------------------------------ Prüfen / Lösung
    def pruefen(self) -> Optional[Pruefung]:
        try:
            e = self.uebung.pruefe()
        except NetzplanFehler as exc:
            self.ergebnis.setText("Prüfen nicht möglich – die Aufgabe ist fehlerhaft:")
            self.meldungen.clear()
            self.meldungen.addItems(str(exc).split("\n"))
            return None
        self.letzte_pruefung = e
        self.pfeil_status = {p: "richtig" for p in e.pfeile_richtig}
        self.pfeil_status.update({p: "zuviel" for p in e.pfeile_zuviel})
        a = self.uebung.aufgabe
        self.ergebnis.setText(e.zusammenfassung(len(a.vorgaenge), len(soll_pfeile(a))))
        self.ergebnis.setStyleSheet("color:#1b7f2a; font-weight:bold" if e.alles_richtig else "")
        self.meldungen.clear()
        self.meldungen.addItems(e.meldungen)
        self._geaendert()
        self.scene.baue()
        return e

    def loesung_anzeigen(self, frage: bool = True):
        if frage and not dialogs.ask_yes_no(
                self, "Lösung anzeigen",
                "Wirklich die komplette Lösung anzeigen?\n\nAlle Knoten, Pfeile und Werte werden "
                "eingetragen. Versuche es vorher lieber selbst und nutze „Prüfen“.",
                "Lösung anzeigen", "Abbrechen"):
            return
        try:
            self.uebung.loesung_anzeigen(abstand_x=W + 90, abstand_y=H_BOX + 2 * H_AUSSEN + 60)
        except NetzplanFehler as exc:
            dialogs.error(self, "Lösung nicht möglich", str(exc))
            return
        self.pfeil_status = {}
        self._geaendert()
        self.scene.baue()
        self.ergebnis.setText("Lösung angezeigt (gelbe Felder).")
        self.meldungen.clear()
        self.view.einpassen()

    def eingaben_loeschen(self, frage: bool = True):
        if frage and not dialogs.ask_yes_no(self, "Eingaben löschen",
                                            "Alle eingetragenen Werte, Markierungen und "
                                            "Prüfergebnisse löschen? Knoten und Pfeile bleiben.",
                                            "Löschen", "Abbrechen"):
            return
        self.uebung.eingaben_loeschen()
        self.pfeil_status = {}
        self._geaendert()
        self.scene.baue()
        self.ergebnis.setText("Noch nicht geprüft.")
        self.meldungen.clear()

    # ------------------------------------------------------------ Datei
    def _darf_verwerfen(self) -> bool:
        if not self.isWindowModified():
            return True
        antwort = dialogs.ask_save_changes(self, self.uebung.aufgabe.name)
        if antwort == "save":
            return self.speichern()
        return antwort == "discard"

    def setze_uebung(self, u: Uebung, pfad: Optional[str]):
        self.uebung, self.pfad = u, pfad
        self.pfeil_status = {}
        self.letzte_pruefung = None
        self._alles_neu()
        self.ergebnis.setText("Noch nicht geprüft.")
        self.ergebnis.setStyleSheet("")
        self.meldungen.clear()
        self.setWindowModified(False)
        self._titel()

    def oeffnen_dialog(self):
        if not self._darf_verwerfen():
            return
        pfad, _ = QFileDialog.getOpenFileName(self, "Übung öffnen",
                                              os.path.dirname(self.pfad or ""), FILTER)
        if pfad:
            self.oeffnen(pfad)

    def oeffnen(self, pfad: str) -> bool:
        try:
            u = lade_uebung(pfad)
        except NetzplanFehler as exc:
            dialogs.error(self, "Öffnen fehlgeschlagen", str(exc))
            return False
        self.setze_uebung(u, pfad)
        self.view.einpassen()
        return True

    def speichern(self) -> bool:
        return self.speichern_nach(self.pfad) if self.pfad else self.speichern_unter()

    def speichern_unter(self) -> bool:
        vorschlag = self.pfad or (self.uebung.aufgabe.name + FILE_EXTENSION)
        pfad, _ = QFileDialog.getSaveFileName(self, "Übung speichern", vorschlag, FILTER)
        if not pfad:
            return False
        if not pfad.lower().endswith(FILE_EXTENSION):
            pfad = (pfad[:-5] if pfad.lower().endswith(".json") else pfad) + FILE_EXTENSION
        return self.speichern_nach(pfad)

    def speichern_nach(self, pfad: str) -> bool:
        try:
            speichere_uebung(self.uebung, pfad)
        except NetzplanFehler as exc:
            dialogs.error(self, "Speichern fehlgeschlagen", str(exc))
            return False
        self.pfad = pfad
        self.setWindowModified(False)
        self._titel()
        self.statusBar().showMessage(f"Gespeichert: {pfad}", 5000)
        return True

    def exportieren(self, fmt_: str):
        basis = (self.pfad[:-len(FILE_EXTENSION)] if self.pfad and self.pfad.endswith(
            FILE_EXTENSION) else self.uebung.aufgabe.name)
        filter_ = {"png": "PNG-Bild (*.png)", "svg": "SVG-Grafik (*.svg)",
                   "pdf": "PDF-Dokument (*.pdf)"}[fmt_]
        pfad, _ = QFileDialog.getSaveFileName(self, "Übung exportieren", f"{basis}.{fmt_}",
                                              filter_)
        if pfad:
            if not pfad.lower().endswith("." + fmt_):
                pfad += "." + fmt_
            self.exportiere_nach(fmt_, pfad)

    def exportiere_nach(self, fmt_: str, pfad: str) -> bool:
        try:
            if fmt_ == "png":
                export_png(self.scene, pfad)
            elif fmt_ == "svg":
                export_svg(self.scene, pfad, title=self.uebung.aufgabe.name)
            else:
                export_pdf(self.scene, pfad, title=self.uebung.aufgabe.name)
        except ExportError as exc:
            dialogs.error(self, "Export fehlgeschlagen", str(exc))
            return False
        self.statusBar().showMessage(f"Exportiert: {pfad}", 5000)
        return True

    def closeEvent(self, ev):
        if not self._darf_verwerfen():
            ev.ignore()
            return
        ev.accept()
        if self._schliessen_callback is not None:
            self._schliessen_callback(self)
