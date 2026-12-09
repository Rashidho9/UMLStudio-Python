"""Ansicht mit Zoom, Verschieben (Pan) und Raster."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsView

MIN_ZOOM, MAX_ZOOM = 0.1, 6.0


class DiagramView(QGraphicsView):
    zoomChanged = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setBackgroundBrush(QColor("#FFFFFF"))
        self.show_grid = True
        self.grid_size = 20
        self._pan = None

    def zoom(self) -> float:
        return self.transform().m11()

    def set_zoom(self, z: float):
        z = max(MIN_ZOOM, min(MAX_ZOOM, z))
        f = z / self.zoom()
        self.scale(f, f)
        self.zoomChanged.emit(self.zoom())

    def zoom_by(self, factor: float):
        self.set_zoom(self.zoom() * factor)

    def fit(self):
        sc = self.scene()
        if sc is None:
            return
        r = sc.content_rect() if hasattr(sc, "content_rect") else sc.itemsBoundingRect()
        if r.isNull() or r.isEmpty():
            self.resetTransform()
            self.centerOn(QPointF(400, 300))
            self.zoomChanged.emit(self.zoom())
            return
        self.fitInView(r.adjusted(-30, -30, 30, 30), Qt.KeepAspectRatio)
        if self.zoom() > 2.0:
            self.set_zoom(2.0)
        self.zoomChanged.emit(self.zoom())

    def wheelEvent(self, ev):
        if ev.modifiers() & Qt.ControlModifier:
            self.zoom_by(1.15 if ev.angleDelta().y() > 0 else 1 / 1.15)
            ev.accept()
            return
        if ev.modifiers() & Qt.ShiftModifier:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - ev.angleDelta().y())
            ev.accept()
            return
        super().wheelEvent(ev)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = ev.position()
            self.setCursor(Qt.ClosedHandCursor)
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            delta = ev.position() - self._pan
            self._pan = ev.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(delta.y()))
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton and self._pan is not None:
            self._pan = None
            self.unsetCursor()
            ev.accept()
            return
        super().mouseReleaseEvent(ev)

    def drawBackground(self, painter: QPainter, rect: QRectF):
        super().drawBackground(painter, rect)
        if not self.show_grid or self.grid_size <= 0:
            return
        g = self.grid_size
        if g * self.zoom() < 6:
            return
        painter.setPen(QPen(QColor("#E8ECF2"), 0))
        left = math.floor(rect.left() / g) * g
        top = math.floor(rect.top() / g) * g
        x = left
        lines = []
        from PySide6.QtCore import QLineF
        while x < rect.right():
            lines.append(QLineF(x, rect.top(), x, rect.bottom()))
            x += g
        y = top
        while y < rect.bottom():
            lines.append(QLineF(rect.left(), y, rect.right(), y))
            y += g
        painter.drawLines(lines)
