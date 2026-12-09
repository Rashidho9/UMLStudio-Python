"""Eingabefelder für Eigenschaften (gemeinsam für Eigenschaftsbereich und Dialog)."""
from __future__ import annotations

import math

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QLineEdit,
                               QPlainTextEdit, QSpinBox)


class CommitPlainTextEdit(QPlainTextEdit):
    """Mehrzeiliges Feld, das beim Verlassen ``committed`` sendet."""
    committed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTabChangesFocus(True)
        self.setMinimumHeight(70)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self.committed.emit()


class NumberEdit(QLineEdit):
    """Zahlenfeld: leer = nicht gesetzt, Komma oder Punkt als Dezimaltrenner."""

    def number(self):
        txt = self.text().strip().replace(",", ".")
        if not txt:
            return ""
        try:
            v = float(txt)
        except ValueError:
            return None
        return v if math.isfinite(v) else None


def format_number(value):
    if isinstance(value, bool) or value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        return f"{float(value):g}"
    return str(value)


def make_field(typ, choices=None):
    if typ == "number":
        w = NumberEdit()
        w.setPlaceholderText("Zahl")
        return w
    if typ == "multiline":
        return CommitPlainTextEdit()
    if typ == "bool":
        return QCheckBox()
    if typ == "choice":
        cb = QComboBox()
        cb.addItems(list(choices or []))
        return cb
    return QLineEdit()


def get_value(widget):
    if isinstance(widget, NumberEdit):
        return widget.number()
    if isinstance(widget, (QDoubleSpinBox, QSpinBox)):
        return widget.value()
    if isinstance(widget, QPlainTextEdit):
        return widget.toPlainText()
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    if isinstance(widget, QComboBox):
        return widget.currentData() if widget.currentData() is not None else widget.currentText()
    return widget.text()


def set_value(widget, value):
    widget.blockSignals(True)
    try:
        if isinstance(widget, NumberEdit):
            text = format_number(value)
            if widget.text() != text and widget.number() != value:
                widget.setText(text)
        elif isinstance(widget, QPlainTextEdit):
            text = "" if value is None else str(value)
            if widget.toPlainText() != text:
                widget.setPlainText(text)
        elif isinstance(widget, (QDoubleSpinBox, QSpinBox)):
            widget.setValue(float(value or 0) if isinstance(widget, QDoubleSpinBox)
                            else int(value or 0))
        elif isinstance(widget, QCheckBox):
            widget.setChecked(bool(value))
        elif isinstance(widget, QComboBox):
            idx = widget.findData(value)
            if idx < 0:
                idx = widget.findText("" if value is None else str(value))
            if idx >= 0:
                widget.setCurrentIndex(idx)
        else:
            text = "" if value is None else str(value)
            if widget.text() != text:
                widget.setText(text)
    finally:
        widget.blockSignals(False)


def connect_commit(widget, fn):
    if isinstance(widget, CommitPlainTextEdit):
        widget.committed.connect(fn)
    elif isinstance(widget, QCheckBox):
        widget.toggled.connect(lambda _v: fn())
    elif isinstance(widget, QComboBox):
        widget.currentIndexChanged.connect(lambda _i: fn())
    else:
        widget.editingFinished.connect(fn)
