"""Grafische Darstellung der UML-Elemente und -Verbindungen.

Die Items lesen ihre Daten direkt aus den Modellobjekten (Node/Edge) und
zeichnen die UML-typische Notation (Abteilungen, Rauten, Dreiecke, gestrichelte
Linien, Lebenslinien, Swimlanes ...).
"""
from __future__ import annotations

import math
from typing import List, Tuple

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QPainter, QPainterPath, QPainterPathStroker, QPen,
                           QPolygonF)
from PySide6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem

from umlstudio.model import catalog
from umlstudio.model import overview as ov
from umlstudio.model import timing as tm
from umlstudio.model.elements import Edge, Node
from umlstudio.scene import style

HANDLE = 8.0
LIFELINE_HEADER = 40.0
ACTOR_LIFELINE_HEADER = 72.0
ELLIPTIC = {"usecase", "initial", "final", "flow_final", "history", "ball", "socket",
            "collaboration"}
OUTSIDE_LABEL = {"actor", "port", "ball", "socket", "diamond", "pin"}
PARTITION_H_HEADER = 30.0
REGION_HEADER = 18.0


# ------------------------------------------------------------ Hilfsfunktionen
def split_lines(text) -> List[str]:
    if not text:
        return []
    return [ln for ln in str(text).replace("\r", "").split("\n") if ln.strip() != ""]


def member_format(line: str):
    """{static} → unterstrichen, {abstract} → kursiv."""
    underline = italic = False
    s = line.strip()
    changed = True
    while changed:
        changed = False
        for tag in ("{static}", "{abstract}"):
            if s.startswith(tag):
                s = s[len(tag):].strip()
                if tag == "{static}":
                    underline = True
                else:
                    italic = True
                changed = True
    return s, underline, italic


def stereotype_of(node: Node) -> str:
    st = node.props.get("stereotype") or catalog.STEREOTYPE_FIXED.get(node.kind, "")
    st = str(st).strip().strip("«»")
    return f"«{st}»" if st else ""


MULTI_OFFSET = 6.0  # Versatz der hinteren Rechtecke eines Multiobjekts
MSG_ROW_PAD = 6.0    # zusätzlicher Zeilenabstand je Nachricht
MSG_ARROW_BOX = 34.0  # Breite des Pfeilbereichs je Nachricht


def object_title(node: Node) -> str:
    cls = str(node.props.get("classifier", "") or "").strip()
    if cls:
        return f"{node.name} : {cls}" if node.name else f": {cls}"
    return node.name


def lifeline_title(node: Node) -> str:
    t = str(node.props.get("type", "") or "").strip()
    return f"{node.name} : {t}" if t else node.name


def part_title(node: Node) -> str:
    t = str(node.props.get("type", "") or "").strip()
    m = str(node.props.get("multiplicity", "") or "").strip()
    s = node.name
    if t:
        s = f"{s} : {t}"
    if m:
        s += f" [{m.strip('[]')}]"
    return s


def wrap(text: str, f, width: float) -> List[str]:
    """Einfacher Zeilenumbruch nach Wörtern."""
    fm = style.metrics(f)
    out = []
    for para in str(text).split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            cand = (cur + " " + w) if cur else w
            if fm.horizontalAdvance(cand) <= width or not cur:
                cur = cand
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out


def content_size(node: Node) -> Tuple[float, float]:
    """Mindestgröße, damit der Inhalt sichtbar ist."""
    k = catalog.NODE_KINDS[node.kind]
    fn, fb = style.font(), style.font(bold=True)
    lh = style.line_height(fn)
    if k.shape == "class":
        head = [stereotype_of(node)] if stereotype_of(node) else []
        attrs = [member_format(a)[0] for a in split_lines(node.props.get("attributes"))]
        ops = [member_format(a)[0] for a in split_lines(node.props.get("operations"))]
        w = max([style.text_width(node.name, fb)] + [style.text_width(t, fn)
                                                     for t in head + attrs + ops]) + 20
        h = (len(head) + 1) * lh + 10 + max(1, len(attrs)) * lh + 8 + max(1, len(ops)) * lh + 8
        return max(w, 80), h
    if k.shape == "object":
        attrs = split_lines(node.props.get("attributes"))
        w = max([style.text_width(object_title(node), fb)] +
                [style.text_width(t, fn) for t in attrs]) + 20
        return max(w, 80), lh + 12 + max(1, len(attrs)) * lh + 8
    if k.shape == "comm_object":
        extra = MULTI_OFFSET if node.props.get("multi") else 0
        return max(style.text_width(object_title(node), fb) + 24 + extra, 70), lh + 22 + extra
    if k.shape in ("timing_state_lane", "timing_value_lane"):
        return 200, tm.min_lane_height(node)
    if k.shape == "state":
        acts = split_lines(node.props.get("activities"))
        w = max([style.text_width(node.name, fb)] + [style.text_width(t, fn) for t in acts]) + 24
        return max(w, 80), lh + 14 + (len(acts) * lh + 8 if acts else 10)
    if k.shape in ("action", "rect", "send_signal", "accept_event", "part", "artifact"):
        title = part_title(node) if k.shape == "part" else node.name
        extra = 1 if (k.shape == "rect" and node.props.get("state")) else 0
        w = style.text_width(title, fb if k.shape != "action" else fn) + 34
        return max(w, 60), (1 + extra) * lh + 20 + (lh if k.shape == "artifact" else 0)
    if k.shape == "usecase":
        return max(style.text_width(node.name, fn) * 1.3 + 30, 100), max(lh * 2 + 20, 50)
    if k.shape == "note":
        lines = str(node.name).split("\n")
        return (max(style.text_width(node.name, fn) + 30, 60), len(lines) * lh + 16)
    if k.shape == "lifeline":
        return max(style.text_width(lifeline_title(node), fn) + 20, 60), node.h
    return node.w, node.h


