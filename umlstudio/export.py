"""Export von Diagrammen als PNG, SVG und PDF."""
from __future__ import annotations

import os

from PySide6.QtCore import QMarginsF, QRectF, QSize, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter
from PySide6.QtSvg import QSvgGenerator

MARGIN = 20.0


class ExportError(Exception):
    pass


class _ExportContext:
    def __init__(self, scene, include_background: bool):
        self.scene = scene
        self.include_background = include_background

    def __enter__(self):
        sc = self.scene
        self.selected = list(sc.selectedItems())
        sc.clearSelection()
        sc.set_export_mode(True)
        bg = sc.background_item()
        self.bg_visible = bg.isVisible() if bg is not None else None
        if bg is not None and not self.include_background:
            bg.setVisible(False)
        rect = sc.content_rect()
        if bg is not None and self.include_background and bg.isVisible():
            rect = rect.united(bg.sceneBoundingRect())
        if rect.isNull() or rect.isEmpty():
            self.__exit__(None, None, None)
            raise ExportError("Das Diagramm ist leer – es gibt nichts zu exportieren.")
        self.rect = rect.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)
        return self

    def __exit__(self, *exc):
        sc = self.scene
        sc.set_export_mode(False)
        bg = sc.background_item()
        if bg is not None and self.bg_visible is not None:
            bg.setVisible(self.bg_visible)
        for it in self.selected:
            it.setSelected(True)
        return False


def _check_target(path: str):
    folder = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(folder):
        raise ExportError(f"Der Zielordner existiert nicht:\n{folder}")


def export_png(scene, path: str, scale: float = 2.0, include_background: bool = False):
    _check_target(path)
    with _ExportContext(scene, include_background) as ctx:
        r = ctx.rect
        w, h = int(r.width() * scale), int(r.height() * scale)
        if w * h > 400_000_000:
            raise ExportError("Das Bild wäre zu groß. Bitte einen kleineren Maßstab wählen.")
        img = QImage(max(1, w), max(1, h), QImage.Format_ARGB32)
        img.fill(QColor("white"))
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        scene.render(p, QRectF(0, 0, w, h), r)
        p.end()
    if not img.save(path, "PNG"):
        raise ExportError(f"PNG konnte nicht gespeichert werden:\n{path}")


def export_svg(scene, path: str, include_background: bool = False, title: str = "UML-Diagramm"):
    _check_target(path)
    with _ExportContext(scene, include_background) as ctx:
        r = ctx.rect
        gen = QSvgGenerator()
        gen.setFileName(path)
        gen.setSize(QSize(int(r.width()), int(r.height())))
        gen.setViewBox(QRectF(0, 0, r.width(), r.height()))
        gen.setTitle(title)
        gen.setDescription("Erstellt mit UMLStudio")
        p = QPainter()
        if not p.begin(gen):
            raise ExportError(f"SVG konnte nicht geschrieben werden:\n{path}")
        p.fillRect(QRectF(0, 0, r.width(), r.height()), QColor("white"))
        scene.render(p, QRectF(0, 0, r.width(), r.height()), r)
        p.end()
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise ExportError(f"SVG konnte nicht geschrieben werden:\n{path}")


def export_pdf(scene, path: str, include_background: bool = False, title: str = "UML-Diagramm"):
    _check_target(path)
    with _ExportContext(scene, include_background) as ctx:
        r = ctx.rect
        writer = QPdfWriter(path)
        writer.setTitle(title)
        writer.setCreator("UMLStudio")
        writer.setResolution(300)
        # Seitengröße passend zum Diagramm (1 Szeneneinheit = 1 pt)
        writer.setPageSize(QPageSize(QSizeF(r.width(), r.height()), QPageSize.Point,
                                     "Diagramm"))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Point)
        p = QPainter()
        if not p.begin(writer):
            raise ExportError(f"PDF konnte nicht geschrieben werden:\n{path}")
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        target = QRectF(0, 0, writer.width(), writer.height())
        scene.render(p, target, r, Qt.KeepAspectRatio)
        p.end()
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise ExportError(f"PDF konnte nicht geschrieben werden:\n{path}")
