"""Farben, Schriften und Linienstile."""
from PySide6.QtGui import QColor, QFont, QFontMetricsF

LINE = QColor("#202020")
SELECT = QColor("#1E66F5")
TEXT = QColor("#111111")
FILLS = {
    "class": QColor("#FFF9E6"), "object": QColor("#EEF6FF"), "note": QColor("#FFF7B3"),
    "container": QColor("#F7FAFF"), "package": QColor("#F3F7EC"), "component": QColor("#EEF4FB"),
    "node3d": QColor("#F1F1F1"), "usecase": QColor("#FFFFFF"), "lifeline": QColor("#FFFFFF"),
    "activation": QColor("#E6E6E6"), "action": QColor("#EAF3FF"), "state": QColor("#EAF7EE"),
    "fragment": QColor(255, 255, 255, 0), "partition": QColor(250, 250, 250, 160),
    "default": QColor("#FFFFFF"),
}

BASE_PIXEL_SIZE = 12  # Pixelgröße: unabhängig von Bildschirm-DPI und Exportauflösung


def font(bold=False, italic=False, underline=False, scale=1.0) -> QFont:
    f = QFont()
    f.setPixelSize(max(6, int(round(BASE_PIXEL_SIZE * scale))))
    f.setBold(bold)
    f.setItalic(italic)
    f.setUnderline(underline)
    return f


def metrics(f: QFont) -> QFontMetricsF:
    return QFontMetricsF(f)


def text_width(text: str, f: QFont) -> float:
    fm = QFontMetricsF(f)
    return max([fm.horizontalAdvance(t) for t in text.split("\n")] or [0])


def line_height(f: QFont) -> float:
    return QFontMetricsF(f).height() + 1
