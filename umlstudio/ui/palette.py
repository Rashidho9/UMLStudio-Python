"""Werkzeugpalette: Auswahl, Elemente und Verbindungen des aktuellen Diagrammtyps."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QLabel, QScrollArea, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from umlstudio.model import catalog
from umlstudio.model.elements import Node
from umlstudio.scene import style
from umlstudio.scene.items import EdgeItem, NodeItem

ICON = 30
_cache = {}


_TIMING_ICONS = ("timing_frame", "timing_state_lane", "timing_value_lane",
                 "io_frame", "io_ref", "io_inline")


def _timing_icon(kind: str) -> QIcon:
    """Eigene kleine Symbole – die echten Elemente sind zu breit zum Verkleinern."""
    n = ICON * 2
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(style.LINE, 1.6))
    if kind in ("io_frame", "io_ref", "io_inline"):
        p.setBrush(QColor("white"))
        top = 6 if kind != "io_ref" else 9
        bottom = n - 4 if kind != "io_ref" else n - 9
        p.drawRect(3, top, n - 6, bottom - top)
        tw = 15 if kind == "io_ref" else 17
        p.drawPolyline([QPointF(3, top + 8), QPointF(tw - 3, top + 8), QPointF(tw, top + 5),
                        QPointF(tw, top)])
        if kind == "io_ref":
            p.drawLine(QPointF(10, n / 2 + 4), QPointF(n - 10, n / 2 + 4))
        elif kind == "io_inline":
            for x in (n * 0.3, n * 0.7):
                p.drawRect(QRectF(x - 4, top + 11, 8, 5))
                p.setPen(QPen(style.LINE, 1.0, Qt.DashLine))
                p.drawLine(QPointF(x, top + 16), QPointF(x, bottom - 2))
                p.setPen(QPen(style.LINE, 1.6))
            p.drawLine(QPointF(n * 0.3, top + 22), QPointF(n * 0.7, top + 22))
    elif kind == "timing_frame":
        p.drawRect(3, 6, n - 6, n - 12)
        p.drawLine(QPointF(8, n - 12), QPointF(n - 6, n - 12))      # Zeitachse
        for i in range(4):
            x = 10 + i * (n - 18) / 3
            p.drawLine(QPointF(x, n - 15), QPointF(x, n - 9))
        p.drawLine(QPointF(3, 13), QPointF(14, 13))
        p.drawLine(QPointF(14, 13), QPointF(17, 6))
    elif kind == "timing_state_lane":
        pts = [QPointF(3, n - 10), QPointF(n * 0.35, n - 10), QPointF(n * 0.35, 10),
               QPointF(n * 0.7, 10), QPointF(n * 0.7, n / 2), QPointF(n - 3, n / 2)]
        p.setPen(QPen(style.LINE, 2.4))
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
    else:
        top, bot, m = n / 2 - 8, n / 2 + 8, n / 2
        for x0, x1 in ((3, n / 2), (n / 2, n - 3)):
            p.drawPolygon([QPointF(x0, m), QPointF(x0 + 5, top), QPointF(x1 - 5, top),
                           QPointF(x1, m), QPointF(x1 - 5, bot), QPointF(x0 + 5, bot)])
    p.end()
    return QIcon(pm)


def node_icon(kind: str) -> QIcon:
    key = ("n", kind)
    if key in _cache:
        return _cache[key]
    if kind in _TIMING_ICONS:
        icon = _timing_icon(kind)
        _cache[key] = icon
        return icon
    k = catalog.NODE_KINDS[kind]
    w, h = k.w, k.h
    if k.shape in ("lifeline", "actor_lifeline"):
        h = 160
    if k.shape == "bar":
        w, h = 60, 8
    node = Node("icon", kind, 0, 0, w, h, "", {"operator": "alt"} if kind == "fragment" else {})
    item = NodeItem(node)
    pm = QPixmap(ICON * 2, ICON * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    sc = min((ICON * 2 - 6) / max(w, 1), (ICON * 2 - 6) / max(h, 1))
    p.translate((ICON * 2 - w * sc) / 2, (ICON * 2 - h * sc) / 2)
    p.scale(sc, sc)
    item.export_mode = True
    item.paint(p, None)
    p.end()
    icon = QIcon(pm)
    _cache[key] = icon
    return icon


def edge_icon(kind: str) -> QIcon:
    key = ("e", kind)
    if key in _cache:
        return _cache[key]
    k = catalog.EDGE_KINDS[kind]
    pm = QPixmap(ICON * 2, ICON * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(style.LINE, 2.4)
    if k.line == "dash":
        pen.setStyle(Qt.DashLine)
    p.setPen(pen)
    a, b = QPointF(6, ICON * 2 - 6), QPointF(ICON * 2 - 6, 6)
    p.drawLine(a, b)
    p.scale(1, 1)
    EdgeItem._draw_head(p, a, b, k.end, style.LINE)
    p.end()
    icon = QIcon(pm)
    _cache[key] = icon
    return icon


class Palette(QScrollArea):
    toolSelected = Signal(str, str)   # mode, kind

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons = {}
        self._inner = QWidget()
        self._layout = QVBoxLayout(self._inner)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._layout.setSpacing(2)
        self.setWidget(self._inner)
        self.set_diagram_type(None)

    def _button(self, text, icon, mode, kind, tip=""):
        b = QToolButton()
        b.setText(text)
        b.setToolTip(tip or text)
        if icon is not None:
            b.setIcon(icon)
            b.setIconSize(QSize(ICON, ICON))
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setCheckable(True)
        b.setAutoRaise(True)
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        b.clicked.connect(lambda _=False, m=mode, k=kind: self.toolSelected.emit(m, k))
        self._group.addButton(b)
        self._buttons[(mode, kind)] = b
        self._layout.addWidget(b)
        return b

    def set_diagram_type(self, dtype):
        while self._layout.count():
            it = self._layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for b in list(self._group.buttons()):
            self._group.removeButton(b)
        self._buttons = {}
        sel = self._button("Auswahl", None, "select", "",
                           "Auswählen, Verschieben, Größe ändern (Esc)")
        sel.setChecked(True)
        if dtype is None:
            self._layout.addStretch(1)
            return
        t = catalog.DIAGRAM_TYPES[dtype]
        lab = QLabel("<b>Elemente</b>")
        self._layout.addWidget(lab)
        for nk in t.nodes:
            k = catalog.NODE_KINDS[nk]
            tip = f"{k.label}: klicken und auf die Zeichenfläche setzen. " \
                  f"Mit Umschalt mehrfach setzen. {k.tooltip}"
            self._button(k.label, node_icon(nk), "node", nk, tip)
        lab = QLabel("<b>Verbindungen</b>")
        self._layout.addWidget(lab)
        for ek in t.edges:
            k = catalog.EDGE_KINDS[ek]
            tip = f"{k.label}: vom Quellelement zum Zielelement ziehen. {k.tooltip}"
            self._button(k.label, edge_icon(ek), "edge", ek, tip)
        self._layout.addStretch(1)

    def reset(self):
        b = self._buttons.get(("select", ""))
        if b is not None:
            b.setChecked(True)

    def button(self, mode, kind):
        return self._buttons.get((mode, kind))
