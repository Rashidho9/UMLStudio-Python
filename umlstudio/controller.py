"""DocumentController: verwaltet Projekt, Undo-Stack, Szenen und alle Bearbeitungsaktionen.

Die Oberfläche ruft ausschließlich Methoden dieses Controllers auf. Jede Änderung
am Modell wird als Befehl auf den Undo-Stack gelegt.
"""
from __future__ import annotations

import contextlib
import copy
import json
from typing import Dict, Iterable, List, Optional

from PySide6.QtCore import QMimeData, QObject, Signal
from PySide6.QtGui import QGuiApplication, QUndoStack

from umlstudio.commands import (DiagramCommand, DiagramPropsCommand, MoveDiagramCommand,
                                ProjectPropsCommand, SnapshotCommand)
from umlstudio.model import catalog
from umlstudio.model import overview as ov
from umlstudio.model import timing as tm
from umlstudio.model.elements import Diagram, Edge, Node, Project, new_id
from umlstudio.persistence.storage import load_project, save_project

CLIP_MIME = "application/x-umlstudio-elements"


def _renew_message_ids(edge_data: dict):
    """Neue IDs für Nachrichten einer kopierten Verbindung (IDs bleiben eindeutig)."""
    msgs = (edge_data.get("props") or {}).get("messages")
    if isinstance(msgs, list):
        for m in msgs:
            if isinstance(m, dict):
                m["id"] = new_id("m")


def release_clipboard():
    """Beim Beenden eigene Daten aus der Zwischenablage entfernen.

    Hintergrund: Mit PySide6 6.12 stürzt der Prozess beim Beenden ab (Speicherzugriffsfehler),
    wenn die System-Zwischenablage noch ein von Python erzeugtes QMimeData hält
    (reproduziert unter Linux/offscreen). Nur UMLStudio-Daten werden entfernt.
    """
    try:
        cb = QGuiApplication.clipboard()
        mime = cb.mimeData()
        if mime is not None and mime.hasFormat(CLIP_MIME):
            cb.clear()
    except Exception:
        pass


def new_default_project() -> Project:
    p = Project(name="Neues Projekt")
    p.diagrams.append(Diagram(new_id("d"), "class", "Klassendiagramm 1"))
    return p


