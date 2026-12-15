"""Zeichnen eines Netzplans: Vorgangsknoten mit 7 Feldern, Pfeile, Legende.

Aufbau eines Knotens (wie im Schulbuch):

        FAZ                FEZ
      +------+-------------------+
      |  Nr  |  Vorgangsname     |
      +------+------+------------+
      | Dauer|  GP  |    FP      |
      +------+------+------------+
        SAZ                SEZ

Hinweis: Dieser Teil wurde von einem KI-Assistenten geschrieben.
"""
from __future__ import annotations

import math
from typing import Callable, Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsTextItem

from umlstudio.netzplan.model import Berechnung, Netzplan, Vorgang, fmt

W = 200.0          # Breite eines Knotens
H_KOPF = 28.0      # Zeile Nr | Name
H_MITTE = 26.0     # Zeile Dauer | GP | FP
H_BOX = H_KOPF + H_MITTE
H_TEXT = 18.0      # Platz für FAZ/FEZ oben und SAZ/SEZ unten
W_NR = 44.0        # Breite des Nr-Feldes
ABSTAND_X = 80.0   # Abstand zwischen den Spalten
ABSTAND_Y = 50.0   # Abstand zwischen den Zeilen
RAND = 40.0

ROT = QColor("#c00000")        # kritisch
BLAU = QColor("#1f3a68")       # nicht kritisch
GRAU = QColor("#666666")


