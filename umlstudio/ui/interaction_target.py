"""Auswahl des Ziel-Diagramms eines ref-/Inline-Knotens (Eigenschaftsbereich)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QGroupBox, QLabel, QPushButton

from umlstudio.model import catalog
from umlstudio.model import overview as ov

NONE_TEXT = "– kein Diagramm (freier Name) –"


class TargetEditor(QGroupBox):
    """Combobox „Ziel-Diagramm“ (stabile Diagramm-ID), Status und „Ziel-Diagramm öffnen“."""

    def __init__(self, controller, diagram_id, node_id, parent=None):
        super().__init__("Interaktion", parent)
        self.c = controller
        self.did, self.nid = diagram_id, node_id
        form = QFormLayout(self)
        self.combo = QComboBox()
        self.combo.setToolTip("Sequenz-, Kommunikations- oder Timingdiagramm dieses Projekts. "
                              "Die Zuordnung bleibt beim Umbenennen erhalten.")
        form.addRow("Ziel-Diagramm", self.combo)
        self.status = QLabel()
        self.status.setWordWrap(True)
        form.addRow("Status", self.status)
        self.b_open = QPushButton("Ziel-Diagramm öffnen")
        form.addRow(self.b_open)
        self.combo.activated.connect(self._on_activated)
        self.b_open.clicked.connect(self._open)
        self.refresh()

    def _node(self):
        d = self.c.diagram(self.did)
        return d.nodes.get(self.nid) if d is not None else None

    def refresh(self):
        n = self._node()
        if n is None:
            return
        cur = str(n.props.get("target") or "")
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem(NONE_TEXT, "")
        for d in ov.candidates(self.c.project):
            self.combo.addItem(f"{d.name}  ({catalog.DIAGRAM_TYPES[d.type].label})", d.id)
        t, st = ov.resolve(self.c.project, n)
        if st == ov.MISSING:
            self.combo.addItem(f"⚠ fehlt: {n.props.get('target_name') or cur}", cur)
        elif st == ov.WRONG_TYPE:
            self.combo.addItem(f"⚠ ungültig: {t.name}", cur)
        idx = self.combo.findData(cur)
        self.combo.setCurrentIndex(max(0, idx))
        self.combo.blockSignals(False)
        text = {ov.LINKED: "verknüpft – Inhalt und Name kommen aus dem Ziel-Diagramm",
                ov.MISSING: "Ziel-Diagramm fehlt (gelöscht?) – bitte neu wählen",
                ov.WRONG_TYPE: "Ziel hat einen nicht erlaubten Diagrammtyp",
                ov.EXTERNAL: "extern – nur freier Name, wird nicht geprüft oder geöffnet",
                ov.EMPTY: "keine Interaktion zugeordnet"}[st]
        self.status.setText(text)
        self.status.setStyleSheet("color:#b00" if st in (ov.MISSING, ov.WRONG_TYPE) else
                                  "color:#555")
        self.b_open.setEnabled(st == ov.LINKED)

    def _on_activated(self, _i):
        tid = self.combo.currentData() or None
        n = self._node()
        if n is not None and tid and tid == n.props.get("target") and \
                ov.resolve(self.c.project, n)[1] != ov.LINKED:
            self.refresh()          # „fehlt“-Eintrag erneut gewählt: nichts ändern
            return
        self.c.set_interaction_target(self.did, self.nid, tid)
        self.refresh()

    def _open(self):
        self.c.open_interaction_target(self.did, self.nid)
