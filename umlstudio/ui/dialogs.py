"""Deutsche Dialoge und Meldungen."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QTextBrowser, QVBoxLayout, QCheckBox)

from umlstudio import __version__
from umlstudio.model import catalog
from umlstudio.ui.fields import NumberEdit, get_value, make_field, set_value
from umlstudio.ui.properties import ROUTING


def _german_buttons(box: QDialogButtonBox):
    names = {QDialogButtonBox.Ok: "OK", QDialogButtonBox.Cancel: "Abbrechen",
             QDialogButtonBox.Close: "Schließen", QDialogButtonBox.Yes: "Ja",
             QDialogButtonBox.No: "Nein"}
    for std, text in names.items():
        b = box.button(std)
        if b is not None:
            b.setText(text)


def error(parent, title, text):
    box = QMessageBox(QMessageBox.Critical, title, text, parent=parent)
    box.addButton("OK", QMessageBox.AcceptRole)
    box.exec()


def info(parent, title, text):
    box = QMessageBox(QMessageBox.Information, title, text, parent=parent)
    box.addButton("OK", QMessageBox.AcceptRole)
    box.exec()


def ask_yes_no(parent, title, text, yes="Ja", no="Nein") -> bool:
    box = QMessageBox(QMessageBox.Question, title, text, parent=parent)
    y = box.addButton(yes, QMessageBox.YesRole)
    box.addButton(no, QMessageBox.NoRole)
    box.setDefaultButton(y)
    box.exec()
    return box.clickedButton() is y


def ask_save_changes(parent, name) -> str:
    """Rückgabe: 'save' | 'discard' | 'cancel'."""
    box = QMessageBox(QMessageBox.Warning, "Ungespeicherte Änderungen",
                      f"Das Projekt „{name}“ enthält ungespeicherte Änderungen.\n"
                      "Möchten Sie die Änderungen speichern?", parent=parent)
    s = box.addButton("Speichern", QMessageBox.AcceptRole)
    d = box.addButton("Nicht speichern", QMessageBox.DestructiveRole)
    c = box.addButton("Abbrechen", QMessageBox.RejectRole)
    box.setDefaultButton(s)
    box.setEscapeButton(c)
    box.exec()
    clicked = box.clickedButton()
    return "save" if clicked is s else "discard" if clicked is d else "cancel"


class NewDiagramDialog(QDialog):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neues Diagramm")
        self.c = controller
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.type_box = QComboBox()
        for key, t in catalog.DIAGRAM_TYPES.items():
            self.type_box.addItem(t.label, key)
            self.type_box.setItemData(self.type_box.count() - 1, t.description, Qt.ToolTipRole)
        self.name = QLineEdit()
        form.addRow("Diagrammtyp", self.type_box)
        form.addRow("Name", self.name)
        self.desc = QLabel()
        self.desc.setWordWrap(True)
        form.addRow(self.desc)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        _german_buttons(bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.type_box.currentIndexChanged.connect(self._update)
        self._update()

    def _update(self):
        key = self.type_box.currentData()
        self.name.setText(self.c.unique_diagram_name(key))
        self.desc.setText(catalog.DIAGRAM_TYPES[key].description)

    def result_values(self):
        return self.type_box.currentData(), self.name.text().strip()


class ElementDialog(QDialog):
    """Bearbeiten-Dialog (Doppelklick) für Element oder Verbindung."""

    def __init__(self, controller, diagram_id, element_id, parent=None):
        super().__init__(parent)
        self.c, self.did, self.eid = controller, diagram_id, element_id
        d = controller.diagram(diagram_id)
        self.is_node = element_id in d.nodes
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.fields = {}
        if self.is_node:
            n = d.nodes[element_id]
            k = catalog.NODE_KINDS[n.kind]
            self.setWindowTitle(f"{k.label} bearbeiten")
            for key, label, typ, choices in k.props:
                w = make_field(typ, choices)
                set_value(w, n.name if key == "name" else n.props.get(key, ""))
                form.addRow(label, w)
                self.fields[key] = w
            if not k.props:
                form.addRow(QLabel("Dieses Element hat keine Texteigenschaften."))
            if k.tooltip:
                form.addRow(QLabel(k.tooltip))
        else:
            e = d.edges[element_id]
            k = catalog.EDGE_KINDS[e.kind]
            self.setWindowTitle(f"{k.label} bearbeiten")
            kind = QComboBox()
            t = catalog.DIAGRAM_TYPES[d.type]
            kinds = [x for x in t.edges if catalog.edge_group(x) == catalog.edge_group(e.kind)]
            if e.kind not in kinds:
                kinds.append(e.kind)
            for x in kinds:
                kind.addItem(catalog.EDGE_KINDS[x].label, x)
            set_value(kind, e.kind)
            form.addRow("Art", kind)
            self.fields["kind"] = kind
            # alle denkbaren Felder dieser Diagrammart anbieten
            seen = set()
            for x in kinds:
                for key, label, typ, choices in catalog.EDGE_KINDS[x].props:
                    if key in seen:
                        continue
                    seen.add(key)
                    w = make_field(typ, choices)
                    set_value(w, e.name if key == "name" else e.props.get(key, ""))
                    form.addRow(label, w)
                    self.fields[key] = w
            if not k.message:
                r = QComboBox()
                for val, lab in ROUTING:
                    r.addItem(lab, val)
                set_value(r, e.props.get("routing", "straight"))
                form.addRow("Linienführung", r)
                self.fields["routing"] = r
            self.reverse = QCheckBox("Richtung umkehren")
            form.addRow(self.reverse)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        _german_buttons(bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def apply(self):
        vals = {k: get_value(w) for k, w in self.fields.items()
                if not (isinstance(w, NumberEdit) and w.number() is None)}  # ungültig: behalten
        if self.is_node:
            name = vals.pop("name", None)
            props = {k: (v if v is not False else None) for k, v in vals.items()}
            self.c.update_node(self.did, self.eid, name=name, props=props,
                               text="Element bearbeiten")
        else:
            kind = vals.pop("kind")
            name = vals.pop("name", None)
            if vals.get("routing") == "straight":
                vals["routing"] = None
            self.c.update_edge(self.did, self.eid, kind=kind, name=name, props=vals,
                               reverse=self.reverse.isChecked())


class IssuesList(QListWidget):
    def show_issues(self, issues):
        self.clear()
        if not issues:
            self.addItem("Keine Auffälligkeiten gefunden.")
            return
        for iss in issues:
            it = QListWidgetItem(f"{iss.level}: {iss.message}")
            it.setData(Qt.UserRole, iss.element_id)
            self.addItem(it)


SHORTCUTS = """
<h3>Bedienung</h3>
<ul>
<li><b>Element einfügen:</b> in der Palette wählen, dann auf die Zeichenfläche klicken
(mit <i>Umschalt</i> mehrere nacheinander).</li>
<li><b>Verbindung:</b> Verbindungsart wählen, auf dem Quellelement drücken und zum Ziel ziehen.</li>
<li><b>Verschieben:</b> Element ziehen; Pfeiltasten (Umschalt = 1 Pixel).</li>
<li><b>Größe ändern:</b> am kleinen Quadrat unten rechts ziehen.</li>
<li><b>Bearbeiten:</b> Doppelklick oder Eigenschaftsbereich rechts.</li>
<li><b>Verschachteln:</b> Element in einen Container (Paket, Komponente, Systemgrenze,
Swimlane, Lebenslinie …) ziehen. Ports rasten am Rand ein.</li>
<li><b>Sequenznachrichten:</b> Nachricht anklicken und senkrecht ziehen.</li>
<li><b>Kommunikationsdiagramm:</b> Link auswählen, rechts unter „Nachrichten an diesem Link“
Nachrichten hinzufügen, Richtung und synchron/asynchron wählen.</li>
<li><b>Timingdiagramm:</b> Lebenslinien in den Timing-Rahmen setzen; Wechsel in der Tabelle
„Verlauf (Wechsel)“ eintragen. Zeitnachricht zwischen zwei Lebenslinien ziehen (x-Position =
Sende-/Empfangszeit), Dauer- und Zeitpunktschranke auf einer Lebenslinie ziehen.</li>
<li><b>Interaktionsübersicht:</b> „Interaktionsrahmen (sd)“ setzen, Start-/Endknoten,
„Interaktionsreferenz (ref)“ und „Inline-Interaktion“ hineinsetzen und mit „Kontrollfluss“
verbinden. Rechts unter „Interaktion“ das „Ziel-Diagramm“ wählen (Sequenz, Kommunikation oder
Timing dieses Projekts). Doppelklick oder „Ziel-Diagramm öffnen“ wechselt zum Ziel; bearbeitet
wird dort, die Inline-Vorschau aktualisiert sich.</li>
<li><b>Ansicht verschieben:</b> mittlere Maustaste ziehen, Mausrad, Umschalt+Mausrad.</li>
<li><b>Zoom:</b> Strg+Mausrad, Strg+Plus/Minus, Strg+0 = 100 %, Strg+Umschalt+F = Einpassen.</li>
</ul>
<h3>Tastenkürzel</h3>
<table>
<tr><td>Strg+N / O / S</td><td>Neues Projekt / Öffnen / Speichern</td></tr>
<tr><td>Strg+Umschalt+S</td><td>Speichern unter</td></tr>
<tr><td>Strg+Z / Strg+Y</td><td>Rückgängig / Wiederholen</td></tr>
<tr><td>Strg+X / C / V</td><td>Ausschneiden / Kopieren / Einfügen</td></tr>
<tr><td>Strg+D</td><td>Duplizieren</td></tr>
<tr><td>Entf</td><td>Löschen</td></tr>
<tr><td>Strg+A</td><td>Alles auswählen</td></tr>
<tr><td>Esc</td><td>Werkzeug abbrechen / Auswahl aufheben</td></tr>
<tr><td>F2</td><td>Ausgewähltes Element bearbeiten</td></tr>
<tr><td>Strg+G</td><td>Raster ein/aus</td></tr>
</table>
<p>Klassen: Präfix <code>{static}</code> unterstreicht ein Attribut/eine Methode,
<code>{abstract}</code> setzt es kursiv.</p>
"""


class TextDialog(QDialog):
    def __init__(self, title, html, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(560, 560)
        lay = QVBoxLayout(self)
        tb = QTextBrowser()
        tb.setOpenExternalLinks(False)
        tb.setHtml(html)
        lay.addWidget(tb)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        _german_buttons(bb)
        bb.rejected.connect(self.reject)
        bb.accepted.connect(self.accept)
        lay.addWidget(bb)


ABOUT = f"""
<h2>UMLStudio {__version__}</h2>
<p>Desktopprogramm zum Erstellen und Bearbeiten von UML-Diagrammen.<br>
Arbeitet vollständig offline. Projektdateien: <code>.umls</code> (JSON).</p>
<p>Unterstützte Diagrammtypen: {", ".join(t.label for t in catalog.DIAGRAM_TYPES.values())}.</p>
<p>Oberfläche: Qt for Python (PySide6, LGPLv3). Siehe THIRD_PARTY_NOTICES.md.</p>
"""