class VorgangItem(QGraphicsItem):
    """Ein Vorgangsknoten. Kann mit der Maus verschoben werden."""

    def __init__(self, nr: str, texte: Dict[str, str], kritisch: bool, beweglich: bool = True):
        super().__init__()
        self.nr = nr
        self.texte = texte          # Schlüssel: nr, name, dauer, gp, fp, faz, fez, saz, sez
        self.kritisch = kritisch
        self.export_mode = False
        self.pfeile = []
        self.beim_verschieben: Optional[Callable] = None
        if beweglich:
            self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
                          | QGraphicsItem.ItemSendsGeometryChanges)
            self.setCursor(Qt.OpenHandCursor)
        self.setZValue(2)

    def boundingRect(self) -> QRectF:
        return QRectF(-4, -H_TEXT - 4, W + 8, H_BOX + 2 * H_TEXT + 8)

    def box(self) -> QRectF:
        """Rechteck des Kastens in Szenenkoordinaten (für die Pfeile)."""
        return QRectF(self.pos(), QPointF(self.pos().x() + W, self.pos().y() + H_BOX))

    def paint(self, p: QPainter, _opt, _w=None):
        farbe = ROT if self.kritisch else BLAU
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(farbe, 2.0 if self.kritisch else 1.4))
        p.setBrush(QBrush(QColor("#fff5f5") if self.kritisch else QColor("white")))
        p.drawRect(QRectF(0, 0, W, H_BOX))
        p.drawLine(QPointF(0, H_KOPF), QPointF(W, H_KOPF))                 # waagerechte Linie
        p.drawLine(QPointF(W_NR, 0), QPointF(W_NR, H_KOPF))                # Nr | Name
        d = W / 3
        p.drawLine(QPointF(d, H_KOPF), QPointF(d, H_BOX))                  # Dauer | GP
        p.drawLine(QPointF(2 * d, H_KOPF), QPointF(2 * d, H_BOX))          # GP | FP
        t = self.texte
        fett = QFont(p.font())
        fett.setPointSizeF(10)
        fett.setBold(True)
        normal = QFont(p.font())
        normal.setPointSizeF(9.5)
        p.setPen(QColor("black"))
        p.setFont(fett)
        p.drawText(QRectF(0, 0, W_NR, H_KOPF), Qt.AlignCenter, t.get("nr", ""))
        p.setFont(normal)
        name = QFontMetricsF(normal).elidedText(t.get("name", ""), Qt.ElideRight, W - W_NR - 8)
        p.drawText(QRectF(W_NR + 4, 0, W - W_NR - 8, H_KOPF), Qt.AlignCenter, name)
        p.drawText(QRectF(0, H_KOPF, d, H_MITTE), Qt.AlignCenter, t.get("dauer", ""))
        p.drawText(QRectF(d, H_KOPF, d, H_MITTE), Qt.AlignCenter, t.get("gp", ""))
        p.drawText(QRectF(2 * d, H_KOPF, d, H_MITTE), Qt.AlignCenter, t.get("fp", ""))
        # Zeitpunkte außerhalb: oben FAZ/FEZ, unten SAZ/SEZ
        p.setFont(fett)
        p.setPen(farbe)
        p.drawText(QRectF(2, -H_TEXT, W / 2, H_TEXT), Qt.AlignLeft | Qt.AlignVCenter,
                   t.get("faz", ""))
        p.drawText(QRectF(W / 2, -H_TEXT, W / 2 - 2, H_TEXT), Qt.AlignRight | Qt.AlignVCenter,
                   t.get("fez", ""))
        p.drawText(QRectF(2, H_BOX, W / 2, H_TEXT), Qt.AlignLeft | Qt.AlignVCenter,
                   t.get("saz", ""))
        p.drawText(QRectF(W / 2, H_BOX, W / 2 - 2, H_TEXT), Qt.AlignRight | Qt.AlignVCenter,
                   t.get("sez", ""))
        if self.isSelected() and not self.export_mode:
            p.setPen(QPen(QColor("#2a7ae2"), 1, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(-3, -3, W + 6, H_BOX + 6))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for pf in self.pfeile:
                pf.aktualisiere()  # Pfeile wandern mit
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        if self.beim_verschieben is not None:
            self.beim_verschieben(self)


def _randpunkt(r: QRectF, richtung: QPointF) -> QPointF:
    """Schnittpunkt einer Linie aus der Mitte von r in 'richtung' mit dem Rand von r."""
    dx, dy = richtung.x(), richtung.y()
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return r.center()
    tx = (r.width() / 2) / abs(dx) if abs(dx) > 1e-9 else math.inf
    ty = (r.height() / 2) / abs(dy) if abs(dy) > 1e-9 else math.inf
    t = min(tx, ty)
    return QPointF(r.center().x() + dx * t, r.center().y() + dy * t)


class PfeilItem(QGraphicsPathItem):
    """Pfeil vom Vorgänger zum Nachfolger."""

    def __init__(self, von: VorgangItem, nach: VorgangItem, kritisch: bool):
        super().__init__()
        self.von, self.nach, self.kritisch = von, nach, kritisch
        self.export_mode = False
        farbe = ROT if kritisch else BLAU
        self.setPen(QPen(farbe, 2.0 if kritisch else 1.3))
        self.setBrush(QBrush(farbe))
        self.setZValue(1)
        von.pfeile.append(self)
        nach.pfeile.append(self)
        self.aktualisiere()

    def aktualisiere(self):
        a, b = self.von.box(), self.nach.box()
        if b.left() >= a.right() - 1:   # normaler Fall: rechts raus, links rein
            start = QPointF(a.right(), a.center().y())
            ende = QPointF(b.left(), b.center().y())
        else:                           # Knoten wurde verschoben: Mitte zu Mitte, am Rand kappen
            richtung = b.center() - a.center()
            start = _randpunkt(a, richtung)
            ende = _randpunkt(b, -richtung)
        path = QPainterPath(start)
        path.lineTo(ende)
        # Pfeilspitze
        winkel = math.atan2(ende.y() - start.y(), ende.x() - start.x())
        laenge, breite = 11.0, 5.0
        basis = QPointF(ende.x() - laenge * math.cos(winkel), ende.y() - laenge * math.sin(winkel))
        quer = QPointF(-math.sin(winkel) * breite, math.cos(winkel) * breite)
        path.addPolygon(QPolygonF([ende, basis + quer, basis - quer, ende]))
        self.setPath(path)


class NetzplanScene(QGraphicsScene):
    """Zeichenfläche. Passt zu umlstudio.export (export_png/svg/pdf)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.knoten: Dict[str, VorgangItem] = {}
        self.pfeile = []
        self.legende = None
        self.legende_knoten = None
        self.position_geaendert: Optional[Callable[[str, float, float], None]] = None
        self._text = ""

    # --------------------------------------------- Aufbau
    def zeige(self, netz: Netzplan, b: Berechnung):
        """Zeichnet alles neu. Positionen aus dem Modell, sonst automatisch nach Spalten."""
        self.clear()
        self.knoten, self.pfeile = {}, []
        zeilen: Dict[int, int] = {}
        for nr in b.reihenfolge:
            v: Vorgang = netz.finde(nr)
            e = b.werte[nr]
            texte = {"nr": nr, "name": v.name, "dauer": fmt(v.dauer), "gp": fmt(e.gp),
                     "fp": fmt(e.fp), "faz": fmt(e.faz), "fez": fmt(e.fez), "saz": fmt(e.saz),
                     "sez": fmt(e.sez)}
            it = VorgangItem(nr, texte, e.kritisch)
            spalte = b.ebene[nr]                  # Spalte = Länge des längsten Weges vom Start
            zeile = zeilen.get(spalte, 0)
            zeilen[spalte] = zeile + 1
            if v.x is not None and v.y is not None:
                it.setPos(v.x, v.y)
            else:
                it.setPos(RAND + spalte * (W + ABSTAND_X),
                          RAND + H_TEXT + zeile * (H_BOX + 2 * H_TEXT + ABSTAND_Y))
            it.beim_verschieben = self._verschoben
            self.addItem(it)
            self.knoten[nr] = it
        for nr in b.reihenfolge:
            for s in b.nachfolger[nr]:
                pf = PfeilItem(self.knoten[nr], self.knoten[s], b.pfeil_kritisch(nr, s))
                self.addItem(pf)
                self.pfeile.append(pf)
        pfad = " → ".join(b.kritischer_pfad) or "–"
        self._text = (f"<b>{netz.name}</b><br>"
                      f"<span style='color:#c00000'><b>Kritischer Pfad:</b> {pfad}</span>"
                      f" &nbsp;&nbsp; <b>Projektdauer:</b> {fmt(b.projektdauer)}")
        self._baue_legende()

    def _baue_legende(self):
        self.legende = QGraphicsTextItem()
        self.legende.setHtml(self._text)
        f = QFont(self.legende.font())
        f.setPointSizeF(10.5)
        self.legende.setFont(f)
        self.addItem(self.legende)
        texte = {"nr": "Nr", "name": "Vorgangsname", "dauer": "Dauer", "gp": "GP", "fp": "FP",
                 "faz": "FAZ", "fez": "FEZ", "saz": "SAZ", "sez": "SEZ"}
        self.legende_knoten = VorgangItem("", texte, False, beweglich=False)
        self.addItem(self.legende_knoten)
        self.platziere_legende()

    def platziere_legende(self):
        """Legende unter alle Knoten setzen (nach dem Verschieben neu)."""
        if self.legende is None:
            return
        r = QRectF()
        for it in self.knoten.values():
            r = r.united(it.sceneBoundingRect())
        links = r.left() if not r.isNull() else RAND
        unten = r.bottom() if not r.isNull() else RAND
        self.legende.setPos(links, unten + 24)
        lr = self.legende.sceneBoundingRect()
        self.legende_knoten.setPos(max(lr.right() + 40, links + 420), unten + 24 + H_TEXT)

    def _verschoben(self, it: VorgangItem):
        if self.position_geaendert is not None:
            self.position_geaendert(it.nr, it.pos().x(), it.pos().y())
        self.platziere_legende()

    # --------------------------------------------- für umlstudio.export
    def set_export_mode(self, on: bool):
        for it in list(self.knoten.values()) + self.pfeile:
            it.export_mode = on
            it.update()

    def background_item(self):
        return None

    def content_rect(self) -> QRectF:
        return self.itemsBoundingRect()
