"""Interaktionsübersichtsdiagramm: Auflösen der Verweise von ref-/Inline-Knoten (ohne Qt).

Ein Knoten ``io_ref`` oder ``io_inline`` verweist über ``props.target`` auf die **stabile ID**
eines Diagramms im selben Projekt (Sequenz, Kommunikation oder Timing). Ohne Ziel-Diagramm kann
ein freier Name (``props.ref_name``) eingetragen werden – z. B. für eine Interaktion außerhalb
des Projekts. Ein solcher Name wird nur angezeigt, nie als Datei, Adresse oder Programm
geöffnet. ``props.target_name`` merkt sich den Namen des Ziels beim Verknüpfen, damit ein
gelöschtes Ziel noch erkennbar gemeldet werden kann.
"""
from __future__ import annotations

from typing import Optional, Tuple

from umlstudio.model import catalog

NODES = catalog.INTERACTION_NODES
TARGET_TYPES = catalog.INTERACTION_TARGET_TYPES

LINKED, MISSING, WRONG_TYPE, EXTERNAL, EMPTY = "linked", "missing", "wrong_type", "external", "empty"


def _s(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def resolve(project, node) -> Tuple[Optional[object], str]:
    """(Ziel-Diagramm oder None, Status)."""
    tid = _s(node.props.get("target"))
    if tid:
        d = project.diagram(tid) if project is not None else None
        if d is None:
            return None, MISSING
        if d.type not in TARGET_TYPES:
            return d, WRONG_TYPE
        return d, LINKED
    if _s(node.props.get("ref_name")):
        return None, EXTERNAL
    return None, EMPTY


def label(project, node) -> str:
    """Angezeigter Interaktionsname (folgt Umbenennungen des Ziels)."""
    d, st = resolve(project, node)
    if st in (LINKED, WRONG_TYPE):
        return d.name
    if st == MISSING:
        known = _s(node.props.get("target_name"))
        return f"{known or '?'} (fehlt)"
    if st == EXTERNAL:
        return _s(node.props.get("ref_name"))
    return "(keine Interaktion)"


def candidates(project):
    """Alle Diagramme des Projekts, auf die verwiesen werden darf (Projektreihenfolge)."""
    return [d for d in project.diagrams if d.type in TARGET_TYPES]


def references_to(project, diagram_id: str):
    """[(Übersichtsdiagramm, Knoten)] aller Knoten, die auf ``diagram_id`` zeigen."""
    out = []
    for d in project.diagrams:
        for n in d.nodes.values():
            if n.kind in NODES and _s(n.props.get("target")) == diagram_id:
                out.append((d, n))
    return out
