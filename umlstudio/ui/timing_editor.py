"""Tabelle der Zustands-/Wertwechsel einer Timing-Lebenslinie (Eigenschaftsbereich)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from umlstudio.model import timing as tm


class ChangeTable(QGroupBox):
    """Zeit | Zustand/Wert | Ereignis – jede Änderung ist ein Undo-Schritt."""

    def __init__(self, controller, diagram_id, lane_id, parent=None):
        super().__init__("Verlauf (Wechsel)", parent)
        self.c = controller
        self.did, self.nid = diagram_id, lane_id
        lane = self._lane()
        self.is_state = lane is not None and lane.kind == tm.STATE_LANE
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Zeit", "Zustand" if self.is_state else "Wert", "Ereignis"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setMinimumHeight(150)
        lay.addWidget(self.table)
        row = QHBoxLayout()
        self.b_add = QPushButton("Wechsel hinzufügen")
        self.b_del = QPushButton("Wechsel entfernen")
        row.addWidget(self.b_add)
        row.addWidget(self.b_del)
        lay.addLayout(row)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color:#b00")
        lay.addWidget(self.error)
        hint = QLabel("Zeit als Zahl in der Einheit der Zeitachse. Zeilen werden nach Zeit "
                      "sortiert." + (" Zustand muss in der Zustandsliste stehen."
                                     if self.is_state else ""))
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#555")
        lay.addWidget(hint)
        self.table.itemChanged.connect(self._on_changed)
        self.b_add.clicked.connect(self._add)
        self.b_del.clicked.connect(self._remove)
        self.refresh()

    def _lane(self):
        d = self.c.diagram(self.did)
        return d.nodes.get(self.nid) if d else None

    def _rows(self):
        lane = self._lane()
        raw = lane.props.get("changes") if lane is not None else None
        return [dict(c) for c in raw if isinstance(c, dict)] if isinstance(raw, list) else []

    def refresh(self):
        if self.table.state() == QAbstractItemView.EditingState:
            return
        rows = self._rows()
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, key in enumerate(("t", "value", "event")):
                v = r.get(key, "")
                txt = tm.fmt(v) if key == "t" and isinstance(v, (int, float)) else str(v or "")
                it = QTableWidgetItem(txt)
                if j == 0:
                    it.setData(Qt.UserRole, r.get("id"))
                self.table.setItem(i, j, it)
        self.table.blockSignals(False)
        self.b_del.setEnabled(bool(rows))

    def _table_rows(self):
        out = []
        for i in range(self.table.rowCount()):
            cells = [self.table.item(i, j) for j in range(3)]
            out.append({"id": cells[0].data(Qt.UserRole) if cells[0] else None,
                        "t": cells[0].text() if cells[0] else "",
                        "value": cells[1].text() if cells[1] else "",
                        "event": cells[2].text() if cells[2] else ""})
        return out

    def _commit(self, rows):
        err = self.c.set_lane_changes(self.did, self.nid, rows)
        self.error.setText(err or "")
        self.refresh()   # bei Fehler: alter Stand wird wieder angezeigt
        return err

    def _on_changed(self, _item):
        self._commit(self._table_rows())

    def _add(self):
        rows = self._rows()
        lane = self._lane()
        d = self.c.diagram(self.did)
        ax = tm.axis(tm.frame_of(d, lane) or lane)
        last = max([tm.num(r.get("t"), ax["t_start"]) for r in rows], default=None)
        t = ax["t_start"] if last is None else min(ax["t_end"], last + ax["tick"])
        if self.is_state:
            st = tm.states(lane) or ["?"]
            cur = str(rows[-1].get("value", "")) if rows else None
            val = st[(st.index(cur) + 1) % len(st)] if cur in st else st[0]
        else:
            val = "0"
        self._commit(rows + [{"t": t, "value": val}])
        self.table.selectRow(self.table.rowCount() - 1)

    def _remove(self):
        rows = self._rows()
        sel = sorted({i.row() for i in self.table.selectedIndexes()}) or [len(rows) - 1]
        keep = [r for i, r in enumerate(rows) if i not in sel]
        self._commit(keep)
