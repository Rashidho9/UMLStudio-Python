"""Nachrichten-Editor für Kommunikationslinks (Eigenschaftsbereich).

Zeigt alle Nachrichten eines Links als Liste. Darunter werden die Felder der
ausgewählten Nachricht bearbeitet. Jede Änderung ist ein eigener Undo-Schritt.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout, QWidget)

from umlstudio.model import catalog
from umlstudio.scene.items import object_title
from umlstudio.ui.fields import set_value

TEXT_FIELDS = (
    ("number", "Sequenznummer (z. B. 1, 1.2.1, 1a)"),
    ("condition", "Bedingung / Iteration [ ] (z. B. i := 1..N)"),
    ("result", "Rückgabe (variable :=)"),
    ("operation", "Operation"),
    ("arguments", "Argumente"),
    ("text", "Freier Text (ersetzt die Beschriftung)"),
)


class MessageEditor(QGroupBox):
    def __init__(self, controller, diagram_id, edge_id, parent=None):
        super().__init__("Nachrichten an diesem Link", parent)
        self.c = controller
        self.did, self.eid = diagram_id, edge_id
        self.current = None   # ID der ausgewählten Nachricht
        lay = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setMinimumHeight(110)
        lay.addWidget(self.list)
        row = QHBoxLayout()
        self.b_add = QPushButton("Nachricht hinzufügen")
        self.b_del = QPushButton("Entfernen")
        row.addWidget(self.b_add)
        row.addWidget(self.b_del)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.b_up = QPushButton("Nach oben")
        self.b_down = QPushButton("Nach unten")
        row2.addWidget(self.b_up)
        row2.addWidget(self.b_down)
        lay.addLayout(row2)
        self.detail = QWidget()
        form = QFormLayout(self.detail)
        form.setContentsMargins(0, 4, 0, 0)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.direction = QComboBox()
        form.addRow("Richtung", self.direction)
        self.call = QComboBox()
        self.call.addItem("synchron (gefüllte Spitze)", "sync")
        self.call.addItem("asynchron (offene Spitze)", "async")
        form.addRow("Aufrufart", self.call)
        self.fields = {}
        for key, label in TEXT_FIELDS:
            w = QLineEdit()
            w.setObjectName("msg_" + key)
            form.addRow(label, w)
            self.fields[key] = w
            w.editingFinished.connect(lambda key=key: self._commit(key))
            if key == "number":
                self.iteration = QCheckBox("Iteration (*)")
                form.addRow("", self.iteration)
        self.preview = QLabel()
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("color:#555")
        form.addRow("Anzeige", self.preview)
        lay.addWidget(self.detail)
        hint = QLabel("Syntax: Nummer[*] [Bedingung]: rückgabe := operation(argumente). "
                      "Nummern werden nicht automatisch geändert.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#555")
        lay.addWidget(hint)
        self.list.currentItemChanged.connect(self._on_current)
        self.b_add.clicked.connect(self._add)
        self.b_del.clicked.connect(self._remove)
        self.b_up.clicked.connect(lambda: self._move(-1))
        self.b_down.clicked.connect(lambda: self._move(1))
        self.direction.currentIndexChanged.connect(lambda _i: self._commit("direction"))
        self.call.currentIndexChanged.connect(lambda _i: self._commit("kind"))
        self.iteration.toggled.connect(lambda _v: self._commit("iteration"))
        self.refresh()

    # ------------------------------------------------------------------
    def _edge(self):
        d = self.c.diagram(self.did)
        return d.edges.get(self.eid) if d else None, d

    def _messages(self):
        e, _d = self._edge()
        return catalog.link_messages(e)

    def _message(self, mid):
        for m in self._messages():
            if m.get("id") == mid:
                return m
        return None

    @staticmethod
    def _arrow(m):
        return "→" if m.get("direction", "forward") == "forward" else "←"

    def refresh(self):
        """Liste und Felder aus dem Modell neu füllen (z. B. nach Undo)."""
        e, d = self._edge()
        if e is None:
            return
        names = []
        for nid in (e.source, e.target):
            n = d.nodes.get(nid)
            names.append((object_title(n) or "?") if n else "?")
        self.direction.blockSignals(True)
        self.direction.clear()
        self.direction.addItem(f"{names[0]} → {names[1]}", "forward")
        self.direction.addItem(f"{names[1]} → {names[0]}", "backward")
        self.direction.blockSignals(False)
        msgs = self._messages()
        ids = [m.get("id") for m in msgs]
        if self.current not in ids:
            self.current = ids[-1] if ids else None
        self.list.blockSignals(True)
        self.list.clear()
        for m in msgs:
            kind = "sync" if m.get("kind", "sync") == "sync" else "async"
            it = QListWidgetItem(f"{self._arrow(m)} {catalog.message_label(m) or '(leer)'}"
                                 f"   [{kind}]")
            it.setData(Qt.UserRole, m.get("id"))
            self.list.addItem(it)
            if m.get("id") == self.current:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self._fill()

    def _fill(self):
        m = self._message(self.current)
        has = m is not None
        self.detail.setEnabled(has)
        for b in (self.b_del, self.b_up, self.b_down):
            b.setEnabled(has)
        m = m or {}
        if not self.direction.hasFocus():
            set_value(self.direction, m.get("direction", "forward"))
        if not self.call.hasFocus():
            set_value(self.call, m.get("kind", "sync"))
        set_value(self.iteration, bool(m.get("iteration")))
        for key, w in self.fields.items():
            if not w.hasFocus():
                set_value(w, m.get(key, ""))
        self.preview.setText(catalog.message_label(m) if has else "–")

    def select(self, mid):
        self.current = mid
        self.refresh()

    # ------------------------------------------------------------------
    def _on_current(self, item, _prev):
        self.current = item.data(Qt.UserRole) if item is not None else None
        self._fill()

    def _add(self):
        mid = self.c.add_message(self.did, self.eid, operation="nachricht")
        if mid:
            self.select(mid)
            self.fields["operation"].setFocus()
            self.fields["operation"].selectAll()

    def _remove(self):
        if self.current:
            self.c.remove_message(self.did, self.eid, self.current)
            self.refresh()

    def _move(self, delta):
        if self.current:
            self.c.move_message(self.did, self.eid, self.current, delta)
            self.refresh()

    def _commit(self, key):
        m = self._message(self.current)
        if m is None:
            return
        try:
            if key == "direction":
                val = self.direction.currentData()
            elif key == "kind":
                val = self.call.currentData()
            elif key == "iteration":
                val = self.iteration.isChecked()
            else:
                val = self.fields[key].text()
        except RuntimeError:   # Widget bereits gelöscht
            return
        old = m.get(key, {"direction": "forward", "kind": "sync", "iteration": False}.get(key, ""))
        if val == old or val is None:
            return
        self.c.update_message(self.did, self.eid, self.current, **{key: val})
        self.refresh()
