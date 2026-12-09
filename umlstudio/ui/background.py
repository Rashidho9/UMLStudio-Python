"""Hintergrundbilder zum Nachzeichnen (Bilder; PDF-Seiten, falls QtPdf installiert ist)."""
from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage


def pdf_available() -> bool:
    try:
        import PySide6.QtPdf  # noqa: F401
        return True
    except ImportError:
        return False


def pdf_page_count(path: str) -> int:
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    doc.load(path)
    if doc.status() != QPdfDocument.Status.Ready:
        raise ValueError("Die PDF-Datei konnte nicht geöffnet werden.")
    return doc.pageCount()


def render_pdf_page(path: str, page: int = 0, dpi: int = 150) -> QImage:
    """Rendert eine PDF-Seite (0-basiert) als Bild."""
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    doc.load(path)
    if doc.status() != QPdfDocument.Status.Ready:
        raise ValueError("Die PDF-Datei konnte nicht geöffnet werden.")
    if not 0 <= page < doc.pageCount():
        raise ValueError(f"Seite {page + 1} gibt es nicht (Seiten: {doc.pageCount()}).")
    pt = doc.pagePointSize(page)
    size = QSize(max(1, int(pt.width() * dpi / 72)), max(1, int(pt.height() * dpi / 72)))
    img = doc.render(page, size)
    if img.isNull():
        raise ValueError("Die PDF-Seite konnte nicht gerendert werden.")
    out = QImage(img.size(), QImage.Format_RGB32)
    out.fill(0xFFFFFFFF)
    from PySide6.QtGui import QPainter
    p = QPainter(out)
    p.drawImage(0, 0, img)
    p.end()
    return out
