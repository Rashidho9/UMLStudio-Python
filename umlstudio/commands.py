"""Undo/Redo-Befehle.

Alle Benutzeraktionen laufen über Befehle auf einem gemeinsamen QUndoStack.
``SnapshotCommand`` speichert für jedes betroffene Element den Zustand vorher
und nachher (``None`` = existiert nicht). Dadurch funktionieren Anlegen,
Löschen, Verschieben, Größe ändern, Eigenschaften, Einfügen, Ausrichten usw.
einheitlich und vollständig umkehrbar.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, Optional

from PySide6.QtGui import QUndoCommand

State = Dict[str, Dict[str, Optional[Dict[str, Any]]]]


class SnapshotCommand(QUndoCommand):
    def __init__(self, controller, diagram_id: str, text: str, before: State, after: State):
        super().__init__(text)
        self.c = controller
        self.diagram_id = diagram_id
        self.before = copy.deepcopy(before)
        self.after = copy.deepcopy(after)

    def redo(self):
        self.c.apply_state(self.diagram_id, self.after)

    def undo(self):
        self.c.apply_state(self.diagram_id, self.before)


class DiagramCommand(QUndoCommand):
    """Diagramm hinzufügen/löschen (vollständiger Diagramm-Zustand)."""

    def __init__(self, controller, text, index: int, before: Optional[dict],
                 after: Optional[dict]):
        super().__init__(text)
        self.c = controller
        self.index = index
        self.before = copy.deepcopy(before)
        self.after = copy.deepcopy(after)

    def redo(self):
        self.c.apply_diagram(self.index, self.before, self.after)

    def undo(self):
        self.c.apply_diagram(self.index, self.after, self.before)


class DiagramPropsCommand(QUndoCommand):
    """Name oder Eigenschaften (z. B. Hintergrundbild) eines Diagramms ändern."""

    def __init__(self, controller, text, diagram_id, before: dict, after: dict):
        super().__init__(text)
        self.c = controller
        self.diagram_id = diagram_id
        self.before = copy.deepcopy(before)
        self.after = copy.deepcopy(after)

    def redo(self):
        self.c.apply_diagram_props(self.diagram_id, self.after)

    def undo(self):
        self.c.apply_diagram_props(self.diagram_id, self.before)


class ProjectPropsCommand(QUndoCommand):
    def __init__(self, controller, text, before: dict, after: dict):
        super().__init__(text)
        self.c = controller
        self.before = copy.deepcopy(before)
        self.after = copy.deepcopy(after)

    def redo(self):
        self.c.apply_project_props(self.after)

    def undo(self):
        self.c.apply_project_props(self.before)


class MoveDiagramCommand(QUndoCommand):
    def __init__(self, controller, diagram_id, old_index, new_index):
        super().__init__("Diagramm verschieben")
        self.c, self.did, self.old, self.new = controller, diagram_id, old_index, new_index

    def redo(self):
        self.c.apply_diagram_order(self.did, self.new)

    def undo(self):
        self.c.apply_diagram_order(self.did, self.old)
