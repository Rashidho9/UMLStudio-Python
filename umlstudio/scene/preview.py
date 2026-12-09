"""Verkleinerte, echte Darstellung eines Diagramms in einem Inline-Interaktionsknoten.

Für jedes Ziel-Diagramm wird eine eigene, unsichtbare Zeichenfläche im Export-Modus gehalten
und bei jeder inhaltlichen Änderung des Ziels neu aufgebaut. Gezeichnet wird mit
``QGraphicsScene.render`` direkt in den Maler des Knotens – dadurch entstehen in PNG, SVG und
PDF echte Linien und Texte (keine Rastergrafik).

Rekursionsschutz: Ziel können nur Sequenz-, Kommunikations- und Timingdiagramme sein (die keine
Inline-Knoten haben). Zusätzlich zeichnet ``render_into`` nie, solange schon eine Vorschau
gezeichnet wird (Tiefe > 0) – auch nicht bei manipulierten Dateien.
"""
from __future__ import annotations

import json

from PySide6.QtCore import QRectF

_depth = 0


def _key(d) -> str:
    return json.dumps({"n": [n.to_dict() for n in d.nodes.values()],
                       "e": [e.to_dict() for e in d.edges.values()], "name": d.name},
                      sort_keys=True, default=str)


def _scene_for(controller, d):
    from umlstudio.scene.diagram_scene import DiagramScene
    cache = controller.__dict__.setdefault("_preview_cache", {})
    key = _key(d)
    hit = cache.get(d.id)
    if hit is not None and hit[0] == key:
        return hit[1], hit[2]
    sc = DiagramScene(controller, d)
    sc.set_export_mode(True)
    bg = sc.background_item()
    if bg is not None:
        bg.setVisible(False)
    rect = sc.content_rect()
    cache[d.id] = (key, sc, rect)
    return sc, rect


def drop_cache(controller):
    cache = controller.__dict__.get("_preview_cache")
    if cache:
        cache.clear()


def render_into(painter, controller, d, area: QRectF) -> str:
    """Zeichnet ``d`` passend in ``area``. Rückgabe: "" oder Grund, warum nicht gezeichnet."""
    global _depth
    if _depth > 0:
        return "Verschachtelte Vorschau wird nicht gezeichnet."
    if not d.nodes:
        return "Das Ziel-Diagramm ist leer."
    _depth += 1
    try:
        sc, src = _scene_for(controller, d)
        if src.isNull() or src.isEmpty() or area.width() < 8 or area.height() < 8:
            return "Das Ziel-Diagramm ist leer."
        src = src.adjusted(-6, -6, 6, 6)
        scale = min(area.width() / src.width(), area.height() / src.height(), 1.0)
        w, h = src.width() * scale, src.height() * scale
        target = QRectF(area.left() + (area.width() - w) / 2, area.top(), w, h)
        painter.save()
        painter.setClipRect(area)
        sc.render(painter, target, src)
        painter.restore()
        return ""
    finally:
        _depth -= 1
