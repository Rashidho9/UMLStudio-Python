"""Fachliches Datenmodell von UMLStudio.

Das Modell ist unabhängig von der Darstellung (Qt). Jedes Element besitzt eine
stabile ID, die beim Speichern und Laden erhalten bleibt. Unbekannte Felder aus
Dateien (z. B. aus neueren Programmversionen) werden in ``extra`` aufbewahrt und
beim Speichern wieder geschrieben.
"""
from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


def new_id(prefix: str = "e") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


NODE_KEYS = {"id", "kind", "x", "y", "w", "h", "name", "props", "parent", "z"}
EDGE_KEYS = {"id", "kind", "source", "target", "name", "props"}
DIAGRAM_KEYS = {"id", "type", "name", "nodes", "edges", "props"}


@dataclass
class Node:
    id: str
    kind: str
    x: float = 0.0
    y: float = 0.0
    w: float = 100.0
    h: float = 60.0
    name: str = ""
    props: Dict[str, Any] = field(default_factory=dict)
    parent: Optional[str] = None
    z: float = 0.0
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = copy.deepcopy(self.extra)
        d.update({
            "id": self.id, "kind": self.kind,
            "x": round(float(self.x), 2), "y": round(float(self.y), 2),
            "w": round(float(self.w), 2), "h": round(float(self.h), 2),
            "name": self.name, "props": copy.deepcopy(self.props),
            "parent": self.parent, "z": self.z,
        })
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Node":
        extra = {k: copy.deepcopy(v) for k, v in d.items() if k not in NODE_KEYS}
        return cls(id=str(d["id"]), kind=str(d["kind"]),
                   x=float(d.get("x", 0)), y=float(d.get("y", 0)),
                   w=float(d.get("w", 100)), h=float(d.get("h", 60)),
                   name=str(d.get("name", "")),
                   props=copy.deepcopy(dict(d.get("props") or {})),
                   parent=d.get("parent") or None,
                   z=float(d.get("z", 0)), extra=extra)

    def rect(self):
        return (self.x, self.y, self.w, self.h)

    def center(self):
        return (self.x + self.w / 2.0, self.y + self.h / 2.0)


@dataclass
class Edge:
    id: str
    kind: str
    source: str
    target: str
    name: str = ""
    props: Dict[str, Any] = field(default_factory=dict)
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = copy.deepcopy(self.extra)
        d.update({"id": self.id, "kind": self.kind, "source": self.source,
                  "target": self.target, "name": self.name,
                  "props": copy.deepcopy(self.props)})
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Edge":
        extra = {k: copy.deepcopy(v) for k, v in d.items() if k not in EDGE_KEYS}
        return cls(id=str(d["id"]), kind=str(d["kind"]), source=str(d["source"]),
                   target=str(d["target"]), name=str(d.get("name", "")),
                   props=copy.deepcopy(dict(d.get("props") or {})), extra=extra)


@dataclass
class Diagram:
    id: str
    type: str
    name: str
    nodes: Dict[str, Node] = field(default_factory=dict)
    edges: Dict[str, Edge] = field(default_factory=dict)
    props: Dict[str, Any] = field(default_factory=dict)
    extra: Dict[str, Any] = field(default_factory=dict)

    # --- Abfragen -------------------------------------------------------
    def children_of(self, node_id: str) -> List[Node]:
        return [n for n in self.nodes.values() if n.parent == node_id]

    def descendants(self, node_id: str) -> List[str]:
        out: List[str] = []
        stack = [node_id]
        while stack:
            cur = stack.pop()
            for n in self.nodes.values():
                if n.parent == cur and n.id not in out:
                    out.append(n.id)
                    stack.append(n.id)
        return out

    def depth(self, node_id: str) -> int:
        depth, seen = 0, set()
        cur = self.nodes.get(node_id)
        while cur is not None and cur.parent and cur.parent not in seen:
            seen.add(cur.parent)
            cur = self.nodes.get(cur.parent)
            depth += 1
        return depth

    def edges_of(self, node_ids) -> List[Edge]:
        ids = set(node_ids)
        return [e for e in self.edges.values() if e.source in ids or e.target in ids]

    def to_dict(self) -> Dict[str, Any]:
        d = copy.deepcopy(self.extra)
        d.update({"id": self.id, "type": self.type, "name": self.name,
                  "nodes": [n.to_dict() for n in self.nodes.values()],
                  "edges": [e.to_dict() for e in self.edges.values()],
                  "props": copy.deepcopy(self.props)})
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Diagram":
        extra = {k: copy.deepcopy(v) for k, v in d.items() if k not in DIAGRAM_KEYS}
        dia = cls(id=str(d["id"]), type=str(d["type"]), name=str(d.get("name", "")),
                  props=copy.deepcopy(dict(d.get("props") or {})), extra=extra)
        for nd in d.get("nodes", []):
            n = Node.from_dict(nd)
            dia.nodes[n.id] = n
        for ed in d.get("edges", []):
            e = Edge.from_dict(ed)
            dia.edges[e.id] = e
        return dia


@dataclass
class Project:
    name: str = "Neues Projekt"
    diagrams: List[Diagram] = field(default_factory=list)
    props: Dict[str, Any] = field(default_factory=dict)
    extra: Dict[str, Any] = field(default_factory=dict)

    def diagram(self, diagram_id: str) -> Optional[Diagram]:
        for d in self.diagrams:
            if d.id == diagram_id:
                return d
        return None

    def index_of(self, diagram_id: str) -> int:
        for i, d in enumerate(self.diagrams):
            if d.id == diagram_id:
                return i
        return -1

    def to_dict(self) -> Dict[str, Any]:
        d = copy.deepcopy(self.extra)
        d.update({"name": self.name, "props": copy.deepcopy(self.props),
                  "diagrams": [x.to_dict() for x in self.diagrams]})
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Project":
        extra = {k: copy.deepcopy(v) for k, v in d.items()
                 if k not in {"name", "props", "diagrams"}}
        p = cls(name=str(d.get("name", "Projekt")),
                props=copy.deepcopy(dict(d.get("props") or {})), extra=extra)
        p.diagrams = [Diagram.from_dict(x) for x in d.get("diagrams", [])]
        return p
