"""Hauptfenster von UMLStudio."""
from __future__ import annotations

import base64
import os
from typing import Optional

from PySide6.QtCore import QBuffer, QIODevice, QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QImage, QKeySequence
from PySide6.QtWidgets import (QDockWidget, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QPushButton,
                               QStackedWidget, QTabBar, QTabWidget, QToolBar, QVBoxLayout, QWidget)

from umlstudio import APP_NAME
from umlstudio.controller import DocumentController
from umlstudio.export import ExportError, export_pdf, export_png, export_svg
from umlstudio.model import catalog
from umlstudio.model.validation import check_diagram
from umlstudio.persistence.storage import FILE_EXTENSION, ProjectFileError
from umlstudio.scene.view import DiagramView
from umlstudio.ui import dialogs
from umlstudio.ui.palette import Palette
from umlstudio.ui.properties import PropertyPanel

FILTER = f"UMLStudio-Projekt (*{FILE_EXTENSION});;Alle Dateien (*)"
AUTOSAVE_MS = 60_000
MAX_RECENT = 8


class MainWindow(QMainWindow):
    def __init__(self, controller: Optional[DocumentController] = None, autosave=None,
                 settings: Optional[QSettings] = None):
        super().__init__()
        self.c = controller or DocumentController()
        self.autosave = autosave
        self.settings = settings or QSettings()
        self.resize(1400, 860)
        self._scene = None
        self._build_ui()
        self._build_actions()
        self._connect()
        self._on_diagrams_changed()
        self._on_current_changed(self.c.current_id or "")
        self._update_title()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.do_autosave)
        self._timer.start(AUTOSAVE_MS)

    # ------------------------------------------------------------ Aufbau
    def _build_ui(self):
        self.view = DiagramView()
        self.stack = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        lab = QLabel("<h2>Kein Diagramm vorhanden</h2>"
                     "<p>Legen Sie über <b>Diagramm → Neues Diagramm</b> ein Diagramm an.</p>")
        lab.setAlignment(Qt.AlignCenter)
        el.addWidget(lab)
        btn = QPushButton("Neues Diagramm …")
        btn.clicked.connect(self.new_diagram)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn)
        row.addStretch(1)
        el.addLayout(row)
        el.addStretch(1)
        self.stack.addWidget(empty)
        self.stack.addWidget(self.view)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.addTab(self.stack, "UML")
        tab_bar = self.tabs.tabBar()
        tab_bar.setTabButton(0, QTabBar.RightSide, None)
        tab_bar.setTabButton(0, QTabBar.LeftSide, None)
        self.setCentralWidget(self.tabs)
        self._uml_dock_visibility = None
        self._netzplan_fenster = set()

        self.diagram_list = QListWidget()
        self.diagram_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.diagram_list.setToolTip("Doppelklick zum Umbenennen")
        d1 = QDockWidget("Projekt", self)
        d1.setObjectName("dock_project")
        d1.setWidget(self.diagram_list)
        self.addDockWidget(Qt.LeftDockWidgetArea, d1)
        self.palette = Palette()
        d2 = QDockWidget("Werkzeuge", self)
        d2.setObjectName("dock_tools")
        d2.setWidget(self.palette)
        self.addDockWidget(Qt.LeftDockWidgetArea, d2)
        self.props = PropertyPanel(self.c)
        d3 = QDockWidget("Eigenschaften", self)
        d3.setObjectName("dock_props")
        d3.setWidget(self.props)
        self.addDockWidget(Qt.RightDockWidgetArea, d3)
        self.issues = dialogs.IssuesList()
        self.issues_dock = QDockWidget("Prüfergebnisse", self)
        self.issues_dock.setObjectName("dock_issues")
        self.issues_dock.setWidget(self.issues)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.issues_dock)
        self.issues_dock.hide()
        self.resizeDocks([d1, d2], [170, 560], Qt.Vertical)
        self.resizeDocks([d1, d3], [270, 320], Qt.Horizontal)
        d2.setMinimumWidth(240)
        d3.setMinimumWidth(260)
        self.zoom_label = QLabel("100 %")
        self.statusBar().addPermanentWidget(self.zoom_label)
        self.docks = (d1, d2, d3)

    def _act(self, text, slot, shortcut=None, tip=None, checkable=False):
        a = QAction(text, self)
        if shortcut:
            if isinstance(shortcut, (list, tuple)):
                a.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                a.setShortcut(QKeySequence(shortcut))
        if tip:
            a.setStatusTip(tip)
        a.setCheckable(checkable)
        a.triggered.connect(slot)
        self.addAction(a)
        return a

    def _build_actions(self):
        mb = self.menuBar()
        S = QKeySequence.StandardKey
        # Datei
        m = mb.addMenu("&Datei")
        self.a_new = self._act("&Neues Projekt", self.new_project, S.New)
        self.a_open = self._act("Ö&ffnen …", self.open_dialog, S.Open)
        self.recent_menu = QMenu("Zuletzt geöffnet", self)
        self.a_save = self._act("&Speichern", self.save, S.Save)
        self.a_save_as = self._act("Speichern &unter …", self.save_as, "Ctrl+Shift+S")
        self.a_png = self._act("Als &PNG exportieren …", lambda: self.export("png"))
        self.a_svg = self._act("Als &SVG exportieren …", lambda: self.export("svg"))
        self.a_pdf = self._act("Als P&DF exportieren …", lambda: self.export("pdf"))
        self.a_quit = self._act("&Beenden", self.close, "Ctrl+Q")
        for a in (self.a_new, self.a_open):
            m.addAction(a)
        m.addMenu(self.recent_menu)
        m.addSeparator()
        m.addAction(self.a_save)
        m.addAction(self.a_save_as)
        m.addSeparator()
        exp = m.addMenu("Exportieren")
        for a in (self.a_png, self.a_svg, self.a_pdf):
            exp.addAction(a)
        m.addSeparator()
        m.addAction(self.a_quit)
        # Bearbeiten
        m = mb.addMenu("&Bearbeiten")
        self.a_undo = self.c.undo_stack.createUndoAction(self, "Rückgängig")
        self.a_undo.setShortcut(S.Undo)
        self.a_redo = self.c.undo_stack.createRedoAction(self, "Wiederholen")
        self.a_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.addAction(self.a_undo)
        self.addAction(self.a_redo)
        self.a_cut = self._act("Ausschneiden", self.cut, S.Cut)
        self.a_copy = self._act("Kopieren", self.copy, S.Copy)
        self.a_paste = self._act("Einfügen", self.paste, S.Paste)
        self.a_dup = self._act("Duplizieren", self.duplicate, "Ctrl+D")
        self.a_del = self._act("Löschen", self.delete, [QKeySequence(S.Delete), "Backspace"])
        self.a_all = self._act("Alles auswählen", self.select_all, S.SelectAll)
        self.a_edit = self._act("Element bearbeiten …", self.edit_selected, "F2")
        for a in (self.a_undo, self.a_redo, None, self.a_cut, self.a_copy, self.a_paste,
                  self.a_dup, self.a_del, None, self.a_all, self.a_edit):
            m.addSeparator() if a is None else m.addAction(a)
        # Ansicht
        m = mb.addMenu("&Ansicht")
        self.a_zin = self._act("Vergrößern", lambda: self.view.zoom_by(1.25),
                               [QKeySequence(S.ZoomIn), "Ctrl+="])
        self.a_zout = self._act("Verkleinern", lambda: self.view.zoom_by(0.8), S.ZoomOut)
        self.a_z100 = self._act("Originalgröße (100 %)", lambda: self.view.set_zoom(1.0), "Ctrl+0")
        self.a_fit = self._act("Diagramm einpassen", self.view.fit, "Ctrl+Shift+F")
        self.a_grid = self._act("Raster anzeigen", self.toggle_grid, "Ctrl+G", checkable=True)
        self.a_snap = self._act("Am Raster ausrichten", self.toggle_snap, checkable=True)
        self.a_grid.setChecked(self.settings.value("view/grid", True, type=bool))
        self.a_snap.setChecked(self.settings.value("view/snap", True, type=bool))
        self.view.show_grid = self.a_grid.isChecked()
        self.c.snap = self.a_snap.isChecked()
        for a in (self.a_zin, self.a_zout, self.a_z100, self.a_fit, None, self.a_grid,
                  self.a_snap):
            m.addSeparator() if a is None else m.addAction(a)
        m.addSeparator()
        for dock in self.docks + (self.issues_dock,):
            m.addAction(dock.toggleViewAction())
        # Anordnen
        m = mb.addMenu("A&nordnen")
        self.align_actions = []
        for text, mode in (("Links ausrichten", "left"), ("Horizontal zentrieren", "hcenter"),
                           ("Rechts ausrichten", "right"), ("Oben ausrichten", "top"),
                           ("Vertikal zentrieren", "vcenter"), ("Unten ausrichten", "bottom")):
            a = self._act(text, lambda _=False, md=mode: self.align(md))
            self.align_actions.append(a)
            m.addAction(a)
        m.addSeparator()
        self.a_dist_h = self._act("Horizontal verteilen", lambda: self.distribute(True))
        self.a_dist_v = self._act("Vertikal verteilen", lambda: self.distribute(False))
        self.a_same = self._act("Gleiche Größe wie erstes Element", self.same_size)
        self.a_fitc = self._act("Größe an Inhalt anpassen", self.fit_content, "Ctrl+Shift+A")
        self.a_front = self._act("In den Vordergrund", lambda: self.z_order(True), "Ctrl+]")
        self.a_back = self._act("In den Hintergrund", lambda: self.z_order(False), "Ctrl+[")
        for a in (self.a_dist_h, self.a_dist_v, self.a_same, self.a_fitc, None, self.a_front,
                  self.a_back):
            m.addSeparator() if a is None else m.addAction(a)
        # Diagramm
        m = mb.addMenu("D&iagramm")
        self.a_new_d = self._act("Neues Diagramm …", self.new_diagram, "Ctrl+Shift+N")
        self.a_ren_d = self._act("Umbenennen …", self.rename_diagram)
        self.a_dup_d = self._act("Duplizieren", self.duplicate_diagram)
        self.a_del_d = self._act("Löschen", self.delete_diagram)
        self.a_up_d = self._act("Nach oben", lambda: self._move_diagram(-1))
        self.a_down_d = self._act("Nach unten", lambda: self._move_diagram(1))
        self.a_check = self._act("Modell prüfen", self.check_model, "F7")
        self.a_netzplan = self._act("Netzplan (Projektmanagement) …", self.open_netzplan,
                                    "Ctrl+Shift+P")
        self.a_netzuebung = self._act("Netzplan üben (Übungsmodus) …", self.open_netzplan_uebung,
                                      "Ctrl+Shift+U")
        self.a_bg = self._act("Hintergrundbild laden (zum Nachzeichnen) …", self.load_background)
        self.a_bg_op = self._act("Hintergrund-Deckkraft …", self.background_opacity)
        self.a_bg_scale = self._act("Hintergrund-Größe …", self.background_scale)
        self.a_bg_vis = self._act("Hintergrundbild anzeigen", self.toggle_background,
                                  checkable=True)
        self.a_bg_del = self._act("Hintergrundbild entfernen", self.remove_background)
        self.a_proj = self._act("Projektname …", self.rename_project)
        for a in (self.a_new_d, self.a_ren_d, self.a_dup_d, self.a_del_d, self.a_up_d,
                  self.a_down_d, None, self.a_check, self.a_netzplan, self.a_netzuebung, None, self.a_bg, self.a_bg_op, self.a_bg_scale,
                  self.a_bg_vis, self.a_bg_del, None, self.a_proj):
            m.addSeparator() if a is None else m.addAction(a)
        # Hilfe
        m = mb.addMenu("&Hilfe")
        self.a_help = self._act("Bedienung und Tastenkürzel", lambda: dialogs.TextDialog(
            "Bedienung", dialogs.SHORTCUTS, self).exec(), "F1")
        self.a_about = self._act("Über UMLStudio", lambda: dialogs.TextDialog(
            "Über UMLStudio", dialogs.ABOUT, self).exec())
        m.addAction(self.a_help)
        m.addAction(self.a_about)
        # Werkzeugleiste
        tb = QToolBar("Werkzeugleiste")
        tb.setObjectName("toolbar_main")
        self.main_toolbar = tb
        self.addToolBar(tb)
        for a in (self.a_new, self.a_open, self.a_save, None, self.a_undo, self.a_redo, None,
                  self.a_new_d, None, self.a_zin, self.a_zout, self.a_fit, None, self.a_png,
                  self.a_svg, self.a_pdf, None, self.a_check):
            tb.addSeparator() if a is None else tb.addAction(a)
        self._update_recent_menu()

    def _connect(self):
        c = self.c
        c.diagramsChanged.connect(self._on_diagrams_changed)
        c.currentDiagramChanged.connect(self._on_current_changed)
        c.modelChanged.connect(self._on_model_changed)
        c.dirtyChanged.connect(lambda _d: self._update_title())
        c.pathChanged.connect(lambda _p: self._update_title())
        c.projectReset.connect(self._on_project_reset)
        self.diagram_list.currentItemChanged.connect(self._on_list_selection)
        self.diagram_list.itemChanged.connect(self._on_list_item_renamed)
        self.diagram_list.customContextMenuRequested.connect(self._diagram_list_menu)
        self.diagram_list.itemDoubleClicked.connect(lambda it: self.diagram_list.editItem(it))
        self.palette.toolSelected.connect(self._on_tool)
        self.view.zoomChanged.connect(lambda z: self.zoom_label.setText(f"{round(z * 100)} %"))
        self.issues.itemDoubleClicked.connect(self._on_issue)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabCloseRequested.connect(self._close_tab)

    # ------------------------------------------------------ Signale
    def _on_project_reset(self):
        self._scene = None
        self.view.setScene(None)

    def _on_diagrams_changed(self):
        lst = self.diagram_list
        lst.blockSignals(True)
        lst.clear()
        for d in self.c.project.diagrams:
            it = QListWidgetItem(d.name)
            it.setData(Qt.UserRole, d.id)
            it.setToolTip(catalog.DIAGRAM_TYPES[d.type].label)
            it.setFlags(it.flags() | Qt.ItemIsEditable)
            lst.addItem(it)
            if d.id == self.c.current_id:
                lst.setCurrentItem(it)
        lst.blockSignals(False)
        self._update_title()
        self._update_actions()
        if self._scene is not None:     # z. B. umbenanntes Ziel-Diagramm im Eigenschaftsbereich
            self.props.refresh()

    def _on_list_selection(self, cur, _prev):
        if cur is not None:
            self.c.set_current(cur.data(Qt.UserRole))

    def _on_list_item_renamed(self, item):
        did = item.data(Qt.UserRole)
        d = self.c.project.diagram(did)
        if d is not None and item.text().strip() and item.text() != d.name:
            self.c.rename_diagram(did, item.text())
        elif d is not None and item.text() != d.name:
            self.diagram_list.blockSignals(True)
            item.setText(d.name)
            self.diagram_list.blockSignals(False)

    def _on_current_changed(self, did):
        d = self.c.diagram(did) if did else None
        if self._scene is not None:
            try:
                self._scene.selectionChanged.disconnect(self._on_selection)
                self._scene.editRequested.disconnect(self.edit_element)
                self._scene.contextMenuRequested.disconnect(self._scene_menu)
                self._scene.toolFinished.disconnect(self._on_tool_finished)
                self._scene.statusMessage.disconnect(self._status)
                self._scene.messageClicked.disconnect(self.props.select_message)
            except (RuntimeError, TypeError):
                pass
        if d is None:
            self._scene = None
            self.view.setScene(None)
            self.stack.setCurrentIndex(0)
            self.palette.set_diagram_type(None)
            self.props.show_selection(None, [])
            self._update_actions()
            return
        sc = self.c.scene(d.id)
        self._scene = sc
        sc.set_tool("select")
        sc.selectionChanged.connect(self._on_selection)
        sc.editRequested.connect(self.edit_element)
        sc.contextMenuRequested.connect(self._scene_menu)
        sc.toolFinished.connect(self._on_tool_finished)
        sc.statusMessage.connect(self._status)
        sc.messageClicked.connect(self.props.select_message)
        self.view.setScene(sc)
        self.view.grid_size = self.c.grid_size
        self.stack.setCurrentIndex(1)
        self.palette.set_diagram_type(d.type)
        for i in range(self.diagram_list.count()):
            it = self.diagram_list.item(i)
            if it.data(Qt.UserRole) == d.id and self.diagram_list.currentItem() is not it:
                self.diagram_list.blockSignals(True)
                self.diagram_list.setCurrentItem(it)
                self.diagram_list.blockSignals(False)
        self._on_selection()
        self._update_actions()

    def _on_selection(self):
        if self._scene is None:
            return
        try:
            self.props.show_selection(self._scene.diagram.id, self._scene.selected_ids())
            cm = getattr(self._scene, "clicked_message", None)
            if cm:
                self.props.select_message(*cm)
        except RuntimeError:  # Szene wurde gerade entfernt
            return
        self._update_actions()

    def _on_model_changed(self, did):
        if self._scene is not None and self._scene.diagram.id == did:
            self.props.refresh()
        self._update_actions()

    def _on_tool(self, mode, kind):
        if self._scene is None:
            return
        self._scene.set_tool(mode, kind or None)
        if mode == "node":
            self._status(f"{catalog.NODE_KINDS[kind].label}: auf die Zeichenfläche klicken.")
        elif mode == "edge":
            k = catalog.EDGE_KINDS[kind]
            self._status(f"{k.label}: vom Quell- zum Zielelement ziehen. {k.tooltip}")
        self.view.setDragMode(DiagramView.RubberBandDrag if mode == "select"
                              else DiagramView.NoDrag)
        self.view.setFocus()

    def _on_tool_finished(self):
        self.palette.reset()
        self.view.setDragMode(DiagramView.RubberBandDrag)

    def _status(self, text):
        self.statusBar().showMessage(text, 6000)

    def _update_title(self):
        name = os.path.basename(self.c.path) if self.c.path else "Unbenannt"
        self.setWindowTitle(f"{self.c.project.name} – {name}[*] – {APP_NAME}")
        self.setWindowModified(self.c.is_dirty())

    def _update_actions(self):
        uml_aktiv = self.tabs.currentWidget() is self.stack
        uml_immer = (self.a_new, self.a_open, self.a_save, self.a_save_as, self.a_new_d,
                     self.a_proj, self.a_grid, self.a_snap, self.a_help)
        if not uml_aktiv:
            for a in (*uml_immer, self.a_undo, self.a_redo, self.a_png, self.a_svg, self.a_pdf,
                      self.a_all, self.a_zin, self.a_zout, self.a_z100, self.a_fit, self.a_ren_d,
                      self.a_dup_d, self.a_del_d, self.a_check, self.a_bg, self.a_up_d,
                      self.a_down_d, self.a_cut, self.a_copy, self.a_dup, self.a_del, self.a_edit,
                      self.a_paste, *self.align_actions, self.a_same, self.a_dist_h, self.a_dist_v,
                      self.a_fitc, self.a_front, self.a_back, self.a_bg_op, self.a_bg_scale,
                      self.a_bg_vis, self.a_bg_del):
                a.setEnabled(False)
            return
        for a in uml_immer:
            a.setEnabled(True)
        self.a_undo.setEnabled(self.c.undo_stack.canUndo())
        self.a_redo.setEnabled(self.c.undo_stack.canRedo())
        has_d = self._scene is not None
        sel = self._scene.selected_ids() if has_d else []
        nodes = self._scene.selected_node_ids() if has_d else []
        for a in (self.a_png, self.a_svg, self.a_pdf, self.a_all, self.a_zin, self.a_zout,
                  self.a_z100, self.a_fit, self.a_ren_d, self.a_dup_d, self.a_del_d,
                  self.a_check, self.a_bg, self.a_up_d, self.a_down_d):
            a.setEnabled(has_d)
        for a in (self.a_cut, self.a_copy, self.a_dup):
            a.setEnabled(bool(nodes))
        self.a_del.setEnabled(bool(sel))
        self.a_edit.setEnabled(len(sel) == 1)
        self.a_paste.setEnabled(has_d and self.c.can_paste())
        for a in self.align_actions + [self.a_same]:
            a.setEnabled(len(nodes) >= 2)
        self.a_dist_h.setEnabled(len(nodes) >= 3)
        self.a_dist_v.setEnabled(len(nodes) >= 3)
        for a in (self.a_fitc, self.a_front, self.a_back):
            a.setEnabled(bool(nodes))
        bg = self.c.diagram().props.get("background") if has_d and self.c.diagram() else None
        for a in (self.a_bg_op, self.a_bg_scale, self.a_bg_vis, self.a_bg_del):
            a.setEnabled(bool(bg))
        self.a_bg_vis.blockSignals(True)
        self.a_bg_vis.setChecked(bool(bg) and bool(bg.get("visible", True)))
        self.a_bg_vis.blockSignals(False)

    # -------------------------------------------------------- Datei
    def maybe_save(self) -> bool:
        if not self.c.is_dirty():
            return True
        ans = dialogs.ask_save_changes(self, self.c.project.name)
        if ans == "cancel":
            return False
        if ans == "save":
            return self.save()
        return True

    def new_project(self):
        if self.maybe_save():
            self.c.new_project()
            self._after_load()

    def open_dialog(self):
        if not self.maybe_save():
            return
        start = os.path.dirname(self.c.path) if self.c.path else self._last_dir()
        path, _ = QFileDialog.getOpenFileName(self, "Projekt öffnen", start, FILTER)
        if path:
            self.open_path(path, ask=False)

    def open_path(self, path, ask=True) -> bool:
        if ask and not self.maybe_save():
            return False
        try:
            self.c.open(path)
        except ProjectFileError as exc:
            dialogs.error(self, "Öffnen fehlgeschlagen", str(exc))
            self._remove_recent(path)
            return False
        self._add_recent(path)
        self._after_load()
        self._status(f"Geöffnet: {path}")
        return True

    def _after_load(self):
        if self.autosave is not None:
            self.autosave.clear()
        QTimer.singleShot(0, self.view.fit)

    def save(self) -> bool:
        if not self.c.path:
            return self.save_as()
        return self._save_to(self.c.path)

    def save_as(self) -> bool:
        start = self.c.path or os.path.join(self._last_dir(),
                                            self._safe_name(self.c.project.name) + FILE_EXTENSION)
        path, _ = QFileDialog.getSaveFileName(self, "Projekt speichern unter", start, FILTER)
        if not path:
            return False
        if not path.lower().endswith(FILE_EXTENSION):
            path += FILE_EXTENSION
        return self._save_to(path)

    def _save_to(self, path) -> bool:
        try:
            self.c.save(path)
        except (ProjectFileError, OSError) as exc:
            dialogs.error(self, "Speichern fehlgeschlagen",
                          f"{exc}\n\nIhre Änderungen sind weiterhin nur im Programm vorhanden.")
            return False
        self._add_recent(path)
        if self.autosave is not None:
            self.autosave.clear()
        self._status(f"Gespeichert: {path}")
        return True

    @staticmethod
    def _safe_name(name):
        bad = '<>:"/\\|?*'
        return "".join("_" if ch in bad else ch for ch in name).strip() or "Projekt"

    def _last_dir(self):
        d = self.settings.value("files/last_dir", "")
        return d if d and os.path.isdir(d) else os.path.expanduser("~")

    def _add_recent(self, path):
        path = os.path.abspath(path)
        rec = [p for p in self.settings.value("files/recent", [], type=list) if p != path]
        rec.insert(0, path)
        self.settings.setValue("files/recent", rec[:MAX_RECENT])
        self.settings.setValue("files/last_dir", os.path.dirname(path))
        self._update_recent_menu()

    def _remove_recent(self, path):
        rec = [p for p in self.settings.value("files/recent", [], type=list)
               if p != os.path.abspath(path)]
        self.settings.setValue("files/recent", rec)
        self._update_recent_menu()

    def _update_recent_menu(self):
        self.recent_menu.clear()
        rec = self.settings.value("files/recent", [], type=list)
        if not rec:
            a = self.recent_menu.addAction("(keine)")
            a.setEnabled(False)
            return
        for p in rec:
            a = self.recent_menu.addAction(p)
            a.triggered.connect(lambda _=False, p=p: self.open_path(p))

    def do_autosave(self):
        if self.autosave is None or not self.c.is_dirty():
            return
        try:
            self.autosave.write(self.c.project, self.c.path)
        except ProjectFileError as exc:
            self._status(f"Automatische Sicherung fehlgeschlagen: {exc}")

    def export(self, fmt):
        if self._scene is None:
            return
        d = self._scene.diagram
        label = {"png": "PNG-Bild (*.png)", "svg": "SVG-Grafik (*.svg)",
                 "pdf": "PDF-Dokument (*.pdf)"}[fmt]
        start = os.path.join(self._last_dir(), self._safe_name(d.name) + "." + fmt)
        path, _ = QFileDialog.getSaveFileName(self, f"Als {fmt.upper()} exportieren", start, label)
        if not path:
            return
        if not path.lower().endswith("." + fmt):
            path += "." + fmt
        include_bg = False
        if d.props.get("background"):
            include_bg = dialogs.ask_yes_no(self, "Export", "Hintergrundbild mit exportieren?")
        try:
            if fmt == "png":
                export_png(self._scene, path, include_background=include_bg)
            elif fmt == "svg":
                export_svg(self._scene, path, include_background=include_bg, title=d.name)
            else:
                export_pdf(self._scene, path, include_background=include_bg, title=d.name)
        except ExportError as exc:
            dialogs.error(self, "Export fehlgeschlagen", str(exc))
            return
        self._status(f"Exportiert: {path}")

    def _on_tab_changed(self, index: int):
        w = self.tabs.widget(index)
        uml_aktiv = w is self.stack
        if not uml_aktiv:
            if self._uml_dock_visibility is None:
                widgets = (*self.docks, self.issues_dock, self.main_toolbar)
                self._uml_dock_visibility = {d: not d.isHidden() for d in widgets}
                for d in widgets:
                    d.hide()
            self.zoom_label.hide()
        else:
            if self._uml_dock_visibility is not None:
                for d, vis in self._uml_dock_visibility.items():
                    d.setVisible(vis)
                self._uml_dock_visibility = None
            self.zoom_label.show()
        for i in range(1, self.tabs.count()):
            tab = self.tabs.widget(i)
            if hasattr(tab, "setze_aktionen_aktiv"):
                tab.setze_aktionen_aktiv(tab is w)
        self._update_actions()
        if not uml_aktiv and w is not None and hasattr(w, "view"):
            w.view.setFocus()

    def _aktualisiere_tab_titel(self, widget):
        idx = self.tabs.indexOf(widget)
        if idx >= 0 and hasattr(widget, "tab_titel"):
            self.tabs.setTabText(idx, widget.tab_titel())

    def _entferne_tab(self, widget):
        idx = self.tabs.indexOf(widget)
        if idx > 0:
            self.tabs.removeTab(idx)
        self._netzplan_fenster.discard(widget)
        widget.deleteLater()

    def _close_tab(self, index: int):
        if index <= 0:
            return
        w = self.tabs.widget(index)
        if w is not None:
            w.close()

    def _als_tab_oeffnen(self, fenster):
        fenster._titel_callback = self._aktualisiere_tab_titel
        fenster._schliessen_callback = self._entferne_tab
        self._netzplan_fenster.add(fenster)
        fenster.destroyed.connect(lambda _=None, f=fenster: self._netzplan_fenster.discard(f))
        idx = self.tabs.addTab(fenster, fenster.tab_titel())
        self.tabs.setCurrentIndex(idx)
        return fenster

    def open_netzplan(self, netz=None):
        """Öffnet den Netzplan (Projektmanagement) als Registerkarte im Hauptfenster."""
        from umlstudio.netzplan.window import NetzplanFenster
        if netz is None:
            for i in range(1, self.tabs.count()):
                w = self.tabs.widget(i)
                if isinstance(w, NetzplanFenster):
                    self.tabs.setCurrentIndex(i)
                    return w
        fenster = NetzplanFenster(netz, parent=self.tabs, als_tab=True)
        fenster._uebung_callback = lambda aufgabe=None: self.open_netzplan_uebung(aufgabe)
        return self._als_tab_oeffnen(fenster)

    def open_netzplan_uebung(self, aufgabe=None):
        """Öffnet den Netzplan-Übungsmodus als Registerkarte im Hauptfenster."""
        from umlstudio.netzplan.uebung_window import UebungFenster
        if aufgabe is None:
            for i in range(1, self.tabs.count()):
                w = self.tabs.widget(i)
                if isinstance(w, UebungFenster):
                    self.tabs.setCurrentIndex(i)
                    return w
        fenster = UebungFenster(aufgabe, parent=self.tabs, als_tab=True)
        return self._als_tab_oeffnen(fenster)

    def closeEvent(self, ev):
        for i in range(1, self.tabs.count()):
            tab = self.tabs.widget(i)
            if hasattr(tab, "_darf_verwerfen") and tab.isWindowModified():
                self.tabs.setCurrentIndex(i)
                if not tab._darf_verwerfen():
                    ev.ignore()
                    return
        if self.c.is_dirty() and self.tabs.currentIndex() != 0:
            self.tabs.setCurrentIndex(0)
        if not self.maybe_save():
            ev.ignore()
            return
        if self._uml_dock_visibility is not None:
            for d, vis in self._uml_dock_visibility.items():
                d.setVisible(vis)
            self._uml_dock_visibility = None
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.setValue("window/state", self.saveState())
        if self.autosave is not None:
            self.autosave.shutdown()
        ev.accept()

    def restore_window_state(self):
        g = self.settings.value("window/geometry")
        s = self.settings.value("window/state")
        if g is not None:
            self.restoreGeometry(g)
        if s is not None:
            self.restoreState(s)

    # -------------------------------------------------- Bearbeiten
    def _did(self):
        return self._scene.diagram.id if self._scene is not None else None

    def cut(self):
        if self.copy():
            self.c.delete_elements(self._did(), self._scene.selected_ids())

    def copy(self) -> bool:
        if self._scene is None:
            return False
        n = self.c.copy_elements(self._did(), self._scene.selected_node_ids())
        if n:
            self._status(f"{n} Element(e) kopiert.")
        self._update_actions()
        return bool(n)

    def paste(self):
        if self._scene is None:
            return
        ids = self.c.paste(self._did())
        self._scene.select_ids(ids)

    def duplicate(self):
        if self._scene is None:
            return
        ids = self.c.duplicate(self._did(), self._scene.selected_node_ids())
        self._scene.select_ids(ids)

    def delete(self):
        if self._scene is not None and self._scene.selected_ids():
            self.c.delete_elements(self._did(), self._scene.selected_ids())

    def select_all(self):
        if self._scene is not None:
            for it in list(self._scene.node_items.values()) + list(
                    self._scene.edge_items.values()):
                it.setSelected(True)

    def edit_selected(self):
        if self._scene is not None and len(self._scene.selected_ids()) == 1:
            self.edit_element(self._scene.selected_ids()[0])

    def edit_element(self, element_id):
        if self._scene is None:
            return
        n = self._scene.diagram.nodes.get(element_id)
        if n is not None and n.kind in catalog.INTERACTION_NODES:
            # Doppelklick auf ref/Inline: Ziel-Diagramm öffnen (nur Ansichtswechsel)
            if self.c.open_interaction_target(self._did(), element_id):
                self._status("Ziel-Diagramm geöffnet – zurück über die Diagrammliste links.")
                return
        dlg = dialogs.ElementDialog(self.c, self._did(), element_id, self)
        if dlg.exec():
            dlg.apply()

    def align(self, mode):
        self.c.align(self._did(), self._scene.selected_node_ids(), mode)

    def distribute(self, horizontal):
        self.c.distribute(self._did(), self._scene.selected_node_ids(), horizontal)

    def same_size(self):
        self.c.same_size(self._did(), self._scene.selected_node_ids())

    def fit_content(self):
        self.c.fit_to_content(self._did(), self._scene.selected_node_ids())

    def z_order(self, front):
        self.c.z_order(self._did(), self._scene.selected_node_ids(), front)

    def toggle_grid(self, on):
        self.view.show_grid = on
        self.settings.setValue("view/grid", on)
        self.view.viewport().update()

    def toggle_snap(self, on):
        self.c.snap = on
        self.settings.setValue("view/snap", on)

    def _scene_menu(self, screen_pos):
        m = QMenu(self)
        sel = self._scene.selected_ids() if self._scene else []
        d = self._scene.diagram
        if len(sel) == 1:
            m.addAction(self.a_edit)
        for a in (self.a_cut, self.a_copy, self.a_paste, self.a_dup, self.a_del):
            m.addAction(a)
        if len(sel) == 1 and sel[0] in d.edges:
            m.addSeparator()
            eid = sel[0]
            m.addAction("Richtung umkehren",
                        lambda: self.c.update_edge(d.id, eid, reverse=True))
            if not catalog.EDGE_KINDS[d.edges[eid].kind].message:
                m.addAction("Gerade Linie",
                            lambda: self.c.update_edge(d.id, eid, props={"routing": None}))
                m.addAction("Rechtwinklige Linie",
                            lambda: self.c.update_edge(d.id, eid, props={"routing": "orthogonal"}))
        if self._scene.selected_node_ids():
            m.addSeparator()
            for a in (self.a_fitc, self.a_front, self.a_back):
                m.addAction(a)
        m.exec(screen_pos)

    # --------------------------------------------------------- Diagramme
    def new_diagram(self):
        dlg = dialogs.NewDiagramDialog(self.c, self)
        if dlg.exec():
            dtype, name = dlg.result_values()
            self.c.add_diagram(dtype, name or None)

    def rename_diagram(self):
        d = self.c.diagram()
        if d is None:
            return
        name, ok = QInputDialog.getText(self, "Diagramm umbenennen", "Neuer Name:", text=d.name)
        if ok:
            self.c.rename_diagram(d.id, name)

    def duplicate_diagram(self):
        if self.c.diagram():
            self.c.duplicate_diagram(self.c.current_id)

    def delete_diagram(self):
        d = self.c.diagram()
        if d is None:
            return
        if dialogs.ask_yes_no(self, "Diagramm löschen",
                              f"Diagramm „{d.name}“ wirklich löschen?\n"
                              "(Kann mit Rückgängig wiederhergestellt werden.)",
                              yes="Löschen", no="Abbrechen"):
            self.c.remove_diagram(d.id)

    def _move_diagram(self, delta):
        if self.c.diagram():
            self.c.move_diagram(self.c.current_id, delta)

    def rename_project(self):
        name, ok = QInputDialog.getText(self, "Projektname", "Name des Projekts:",
                                        text=self.c.project.name)
        if ok:
            self.c.set_project_name(name)

    def _diagram_list_menu(self, pos):
        m = QMenu(self)
        for a in (self.a_new_d, self.a_ren_d, self.a_dup_d, self.a_del_d, self.a_up_d,
                  self.a_down_d):
            m.addAction(a)
        m.exec(self.diagram_list.mapToGlobal(pos))

    def check_model(self):
        d = self.c.diagram()
        if d is None:
            return
        issues = check_diagram(d, self.c.project)
        self.issues.show_issues(issues)
        self.issues_dock.setWindowTitle(f"Prüfergebnisse – {d.name} ({len(issues)})")
        self.issues_dock.show()

    def _on_issue(self, item):
        eid = item.data(Qt.UserRole)
        if eid and self._scene is not None:
            self._scene.select_ids([eid])
            it = self._scene.node_items.get(eid) or self._scene.edge_items.get(eid)
            if it is not None:
                self.view.centerOn(it)

    # --------------------------------------------------- Hintergrundbild
    def load_background(self, path=None, page=None):
        from umlstudio.ui.background import pdf_available, pdf_page_count, render_pdf_page
        d = self.c.diagram()
        if d is None:
            return
        if not path:
            filt = "Bilder (*.png *.jpg *.jpeg *.bmp *.gif)"
            if pdf_available():
                filt = "Bilder und PDF (*.png *.jpg *.jpeg *.bmp *.gif *.pdf);;" + filt
            path, _ = QFileDialog.getOpenFileName(self, "Hintergrundbild laden", self._last_dir(),
                                                  filt + ";;Alle Dateien (*)")
        if not path:
            return
        if path.lower().endswith(".pdf"):
            if not pdf_available():
                dialogs.error(self, "Hintergrundbild",
                              "PDF-Dateien benötigen das Zusatzpaket PySide6-Addons "
                              "(siehe README_DE.md). Alternativ die Seite als PNG speichern.")
                return
            try:
                count = pdf_page_count(path)
                if page is None:
                    page, ok = QInputDialog.getInt(self, "PDF-Seite", f"Seite (1–{count}):",
                                                   1, 1, count, 1)
                    if not ok:
                        return
                img = render_pdf_page(path, page - 1)
            except ValueError as exc:
                dialogs.error(self, "Hintergrundbild", str(exc))
                return
        else:
            img = QImage(path)
        if img.isNull():
            dialogs.error(self, "Hintergrundbild", "Das Bild konnte nicht gelesen werden.")
            return
        if max(img.width(), img.height()) > 3000:
            img = img.scaled(3000, 3000, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        data = base64.b64encode(bytes(buf.data())).decode("ascii")
        self.c.set_diagram_prop(d.id, "background",
                                {"png_base64": data, "x": 0, "y": 0, "scale": 1.0,
                                 "opacity": 0.45, "visible": True,
                                 "source": os.path.basename(path)},
                                text="Hintergrundbild laden")
        self._update_actions()

    def background_scale(self):
        bg = self.c.diagram().props.get("background") or {}
        val, ok = QInputDialog.getInt(self, "Hintergrund-Größe", "Größe in Prozent:",
                                      int(float(bg.get("scale", 1.0)) * 100), 5, 1000, 5)
        if ok:
            self._bg_update(scale=val / 100.0)

    def _bg_update(self, **changes):
        d = self.c.diagram()
        bg = dict(d.props.get("background") or {})
        if not bg:
            return
        bg.update(changes)
        self.c.set_diagram_prop(d.id, "background", bg, text="Hintergrundbild ändern")
        self._update_actions()

    def background_opacity(self):
        bg = self.c.diagram().props.get("background") or {}
        val, ok = QInputDialog.getInt(self, "Hintergrund-Deckkraft", "Deckkraft in Prozent:",
                                      int(float(bg.get("opacity", 0.45)) * 100), 5, 100, 5)
        if ok:
            self._bg_update(opacity=val / 100.0)

    def toggle_background(self, on):
        self._bg_update(visible=bool(on))

    def remove_background(self):
        d = self.c.diagram()
        self.c.set_diagram_prop(d.id, "background", None, text="Hintergrundbild entfernen")
        self._update_actions()