# ------------------------------------------------------------------ Elemente
class NodeItem(QGraphicsItem):
    def __init__(self, node: Node):
        super().__init__()
        self.node = node
        self.kind = catalog.NODE_KINDS[node.kind]
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.export_mode = False
        self.sync()

    # Geometrie --------------------------------------------------------
    def sync(self):
        self.prepareGeometryChange()
        self.setPos(self.node.x, self.node.y)
        self.update()

    def local_rect(self) -> QRectF:
        return QRectF(0, 0, self.node.w, self.node.h)

    def scene_rect(self) -> QRectF:
        n = self.node
        return QRectF(n.x, n.y, n.w, n.h)

    def _label_extent(self) -> QRectF:
        r = self.local_rect()
        if self.kind.shape == "pin":
            label = f"{self.node.name} : {self.node.props.get('type', '')}"
            tw = style.text_width(label, style.font()) + 12
            lh = style.line_height(style.font())
            return QRectF(-tw - 4, -lh - 4, 2 * tw + r.width() + 8, r.height() + 2 * lh + 8)
        if self.kind.shape in OUTSIDE_LABEL and self.node.name:
            tw = style.text_width(self.node.name, style.font()) + 8
            lh = style.line_height(style.font())
            return QRectF(r.center().x() - tw / 2 - 30, -lh - 6, tw + 60, r.height() + 2 * lh + 16)
        return r

    def boundingRect(self) -> QRectF:
        m = HANDLE + 4
        return self.local_rect().united(self._label_extent()).adjusted(-m, -m, m, m)

    def shape(self) -> QPainterPath:
        p = QPainterPath()
        r = self.local_rect()
        if self.kind.container:
            # Container nur über Rand und Kopfzeile greifbar, Inneres bleibt frei
            p.addRect(r)
            if self.kind.shape == "partition_h":
                inner = r.adjusted(PARTITION_H_HEADER + 4, 10, -10, -10)
            elif self.kind.shape == "collaboration":
                inner = r.adjusted(r.width() * 0.18, r.height() * 0.2, -r.width() * 0.18,
                                   -r.height() * 0.18)
            else:
                inner = r.adjusted(10, self.header_height() + 4, -10, -10)
            if inner.width() > 20 and inner.height() > 20:
                ip = QPainterPath()
                ip.addRect(inner)
                p = p.subtracted(ip)
            if self.kind.shape in ("lifeline", "actor_lifeline"):
                p = QPainterPath()
                p.setFillRule(Qt.WindingFill)
                hh = self.header_height()
                p.addRect(QRectF(0, 0, r.width(), hh))
                p.addRect(QRectF(r.width() / 2 - 6, hh, 12, r.height() - hh))
        else:
            p.addRect(r.adjusted(-2, -2, 2, 2))
        if self.isSelected():
            hp = QPainterPath()
            hp.addRect(self.handle_rect().adjusted(-3, -3, 3, 3))
            p = p.united(hp)
        p.setFillRule(Qt.WindingFill)
        return p

    def header_height(self) -> float:
        lh = style.line_height(style.font(bold=True))
        s = self.kind.shape
        if s == "package":
            return 22
        if s == "region":
            return REGION_HEADER
        if s == "collaboration":
            return lh + 14
        if s in ("structured", "partition", "boundary", "composite_state", "component"):
            return lh + 12 + (lh if stereotype_of(self.node) and s == "component" else 0)
        if s == "node3d":
            return 14 + lh * 2 + 6
        if s == "fragment":
            return 24
        if s == "timing_frame":
            return tm.FRAME_HEADER
        if s == "io_frame":
            return 24
        if s == "lifeline":
            return LIFELINE_HEADER
        if s == "actor_lifeline":
            return ACTOR_LIFELINE_HEADER
        if s == "part":
            return lh + 10
        return 0

    def handle_rect(self) -> QRectF:
        r = self.local_rect()
        return QRectF(r.right() - HANDLE / 2, r.bottom() - HANDLE / 2, HANDLE, HANDLE)

    def handle_hit(self, scene_pos: QPointF) -> bool:
        if not self.isSelected() or not self.kind.resizable:
            return False
        return self.handle_rect().adjusted(-3, -3, 3, 3).contains(self.mapFromScene(scene_pos))

    # Zeichnen ---------------------------------------------------------
    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget=None):
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(style.LINE, 1.3))
        r = self.local_rect()
        getattr(self, "_paint_" + self.kind.shape, self._paint_rect)(painter, r)
        if self.isSelected() and not self.export_mode:
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(style.SELECT, 1.2, Qt.DashLine))
            painter.drawRect(r.adjusted(-3, -3, 3, 3))
            if self.kind.resizable:
                painter.setPen(QPen(style.SELECT, 1))
                painter.setBrush(QBrush(QColor("white")))
                painter.drawRect(self.handle_rect())

    def _fill(self, key):
        return QBrush(style.FILLS.get(key, style.FILLS["default"]))

    def _text(self, p, rect, text, flags=Qt.AlignCenter, bold=False, italic=False,
              underline=False, scale=1.0):
        p.setFont(style.font(bold, italic, underline, scale))
        p.setPen(QPen(style.TEXT))
        p.drawText(rect, int(flags), text)
        p.setPen(QPen(style.LINE, 1.3))

    def _outside_label(self, p, r, below=True):
        if not self.node.name:
            return
        lh = style.line_height(style.font())
        tw = style.text_width(self.node.name, style.font()) + 8
        if below:
            rect = QRectF(r.center().x() - tw / 2, r.bottom() + 2, tw, lh)
        else:
            rect = QRectF(r.right() + 2, r.top() - lh - 2, tw, lh)
        self._text(p, rect, self.node.name)

    def _paint_rect(self, p, r):
        p.setBrush(self._fill("default"))
        p.drawRect(r)
        lh = style.line_height(style.font())
        state = self.node.props.get("state")
        if state:
            self._text(p, QRectF(r.x(), r.center().y() - lh, r.width(), lh), self.node.name)
            self._text(p, QRectF(r.x(), r.center().y(), r.width(), lh),
                       "[" + str(state).strip("[]") + "]")
        else:
            self._text(p, r, self.node.name, Qt.AlignCenter | Qt.TextWordWrap)

    def _paint_class(self, p, r):
        n = self.node
        fn = style.font()
        lh = style.line_height(fn)
        p.setBrush(self._fill("class"))
        p.drawRect(r)
        y = r.top() + 5
        st = stereotype_of(n)
        if st:
            self._text(p, QRectF(r.left(), y, r.width(), lh), st)
            y += lh
        abstract = bool(n.props.get("abstract"))
        self._text(p, QRectF(r.left(), y, r.width(), lh), n.name, bold=True, italic=abstract)
        y += lh + 5
        attrs = split_lines(n.props.get("attributes"))
        ops = split_lines(n.props.get("operations"))
        show_attr = n.kind == "class" or attrs
        show_ops = n.kind == "class" or ops
        clip = r.bottom()
        for show, lines in ((show_attr, attrs), (show_ops, ops)):
            if not show or y >= clip:
                continue
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            y += 4
            for line in lines:
                if y + lh > clip + 1:
                    break
                text, ul, it = member_format(line)
                self._text(p, QRectF(r.left() + 6, y, r.width() - 10, lh), text,
                           Qt.AlignLeft | Qt.AlignVCenter, underline=ul, italic=it)
                y += lh
            if not lines:
                y += lh * 0.6
            y += 4

    def _paint_object(self, p, r):
        n = self.node
        lh = style.line_height(style.font())
        p.setBrush(self._fill("object"))
        p.drawRect(r)
        self._text(p, QRectF(r.left(), r.top() + 5, r.width(), lh), object_title(n),
                   bold=True, underline=True)
        y = r.top() + lh + 10
        p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        y += 4
        for line in split_lines(n.props.get("attributes")):
            if y + lh > r.bottom() + 1:
                break
            self._text(p, QRectF(r.left() + 6, y, r.width() - 10, lh), line,
                       Qt.AlignLeft | Qt.AlignVCenter)
            y += lh

    def _paint_comm_object(self, p, r):
        p.setBrush(self._fill("object"))
        if self.node.props.get("multi"):
            o = MULTI_OFFSET
            p.drawRect(r.adjusted(o, 0, 0, -o))          # hinteres Rechteck (gestapelt)
            r = r.adjusted(0, o, -o, 0)
        p.drawRect(r)
        self._text(p, r.adjusted(4, 2, -4, -2), object_title(self.node), bold=True,
                   underline=True)

    # ------------------------------------------------------------ Timing
    def _timing_frame(self):
        """(Rahmen-Knoten oder die Lebenslinie selbst als Ersatz, Diagramm)."""
        sc = self.scene()
        d = getattr(sc, "diagram", None)
        fr = tm.frame_of(d, self.node) if d is not None else None
        return (fr or self.node), d

    # ------------------------------------------- Interaktionsübersicht
    def _tag(self, p, r, text, h=20.0):
        """Fünfeck-Reiter oben links (wie bei Rahmen/Fragmenten); liefert seine Breite."""
        fb = style.font(bold=True)
        tw = min(style.text_width(text, fb) + 18, max(30.0, r.width() - 4))
        p.setBrush(QBrush(QColor("white")))
        p.drawPolygon(QPolygonF([r.topLeft(), QPointF(r.left() + tw, r.top()),
                                 QPointF(r.left() + tw, r.top() + h - 6),
                                 QPointF(r.left() + tw - 6, r.top() + h),
                                 QPointF(r.left(), r.top() + h)]))
        p.setFont(fb)
        p.setPen(QPen(style.TEXT))
        txt = p.fontMetrics().elidedText(text, Qt.ElideRight, int(tw - 10))
        p.drawText(QRectF(r.left() + 4, r.top(), tw - 10, h), int(Qt.AlignVCenter | Qt.AlignLeft),
                   txt)
        p.setPen(QPen(style.LINE, 1.3))
        return tw

    def _overview_ctx(self):
        sc = self.scene()
        ctrl = getattr(sc, "c", None)
        return ctrl, (ctrl.project if ctrl is not None else None)

    def _paint_io_frame(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawRect(r)
        self._tag(p, r, "sd " + (self.node.name or ""), 24)

    def _io_border(self, p, status):
        if status in (ov.MISSING, ov.WRONG_TYPE):
            p.setPen(QPen(QColor("#b00020"), 1.6, Qt.DashLine))
        else:
            p.setPen(QPen(style.LINE, 1.3))

    def _paint_io_ref(self, p, r):
        ctrl, project = self._overview_ctx()
        _d, st = ov.resolve(project, self.node) if project is not None else (None, ov.EMPTY)
        p.setBrush(QBrush(QColor("white")))
        self._io_border(p, st)
        p.drawRect(r)
        p.setPen(QPen(style.LINE, 1.3))
        tw = self._tag(p, r, "ref")
        text = ov.label(project, self.node) if project is not None else "Interaktion"
        if st in (ov.MISSING, ov.WRONG_TYPE):
            text = "⚠ " + text
        body = r.adjusted(6, 18 if r.height() > 44 else 2, -6, -2)
        if body.left() < r.left() + tw and r.height() <= 44:
            body.setLeft(r.left() + tw + 4)
        p.setFont(style.font(bold=False))
        p.setPen(QPen(QColor("#b00020") if st in (ov.MISSING, ov.WRONG_TYPE) else
                      (QColor("#777") if st == ov.EMPTY else style.TEXT)))
        p.drawText(body, int(Qt.AlignCenter | Qt.TextWordWrap), text)
        if st == ov.EXTERNAL and r.height() > 50:
            p.setFont(style.font(italic=True, scale=0.85))
            p.setPen(QPen(QColor("#666")))
            p.drawText(r.adjusted(4, 0, -4, -2), int(Qt.AlignBottom | Qt.AlignRight),
                       "extern")
        p.setPen(QPen(style.LINE, 1.3))

    def _paint_io_inline(self, p, r):
        ctrl, project = self._overview_ctx()
        d, st = ov.resolve(project, self.node) if project is not None else (None, ov.EMPTY)
        p.setBrush(QBrush(QColor("white")))
        self._io_border(p, st)
        p.drawRect(r)
        p.setPen(QPen(style.LINE, 1.3))
        name = ov.label(project, self.node) if project is not None else "Interaktion"
        self._tag(p, r, ("⚠ " if st in (ov.MISSING, ov.WRONG_TYPE) else "") + "sd " + name)
        body = r.adjusted(4, 24, -4, -4)
        if project is None:            # Palettensymbol: nur schematisch
            for fx in (0.25, 0.75):
                x = r.left() + r.width() * fx
                p.drawRect(QRectF(x - r.width() * 0.15, body.top(), r.width() * 0.3, 30))
                p.setPen(QPen(style.LINE, 1.3, Qt.DashLine))
                p.drawLine(QPointF(x, body.top() + 30), QPointF(x, body.bottom()))
                p.setPen(QPen(style.LINE, 1.3))
            y = body.top() + 30 + (body.height() - 30) / 2
            p.drawLine(QPointF(r.left() + r.width() * 0.25, y),
                       QPointF(r.left() + r.width() * 0.75, y))
            return
        reason = ""
        if st == ov.LINKED:
            from umlstudio.scene.preview import render_into
            reason = render_into(p, ctrl, d, body)
            p.setPen(QPen(style.LINE, 1.3))
        else:
            reason = {ov.MISSING: "Ziel-Diagramm fehlt (gelöscht?).",
                      ov.WRONG_TYPE: "Ziel ist kein Sequenz-, Kommunikations- oder Timingdiagramm.",
                      ov.EXTERNAL: "Externe Interaktion – kein Inhalt im Projekt.",
                      ov.EMPTY: "Kein Ziel-Diagramm gewählt."}[st]
        if reason:
            p.setFont(style.font(italic=True))
            p.setPen(QPen(QColor("#b00020") if st in (ov.MISSING, ov.WRONG_TYPE) else
                          QColor("#666")))
            p.drawText(body, int(Qt.AlignCenter | Qt.TextWordWrap), reason)
            p.setPen(QPen(style.LINE, 1.3))

    def _paint_timing_frame(self, p, r):
        n = self.node
        ax = tm.axis(n)
        p.setBrush(QBrush(QColor("white")))
        p.drawRect(r)
        fb = style.font(bold=True)
        title = ("sd " + n.name) if n.name else "sd"
        tw = style.text_width(title, fb) + 22
        hh = tm.FRAME_HEADER - 4
        p.setBrush(QBrush(QColor(245, 245, 245)))
        p.drawPolygon(QPolygonF([r.topLeft(), QPointF(r.left() + tw, r.top()),
                                 QPointF(r.left() + tw, r.top() + hh - 7),
                                 QPointF(r.left() + tw - 7, r.top() + hh),
                                 QPointF(r.left(), r.top() + hh)]))
        self._text(p, QRectF(r.left() + 6, r.top(), tw - 12, hh), title,
                   Qt.AlignLeft | Qt.AlignVCenter, bold=True)
        left, right = tm.plot_range(n, 0.0, n.w)
        lanes_bottom = r.bottom() - tm.AXIS_HEIGHT
        y = lanes_bottom + 10
        lw = ax["label_width"]
        # Gitter, Achse, Marken
        grid = QPen(QColor(205, 205, 205), 1, Qt.DotLine)
        f = style.font(scale=0.85)
        lh = style.line_height(f)
        for t in tm.ticks(n):
            x = tm.t_to_x(n, t, 0.0, n.w)
            p.setPen(grid)
            p.drawLine(QPointF(x, r.top() + tm.FRAME_HEADER), QPointF(x, lanes_bottom))
            p.setPen(QPen(style.LINE, 1.1))
            p.drawLine(QPointF(x, y - 4), QPointF(x, y + 4))
            self._text(p, QRectF(x - 30, y + 4, 60, lh), tm.fmt(t), Qt.AlignCenter, scale=0.85)
        p.setPen(QPen(style.LINE, 1.3))
        p.drawLine(QPointF(left, y), QPointF(right + 8, y))
        p.drawLine(QPointF(right + 8, y), QPointF(right + 2, y - 4))
        p.drawLine(QPointF(right + 8, y), QPointF(right + 2, y + 4))
        unit = ax["unit"].strip()
        self._text(p, QRectF(r.left() + 6, y - lh / 2, lw - 12, lh),
                   f"Zeit [{unit}]" if unit else "Zeit", Qt.AlignRight | Qt.AlignVCenter,
                   scale=0.85)
        for name, t in tm.markers(n):
            if not (ax["t_start"] - 1e-9 <= t <= ax["t_end"] + 1e-9):
                continue
            x = tm.t_to_x(n, t, 0.0, n.w)
            p.setPen(QPen(style.LINE, 1.1, Qt.DashLine))
            p.drawLine(QPointF(x, r.top() + tm.FRAME_HEADER), QPointF(x, y))
            p.setPen(QPen(style.LINE, 1.3))
            self._text(p, QRectF(x - 30, r.top() + 4, 60, lh), name, Qt.AlignCenter,
                       bold=True, scale=0.85)

    def _lane_head(self, p, r, frame):
        """Rahmen, Namensspalte und Name einer Lebenslinie; liefert die Spaltenbreite."""
        p.setBrush(QBrush(QColor(255, 255, 255, 0)))
        p.drawRect(r)
        lw = min(tm.axis(frame)["label_width"], r.width() - 20)
        p.drawLine(QPointF(lw, r.top()), QPointF(lw, r.bottom()))
        title = object_title(self.node)
        self._text(p, QRectF(r.left() + 6, r.top() + 2, lw - 12, r.height() - 4), title,
                   Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, bold=True)
        return lw

    def _lane_xs(self, frame, n):
        fx = frame.x - n.x  # in lokale Koordinaten
        left, right = tm.plot_range(frame, fx, frame.w)

        def X(t):
            return tm.t_to_x(frame, t, fx, frame.w)
        return left, right, X

    def _paint_timing_state_lane(self, p, r):
        n = self.node
        frame, _d = self._timing_frame()
        lw = self._lane_head(p, r, frame)
        st = tm.states(n)
        f = style.font(scale=0.9)
        lh = style.line_height(f)
        for s in st:
            y = tm.state_y(n, s, 0.0, n.h)
            self._text(p, QRectF(lw - 140, y - lh / 2, 134, lh), s,
                       Qt.AlignRight | Qt.AlignVCenter, scale=0.9)
            p.setPen(QPen(QColor(225, 225, 225), 1, Qt.DotLine))
            p.drawLine(QPointF(lw + 1, y), QPointF(r.right() - 1, y))
            p.setPen(QPen(style.LINE, 1.3))
        left, right, X = self._lane_xs(frame, n)
        ch = tm.changes(n)
        ax = tm.axis(frame)
        slope = max(0.0, tm.num(n.props.get("slope"), 0.0) or 0.0)
        slope_px = X(ax["t_start"] + slope) - X(ax["t_start"]) if slope else 0.0
        trace = QPen(style.LINE, 2.2, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)
        bad = QPen(QColor(200, 30, 30), 2.0, Qt.DashLine)
        prev = None   # (x, y)
        for i, c in enumerate(ch):
            x0 = max(left, min(right, X(c["t"])))
            x1 = max(left, min(right, X(ch[i + 1]["t"]))) if i + 1 < len(ch) else right
            y = tm.state_y(n, str(c.get("value", "")), 0.0, n.h)
            ok = y is not None
            if not ok:
                y = n.h / 2
            if prev is not None:
                p.setPen(trace if ok else bad)
                p.drawLine(QPointF(prev[0], prev[1]),
                           QPointF(min(prev[0] + slope_px, x1), y))
                xs = min(prev[0] + slope_px, x1)
            else:
                xs = x0
            p.setPen(trace if ok else bad)
            if x1 > xs:
                p.drawLine(QPointF(xs, y), QPointF(x1, y))
            if not ok:
                self._text(p, QRectF(xs + 2, y - lh - 1, 200, lh),
                           f"? {c.get('value', '')}", Qt.AlignLeft | Qt.AlignVCenter, scale=0.9)
            ev = str(c.get("event", "") or "")
            if ev and left <= x0 <= right:
                ty = (min(prev[1], y) if prev is not None else y) - lh - 2
                ty = max(r.top() + 1, ty)
                self._text(p, QRectF(x0 + 3, ty, 220, lh), ev, Qt.AlignLeft | Qt.AlignVCenter,
                           italic=True, scale=0.9)
            prev = (x1, y)
        p.setPen(QPen(style.LINE, 1.3))

    def _paint_timing_value_lane(self, p, r):
        n = self.node
        frame, _d = self._timing_frame()
        self._lane_head(p, r, frame)
        left, right, X = self._lane_xs(frame, n)
        ch = tm.changes(n)
        ax = tm.axis(frame)
        slope = max(0.0, tm.num(n.props.get("slope"), 0.0) or 0.0)
        cpx = (X(ax["t_start"] + slope) - X(ax["t_start"])) / 2 if slope else 5.0
        ym = tm.value_mid(n, 0.0, n.h)
        hh = min(12.0, (r.height() - tm.BAND - 16.0) / 2 - 2)
        f = style.font(scale=0.9)
        lh = style.line_height(f)
        p.setPen(QPen(style.LINE, 1.6))
        for i, c in enumerate(ch):
            xa = max(left, min(right, X(c["t"])))
            xb = max(left, min(right, X(ch[i + 1]["t"]))) if i + 1 < len(ch) else right
            if xb - xa < 1:
                continue
            ca = min(cpx, (xb - xa) / 2) if xa > left or c["t"] >= ax["t_start"] else 0
            cb = min(cpx, (xb - xa) / 2) if i + 1 < len(ch) else 0
            poly = QPolygonF([QPointF(xa, ym), QPointF(xa + ca, ym - hh),
                              QPointF(xb - cb, ym - hh), QPointF(xb, ym),
                              QPointF(xb - cb, ym + hh), QPointF(xa + ca, ym + hh)])
            p.setBrush(QBrush(QColor(250, 250, 235)))
            p.drawPolygon(poly)
            txt = str(c.get("value", ""))
            rect = QRectF(xa + ca, ym - hh, max(0.0, xb - xa - ca - cb), 2 * hh)
            fm_w = style.text_width(txt, f)
            if fm_w > rect.width():
                txt = txt[:max(1, int(len(txt) * rect.width() / max(fm_w, 1)) - 1)] + "…"
            self._text(p, rect, txt, Qt.AlignCenter, scale=0.9)
            ev = str(c.get("event", "") or "")
            if ev:
                self._text(p, QRectF(xa + 2, ym + hh + 1, 220, lh), ev,
                           Qt.AlignLeft | Qt.AlignVCenter, italic=True, scale=0.9)
        p.setPen(QPen(style.LINE, 1.3))

    def _paint_note(self, p, r):
        c = min(14.0, r.width() / 3, r.height() / 3)
        poly = QPolygonF([r.topLeft(), QPointF(r.right() - c, r.top()),
                          QPointF(r.right(), r.top() + c), r.bottomRight(), r.bottomLeft()])
        p.setBrush(self._fill("note"))
        p.drawPolygon(poly)
        p.drawPolyline(QPolygonF([QPointF(r.right() - c, r.top()),
                                  QPointF(r.right() - c, r.top() + c),
                                  QPointF(r.right(), r.top() + c)]))
        self._text(p, r.adjusted(6, 4, -c, -4), self.node.name,
                   Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap)

    def _paint_package(self, p, r):
        fb = style.font(bold=True)
        tab_w = min(r.width() * 0.8, max(60.0, style.text_width(self.node.name, fb) + 20))
        tab = QRectF(r.left(), r.top(), tab_w, 22)
        body = QRectF(r.left(), r.top() + 22, r.width(), r.height() - 22)
        p.setBrush(self._fill("package"))
        p.drawRect(tab)
        p.drawRect(body)
        self._text(p, tab, self.node.name, bold=True)
        st = stereotype_of(self.node)
        if st:
            self._text(p, QRectF(body.left(), body.top() + 2, body.width(), 16), st)

    def _header_box(self, p, r, fill, rounded=0.0, sep=True, stereo=False):
        p.setBrush(self._fill(fill))
        if rounded:
            p.drawRoundedRect(r, rounded, rounded)
        else:
            p.drawRect(r)
        lh = style.line_height(style.font(bold=True))
        y = r.top() + 6
        if stereo and stereotype_of(self.node):
            self._text(p, QRectF(r.left(), y, r.width(), lh), stereotype_of(self.node))
            y += lh
        self._text(p, QRectF(r.left(), y, r.width(), lh), self.node.name, bold=True)
        hh = self.header_height()
        if sep:
            p.drawLine(QPointF(r.left(), r.top() + hh), QPointF(r.right(), r.top() + hh))

    def _paint_structured(self, p, r):
        self._header_box(p, r, "container", stereo=True)

    def _paint_boundary(self, p, r):
        self._header_box(p, r, "container", sep=False)

    def _paint_partition(self, p, r):
        self._header_box(p, r, "partition")

    def _paint_composite_state(self, p, r):
        self._header_box(p, r, "state", rounded=14)
        acts = split_lines(self.node.props.get("activities"))
        lh = style.line_height(style.font())
        y = r.top() + self.header_height() + 3
        for a in acts:
            self._text(p, QRectF(r.left() + 8, y, r.width() - 12, lh), a,
                       Qt.AlignLeft | Qt.AlignVCenter)
            y += lh

    def _paint_component(self, p, r):
        p.setBrush(self._fill("component"))
        p.drawRect(r)
        lh = style.line_height(style.font(bold=True))
        y = r.top() + 6
        st = stereotype_of(self.node)
        if st:
            self._text(p, QRectF(r.left(), y, r.width() - 24, lh), st)
            y += lh
        self._text(p, QRectF(r.left(), y, r.width() - 24, lh), self.node.name, bold=True)
        # Komponentensymbol
        ix, iy = r.right() - 22, r.top() + 6
        p.setBrush(QBrush(QColor("white")))
        p.drawRect(QRectF(ix + 4, iy, 14, 16))
        p.drawRect(QRectF(ix, iy + 3, 8, 4))
        p.drawRect(QRectF(ix, iy + 9, 8, 4))

    def _paint_artifact(self, p, r):
        p.setBrush(self._fill("default"))
        p.drawRect(r)
        ix, iy = r.right() - 20, r.top() + 5
        c = 5
        p.drawPolygon(QPolygonF([QPointF(ix, iy), QPointF(ix + 10, iy), QPointF(ix + 14, iy + c),
                                 QPointF(ix + 14, iy + 16), QPointF(ix, iy + 16)]))
        lh = style.line_height(style.font())
        cy = r.center().y()
        self._text(p, QRectF(r.left(), cy - lh, r.width(), lh), stereotype_of(self.node))
        self._text(p, QRectF(r.left(), cy, r.width(), lh), self.node.name, bold=True)

    def _paint_node3d(self, p, r):
        d = 12.0
        front = QRectF(r.left(), r.top() + d, r.width() - d, r.height() - d)
        p.setBrush(self._fill("node3d"))
        p.drawPolygon(QPolygonF([QPointF(r.left(), r.top() + d), QPointF(r.left() + d, r.top()),
                                 QPointF(r.right(), r.top()), QPointF(r.right() - d, r.top() + d)]))
        p.setBrush(QBrush(style.FILLS["node3d"].darker(108)))
        p.drawPolygon(QPolygonF([QPointF(r.right() - d, r.top() + d), QPointF(r.right(), r.top()),
                                 QPointF(r.right(), r.bottom() - d),
                                 QPointF(r.right() - d, r.bottom())]))
        p.setBrush(self._fill("node3d"))
        p.drawRect(front)
        lh = style.line_height(style.font(bold=True))
        y = front.top() + 4
        st = stereotype_of(self.node)
        if st:
            self._text(p, QRectF(front.left(), y, front.width(), lh), st)
            y += lh
        self._text(p, QRectF(front.left(), y, front.width(), lh), self.node.name, bold=True)

    def _paint_part(self, p, r):
        p.setBrush(self._fill("default"))
        p.drawRect(r)
        lh = style.line_height(style.font(bold=True))
        self._text(p, QRectF(r.left(), r.top() + 5, r.width(), lh), part_title(self.node),
                   bold=True)

    def _paint_port(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawRect(r)
        self._outside_label(p, r, below=False)

    def _paint_ball(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawEllipse(r)
        self._outside_label(p, r)

    def _paint_socket(self, p, r):
        p.setBrush(Qt.NoBrush)
        p.drawArc(r, 90 * 16, 180 * 16)  # nach rechts offener Halbkreis
        self._outside_label(p, r)

    def _paint_actor(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        self._stick(p, r)
        self._outside_label(p, r)

    def _stick(self, p, r):
        head = min(r.width() * 0.5, r.height() * 0.25)
        cx = r.center().x()
        p.drawEllipse(QRectF(cx - head / 2, r.top(), head, head))
        neck = r.top() + head
        hip = r.top() + r.height() * 0.62
        p.drawLine(QPointF(cx, neck), QPointF(cx, hip))
        arm_y = neck + (hip - neck) * 0.3
        p.drawLine(QPointF(r.left(), arm_y), QPointF(r.right(), arm_y))
        p.drawLine(QPointF(cx, hip), QPointF(r.left(), r.bottom()))
        p.drawLine(QPointF(cx, hip), QPointF(r.right(), r.bottom()))

    def _paint_usecase(self, p, r):
        p.setBrush(self._fill("usecase"))
        p.drawEllipse(r)
        ext = split_lines(self.node.props.get("extension_points"))
        if ext:
            style.line_height(style.font(scale=0.85))
            top = QRectF(r.left() + r.width() * 0.12, r.top() + 4, r.width() * 0.76,
                         r.height() * 0.45)
            self._text(p, top, self.node.name, Qt.AlignCenter | Qt.TextWordWrap)
            y = r.top() + r.height() * 0.5
            half = math.sqrt(max(0.0, 1 - ((y - r.center().y()) / (r.height() / 2)) ** 2))
            p.drawLine(QPointF(r.center().x() - half * r.width() / 2, y),
                       QPointF(r.center().x() + half * r.width() / 2, y))
            txt = "extension points\n" + "\n".join(ext)
            self._text(p, QRectF(r.left() + r.width() * 0.15, y + 1, r.width() * 0.7,
                                 r.height() * 0.5 - 2), txt, Qt.AlignHCenter | Qt.AlignTop,
                       scale=0.85)
        else:
            self._text(p, r.adjusted(r.width() * 0.1, 2, -r.width() * 0.1, -2), self.node.name,
                       Qt.AlignCenter | Qt.TextWordWrap)

    def _lifeline_tail(self, p, r, top):
        p.setPen(QPen(style.LINE, 1.2, Qt.DashLine))
        p.drawLine(QPointF(r.center().x(), top), QPointF(r.center().x(), r.bottom()))
        p.setPen(QPen(style.LINE, 1.3))

    def _paint_lifeline(self, p, r):
        head = QRectF(r.left(), r.top(), r.width(), LIFELINE_HEADER)
        p.setBrush(self._fill("lifeline"))
        p.drawRect(head)
        self._text(p, head.adjusted(3, 0, -3, 0), lifeline_title(self.node),
                   Qt.AlignCenter | Qt.TextWordWrap)
        self._lifeline_tail(p, r, head.bottom())

    def _paint_actor_lifeline(self, p, r):
        w = min(36.0, r.width())
        fig = QRectF(r.center().x() - w / 2, r.top(), w, 50)
        p.setBrush(QBrush(QColor("white")))
        self._stick(p, fig)
        lh = style.line_height(style.font())
        self._text(p, QRectF(r.left() - 20, fig.bottom() + 2, r.width() + 40, lh), self.node.name)
        self._lifeline_tail(p, r, r.top() + ACTOR_LIFELINE_HEADER)

    def _paint_activation(self, p, r):
        p.setBrush(self._fill("activation"))
        p.drawRect(r)

    def _paint_fragment(self, p, r):
        p.setBrush(self._fill("fragment"))
        p.drawRect(r)
        op = str(self.node.props.get("operator") or "alt")
        fb = style.font(bold=True)
        tw = style.text_width(op, fb) + 18
        h = 20.0
        p.setBrush(QBrush(QColor("white")))
        p.drawPolygon(QPolygonF([r.topLeft(), QPointF(r.left() + tw, r.top()),
                                 QPointF(r.left() + tw, r.top() + h - 6),
                                 QPointF(r.left() + tw - 6, r.top() + h),
                                 QPointF(r.left(), r.top() + h)]))
        self._text(p, QRectF(r.left(), r.top(), tw - 4, h), op, bold=True)
        operands = split_lines(self.node.props.get("operands"))
        if op == "ref":
            self._text(p, r, "\n".join(operands) or self.node.name)
            return
        n = max(1, len(operands))
        lh = style.line_height(style.font())
        body_top = r.top() + h
        seg = (r.bottom() - body_top) / n
        for i in range(n):
            y0 = body_top + i * seg
            if i > 0:
                p.setPen(QPen(style.LINE, 1.2, Qt.DashLine))
                p.drawLine(QPointF(r.left(), y0), QPointF(r.right(), y0))
                p.setPen(QPen(style.LINE, 1.3))
            if i < len(operands):
                g = operands[i].strip()
                if not g.startswith("["):
                    g = "[" + g + "]"
                x0 = r.left() + (tw + 6 if i == 0 else 8)
                self._text(p, QRectF(x0, y0 + (2 if i else -h + 2), r.width() - x0 + r.left(),
                                     lh), g, Qt.AlignLeft | Qt.AlignVCenter)

    def _paint_destruction(self, p, r):
        p.setPen(QPen(style.LINE, 2.2))
        p.drawLine(r.topLeft(), r.bottomRight())
        p.drawLine(r.topRight(), r.bottomLeft())

    def _paint_initial(self, p, r):
        p.setBrush(QBrush(style.LINE))
        p.drawEllipse(r)

    def _paint_final(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawEllipse(r)
        p.setBrush(QBrush(style.LINE))
        p.drawEllipse(r.adjusted(5, 5, -5, -5))

    def _paint_flow_final(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawEllipse(r)
        k = r.width() * 0.1464
        p.drawLine(QPointF(r.left() + k, r.top() + k), QPointF(r.right() - k, r.bottom() - k))
        p.drawLine(QPointF(r.right() - k, r.top() + k), QPointF(r.left() + k, r.bottom() - k))

    def _paint_history(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawEllipse(r)
        self._text(p, r, "H*" if self.node.props.get("deep") else "H", bold=True)

    def _paint_action(self, p, r):
        p.setBrush(self._fill("action"))
        rad = min(12.0, r.height() / 2)
        p.drawRoundedRect(r, rad, rad)
        self._text(p, r.adjusted(6, 2, -6, -2), self.node.name, Qt.AlignCenter | Qt.TextWordWrap)

    def _paint_diamond(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawPolygon(QPolygonF([QPointF(r.center().x(), r.top()),
                                 QPointF(r.right(), r.center().y()),
                                 QPointF(r.center().x(), r.bottom()),
                                 QPointF(r.left(), r.center().y())]))
        self._outside_label(p, r, below=False)

    def _paint_bar(self, p, r):
        p.setBrush(QBrush(style.LINE))
        p.drawRect(r)

    def _paint_send_signal(self, p, r):
        a = min(16.0, r.width() / 3)
        p.setBrush(self._fill("action"))
        p.drawPolygon(QPolygonF([r.topLeft(), QPointF(r.right() - a, r.top()),
                                 QPointF(r.right(), r.center().y()),
                                 QPointF(r.right() - a, r.bottom()), r.bottomLeft()]))
        self._text(p, r.adjusted(4, 0, -a, 0), self.node.name, Qt.AlignCenter | Qt.TextWordWrap)

    def _paint_accept_event(self, p, r):
        a = min(16.0, r.width() / 3)
        p.setBrush(self._fill("action"))
        p.drawPolygon(QPolygonF([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft(),
                                 QPointF(r.left() + a, r.center().y())]))
        self._text(p, r.adjusted(a, 0, -4, 0), self.node.name, Qt.AlignCenter | Qt.TextWordWrap)

    def _paint_partition_h(self, p, r):
        p.setBrush(self._fill("partition"))
        p.drawRect(r)
        hw = PARTITION_H_HEADER
        p.drawLine(QPointF(r.left() + hw, r.top()), QPointF(r.left() + hw, r.bottom()))
        p.save()
        p.translate(r.left() + hw / 2, r.center().y())
        p.rotate(-90)
        self._text(p, QRectF(-r.height() / 2, -hw / 2, r.height(), hw), self.node.name, bold=True)
        p.restore()

    def _paint_pin(self, p, r):
        p.setBrush(QBrush(QColor("white")))
        p.drawRect(r)
        label = self.node.name
        t = str(self.node.props.get("type", "") or "").strip()
        if t:
            label = f"{label} : {t}" if label else f": {t}"
        if label:
            f = style.font(scale=0.9)
            lh = style.line_height(f)
            tw = style.text_width(label, f) + 6
            side = self._pin_side()
            if side == "left":
                rect = QRectF(r.left() - tw - 2, r.top() - lh - 1, tw, lh)
                align = Qt.AlignRight | Qt.AlignVCenter
            elif side == "bottom":
                rect = QRectF(r.right() + 2, r.bottom() + 1, tw, lh)
                align = Qt.AlignLeft | Qt.AlignVCenter
            else:  # rechts / oben / frei: rechts oberhalb, außerhalb der Aktion
                rect = QRectF(r.right() + 2, r.top() - lh - 1, tw, lh)
                align = Qt.AlignLeft | Qt.AlignVCenter
            self._text(p, rect, label, align, scale=0.9)

    def _pin_side(self) -> str:
        """Seite der Aktion, an der der Pin sitzt (für die Beschriftung außen)."""
        sc = self.scene()
        d = getattr(sc, "diagram", None)
        par = d.nodes.get(self.node.parent) if d is not None and self.node.parent else None
        if par is None:
            return "right"
        n = self.node
        cx, cy = n.x + n.w / 2, n.y + n.h / 2
        dist = {"left": abs(cx - par.x), "right": abs(cx - par.x - par.w),
                "top": abs(cy - par.y), "bottom": abs(cy - par.y - par.h)}
        return min(dist, key=dist.get)

    def _paint_region(self, p, r):
        # Regionen: gestrichelte Trennlinie oben, Rahmen nur angedeutet
        p.setBrush(Qt.NoBrush)
        pen = QPen(style.LINE, 1.2, Qt.DashLine)
        p.setPen(pen)
        p.drawLine(r.topLeft(), r.topRight())
        if not self.export_mode:  # Bearbeitungshilfe, nicht im Export
            p.setPen(QPen(QColor(150, 150, 150, 90), 1, Qt.DotLine))
            p.drawRect(r)
        p.setPen(QPen(style.LINE, 1.3))
        if self.node.name:
            self._text(p, QRectF(r.left() + 6, r.top() + 1, r.width() - 12, REGION_HEADER - 2),
                       self.node.name, Qt.AlignLeft | Qt.AlignVCenter, italic=True, scale=0.9)

    def _paint_collaboration(self, p, r):
        p.setBrush(QBrush(QColor(255, 255, 255, 0)))
        p.setPen(QPen(style.LINE, 1.3, Qt.DashLine))
        p.drawEllipse(r)
        p.setPen(QPen(style.LINE, 1.3))
        lh = style.line_height(style.font(bold=True))
        self._text(p, QRectF(r.left(), r.top() + r.height() * 0.08, r.width(), lh),
                   self.node.name, bold=True)

    def _paint_state(self, p, r):
        p.setBrush(self._fill("state"))
        p.drawRoundedRect(r, 14, 14)
        acts = split_lines(self.node.props.get("activities"))
        lh = style.line_height(style.font(bold=True))
        if not acts:
            self._text(p, r, self.node.name, Qt.AlignCenter | Qt.TextWordWrap, bold=True)
            return
        self._text(p, QRectF(r.left(), r.top() + 5, r.width(), lh), self.node.name, bold=True)
        y = r.top() + lh + 9
        p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        y += 3
        for a in acts:
            if y + lh > r.bottom() + 1:
                break
            self._text(p, QRectF(r.left() + 8, y, r.width() - 12, lh), a,
                       Qt.AlignLeft | Qt.AlignVCenter)
            y += lh


# ---------------------------------------------------------------- Geometrie
def anchor_rect(item: NodeItem) -> QRectF:
    r = item.scene_rect()
    if item.kind.shape in ("lifeline", "actor_lifeline"):
        return QRectF(r.left(), r.top(), r.width(), item.header_height())
    return r


def clip_to_node(item: NodeItem, toward: QPointF) -> QPointF:
    r = anchor_rect(item)
    c = r.center()
    dx, dy = toward.x() - c.x(), toward.y() - c.y()
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return c
    hw, hh = max(r.width() / 2, 0.5), max(r.height() / 2, 0.5)
    shape = item.kind.shape
    if shape in ELLIPTIC:
        t = 1.0 / math.sqrt((dx / hw) ** 2 + (dy / hh) ** 2)
    elif shape == "diamond":
        t = 1.0 / (abs(dx) / hw + abs(dy) / hh)
    else:
        t = min(hw / abs(dx) if dx else float("inf"), hh / abs(dy) if dy else float("inf"))
    return QPointF(c.x() + dx * t, c.y() + dy * t)


def polyline_midpoint(points: List[QPointF]) -> QPointF:
    """Punkt in der Mitte (nach Länge) eines Linienzugs."""
    segs = [QLineF(points[i], points[i + 1]) for i in range(len(points) - 1)]
    total = sum(sg.length() for sg in segs)
    half = total / 2
    for sg in segs:
        if sg.length() >= half and sg.length() > 0:
            return sg.pointAt(half / sg.length())
        half -= sg.length()
    return points[-1]


def message_x(item: NodeItem, other_x: float) -> float:
    r = item.scene_rect()
    if item.kind.shape in ("lifeline", "actor_lifeline"):
        return r.center().x()
    return r.right() if other_x > r.center().x() else r.left()


def _segment_at_middle(points: List[QPointF]):
    """(Mittelpunkt, Einheitsvektor) des Linienzugs an der Längenmitte."""
    segs = [QLineF(points[i], points[i + 1]) for i in range(len(points) - 1)]
    total = sum(sg.length() for sg in segs)
    half = total / 2
    for sg in segs:
        if sg.length() > 0 and sg.length() >= half:
            break
        half -= sg.length()
    ln = sg.length() or 1.0
    t = QPointF(sg.dx() / ln, sg.dy() / ln)
    if sg.length() <= 0:
        t = QPointF(1.0, 0.0)
    return sg.pointAt(min(1.0, half / ln)) if sg.length() else sg.p1(), t


def message_layout(points: List[QPointF], messages: list) -> list:
    """Anordnung der Nachrichtenpfeile entlang eines Kommunikationslinks.

    Nachrichten Quelle → Ziel liegen auf der einen, Ziel → Quelle auf der anderen Seite
    der Linie. Jede Nachricht bekommt eine eigene Zeile (Pfeil parallel zur Linie +
    waagerechter Text). Der Block einer Seite liegt vollständig neben der Linie.
    Rückgabe je Nachricht: dict(id, a, b, kind, rect, text, row, align).
    """
    if len(points) < 2 or not messages:
        return []
    f = style.font()
    lh = style.line_height(f)
    rh = lh + MSG_ROW_PAD
    mid, t = _segment_at_middle(points)
    out = []
    for direction, sign in (("forward", 1.0), ("backward", -1.0)):
        group = [m for m in messages if m.get("direction", "forward") == direction]
        if not group:
            continue
        n = QPointF(t.y() * sign, -t.x() * sign)          # Seite der Gruppe
        d = QPointF(t.x() * sign, t.y() * sign)           # Pfeilrichtung (Sender → Empfänger)
        texts = [catalog.message_label(m) or "?" for m in group]
        tw = max(style.text_width(x, f) for x in texts) + 8
        W, H = MSG_ARROW_BOX + tw, rh * len(group)
        dist = 8 + abs(n.x()) * W / 2 + abs(n.y()) * H / 2
        c = QPointF(mid.x() + n.x() * dist, mid.y() + n.y() * dist)
        left, top = c.x() - W / 2, c.y() - H / 2
        arrow_left = n.x() >= -0.2   # Pfeil auf der linienzugewandten Seite
        dx, dy = d.x(), d.y()
        L = min(MSG_ARROW_BOX - 8, 26.0)
        if abs(dx) > 1e-6:
            L = min(L, (MSG_ARROW_BOX - 8) / abs(dx))
        if abs(dy) > 1e-6:
            L = min(L, (rh - 3) / abs(dy))
        for i, (m, txt) in enumerate(zip(group, texts)):
            y = top + i * rh
            if arrow_left:
                box = QRectF(left, y, MSG_ARROW_BOX, rh)
                rect = QRectF(left + MSG_ARROW_BOX, y + MSG_ROW_PAD / 2, tw, lh)
                align = Qt.AlignLeft | Qt.AlignVCenter
            else:
                box = QRectF(left + tw, y, MSG_ARROW_BOX, rh)
                rect = QRectF(left, y + MSG_ROW_PAD / 2, tw, lh)
                align = Qt.AlignRight | Qt.AlignVCenter
            bc = box.center()
            a = QPointF(bc.x() - dx * L / 2, bc.y() - dy * L / 2)
            b = QPointF(bc.x() + dx * L / 2, bc.y() + dy * L / 2)
            out.append({"id": m.get("id"), "a": a, "b": b,
                        "kind": m.get("kind", "sync"), "rect": rect, "text": txt,
                        "row": box.united(rect), "align": align})
    return out


class EdgeItem(QGraphicsItem):
    def __init__(self, edge: Edge, scene_ref):
        super().__init__()
        self.edge = edge
        self.scene_ref = scene_ref
        self.kind = catalog.EDGE_KINDS[edge.kind]
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setZValue(1_000_000)
        self.export_mode = False
        self._points: List[QPointF] = []
        self._bounds = QRectF()
        self._label_rects: List[QRectF] = []
        self._msg_layout: list = []
        self.sync()

    def sync(self):
        self.kind = catalog.EDGE_KINDS[self.edge.kind]
        self.prepareGeometryChange()
        self._points = self.compute_points()
        self._compute_bounds()
        self.update()

    # Route --------------------------------------------------------------
    def compute_points(self) -> List[QPointF]:
        s = self.scene_ref.node_items.get(self.edge.source)
        if self.edge.kind in catalog.EDGE_TO_EDGE:
            te = self.scene_ref.edge_items.get(self.edge.target)
            if s is None or te is None or len(te._points) < 2:
                return []
            mid = polyline_midpoint(te._points)
            return [clip_to_node(s, mid), mid]
        t = self.scene_ref.node_items.get(self.edge.target)
        if s is None or t is None:
            return []
        if self.edge.kind in tm.EDGES:
            return self._timing_points(s.node, t.node)
        if self.kind.message:
            return self._message_points(s, t)
        if s is t:
            r = anchor_rect(s)
            off = 28.0
            return [QPointF(r.right(), r.top() + r.height() * 0.35),
                    QPointF(r.right() + off, r.top() + r.height() * 0.35),
                    QPointF(r.right() + off, r.top() - off),
                    QPointF(r.left() + r.width() * 0.65, r.top() - off),
                    QPointF(r.left() + r.width() * 0.65, r.top())]
        sr, tr = anchor_rect(s), anchor_rect(t)
        if self.edge.props.get("routing") == "orthogonal":
            sc, tc = sr.center(), tr.center()
            d = getattr(self.scene_ref, "diagram", None)
            if (d is not None and d.type == "interaction_overview" and tc.y() < sc.y()
                    and abs(tc.x() - sc.x()) < (sr.width() + tr.width()) / 2):
                # Rücksprung (Schleife) nach oben: rechts außen herum führen
                x = max(sr.right(), tr.right()) + 30
                return [QPointF(sr.right(), sc.y()), QPointF(x, sc.y()), QPointF(x, tc.y()),
                        QPointF(tr.right(), tc.y())]
            if abs(tc.x() - sc.x()) >= abs(tc.y() - sc.y()):
                x1 = sr.right() if tc.x() > sc.x() else sr.left()
                x2 = tr.left() if tc.x() > sc.x() else tr.right()
                mx = (x1 + x2) / 2
                return [QPointF(x1, sc.y()), QPointF(mx, sc.y()), QPointF(mx, tc.y()),
                        QPointF(x2, tc.y())]
            y1 = sr.bottom() if tc.y() > sc.y() else sr.top()
            y2 = tr.top() if tc.y() > sc.y() else tr.bottom()
            my = (y1 + y2) / 2
            return [QPointF(sc.x(), y1), QPointF(sc.x(), my), QPointF(tc.x(), my),
                    QPointF(tc.x(), y2)]
        return [clip_to_node(s, tr.center()), clip_to_node(t, sr.center())]

    def _frame(self, lane):
        return tm.frame_of(self.scene_ref.diagram, lane) or lane

    def _timing_points(self, s: Node, t: Node) -> List[QPointF]:
        a, b = tm.edge_times(self.edge)
        fs, ft = self._frame(s), self._frame(t)
        if self.edge.kind == tm.MSG:
            return [QPointF(tm.t_to_x(fs, a), tm.lane_y_at(s, a)),
                    QPointF(tm.t_to_x(ft, b), tm.lane_y_at(t, b))]
        if self.edge.kind == tm.DURATION:
            y = s.y + tm.BAND - 8.0
            return [QPointF(tm.t_to_x(fs, a), y), QPointF(tm.t_to_x(fs, b), y)]
        x = tm.t_to_x(fs, a)
        return [QPointF(x, s.y + 2), QPointF(x, s.y + s.h - 2)]

    def timing_unit(self) -> str:
        s = self.scene_ref.diagram.nodes.get(self.edge.source)
        return tm.axis(self._frame(s))["unit"].strip() if s is not None else ""

    def timing_violated(self) -> bool:
        return self.edge.kind == tm.DURATION and tm.duration_status(self.edge) is False

    def message_y(self, s: NodeItem) -> float:
        y = self.edge.props.get("y")
        if isinstance(y, (int, float)) and not isinstance(y, bool):
            return float(y)
        r = s.scene_rect()
        return r.top() + s.header_height() + 30

    def _message_points(self, s: NodeItem, t: NodeItem) -> List[QPointF]:
        y = self.message_y(s)
        same = s is t or (t.node.parent == s.node.id) or (s.node.parent == t.node.id)
        if same:
            x = max(s.scene_rect().right(), t.scene_rect().right()) \
                if s.kind.shape == "activation" or t.kind.shape == "activation" \
                else s.scene_rect().center().x()
            return [QPointF(x, y), QPointF(x + 40, y), QPointF(x + 40, y + 20),
                    QPointF(x + 2, y + 20)]
        if self.edge.kind == "create_msg" and t.kind.shape in ("lifeline", "actor_lifeline"):
            # Erzeugungsnachricht endet am Kopf der erzeugten Lebenslinie
            tr = t.scene_rect()
            x1 = message_x(s, tr.center().x())
            x2 = tr.left() if tr.center().x() > x1 else tr.right()
            return [QPointF(x1, y), QPointF(x2, y)]
        x1 = message_x(s, t.scene_rect().center().x())
        x2 = message_x(t, x1)
        return [QPointF(x1, y), QPointF(x2, y)]

    # Beschriftungen -----------------------------------------------------
    def _labels(self):
        """Liefert (Text, Rechteck) aller Beschriftungen."""
        out = []
        pts = self._points
        if len(pts) < 2:
            return out
        f = style.font()
        lh = style.line_height(f)
        if self.edge.kind in (tm.DURATION, tm.TIMEPOINT):
            fs = style.font(scale=0.9)
            txt = (tm.duration_label(self.edge, self.timing_unit())
                   if self.edge.kind == tm.DURATION else
                   tm.time_label(self.edge, self.timing_unit()))
            w = style.text_width(txt, fs) + 8
            lh2 = style.line_height(fs)
            if self.edge.kind == tm.DURATION:
                m = (pts[0] + pts[-1]) / 2
                rect = QRectF(m.x() - w / 2, m.y() - lh2 - 3, w, lh2)
            else:
                rect = QRectF(pts[0].x() + 3, pts[0].y(), w, lh2)
            return [(txt, rect, Qt.AlignCenter)]
        label = catalog.edge_label(self.edge)
        if label:
            if len(pts) >= 4 and not self.kind.message and len(pts) == 5:
                a, b = pts[2], pts[3]
            elif len(pts) == 4 and self.kind.message:
                a, b = pts[1], pts[2]
            else:
                mid = (len(pts) - 1) // 2
                a, b = pts[mid], pts[mid + 1]
            m = (a + b) / 2
            lines = label.split("\n")
            w = style.text_width(label, f) + 8
            h = lh * len(lines)
            if self.edge.kind == tm.MSG:   # Beschriftung nahe am Sender
                a0 = pts[0]
                rect = QRectF(a0.x() + 6, a0.y() + 2, w, h)
            elif self.kind.message and len(pts) == 4:
                rect = QRectF(m.x() + 4, m.y() - h / 2, w, h)
            elif abs(a.y() - b.y()) <= abs(a.x() - b.x()) or self.kind.message:
                rect = QRectF(m.x() - w / 2, m.y() - h - 2, w, h)
            else:
                rect = QRectF(m.x() + 4, m.y() - h / 2, w, h)
            out.append((label, rect, Qt.AlignCenter))
        p = self.edge.props
        for end, (a, b) in (("source", (pts[0], pts[1])), ("target", (pts[-1], pts[-2]))):
            role = str(p.get(f"{end}_role", "") or "")
            mult = str(p.get(f"{end}_mult", "") or "")
            if not role and not mult:
                continue
            ln = QLineF(a, b)
            length = ln.length() or 1.0
            ux, uy = (b.x() - a.x()) / length, (b.y() - a.y()) / length
            nx, ny = -uy, ux
            for txt, sign in ((role, 1), (mult, -1)):
                if not txt:
                    continue
                w = style.text_width(txt, f) + 6
                along = 10 + abs(ux) * w / 2 + abs(uy) * lh / 2
                side = 4 + abs(nx) * w / 2 + abs(ny) * lh / 2
                c = QPointF(a.x() + ux * along + nx * side * sign,
                            a.y() + uy * along + ny * side * sign)
                out.append((txt, QRectF(c.x() - w / 2, c.y() - lh / 2, w, lh), Qt.AlignCenter))
        return out

    def messages(self) -> list:
        """Layout der Nachrichtenpfeile (nur Kommunikationslinks)."""
        if self.edge.kind not in catalog.MESSAGE_LINKS:
            return []
        return message_layout(self._points, catalog.link_messages(self.edge))

    def message_at(self, scene_pos: QPointF):
        """ID der Nachricht unter der Position oder ``None``."""
        for m in self._msg_layout:
            if m["row"].contains(scene_pos):
                return m["id"]
        return None

    def _compute_bounds(self):
        self._msg_layout = self.messages() if self._points else []
        if not self._points:
            self._bounds = QRectF()
            return
        poly = QPolygonF(self._points)
        r = poly.boundingRect().adjusted(-16, -16, 16, 16)
        for _, lr, _f in self._labels():
            r = r.united(lr.adjusted(-2, -2, 2, 2))
        for m in self._msg_layout:
            r = r.united(m["row"].adjusted(-3, -3, 3, 3))
        self._bounds = r

    def boundingRect(self) -> QRectF:
        return self._bounds

    def path(self) -> QPainterPath:
        path = QPainterPath()
        if self._points:
            path.moveTo(self._points[0])
            for pt in self._points[1:]:
                path.lineTo(pt)
        return path

    def shape(self) -> QPainterPath:
        st = QPainterPathStroker()
        st.setWidth(12)
        sp = st.createStroke(self.path())
        sp.setFillRule(Qt.WindingFill)
        for _, lr, _f in self._labels():
            lp = QPainterPath()
            lp.addRect(lr)
            sp = sp.united(lp)
        for m in getattr(self, "_msg_layout", []):
            lp = QPainterPath()
            lp.addRect(m["row"])
            sp = sp.united(lp)
        return sp

    # Zeichnen -------------------------------------------------------------
    def paint(self, painter: QPainter, option, widget=None):
        pts = self._points
        if len(pts) < 2:
            return
        painter.setRenderHint(QPainter.Antialiasing, True)
        selected = self.isSelected() and not self.export_mode
        color = style.SELECT if selected else style.LINE
        pen = QPen(color, 2.2 if selected else 1.3)
        if self.kind.line == "dash":
            pen.setStyle(Qt.DashLine)
        end = self.kind.end
        head_len = {"triangle": 14.0, "diamond": 18.0, "filled_diamond": 18.0}.get(end, 0.0)
        draw_pts = list(pts)
        if head_len:
            a, b = draw_pts[-2], draw_pts[-1]
            ln = QLineF(b, a)
            if ln.length() > head_len:
                ln.setLength(head_len)
                draw_pts[-1] = ln.p2()
        if self.timing_violated():
            color = QColor(200, 30, 30)
            pen.setColor(color)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPolyline(QPolygonF(draw_pts))
        self._draw_head(painter, pts[-2], pts[-1], end, color)
        if self.edge.kind == tm.DURATION:     # Maßpfeil mit Begrenzungsstrichen
            a, b = pts[0], pts[-1]
            for q in (a, b):
                painter.drawLine(QPointF(q.x(), q.y() - 6), QPointF(q.x(), q.y() + 6))
            if abs(b.x() - a.x()) > 14:
                self._draw_head(painter, a, b, "open", color)
                self._draw_head(painter, b, a, "open", color)
        painter.setFont(style.font(scale=0.9) if self.edge.kind in (tm.DURATION, tm.TIMEPOINT)
                        else style.font())
        for txt, rect, flags in self._labels():
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 215)))
            painter.drawRect(rect)
            painter.setPen(QPen(QColor(200, 30, 30) if self.timing_violated() else
                                (style.TEXT if not selected else style.SELECT)))
            painter.drawText(rect, int(flags), txt)
        for m in getattr(self, "_msg_layout", []):
            self._draw_message(painter, m, color, selected)

    def _draw_message(self, p: QPainter, m: dict, color: QColor, selected: bool):
        a, b = m["a"], m["b"]
        p.setPen(QPen(color, 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawLine(a, b)
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        hl, hw = 8.0, 4.0

        def pt(off):
            return QPointF(b.x() - hl * math.cos(ang) - off * math.sin(ang),
                           b.y() - hl * math.sin(ang) + off * math.cos(ang))
        if m["kind"] == "async":   # offene Pfeilspitze
            p.drawLine(b, pt(hw))
            p.drawLine(b, pt(-hw))
        else:                      # synchron: gefüllte, geschlossene Spitze
            p.setBrush(QBrush(color))
            p.drawPolygon(QPolygonF([b, pt(hw), pt(-hw)]))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(255, 255, 255, 215)))
        p.drawRect(m["rect"])
        p.setPen(QPen(style.TEXT if not selected else style.SELECT))
        p.setFont(style.font())
        p.drawText(m["rect"], int(m["align"]), m["text"])

    @staticmethod
    def _draw_head(p: QPainter, a: QPointF, b: QPointF, end: str, color: QColor):
        if end == "none":
            return
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        p.setPen(QPen(color, 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

        def pt(dist, off):
            return QPointF(b.x() - dist * math.cos(ang) - off * math.sin(ang),
                           b.y() - dist * math.sin(ang) + off * math.cos(ang))
        if end == "open":
            p.drawLine(b, pt(12, 6))
            p.drawLine(b, pt(12, -6))
        elif end == "filled":
            p.setBrush(QBrush(color))
            p.drawPolygon(QPolygonF([b, pt(12, 5.5), pt(12, -5.5)]))
        elif end == "triangle":
            p.setBrush(QBrush(QColor("white")))
            p.drawPolygon(QPolygonF([b, pt(14, 8), pt(14, -8)]))
        elif end in ("diamond", "filled_diamond"):
            p.setBrush(QBrush(color if end == "filled_diamond" else QColor("white")))
            p.drawPolygon(QPolygonF([b, pt(9, 5.5), pt(18, 0), pt(9, -5.5)]))
