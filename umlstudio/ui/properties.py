"""Eigenschaftsbereich: zeigt und bearbeitet das ausgewählte Element live."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from umlstudio.model import catalog
from umlstudio.scene.items import object_title
from umlstudio.ui.fields import NumberEdit, connect_commit, get_value, make_field, set_value
from umlstudio.ui.interaction_target import TargetEditor
from umlstudio.ui.messages import MessageEditor
from umlstudio.ui.timing_editor import ChangeTable

ROUTING = [("straight", "Gerade"), ("orthogonal", "Rechtwinklig")]


class PropertyPanel(QScrollArea):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        self.setWidgetResizable(True)
        self._target = None      # (diagram_id, element_id | None)
        self._fields = {}
        self._build_empty("Kein Diagramm")
        self._apply_pending()

    # ----------------------------------------------------------------
    def _new_form(self, title):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        head = QLabel(f"<b>{title}</b>")
        head.setWordWrap(True)
        lay.addWidget(head)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        lay.addLayout(form)
        lay.addStretch(1)
        self._pending = w
        self._fields = {}
        self.message_editor = None
        self.change_table = None
        self.target_editor = None
        return lay, form

    def _apply_pending(self):
        if getattr(self, "_pending", None) is not None:
            self.setWidget(self._pending)  # erst komplett aufbauen, dann anzeigen
            self._pending = None

    def _build_empty(self, text):
        lay, form = self._new_form(text)
        self._target = None

    def show_selection(self, diagram_id, ids):
        try:
            self._show_selection(diagram_id, ids)
        finally:
            self._apply_pending()

    def _show_selection(self, diagram_id, ids):
        d = self.c.diagram(diagram_id) if diagram_id else None
        if d is None:
            self._build_empty("Kein Diagramm")
            return
        if len(ids) > 1:
            self._build_empty(f"{len(ids)} Elemente ausgewählt")
            self._target = (diagram_id, None, "multi")
            return
        if not ids:
            self._build_diagram(d)
            return
        eid = ids[0]
        if eid in d.nodes:
            self._build_node(d, d.nodes[eid])
        elif eid in d.edges:
            self._build_edge(d, d.edges[eid])
        else:
            self._build_diagram(d)

    def refresh(self):
        """Werte nach Modelländerung (z. B. Undo) aktualisieren."""
        try:
            self._refresh()
        finally:
            self._apply_pending()

    def _refresh(self):
        if not self._target:
            return
        did, eid, typ = self._target
        d = self.c.diagram(did)
        if d is None:
            self._build_empty("Kein Diagramm")
            return
        if typ == "node":
            n = d.nodes.get(eid)
            if n is None:
                self._build_diagram(d)
                return
            for key, w in self._fields.items():
                if w.hasFocus():
                    continue
                set_value(w, self._node_value(n, key))
            if self.change_table is not None:
                try:
                    self.change_table.refresh()
                except RuntimeError:
                    self.change_table = None
            if self.target_editor is not None:
                try:
                    self.target_editor.refresh()
                except RuntimeError:
                    self.target_editor = None
        elif typ == "edge":
            e = d.edges.get(eid)
            if e is None:
                self._build_diagram(d)
                return
            if e.kind != self._kind_shown:
                self._build_edge(d, e)
                return
            for key, w in self._fields.items():
                if not w.hasFocus():
                    set_value(w, self._edge_value(e, key))
            if self.message_editor is not None:
                try:
                    self.message_editor.refresh()
                except RuntimeError:
                    self.message_editor = None
        elif typ == "diagram":
            for key, w in self._fields.items():
                if not w.hasFocus():
                    set_value(w, d.name if key == "dname" else self.c.project.name)

    # ------------------------------------------------------------ Diagramm
    def _build_diagram(self, d):
        t = catalog.DIAGRAM_TYPES[d.type]
        lay, form = self._new_form(t.label)
        self._target = (d.id, None, "diagram")
        info = QLabel(t.description)
        info.setWordWrap(True)
        form.addRow(info)
        name = QLineEdit(d.name)
        form.addRow("Diagrammname", name)
        name.editingFinished.connect(lambda: self.c.rename_diagram(d.id, name.text()))
        pname = QLineEdit(self.c.project.name)
        form.addRow("Projektname", pname)
        pname.editingFinished.connect(lambda: self.c.set_project_name(pname.text()))
        self._fields = {"dname": name, "pname": pname}
        hint = QLabel("Element in der Palette wählen und auf die Zeichenfläche klicken. "
                      "Verbindungen vom Quell- zum Zielelement ziehen. Doppelklick "
                      "öffnet den Bearbeiten-Dialog.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#555")
        form.addRow(hint)

    # ------------------------------------------------------------ Element
    @staticmethod
    def _node_value(n, key):
        if key == "name":
            return n.name
        if key in ("x", "y", "w", "h"):
            return getattr(n, key)
        return n.props.get(key, "")

    def _build_node(self, d, n):
        k = catalog.NODE_KINDS[n.kind]
        lay, form = self._new_form(k.label)
        self._target = (d.id, n.id, "node")
        if k.tooltip:
            tip = QLabel(k.tooltip)
            tip.setWordWrap(True)
            tip.setStyleSheet("color:#555")
            form.addRow(tip)
        for key, label, typ, choices in k.props:
            w = make_field(typ, choices)
            set_value(w, self._node_value(n, key))
            form.addRow(label, w)
            self._fields[key] = w
            connect_commit(w, lambda key=key, w=w, t=self._target: self._commit_node(key, w, t))
        for key, label in (("x", "X"), ("y", "Y"), ("w", "Breite"), ("h", "Höhe")):
            sb = QDoubleSpinBox()
            sb.setRange(-100000, 100000)
            sb.setDecimals(0)
            sb.setKeyboardTracking(False)
            if key in ("w", "h"):
                sb.setRange(4, 100000)
                sb.setEnabled(k.resizable)
            sb.setValue(getattr(n, key))
            form.addRow(label, sb)
            self._fields[key] = sb
            sb.editingFinished.connect(self._commit_geometry)
        par = d.nodes.get(n.parent) if n.parent else None
        form.addRow("Enthalten in", QLabel(
            (par.name or catalog.NODE_KINDS[par.kind].label) if par else "–"))
        if n.kind == "composite_state":
            reg = QPushButton("Region hinzufügen (orthogonal)")
            reg.clicked.connect(lambda: self.c.add_region(d.id, n.id))
            form.addRow(reg)
        if n.kind in catalog.INTERACTION_NODES:
            self.target_editor = TargetEditor(self.c, d.id, n.id)
            lay.insertWidget(1, self.target_editor)     # oben, vor den übrigen Feldern
        if n.kind in ("timing_state_lane", "timing_value_lane"):
            self.change_table = ChangeTable(self.c, d.id, n.id)
            lay.insertWidget(lay.count() - 1, self.change_table)
        fit = QPushButton("Größe an Inhalt anpassen")
        fit.clicked.connect(lambda: self.c.fit_to_content(d.id, [n.id]))
        form.addRow(fit)

    def _commit_node(self, key, w, target):
        did, nid, _ = target
        try:
            val = get_value(w)
        except RuntimeError:  # Widget bereits gelöscht
            return
        n = self.c.diagram(did).nodes.get(nid) if self.c.diagram(did) else None
        if n is not None and isinstance(w, NumberEdit) and val is None:
            set_value(w, self._node_value(n, key))      # ungültige Zahl verwerfen
            return
        if n is None or self._node_value(n, key) == val or (
                val is False and not n.props.get(key)):
            return
        if key == "name":
            self.c.update_node(did, nid, name=val)
        else:
            self.c.update_node(did, nid, props={key: val if val not in (False,) else None})

    def _commit_geometry(self):
        if not self._target:
            return
        did, nid, _ = self._target
        n = self.c.diagram(did).nodes.get(nid)
        if n is None:
            return
        g = tuple(self._fields[k].value() for k in ("x", "y", "w", "h"))
        if g != (n.x, n.y, n.w, n.h):
            self.c.update_node(did, nid, geometry=g, text="Position/Größe ändern")

    # ---------------------------------------------------------- Verbindung
    @staticmethod
    def _edge_value(e, key):
        if key == "name":
            return e.name
        if key == "kind":
            return e.kind
        if key == "routing":
            return e.props.get("routing", "straight")
        return e.props.get(key, "")

    def _build_edge(self, d, e):
        k = catalog.EDGE_KINDS[e.kind]
        lay, form = self._new_form(k.label)
        self._target = (d.id, e.id, "edge")
        self._kind_shown = e.kind
        t = catalog.DIAGRAM_TYPES[d.type]
        kind = QComboBox()
        kinds = [x for x in t.edges if catalog.edge_group(x) == catalog.edge_group(e.kind)]
        if e.kind not in kinds:
            kinds.append(e.kind)
        for x in kinds:
            kind.addItem(catalog.EDGE_KINDS[x].label, x)
        set_value(kind, e.kind)
        form.addRow("Art", kind)
        self._fields["kind"] = kind
        kind.currentIndexChanged.connect(lambda _i: self.c.update_edge(d.id, e.id,
                                                                       kind=kind.currentData()))
        s, tg = d.nodes.get(e.source), d.nodes.get(e.target)
        def title(n):
            if n is None:
                return "?"
            if n.kind == "comm_object":
                return object_title(n)
            return n.name or catalog.NODE_KINDS[n.kind].label
        form.addRow("Von", QLabel(title(s)))
        if e.kind in catalog.EDGE_TO_EDGE:
            form.addRow("Nach", QLabel("Assoziation"))
        else:
            form.addRow("Nach", QLabel(title(tg)))
        if k.tooltip:
            tip = QLabel(k.tooltip)
            tip.setWordWrap(True)
            tip.setStyleSheet("color:#555")
            form.addRow(tip)
        for key, label, typ, choices in k.props:
            w = make_field(typ, choices)
            set_value(w, self._edge_value(e, key))
            form.addRow(label, w)
            self._fields[key] = w
            connect_commit(w, lambda key=key, w=w, t=self._target: self._commit_edge(key, w, t))
        if not k.message:
            r = QComboBox()
            for val, lab in ROUTING:
                r.addItem(lab, val)
            set_value(r, self._edge_value(e, "routing"))
            form.addRow("Linienführung", r)
            self._fields["routing"] = r
            r.currentIndexChanged.connect(lambda _i: self.c.update_edge(
                d.id, e.id, props={"routing": r.currentData() if r.currentData() != "straight"
                                   else None}))
        rev = QPushButton("Richtung umkehren")
        rev.clicked.connect(lambda: self.c.update_edge(d.id, e.id, reverse=True))
        form.addRow(rev)
        if e.kind in catalog.MESSAGE_LINKS:
            self.message_editor = MessageEditor(self.c, d.id, e.id)
            lay.insertWidget(lay.count() - 1, self.message_editor)

    def select_message(self, edge_id, message_id):
        """Nachricht im Editor auswählen (z. B. nach Klick auf den Pfeil)."""
        if self.message_editor is not None and self.message_editor.eid == edge_id:
            self.message_editor.select(message_id)

    def _commit_edge(self, key, w, target):
        did, eid, _ = target
        try:
            val = get_value(w)
        except RuntimeError:
            return
        e = self.c.diagram(did).edges.get(eid) if self.c.diagram(did) else None
        if e is not None and isinstance(w, NumberEdit) and val is None:
            set_value(w, self._edge_value(e, key))      # ungültige Zahl verwerfen
            return
        if e is None or self._edge_value(e, key) == val:
            return
        if key == "name":
            self.c.update_edge(did, eid, name=val)
        else:
            self.c.update_edge(did, eid, props={key: val})