class DocumentController(QObject):
    projectReset = Signal()
    diagramsChanged = Signal()
    currentDiagramChanged = Signal(str)
    modelChanged = Signal(str)
    dirtyChanged = Signal(bool)
    pathChanged = Signal(str)

    def __init__(self, project: Optional[Project] = None, parent=None):
        super().__init__(parent)
        self.undo_stack = QUndoStack(self)
        self.undo_stack.cleanChanged.connect(self._on_clean_changed)
        self.scenes: Dict[str, object] = {}
        self.project: Project = project or new_default_project()
        self.path: Optional[str] = None
        self.current_id: Optional[str] = None
        self.grid_size = 20
        self.snap = True
        self._forced_dirty = False
        self._clipboard: Optional[dict] = None
        self._paste_count = 0
        self.modelChanged.connect(self._refresh_overviews)
        self.diagramsChanged.connect(lambda: self._refresh_overviews(None))
        self.set_project(self.project, None)

    # ------------------------------------------------------------ Projekt
    def set_project(self, project: Project, path: Optional[str], dirty: bool = False):
        self.undo_stack.clear()
        for s in self.scenes.values():
            s.blockSignals(True)
            s.deleteLater()
        self.scenes = {}
        self.project = project
        self.path = path
        self._forced_dirty = dirty
        self.current_id = project.diagrams[0].id if project.diagrams else None
        self.projectReset.emit()
        self.diagramsChanged.emit()
        self.currentDiagramChanged.emit(self.current_id or "")
        self.pathChanged.emit(path or "")
        self.dirtyChanged.emit(self.is_dirty())

    def _refresh_overviews(self, diagram_id: Optional[str]):
        """ref-/Inline-Knoten neu zeichnen, wenn sich ein Ziel-Diagramm ändert (oder Diagramme
        umbenannt, gelöscht, wiederhergestellt werden)."""
        for did, sc in list(self.scenes.items()):
            d = self.project.diagram(did)
            if d is None or d.type != "interaction_overview":
                continue
            for nid, it in sc.node_items.items():
                n = it.node
                if n.kind in ov.NODES and (diagram_id is None
                                           or n.props.get("target") == diagram_id):
                    it.update()

    # ---------------------------------------------- Interaktionsübersicht
    def set_interaction_target(self, diagram_id: str, node_id: str,
                               target_id: Optional[str]) -> Optional[str]:
        """Ziel-Diagramm (stabile ID) eines ref-/Inline-Knotens setzen; None/"" = kein Ziel
        (dann gilt der freie Name). Ein Undo-Schritt. Rückgabe: Fehlermeldung oder None."""
        d = self.diagram(diagram_id)
        n = d.nodes.get(node_id) if d is not None else None
        if n is None or n.kind not in ov.NODES:
            return "Kein Interaktionsknoten ausgewählt."
        if target_id:
            t = self.project.diagram(target_id)
            if t is None:
                return "Das gewählte Diagramm gibt es nicht."
            if t.type not in ov.TARGET_TYPES:
                return ("Ziel kann nur ein Sequenz-, Kommunikations- oder Timingdiagramm "
                        "sein.")
            if n.props.get("target") == target_id and n.props.get("target_name") == t.name:
                return None
            with self.transaction(diagram_id, "Interaktion zuordnen"):
                n.props["target"] = target_id
                n.props["target_name"] = t.name
        else:
            if "target" not in n.props and "target_name" not in n.props:
                return None
            with self.transaction(diagram_id, "Zuordnung entfernen"):
                n.props.pop("target", None)
                n.props.pop("target_name", None)
        return None

    def interaction_target(self, diagram_id: str, node_id: str) -> Optional[str]:
        """ID des verknüpften, vorhandenen Ziel-Diagramms (zum Öffnen) oder None."""
        d = self.diagram(diagram_id)
        n = d.nodes.get(node_id) if d is not None else None
        if n is None or n.kind not in ov.NODES:
            return None
        t, st = ov.resolve(self.project, n)
        return t.id if st == ov.LINKED else None

    def open_interaction_target(self, diagram_id: str, node_id: str) -> Optional[str]:
        """Wechselt zum Ziel-Diagramm (nur Ansicht, nichts geht verloren)."""
        tid = self.interaction_target(diagram_id, node_id)
        if tid:
            self.set_current(tid)
        return tid

    def new_project(self):
        self.set_project(new_default_project(), None)

    def open(self, path: str):
        project = load_project(path)  # wirft ProjectFileError
        self.set_project(project, path)

    def save(self, path: Optional[str] = None):
        """Speichert; bei Fehler bleibt der Änderungsstatus erhalten (Exception)."""
        target = path or self.path
        if not target:
            raise ValueError("Kein Dateiname angegeben.")
        save_project(self.project, target)
        self.path = target
        self._forced_dirty = False
        self.undo_stack.setClean()
        self.pathChanged.emit(target)
        self.dirtyChanged.emit(self.is_dirty())

    def is_dirty(self) -> bool:
        return self._forced_dirty or not self.undo_stack.isClean()

    def _on_clean_changed(self, _clean):
        self.dirtyChanged.emit(self.is_dirty())

    # ------------------------------------------------------------ Szenen
    def scene(self, diagram_id: str):
        from umlstudio.scene.diagram_scene import DiagramScene
        if diagram_id not in self.scenes:
            d = self.project.diagram(diagram_id)
            if d is None:
                return None
            self.scenes[diagram_id] = DiagramScene(self, d)
        return self.scenes[diagram_id]

    def diagram(self, diagram_id: Optional[str] = None) -> Optional[Diagram]:
        return self.project.diagram(diagram_id or self.current_id or "")

    def set_current(self, diagram_id: Optional[str]):
        if diagram_id != self.current_id:
            self.current_id = diagram_id
            self.currentDiagramChanged.emit(diagram_id or "")

    # ------------------------------------------------- Snapshot / Anwenden
    @staticmethod
    def snapshot(d: Diagram) -> dict:
        return {"nodes": {k: n.to_dict() for k, n in d.nodes.items()},
                "edges": {k: e.to_dict() for k, e in d.edges.items()}}

    def finish(self, diagram_id: str, text: str, before: dict) -> bool:
        """Vergleicht den aktuellen Zustand mit ``before`` und legt einen Befehl an."""
        d = self.diagram(diagram_id)
        after = self.snapshot(d)
        b_state, a_state = {"nodes": {}, "edges": {}}, {"nodes": {}, "edges": {}}
        for part in ("nodes", "edges"):
            for k in set(before[part]) | set(after[part]):
                bv, av = before[part].get(k), after[part].get(k)
                if bv != av:
                    b_state[part][k] = bv
                    a_state[part][k] = av
        if not b_state["nodes"] and not b_state["edges"]:
            return False
        b_state["order"] = {"nodes": list(before["nodes"]), "edges": list(before["edges"])}
        a_state["order"] = {"nodes": list(after["nodes"]), "edges": list(after["edges"])}
        self.undo_stack.push(SnapshotCommand(self, diagram_id, text, b_state, a_state))
        return True

    @contextlib.contextmanager
    def transaction(self, diagram_id: str, text: str):
        d = self.diagram(diagram_id)
        before = self.snapshot(d)
        try:
            yield d
        except Exception:
            self.apply_state(diagram_id, {"nodes": before["nodes"], "edges": before["edges"]},
                             full=True)
            raise
        self.finish(diagram_id, text, before)

    def apply_state(self, diagram_id: str, state: dict, full: bool = False):
        d = self.diagram(diagram_id)
        if d is None:
            return
        nodes, edges = state.get("nodes", {}), state.get("edges", {})
        if full:  # Rückabwicklung: alles, was nicht im Zustand ist, entfernen
            for k in list(d.edges):
                if k not in edges:
                    edges = dict(edges, **{k: None})
            for k in list(d.nodes):
                if k not in nodes:
                    nodes = dict(nodes, **{k: None})
        changed_nodes, changed_edges = set(), set()
        for nid, data in nodes.items():
            if data is not None:
                fresh = Node.from_dict(data)
                if nid in d.nodes:
                    d.nodes[nid].__dict__.update(fresh.__dict__)
                else:
                    d.nodes[nid] = fresh
                changed_nodes.add(nid)
        for eid, data in edges.items():
            if data is None:
                d.edges.pop(eid, None)
                changed_edges.add(eid)
        for eid, data in edges.items():
            if data is not None:
                fresh = Edge.from_dict(data)
                if eid in d.edges:
                    d.edges[eid].__dict__.update(fresh.__dict__)
                else:
                    d.edges[eid] = fresh
                changed_edges.add(eid)
        for nid, data in nodes.items():
            if data is None:
                d.nodes.pop(nid, None)
                changed_nodes.add(nid)
        order = state.get("order")
        if order:  # Reihenfolge (und damit Dateiinhalt) exakt wiederherstellen
            rank = {k: i for i, k in enumerate(order.get("nodes", []))}
            d.nodes = dict(sorted(d.nodes.items(), key=lambda kv: rank.get(kv[0], 1e9)))
            rank = {k: i for i, k in enumerate(order.get("edges", []))}
            d.edges = dict(sorted(d.edges.items(), key=lambda kv: rank.get(kv[0], 1e9)))
        sc = self.scenes.get(diagram_id)
        if sc is not None:
            sc.sync(changed_nodes, changed_edges)
        if diagram_id != self.current_id:
            self.set_current(diagram_id)
        self.modelChanged.emit(diagram_id)

    # --------------------------------------------------- Diagrammverwaltung
    def unique_diagram_name(self, dtype: str) -> str:
        base = catalog.DIAGRAM_TYPES[dtype].label
        names = {d.name for d in self.project.diagrams}
        i = 1
        while f"{base} {i}" in names:
            i += 1
        return f"{base} {i}"

    def add_diagram(self, dtype: str, name: Optional[str] = None) -> str:
        if dtype not in catalog.DIAGRAM_TYPES:
            raise ValueError(f"Unbekannter Diagrammtyp: {dtype}")
        d = Diagram(new_id("d"), dtype, name or self.unique_diagram_name(dtype))
        self.undo_stack.push(DiagramCommand(self, "Diagramm anlegen", len(self.project.diagrams),
                                            None, d.to_dict()))
        return d.id

    def remove_diagram(self, diagram_id: str):
        idx = self.project.index_of(diagram_id)
        if idx < 0:
            return
        self.undo_stack.push(DiagramCommand(self, "Diagramm löschen", idx,
                                            self.project.diagrams[idx].to_dict(), None))

    def duplicate_diagram(self, diagram_id: str) -> Optional[str]:
        src = self.project.diagram(diagram_id)
        if src is None:
            return None
        data = copy.deepcopy(src.to_dict())
        data["id"] = new_id("d")
        data["name"] = src.name + " (Kopie)"
        mapping = {n["id"]: new_id("n") for n in data["nodes"]}
        for n in data["nodes"]:
            n["id"] = mapping[n["id"]]
            if n.get("parent"):
                n["parent"] = mapping.get(n["parent"])
        for e in data["edges"]:
            mapping[e["id"]] = new_id("c")
        for e in data["edges"]:
            e["id"] = mapping[e["id"]]
            e["source"], e["target"] = mapping[e["source"]], mapping[e["target"]]
            _renew_message_ids(e)
        self.undo_stack.push(DiagramCommand(self, "Diagramm duplizieren",
                                            self.project.index_of(diagram_id) + 1, None, data))
        return data["id"]

    def apply_diagram(self, index: int, before: Optional[dict], after: Optional[dict]):
        if before is not None:
            idx = self.project.index_of(before["id"])
            if idx >= 0:
                d = self.project.diagrams.pop(idx)
                sc = self.scenes.pop(d.id, None)
                if sc is not None:
                    sc.blockSignals(True)
                    sc.deleteLater()
        new_current = None
        if after is not None:
            d = Diagram.from_dict(after)
            self.project.diagrams.insert(min(index, len(self.project.diagrams)), d)
            new_current = d.id
        elif self.project.diagrams:
            new_current = self.project.diagrams[min(index, len(self.project.diagrams) - 1)].id
        self.current_id = new_current
        self.diagramsChanged.emit()
        self.currentDiagramChanged.emit(new_current or "")

    def rename_diagram(self, diagram_id: str, name: str):
        d = self.project.diagram(diagram_id)
        name = name.strip()
        if d is None or not name or name == d.name:
            return
        self.undo_stack.push(DiagramPropsCommand(self, "Diagramm umbenennen", diagram_id,
                                                 {"name": d.name}, {"name": name}))

    def set_diagram_prop(self, diagram_id: str, key: str, value, text="Diagramm ändern"):
        d = self.project.diagram(diagram_id)
        if d is None:
            return
        before = {"props": copy.deepcopy(d.props)}
        props = copy.deepcopy(d.props)
        if value is None:
            props.pop(key, None)
        else:
            props[key] = value
        if props == d.props:
            return
        self.undo_stack.push(DiagramPropsCommand(self, text, diagram_id, before, {"props": props}))

    def apply_diagram_props(self, diagram_id: str, data: dict):
        d = self.project.diagram(diagram_id)
        if d is None:
            return
        if "name" in data:
            d.name = data["name"]
        if "props" in data:
            d.props = copy.deepcopy(data["props"])
            sc = self.scenes.get(diagram_id)
            if sc is not None:
                sc.sync_background()
        self.diagramsChanged.emit()
        self.set_current(diagram_id)
        self.modelChanged.emit(diagram_id)

    def move_diagram(self, diagram_id: str, delta: int):
        old = self.project.index_of(diagram_id)
        new = old + delta
        if old < 0 or not (0 <= new < len(self.project.diagrams)):
            return
        self.undo_stack.push(MoveDiagramCommand(self, diagram_id, old, new))

    def apply_diagram_order(self, diagram_id: str, index: int):
        old = self.project.index_of(diagram_id)
        d = self.project.diagrams.pop(old)
        self.project.diagrams.insert(index, d)
        self.diagramsChanged.emit()
        self.set_current(diagram_id)

    def set_project_name(self, name: str):
        name = name.strip()
        if name and name != self.project.name:
            self.undo_stack.push(ProjectPropsCommand(self, "Projekt umbenennen",
                                                     {"name": self.project.name}, {"name": name}))

    def apply_project_props(self, data: dict):
        if "name" in data:
            self.project.name = data["name"]
        self.diagramsChanged.emit()

    # ------------------------------------------------------------ Elemente
    def next_z(self, d: Diagram) -> float:
        return max([n.z for n in d.nodes.values()] + [0]) + 1

    def snap_value(self, v: float) -> float:
        if not self.snap or self.grid_size <= 0:
            return v
        return round(v / self.grid_size) * self.grid_size

    def create_node(self, diagram_id: str, kind: str, x: float, y: float,
                    name: Optional[str] = None, props: Optional[dict] = None,
                    w: Optional[float] = None, h: Optional[float] = None,
                    parent: Optional[str] = "auto") -> str:
        k = catalog.NODE_KINDS[kind]
        d = self.diagram(diagram_id)
        nid = new_id("n")
        with self.transaction(diagram_id, f"{k.label} einfügen"):
            n = Node(nid, kind, x, y, w or k.w, h or k.h,
                     k.default_name if name is None else name,
                     dict(props or {}), None, self.next_z(d))
            if kind == "fragment" and "operator" not in n.props:
                n.props["operator"] = "alt"
            if k.resizable and (w is None or h is None):
                from umlstudio.scene.items import content_size
                cw, ch = content_size(n)
                n.w, n.h = max(n.w, cw), max(n.h, ch)
            if kind == tm.STATE_LANE and "states" not in n.props:
                n.props["states"] = "AN\nAUS"
            d.nodes[nid] = n
            if parent == "auto":
                self._reparent(d, [nid])
            elif parent:
                n.parent = parent
                self._snap_special(d, n)
            if kind in tm.LANES and "changes" not in n.props:
                t0 = tm.axis(tm.frame_of(d, n) or n)["t_start"]
                first = tm.states(n)[-1] if kind == tm.STATE_LANE and tm.states(n) else "0"
                n.props["changes"] = [{"id": new_id("w"), "t": t0, "value": first}]
        return nid

    def can_connect(self, diagram_id: str, kind: str, source: str, target: str) -> Optional[str]:
        """Liefert eine Fehlermeldung oder None, wenn die Verbindung erlaubt ist."""
        d = self.diagram(diagram_id)
        if kind in catalog.EDGE_TO_EDGE:
            s, te = d.nodes.get(source), d.edges.get(target)
            if s is None or s.kind != "class":
                return "Eine Assoziationsklasse muss eine Klasse sein."
            if te is None or te.kind not in catalog.ASSOCIATION_KINDS:
                return "Die Assoziationsklasse muss auf eine Assoziation zeigen."
            if any(e.kind == kind and e.target == target for e in d.edges.values()):
                return "Diese Assoziation hat bereits eine Assoziationsklasse."
            return None
        s, t = d.nodes.get(source), d.nodes.get(target)
        if s is None or t is None:
            return "Quelle oder Ziel fehlt."
        ek = catalog.EDGE_KINDS[kind]
        if kind == "deploy" and (s.kind != "artifact" or t.kind not in (
                "deploy_node", "device", "exec_env")):
            return "«deploy»: vom Artefakt zum Knoten / Gerät / Ausführungsumgebung ziehen."
        if kind == "manifest" and (s.kind != "artifact" or t.kind == "artifact"):
            return "«manifest»: vom Artefakt zum manifestierten Element (z. B. Komponente) ziehen."
        if kind in ("aggregation", "composition") and d.type == "object" and source == target:
            return "Ein Objekt kann nicht Teil von sich selbst sein."
        if kind == "note_link" and "note" not in (s.kind, t.kind):
            return "Eine Notizverbindung muss an einer Notiz beginnen oder enden."
        if source == target and kind in ("generalization", "realization", "include", "extend",
                                         "note_link", "create_msg"):
            return "Diese Verbindung kann nicht auf dasselbe Element zeigen."
        if ek.message:
            ok = {"lifeline", "actor_lifeline", "activation"}
            if s.kind not in ok or t.kind not in ok and not (kind == "sync_msg" and
                                                             t.kind == "destruction"):
                return "Nachrichten verbinden Lebenslinien oder Aktivierungsbalken."
        if kind in ("include", "extend") and not (s.kind == t.kind == "usecase"):
            return "«include» und «extend» verbinden nur Anwendungsfälle."
        if kind in ("control_flow", "object_flow", "transition"):
            if s.kind in ("final", "flow_final"):
                return "Vom Endknoten darf keine Kante ausgehen."
            if t.kind == "initial":
                return "Zum Startknoten darf keine Kante führen."
        if s.kind == "note" and kind != "note_link" or t.kind == "note" and kind != "note_link":
            return "Notizen werden nur mit der Notizverbindung angebunden."
        if kind == "control_flow" and "io_frame" in (s.kind, t.kind):
            return ("Der Rahmen ist kein Ablaufknoten – Kontrollfluss zwischen den Knoten im "
                    "Rahmen ziehen.")
        if kind in catalog.MESSAGE_LINKS and not (s.kind == t.kind == "comm_object"):
            return "Ein Kommunikationslink verbindet zwei Objekte / Rollen."
        if kind in tm.EDGES:
            if s.kind not in tm.LANES or t.kind not in tm.LANES:
                return "Timing-Verbindungen liegen auf Lebenslinien (Zustand oder Wert)."
            if tm.frame_of(d, s) is None or tm.frame_of(d, t) is None:
                return "Die Lebenslinie muss in einem Timing-Rahmen liegen."
            if kind == tm.MSG and source == target:
                return "Eine Zeitnachricht verbindet zwei verschiedene Lebenslinien."
            if kind == tm.MSG and tm.frame_of(d, s) is not tm.frame_of(d, t):
                return "Zeitnachrichten verbinden Lebenslinien desselben Timing-Rahmens."
            if kind in tm.SELF_EDGES and source != target:
                return "Zeitschranken liegen auf einer einzigen Lebenslinie."
        return None

    def create_edge(self, diagram_id: str, kind: str, source: str, target: str,
                    name: str = "", props: Optional[dict] = None) -> Optional[str]:
        if self.can_connect(diagram_id, kind, source, target):
            return None
        d = self.diagram(diagram_id)
        eid = new_id("c")
        with self.transaction(diagram_id, f"{catalog.EDGE_KINDS[kind].label} anlegen"):
            d.edges[eid] = Edge(eid, kind, source, target, name, dict(props or {}))
        return eid

    @staticmethod
    def _dependent_edges(d: Diagram, edge_ids) -> set:
        """Verbindungen, die auf eine der angegebenen Verbindungen zeigen."""
        out, frontier = set(), set(edge_ids)
        while frontier:
            new = {e.id for e in d.edges.values()
                   if e.kind in catalog.EDGE_TO_EDGE and e.target in frontier and e.id not in out}
            out |= new
            frontier = new
        return out

    def expand_ids(self, d: Diagram, ids: Iterable[str]) -> List[str]:
        out = []
        for i in ids:
            if i in d.nodes and i not in out:
                out.append(i)
                out.extend(x for x in d.descendants(i) if x not in out)
        return out

    def delete_elements(self, diagram_id: str, ids: Iterable[str]):
        d = self.diagram(diagram_id)
        ids = list(ids)
        node_ids = self.expand_ids(d, ids)
        edge_ids = {i for i in ids if i in d.edges}
        edge_ids |= {e.id for e in d.edges_of(node_ids)}
        edge_ids |= self._dependent_edges(d, edge_ids)
        if not node_ids and not edge_ids:
            return
        with self.transaction(diagram_id, "Löschen"):
            for e in edge_ids:
                d.edges.pop(e, None)
            for n in node_ids:
                d.nodes.pop(n, None)

    def update_node(self, diagram_id: str, node_id: str, name: Optional[str] = None,
                    props: Optional[dict] = None, geometry: Optional[tuple] = None,
                    grow: bool = True, text: str = "Eigenschaften ändern"):
        from umlstudio.scene.items import content_size
        d = self.diagram(diagram_id)
        n = d.nodes.get(node_id)
        if n is None:
            return
        with self.transaction(diagram_id, text):
            if name is not None:
                n.name = name
            if props:
                for k, v in props.items():
                    if v is None or v == "":
                        n.props.pop(k, None)
                    else:
                        n.props[k] = v
            if geometry is not None:
                x, y, w, h = geometry
                k = catalog.NODE_KINDS[n.kind]
                dx, dy = x - n.x, y - n.y
                for c in d.descendants(n.id):
                    d.nodes[c].x += dx
                    d.nodes[c].y += dy
                n.x, n.y = x, y
                n.w, n.h = max(k.min_w, w), max(k.min_h, h)
            if grow and (name is not None or props) and catalog.NODE_KINDS[n.kind].resizable:
                cw, ch = content_size(n)
                n.w, n.h = max(n.w, cw), max(n.h, ch)
            if geometry is not None:
                self._reparent(d, [n.id])
            self._relayout(d, n)

    def update_edge(self, diagram_id: str, edge_id: str, kind: Optional[str] = None,
                    name: Optional[str] = None, props: Optional[dict] = None,
                    reverse: bool = False):
        d = self.diagram(diagram_id)
        e = d.edges.get(edge_id)
        if e is None:
            return
        with self.transaction(diagram_id, "Verbindung ändern"):
            if kind is not None and kind in catalog.EDGE_KINDS and \
                    catalog.edge_group(kind) == catalog.edge_group(e.kind):
                e.kind = kind
            if name is not None:
                e.name = name
            if props:
                for k, v in props.items():
                    if v is None or v == "":
                        e.props.pop(k, None)
                    else:
                        e.props[k] = v
            if reverse and e.kind not in catalog.EDGE_TO_EDGE:
                e.source, e.target = e.target, e.source
                # Nachrichten behalten Sender und Empfänger
                for m in catalog.link_messages(e):
                    m["direction"] = "backward" if m.get("direction") == "forward" else "forward"
                if e.kind == tm.MSG:
                    snd, rcv = e.props.get("send"), e.props.get("receive")
                    for k, v in (("send", rcv), ("receive", snd)):
                        if v is None:
                            e.props.pop(k, None)
                        else:
                            e.props[k] = v
                for a, b in (("source_role", "target_role"), ("source_mult", "target_mult")):
                    va, vb = e.props.pop(a, None), e.props.pop(b, None)
                    if vb is not None:
                        e.props[a] = vb
                    if va is not None:
                        e.props[b] = va

    # ------------------------------------------------ Nachrichten (Kommunikation)
    @staticmethod
    def _clean_message(m: dict) -> dict:
        out = {"id": str(m.get("id") or new_id("m"))}
        out["direction"] = m.get("direction") if m.get("direction") in \
            catalog.MESSAGE_DIRECTIONS else "forward"
        out["kind"] = m.get("kind") if m.get("kind") in catalog.MESSAGE_CALLS else "sync"
        for k in catalog.MESSAGE_TEXT_FIELDS:
            v = str(m.get(k, "") or "")
            if v.strip():
                out[k] = v
        if m.get("iteration"):
            out["iteration"] = True
        return out

    def _edit_messages(self, diagram_id: str, edge_id: str, text: str, fn):
        d = self.diagram(diagram_id)
        e = d.edges.get(edge_id) if d else None
        if e is None or e.kind not in catalog.MESSAGE_LINKS:
            return None
        with self.transaction(diagram_id, text):
            msgs = [dict(m) for m in catalog.link_messages(e)]
            result = fn(msgs)
            if msgs:
                e.props["messages"] = [self._clean_message(m) for m in msgs]
            else:
                e.props.pop("messages", None)
        return result

    def add_message(self, diagram_id: str, edge_id: str, **fields) -> Optional[str]:
        """Fügt dem Kommunikationslink eine Nachricht hinzu und gibt ihre ID zurück.

        Felder: number, iteration, condition, result, operation, arguments, text,
        direction ("forward" = Quelle → Ziel, "backward"), kind ("sync"/"async").
        Ohne Nummer wird die nächste freie Hauptnummer vorgeschlagen (änderbar).
        """
        mid = new_id("m")

        def fn(msgs):
            m = dict(fields, id=mid)
            if "number" not in fields:
                m["number"] = self.suggest_message_number(diagram_id)
            msgs.append(m)
            return mid
        return self._edit_messages(diagram_id, edge_id, "Nachricht hinzufügen", fn)

    def update_message(self, diagram_id: str, edge_id: str, message_id: str, **fields) -> bool:
        def fn(msgs):
            for m in msgs:
                if m.get("id") == message_id:
                    for k, v in fields.items():
                        if k == "id":
                            continue
                        if v is None or v == "" or v is False:
                            m.pop(k, None)
                        else:
                            m[k] = v
                    return True
            return False
        return bool(self._edit_messages(diagram_id, edge_id, "Nachricht ändern", fn))

    def remove_message(self, diagram_id: str, edge_id: str, message_id: str) -> bool:
        def fn(msgs):
            n = len(msgs)
            msgs[:] = [m for m in msgs if m.get("id") != message_id]
            return len(msgs) != n
        return bool(self._edit_messages(diagram_id, edge_id, "Nachricht entfernen", fn))

    def move_message(self, diagram_id: str, edge_id: str, message_id: str, delta: int) -> bool:
        def fn(msgs):
            ids = [m.get("id") for m in msgs]
            if message_id not in ids:
                return False
            i = ids.index(message_id)
            j = max(0, min(len(msgs) - 1, i + delta))
            if i == j:
                return False
            msgs.insert(j, msgs.pop(i))
            return True
        return bool(self._edit_messages(diagram_id, edge_id, "Nachricht verschieben", fn))

    def suggest_message_number(self, diagram_id: str) -> str:
        """Nächste freie Hauptnummer (nur Vorschlag, keine automatische Umnummerierung)."""
        d = self.diagram(diagram_id)
        top = 0
        for e in d.edges.values() if d else ():
            for m in catalog.link_messages(e):
                head = ""
                for ch in str(m.get("number", "")).strip():
                    if not ch.isdigit():
                        break
                    head += ch
                if head:
                    top = max(top, int(head))
        return str(top + 1)

    def fit_to_content(self, diagram_id: str, ids: Iterable[str]):
        from umlstudio.scene.items import content_size
        d = self.diagram(diagram_id)
        with self.transaction(diagram_id, "Größe an Inhalt anpassen"):
            for i in ids:
                n = d.nodes.get(i)
                if n is None or not catalog.NODE_KINDS[n.kind].resizable:
                    continue
                if catalog.NODE_KINDS[n.kind].container:
                    kids = [d.nodes[c] for c in d.descendants(n.id)]
                    if kids:
                        n.w = max(n.w, max(k.x + k.w for k in kids) - n.x + 20)
                        n.h = max(n.h, max(k.y + k.h for k in kids) - n.y + 20)
                    continue
                cw, ch = content_size(n)
                n.w, n.h = cw, ch

    # ------------------------------------------------------- Verschachtelung
    def _reparent(self, d: Diagram, ids: Iterable[str]):
        """Setzt den Container (innerster umschließender Container) neu."""
        for nid in ids:
            n = d.nodes.get(nid)
            if n is None:
                continue
            forbidden = set(d.descendants(nid)) | {nid}
            cx, cy = n.center()
            best, best_area = None, None
            margin = 14 if n.kind in ("port", "pin") else 0
            for c in d.nodes.values():
                if c.id in forbidden:
                    continue
                if n.kind == "pin":  # Pins nur an Aktionen (keine Container)
                    if c.kind not in catalog.PIN_HOSTS:
                        continue
                elif not catalog.NODE_KINDS[c.kind].container:
                    continue
                if n.kind == "region" and c.kind != "composite_state":
                    continue
                if (n.kind in tm.LANES) != (c.kind == tm.FRAME):
                    continue   # Lebenslinien nur in Timing-Rahmen, Rahmen nur Lebenslinien
                if c.kind == "composite_state" and n.kind != "region" and any(
                        r.parent == c.id and r.kind == "region" for r in d.nodes.values()):
                    continue  # Zustand mit Regionen: Inhalt gehört in eine Region
                if n.kind == "activation" and c.kind not in ("lifeline", "actor_lifeline"):
                    continue
                if c.kind in ("lifeline", "actor_lifeline") and n.kind not in (
                        "activation", "destruction"):
                    continue
                if n.kind == "port" and c.kind not in ("structured_class", "component", "part",
                                                       "deploy_node", "device", "exec_env"):
                    continue
                if not (c.x - margin <= cx <= c.x + c.w + margin and
                        c.y - margin <= cy <= c.y + c.h + margin):
                    continue
                area = c.w * c.h
                if best_area is None or area < best_area:
                    best, best_area = c, area
            n.parent = best.id if best else None
            self._snap_special(d, n)

    def _snap_special(self, d: Diagram, n: Node):
        par = d.nodes.get(n.parent) if n.parent else None
        if par is None:
            return
        if n.kind == "region" and par.kind == "composite_state":
            self._layout_regions(d, par)
            return
        if n.kind in tm.LANES and par.kind == tm.FRAME:
            self._layout_lanes(d, par)
            return
        if n.kind in ("port", "pin"):
            cx, cy = n.center()
            dist = {"l": abs(cx - par.x), "r": abs(cx - (par.x + par.w)),
                    "t": abs(cy - par.y), "b": abs(cy - (par.y + par.h))}
            side = min(dist, key=dist.get)
            if side == "l":
                cx = par.x
            elif side == "r":
                cx = par.x + par.w
            elif side == "t":
                cy = par.y
            else:
                cy = par.y + par.h
            cx = min(max(cx, par.x), par.x + par.w)
            cy = min(max(cy, par.y), par.y + par.h)
            n.x, n.y = cx - n.w / 2, cy - n.h / 2
        elif n.kind in ("activation", "destruction") and par.kind in ("lifeline",
                                                                      "actor_lifeline"):
            # verschachtelte Aktivierungen leicht nach rechts versetzen
            nested = 0
            if n.kind == "activation":
                nested = sum(1 for o in d.nodes.values()
                             if o.id != n.id and o.parent == par.id and o.kind == "activation"
                             and o.y < n.y < o.y + o.h and o.h > n.h)
            n.x = par.x + par.w / 2 - n.w / 2 + nested * n.w * 0.6
            from umlstudio.scene.items import LIFELINE_HEADER, ACTOR_LIFELINE_HEADER
            top = par.y + (LIFELINE_HEADER if par.kind == "lifeline" else ACTOR_LIFELINE_HEADER)
            n.y = max(n.y, top)
            if n.kind == "destruction":
                n.y = min(n.y, par.y + par.h - n.h / 2)

    def _relayout(self, d: Diagram, n: Node):
        """Automatische Anordnung von Regionen bzw. Lebenslinien nach Änderungen."""
        if n.kind == "composite_state":
            self._layout_regions(d, n)
        elif n.kind == tm.FRAME:
            self._layout_lanes(d, n)
        elif n.kind in tm.LANES:
            fr = tm.frame_of(d, n)
            if fr is not None:
                self._layout_lanes(d, fr)

    # ------------------------------------------------------ Timingdiagramm
    def _layout_lanes(self, d: Diagram, frame: Node):
        """Lebenslinien eines Timing-Rahmens lückenlos untereinander auf volle Breite."""
        lanes = sorted((n for n in d.nodes.values()
                        if n.parent == frame.id and n.kind in tm.LANES), key=lambda n: n.y)
        y = frame.y + tm.FRAME_HEADER
        for ln in lanes:
            ln.x, ln.w = frame.x, frame.w
            ln.h = max(ln.h, tm.min_lane_height(ln))
            ln.y = y
            y += ln.h
        frame.h = max(frame.h, y - frame.y + tm.AXIS_HEIGHT)

    def set_lane_changes(self, diagram_id: str, lane_id: str, rows: list) -> Optional[str]:
        """Setzt die Wechsel einer Lebenslinie (ein Undo-Schritt).

        ``rows``: Liste von dicts mit ``t`` (Zahl oder Text), ``value``, ``event`` und optional
        ``id``. Liefert eine Fehlermeldung (nichts geändert) oder ``None``.
        Die Zeilen werden stabil nach Zeit sortiert.
        """
        d = self.diagram(diagram_id)
        lane = d.nodes.get(lane_id) if d else None
        if lane is None or lane.kind not in tm.LANES:
            return "Keine Lebenslinie ausgewählt."
        allowed = tm.states(lane)
        clean = []
        for i, r in enumerate(rows, 1):
            t = tm.num(r.get("t"))
            if t is None:
                return f"Zeile {i}: Zeit „{r.get('t')}“ ist keine endliche Zahl."
            val = str(r.get("value", "") or "").strip()
            if lane.kind == tm.STATE_LANE and val not in allowed:
                return (f"Zeile {i}: Zustand „{val}“ ist nicht in der Liste der Zustände "
                        f"({', '.join(allowed) or 'leer'}).")
            row = {"id": str(r.get("id") or new_id("w")), "t": t, "value": val}
            ev = str(r.get("event", "") or "").strip()
            if ev:
                row["event"] = ev
            clean.append(row)
        clean.sort(key=lambda r: r["t"])
        with self.transaction(diagram_id, "Verlauf ändern"):
            if clean:
                lane.props["changes"] = clean
            else:
                lane.props.pop("changes", None)
        return None

    def timing_edge_props(self, diagram_id: str, kind: str, source: str, target: str,
                          x1: float, x2: float) -> dict:
        """Zeitwerte für eine neue Timing-Verbindung aus den x-Positionen der Maus."""
        d = self.diagram(diagram_id)

        def t_at(nid, x):
            n = d.nodes.get(nid)
            fr = tm.frame_of(d, n) or n
            ax = tm.axis(fr)
            step = ax["tick"] / 10.0
            return round(round(tm.x_to_t(fr, x) / step) * step, 9)
        a, b = t_at(source, x1), t_at(target, x2)
        if kind == tm.MSG:
            return {"send": a, "receive": max(a, b)}
        if kind == tm.DURATION:
            lo, hi = sorted((a, b))
            if hi == lo:
                hi = lo + tm.axis(tm.frame_of(d, d.nodes[source]) or d.nodes[source])["tick"]
            return {"t1": lo, "t2": hi}
        return {"t": b}

    # --------------------------------------------------------- Regionen
    def _layout_regions(self, d: Diagram, state: Node):
        """Regionen eines zusammengesetzten Zustands untereinander auf volle Breite legen.

        Die Reihenfolge folgt der y-Position; Inhalte der Regionen werden mitverschoben.
        """
        from umlstudio.scene import style
        regions = sorted((r for r in d.nodes.values()
                          if r.parent == state.id and r.kind == "region"), key=lambda r: r.y)
        if not regions:
            return
        lh = style.line_height(style.font(bold=True))
        top = state.y + lh + 12
        acts = [x for x in str(state.props.get("activities", "")).split("\n") if x.strip()]
        top += len(acts) * style.line_height(style.font())
        min_h = 50.0
        state.h = max(state.h, top - state.y + len(regions) * min_h)
        avail = state.y + state.h - top
        # vorhandene Höhen proportional beibehalten
        total = sum(max(r.h, 1.0) for r in regions)
        y = top
        for i, r in enumerate(regions):
            h = avail * max(r.h, 1.0) / total if i < len(regions) - 1 else state.y + state.h - y
            h = max(min_h, h)
            dx, dy = state.x - r.x, y - r.y
            for c in d.descendants(r.id):
                d.nodes[c].x += dx
                d.nodes[c].y += dy
            r.x, r.y, r.w, r.h = state.x, y, state.w, h
            y += h

    def add_region(self, diagram_id: str, state_id: str, name: str = "") -> Optional[str]:
        """Fügt einem zusammengesetzten Zustand eine Region hinzu.

        Hat der Zustand noch keine Region, wird zuerst eine Region für den bisherigen Inhalt
        angelegt (Verschachtelung bleibt erhalten), danach die neue Region darunter.
        """
        d = self.diagram(diagram_id)
        st = d.nodes.get(state_id)
        if st is None or st.kind != "composite_state":
            return None
        rid = new_id("n")
        with self.transaction(diagram_id, "Region hinzufügen"):
            regions = [r for r in d.nodes.values() if r.parent == st.id and r.kind == "region"]
            if not regions:
                first = Node(new_id("n"), "region", st.x, st.y + 30, st.w, st.h, "", {},
                             st.id, self.next_z(d))
                for c in list(d.nodes.values()):
                    if c.parent == st.id:
                        c.parent = first.id
                d.nodes[first.id] = first
                regions = [first]
            self._layout_regions(d, st)
            # jede Region nur so hoch wie ihr Inhalt (min. 80), neue Region darunter
            for r in regions:
                kids = [d.nodes[k] for k in d.descendants(r.id)]
                need = max([k.y + k.h for k in kids], default=r.y) - r.y + 20
                r.h = max(80.0, need)
            regions.sort(key=lambda r: r.y)
            y = regions[0].y
            for r in regions:
                dy = y - r.y
                for k in d.descendants(r.id):
                    d.nodes[k].y += dy
                r.y = y
                y += r.h
            new_h = max(80.0, sum(r.h for r in regions) / len(regions))
            st.h = y + new_h - st.y
            d.nodes[rid] = Node(rid, "region", st.x, y, st.w, new_h, name, {}, st.id,
                                self.next_z(d))
            self._layout_regions(d, st)
        return rid

    def commit_live(self, diagram_id: str, text: str, before: dict, moved: Iterable[str] = ()):
        d = self.diagram(diagram_id)
        moved = list(moved)
        if moved:
            self._reparent(d, moved)
            for nid in moved:
                n = d.nodes.get(nid)
                if n is not None:
                    self._relayout(d, n)
        changed = self.finish(diagram_id, text, before)
        sc = self.scenes.get(diagram_id)
        if sc is not None:
            sc.sync(set(moved), set())
        return changed

    def move_by(self, diagram_id: str, ids: Iterable[str], dx: float, dy: float,
                text="Verschieben"):
        d = self.diagram(diagram_id)
        sel = [i for i in ids if i in d.nodes]
        all_ids = self.expand_ids(d, sel)
        with self.transaction(diagram_id, text):
            for i in all_ids:
                d.nodes[i].x += dx
                d.nodes[i].y += dy
            for e in d.edges.values():  # Nachrichten mitbewegen, wenn beide Enden bewegt
                if catalog.EDGE_KINDS[e.kind].message and "y" in e.props \
                        and e.source in all_ids and e.target in all_ids:
                    e.props["y"] = float(e.props["y"]) + dy
            self._reparent(d, sel)
            for nid in sel:
                n = d.nodes.get(nid)
                if n is not None and (n.kind in tm.LANES or n.kind == tm.FRAME):
                    self._relayout(d, n)

    # -------------------------------------------------- Ausrichten / Ordnen
    def align(self, diagram_id: str, ids: Iterable[str], mode: str):
        d = self.diagram(diagram_id)
        nodes = [d.nodes[i] for i in ids if i in d.nodes]
        if len(nodes) < 2:
            return
        left = min(n.x for n in nodes)
        right = max(n.x + n.w for n in nodes)
        top = min(n.y for n in nodes)
        bottom = max(n.y + n.h for n in nodes)
        cx, cy = (left + right) / 2, (top + bottom) / 2
        with self.transaction(diagram_id, "Ausrichten"):
            for n in nodes:
                nx, ny = n.x, n.y
                if mode == "left":
                    nx = left
                elif mode == "right":
                    nx = right - n.w
                elif mode == "hcenter":
                    nx = cx - n.w / 2
                elif mode == "top":
                    ny = top
                elif mode == "bottom":
                    ny = bottom - n.h
                elif mode == "vcenter":
                    ny = cy - n.h / 2
                dx, dy = nx - n.x, ny - n.y
                for c in [n.id] + d.descendants(n.id):
                    d.nodes[c].x += dx
                    d.nodes[c].y += dy
            self._reparent(d, [n.id for n in nodes])

    def distribute(self, diagram_id: str, ids: Iterable[str], horizontal: bool = True):
        d = self.diagram(diagram_id)
        nodes = [d.nodes[i] for i in ids if i in d.nodes]
        if len(nodes) < 3:
            return
        key = (lambda n: n.x) if horizontal else (lambda n: n.y)
        nodes.sort(key=key)
        size = sum((n.w if horizontal else n.h) for n in nodes)
        first, last = nodes[0], nodes[-1]
        span = ((last.x + last.w - first.x) if horizontal else (last.y + last.h - first.y))
        gap = (span - size) / (len(nodes) - 1)
        with self.transaction(diagram_id, "Verteilen"):
            pos = first.x if horizontal else first.y
            for n in nodes:
                delta = pos - (n.x if horizontal else n.y)
                for c in [n.id] + d.descendants(n.id):
                    if horizontal:
                        d.nodes[c].x += delta
                    else:
                        d.nodes[c].y += delta
                pos += (n.w if horizontal else n.h) + gap

    def same_size(self, diagram_id: str, ids: List[str]):
        d = self.diagram(diagram_id)
        nodes = [d.nodes[i] for i in ids if i in d.nodes]
        if len(nodes) < 2:
            return
        ref = nodes[0]
        with self.transaction(diagram_id, "Gleiche Größe"):
            for n in nodes[1:]:
                if catalog.NODE_KINDS[n.kind].resizable:
                    n.w, n.h = ref.w, ref.h

    def z_order(self, diagram_id: str, ids: Iterable[str], front: bool = True):
        d = self.diagram(diagram_id)
        nodes = [d.nodes[i] for i in ids if i in d.nodes]
        if not nodes:
            return
        zs = [n.z for n in d.nodes.values()]
        with self.transaction(diagram_id, "In den Vordergrund" if front else "In den Hintergrund"):
            for i, n in enumerate(nodes):
                n.z = (max(zs) + 1 + i) if front else (min(zs) - 1 - i)

    # ---------------------------------------------------- Zwischenablage
    def copy_elements(self, diagram_id: str, ids: Iterable[str]) -> int:
        data = self._selection_data(self.diagram(diagram_id), ids)
        if not data:
            return 0
        node_ids = data["nodes"]
        self._clipboard = data
        self._paste_count = 0
        try:
            mime = QMimeData()
            text = json.dumps(data, ensure_ascii=False)
            mime.setData(CLIP_MIME, text.encode("utf-8"))
            mime.setText(", ".join(n["name"] or n["kind"] for n in data["nodes"]))
            QGuiApplication.clipboard().setMimeData(mime)
        except Exception:  # Zwischenablage des Systems nicht verfügbar
            pass
        return len(node_ids)

    def _clipboard_data(self) -> Optional[dict]:
        try:
            mime = QGuiApplication.clipboard().mimeData()
            if mime is not None and mime.hasFormat(CLIP_MIME):
                return json.loads(bytes(mime.data(CLIP_MIME)).decode("utf-8"))
        except Exception:
            pass
        return self._clipboard

    def can_paste(self) -> bool:
        return self._clipboard_data() is not None

    def paste(self, diagram_id: str, offset: Optional[float] = None) -> List[str]:
        data = self._clipboard_data()
        if not data:
            return []
        self._paste_count += 1
        off = offset if offset is not None else 20.0 * self._paste_count
        return self._insert_data(diagram_id, data, off, "Einfügen")

    def _insert_data(self, diagram_id: str, data: dict, off: float, text: str) -> List[str]:
        d = self.diagram(diagram_id)
        if d is None:
            return []
        mapping = {nd["id"]: new_id("n") for nd in data.get("nodes", [])
                   if nd.get("kind") in catalog.NODE_KINDS}
        new_ids: List[str] = []
        z = self.next_z(d)
        with self.transaction(diagram_id, text):
            for nd in data.get("nodes", []):
                if nd.get("id") not in mapping:
                    continue
                nd = copy.deepcopy(nd)
                nd["id"] = mapping[nd["id"]]
                nd["parent"] = mapping.get(nd.get("parent")) if nd.get("parent") else None
                nd["x"] = float(nd.get("x", 0)) + off
                nd["y"] = float(nd.get("y", 0)) + off
                nd["z"] = z
                z += 1
                d.nodes[nd["id"]] = Node.from_dict(nd)
                new_ids.append(nd["id"])
            for ed in data.get("edges", []):
                ed = copy.deepcopy(ed)
                if ed.get("source") not in mapping or ed.get("target") not in mapping \
                        or ed.get("kind") not in catalog.EDGE_KINDS:
                    continue
                ed["id"] = new_id("c")
                ed["source"], ed["target"] = mapping[ed["source"]], mapping[ed["target"]]
                _renew_message_ids(ed)
                y = ed.get("props", {}).get("y")
                if isinstance(y, (int, float)) and not isinstance(y, bool):
                    ed["props"]["y"] = y + off
                d.edges[ed["id"]] = Edge.from_dict(ed)
            roots = [i for i in new_ids if d.nodes[i].parent is None]
            self._reparent(d, roots)
        return new_ids

    def _selection_data(self, d: Diagram, ids: Iterable[str]) -> Optional[dict]:
        node_ids = self.expand_ids(d, ids)
        if not node_ids:
            return None
        sel = set(node_ids)
        data = {"diagram_type": d.type,
                "nodes": [d.nodes[i].to_dict() for i in node_ids],
                "edges": [e.to_dict() for e in d.edges.values()
                          if e.source in sel and e.target in sel]}
        for nd in data["nodes"]:
            if nd.get("parent") not in sel:
                nd["parent"] = None
        return data

    def duplicate(self, diagram_id: str, ids: Iterable[str]) -> List[str]:
        """Dupliziert ohne die Zwischenablage zu verändern."""
        data = self._selection_data(self.diagram(diagram_id), ids)
        if not data:
            return []
        return self._insert_data(diagram_id, data, 20.0, "Duplizieren")
