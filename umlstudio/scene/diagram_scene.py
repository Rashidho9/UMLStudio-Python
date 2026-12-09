"""Zeichenfläche (QGraphicsScene) eines Diagramms mit Maus-Bedienung."""
from __future__ import annotations

import base64
from typing import Dict, List, Optional, Set

from PySide6.QtCore import QByteArray, QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPen, QPixmap, QTransform
from PySide6.QtWidgets import (QGraphicsLineItem, QGraphicsPixmapItem, QGraphicsScene,
                               QGraphicsSceneMouseEvent)

from umlstudio.model import catalog
from umlstudio.model import timing as tm
from umlstudio.scene import style
from umlstudio.scene.items import EdgeItem, NodeItem

MIN_SCENE = QRectF(-200, -200, 2400, 1800)


class DiagramScene(QGraphicsScene):
    toolFinished = Signal()
    editRequested = Signal(str)
    contextMenuRequested = Signal(object)   # QPoint (Bildschirm)
    statusMessage = Signal(str)
    messageClicked = Signal(str, str)        # Link-ID, Nachrichten-ID (Kommunikation)

    def __init__(self, controller, diagram):
        super().__init__()
        self.clicked_message = None
        self.c = controller
        self.diagram = diagram
        self.node_items: Dict[str, NodeItem] = {}
        self.edge_items: Dict[str, EdgeItem] = {}
        self.mode = "select"        # select | node | edge
        self.tool_kind: Optional[str] = None
        self._drag = None
        self._temp_line: Optional[QGraphicsLineItem] = None
        self._bg_item: Optional[QGraphicsPixmapItem] = None
        self.rebuild()

    # ----------------------------------------------------------- Aufbau
    def rebuild(self):
        self.clear()
        self.node_items, self.edge_items = {}, {}
        self._bg_item = None
        for n in self.diagram.nodes.values():
            it = NodeItem(n)
            self.node_items[n.id] = it
            self.addItem(it)
        for e in self.diagram.edges.values():
            it = EdgeItem(e, self)
            self.edge_items[e.id] = it
            self.addItem(it)
        self._sync_edge_links(set(self.edge_items))
        self.update_z()
        self.sync_background()
        self.update_scene_rect()

    def sync(self, node_ids: Set[str], edge_ids: Set[str]):
        d = self.diagram
        # Zeitachse geändert → alle Lebenslinien des Rahmens neu zeichnen
        frames = {i for i in node_ids if i in d.nodes and d.nodes[i].kind == tm.FRAME}
        if frames:
            node_ids = set(node_ids) | {n.id for n in d.nodes.values() if n.parent in frames}
        for nid in node_ids:
            it = self.node_items.get(nid)
            if nid in d.nodes:
                if it is None:
                    it = NodeItem(d.nodes[nid])
                    self.node_items[nid] = it
                    self.addItem(it)
                else:
                    it.node = d.nodes[nid]
                    it.sync()
            elif it is not None:
                self.removeItem(it)
                del self.node_items[nid]
        for eid in edge_ids:
            it = self.edge_items.get(eid)
            if eid in d.edges:
                if it is None:
                    it = EdgeItem(d.edges[eid], self)
                    self.edge_items[eid] = it
                    self.addItem(it)
                else:
                    it.edge = d.edges[eid]
            elif it is not None:
                self.removeItem(it)
                del self.edge_items[eid]
        # Verbindungen an geänderten Elementen aktualisieren
        self.refresh_edges(node_ids, extra=edge_ids)
        self.update_z()
        self.update_scene_rect()
        self.update()

    def refresh_edges(self, node_ids, extra=()):
        ids = set(node_ids)
        done = set()
        for eid, it in self.edge_items.items():
            e = it.edge
            if e.kind in catalog.EDGE_TO_EDGE:
                continue
            if eid in extra or e.source in ids or e.target in ids:
                it.sync()
                done.add(eid)
        self._sync_edge_links(done, ids, extra)

    def _sync_edge_links(self, edge_ids, node_ids=(), extra=()):
        """Verbindungen, die auf andere Verbindungen zeigen (Assoziationsklasse)."""
        for eid, it in self.edge_items.items():
            e = it.edge
            if e.kind in catalog.EDGE_TO_EDGE and (e.target in edge_ids or e.source in node_ids
                                                   or eid in extra):
                it.sync()

    def update_z(self):
        for nid, it in self.node_items.items():
            it.setZValue(self.diagram.depth(nid) * 100000 + it.node.z)

    def update_scene_rect(self):
        r = self.itemsBoundingRect().adjusted(-400, -400, 400, 400)
        self.setSceneRect(r.united(MIN_SCENE))

    def sync_background(self):
        bg = self.diagram.props.get("background")
        if self._bg_item is not None:
            self.removeItem(self._bg_item)
            self._bg_item = None
        if not isinstance(bg, dict) or not bg.get("png_base64"):
            return
        pm = QPixmap()
        if not pm.loadFromData(QByteArray(base64.b64decode(bg["png_base64"]))):
            return
        self._bg_item = QGraphicsPixmapItem(pm)
        self._bg_item.setPos(float(bg.get("x", 0)), float(bg.get("y", 0)))
        self._bg_item.setScale(float(bg.get("scale", 1.0)))
        self._bg_item.setOpacity(float(bg.get("opacity", 0.45)))
        self._bg_item.setZValue(-1e9)
        self._bg_item.setVisible(bool(bg.get("visible", True)))
        self._bg_item.setAcceptedMouseButtons(Qt.NoButton)
        self.addItem(self._bg_item)

    def background_item(self):
        return self._bg_item

    # ------------------------------------------------------------ Auswahl
    def selected_ids(self) -> List[str]:
        out = []
        for it in self.selectedItems():
            if isinstance(it, NodeItem):
                out.append(it.node.id)
            elif isinstance(it, EdgeItem):
                out.append(it.edge.id)
        return out

    def selected_node_ids(self) -> List[str]:
        return [it.node.id for it in self.selectedItems() if isinstance(it, NodeItem)]

    def select_ids(self, ids):
        self.clearSelection()
        for i in ids:
            it = self.node_items.get(i) or self.edge_items.get(i)
            if it is not None:
                it.setSelected(True)

    def set_tool(self, mode: str, kind: Optional[str] = None):
        self.mode, self.tool_kind = mode, kind
        self._cancel_temp()

    def node_at_rect(self, pos: QPointF):
        """Oberstes Element, dessen Rechteck den Punkt enthält (auch Container-Inneres)."""
        best = None
        for it in self.node_items.values():
            r = it.scene_rect().adjusted(-3, -3, 3, 3)
            if r.contains(pos) and (best is None or it.zValue() > best.zValue()):
                best = it
        return best

    def element_at(self, pos: QPointF, nodes_only=False):
        for it in self.items(pos, Qt.IntersectsItemShape, Qt.DescendingOrder, QTransform()):
            if isinstance(it, NodeItem):
                return it
            if isinstance(it, EdgeItem) and not nodes_only:
                return it
        return None

    # --------------------------------------------------------------- Maus
    def mousePressEvent(self, ev: QGraphicsSceneMouseEvent):
        pos = ev.scenePos()
        if ev.button() == Qt.RightButton:
            it = self.element_at(pos)
            if it is not None and not it.isSelected():
                self.clearSelection()
                it.setSelected(True)
            ev.accept()
            return
        if ev.button() != Qt.LeftButton:
            super().mousePressEvent(ev)
            return
        did = self.diagram.id
        if self.mode == "node" and self.tool_kind:
            k = catalog.NODE_KINDS[self.tool_kind]
            x = self.c.snap_value(pos.x() - k.w / 2 if not k.resizable else pos.x())
            y = self.c.snap_value(pos.y() - k.h / 2 if not k.resizable else pos.y())
            nid = self.c.create_node(did, self.tool_kind, x, y)
            self.select_ids([nid])
            if not (ev.modifiers() & Qt.ShiftModifier):
                self.set_tool("select")
                self.toolFinished.emit()
            ev.accept()
            return
        if self.mode == "edge" and self.tool_kind:
            it = self.node_at_rect(pos)
            if it is not None:
                self._drag = {"type": "edge", "source": it.node.id, "start": pos}
                self._temp_line = QGraphicsLineItem(QLineF(pos, pos))
                self._temp_line.setPen(QPen(style.SELECT, 1.5, Qt.DashLine))
                self._temp_line.setZValue(2e6)
                self.addItem(self._temp_line)
            else:
                self.statusMessage.emit("Bitte auf ein Element klicken und zum Ziel ziehen.")
            ev.accept()
            return
        it = self.element_at(pos)
        self.clicked_message = None
        if isinstance(it, EdgeItem):
            mid = it.message_at(pos)
            if mid:
                self.clicked_message = (it.edge.id, mid)
                self.messageClicked.emit(it.edge.id, mid)
        ctrl = bool(ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier))
        if isinstance(it, NodeItem):
            if it.handle_hit(pos) and not ctrl:
                self.clearSelection()
                it.setSelected(True)
                n = it.node
                self._drag = {"type": "resize", "id": n.id, "start": pos,
                              "orig": (n.w, n.h), "before": self.c.snapshot(self.diagram)}
                ev.accept()
                return
            if ctrl:
                it.setSelected(not it.isSelected())
            elif not it.isSelected():
                self.clearSelection()
                it.setSelected(True)
            sel = self.selected_node_ids()
            if it.node.id in sel:
                move_ids = self.c.expand_ids(self.diagram, sel)
                self._drag = {"type": "move", "start": pos, "primary": it.node.id,
                              "ids": move_ids, "roots": sel,
                              "orig": {i: (self.diagram.nodes[i].x, self.diagram.nodes[i].y)
                                       for i in move_ids},
                              "msg_orig": self._messages_between(move_ids),
                              "before": self.c.snapshot(self.diagram), "moved": False}
            ev.accept()
            return
        if isinstance(it, EdgeItem):
            if ctrl:
                it.setSelected(not it.isSelected())
            elif not it.isSelected():
                self.clearSelection()
                it.setSelected(True)
            if it.kind.message:
                s = self.node_items.get(it.edge.source)
                y0 = it.message_y(s) if s else pos.y()
                self._drag = {"type": "message", "id": it.edge.id, "start": pos, "y0": y0,
                              "before": self.c.snapshot(self.diagram), "moved": False}
            ev.accept()
            return
        super().mousePressEvent(ev)  # leere Fläche → Gummiband-Auswahl der Ansicht

    def _messages_between(self, ids):
        s = set(ids)
        return {e.id: float(e.props["y"]) for e in self.diagram.edges.values()
                if catalog.EDGE_KINDS[e.kind].message and e.source in s and e.target in s
                and isinstance(e.props.get("y"), (int, float))}

    def mouseMoveEvent(self, ev: QGraphicsSceneMouseEvent):
        dr = self._drag
        if dr is None:
            super().mouseMoveEvent(ev)
            return
        pos = ev.scenePos()
        d = self.diagram
        if dr["type"] == "edge" and self._temp_line is not None:
            self._temp_line.setLine(QLineF(dr["start"], pos))
        elif dr["type"] == "move":
            dx, dy = pos.x() - dr["start"].x(), pos.y() - dr["start"].y()
            px, py = dr["orig"][dr["primary"]]
            if self.c.snap:
                dx = self.c.snap_value(px + dx) - px
                dy = self.c.snap_value(py + dy) - py
            if abs(dx) + abs(dy) > 0:
                dr["moved"] = True
            for i in dr["ids"]:
                ox, oy = dr["orig"][i]
                d.nodes[i].x, d.nodes[i].y = ox + dx, oy + dy
                self.node_items[i].sync()
            for eid, y in dr["msg_orig"].items():
                d.edges[eid].props["y"] = y + dy
            self.refresh_edges(dr["ids"], extra=set(dr["msg_orig"]))
        elif dr["type"] == "resize":
            n = d.nodes[dr["id"]]
            k = catalog.NODE_KINDS[n.kind]
            w = dr["orig"][0] + pos.x() - dr["start"].x()
            h = dr["orig"][1] + pos.y() - dr["start"].y()
            if self.c.snap:
                w = self.c.snap_value(n.x + w) - n.x
                h = self.c.snap_value(n.y + h) - n.y
            n.w, n.h = max(k.min_w, w), max(k.min_h, h)
            self.node_items[n.id].sync()
            self.refresh_edges([n.id])
        elif dr["type"] == "message":
            e = d.edges[dr["id"]]
            e.props["y"] = round(dr["y0"] + pos.y() - dr["start"].y(), 1)
            dr["moved"] = True
            self.edge_items[e.id].sync()
        ev.accept()

    def mouseReleaseEvent(self, ev: QGraphicsSceneMouseEvent):
        dr = self._drag
        self._drag = None
        if dr is None:
            super().mouseReleaseEvent(ev)
            return
        did = self.diagram.id
        pos = ev.scenePos()
        if dr["type"] == "edge":
            self._cancel_temp()
            if self.tool_kind in catalog.EDGE_TO_EDGE:
                self._finish_edge_to_edge(dr, pos, ev)
                ev.accept()
                return
            target = self.node_at_rect(pos)
            if self.tool_kind in tm.SELF_EDGES:   # Zeitschranken: immer auf der Startlinie
                target = self.node_items.get(dr["source"])
            if target is None:
                self.statusMessage.emit("Verbindung abgebrochen: kein Zielelement.")
            else:
                kind = self.tool_kind
                err = self.c.can_connect(did, kind, dr["source"], target.node.id)
                if err:
                    self.statusMessage.emit(err)
                else:
                    props = {}
                    if catalog.EDGE_KINDS[kind].message:
                        props["y"] = round(dr["start"].y(), 1)
                    if kind in tm.EDGES:
                        props = self.c.timing_edge_props(did, kind, dr["source"],
                                                         target.node.id, dr["start"].x(),
                                                         pos.x())
                    eid = self.c.create_edge(did, kind, dr["source"], target.node.id,
                                             props=props)
                    self.select_ids([eid])
                if not (ev.modifiers() & Qt.ShiftModifier):
                    self.set_tool("select")
                    self.toolFinished.emit()
        elif dr["type"] == "move":
            if dr["moved"]:
                self.c.commit_live(did, "Verschieben", dr["before"], dr["roots"])
        elif dr["type"] == "resize":
            self.c.commit_live(did, "Größe ändern", dr["before"], [dr["id"]])
        elif dr["type"] == "message":
            if dr["moved"]:
                self.c.commit_live(did, "Nachricht verschieben", dr["before"])
        ev.accept()

    def _finish_edge_to_edge(self, dr, pos, ev):
        target = None
        for it in self.items(pos, Qt.IntersectsItemShape, Qt.DescendingOrder, QTransform()):
            if isinstance(it, EdgeItem):
                target = it
                break
        did = self.diagram.id
        if target is None:
            self.statusMessage.emit("Bitte auf eine Assoziationslinie ziehen.")
        else:
            err = self.c.can_connect(did, self.tool_kind, dr["source"], target.edge.id)
            if err:
                self.statusMessage.emit(err)
            else:
                eid = self.c.create_edge(did, self.tool_kind, dr["source"], target.edge.id)
                self.select_ids([eid])
        if not (ev.modifiers() & Qt.ShiftModifier):
            self.set_tool("select")
            self.toolFinished.emit()

    def _cancel_temp(self):
        if self._temp_line is not None:
            self.removeItem(self._temp_line)
            self._temp_line = None

    def mouseDoubleClickEvent(self, ev):
        it = self.element_at(ev.scenePos())
        if isinstance(it, NodeItem):
            self.editRequested.emit(it.node.id)
        elif isinstance(it, EdgeItem):
            self.editRequested.emit(it.edge.id)
        ev.accept()

    def contextMenuEvent(self, ev):
        self.contextMenuRequested.emit(ev.screenPos())
        ev.accept()

    def keyPressEvent(self, ev):
        step = 1 if ev.modifiers() & Qt.ShiftModifier else (self.c.grid_size or 10)
        delta = {Qt.Key_Left: (-step, 0), Qt.Key_Right: (step, 0), Qt.Key_Up: (0, -step),
                 Qt.Key_Down: (0, step)}.get(ev.key())
        if delta and self.selected_node_ids():
            self.c.move_by(self.diagram.id, self.selected_node_ids(), *delta)
            ev.accept()
            return
        if ev.key() == Qt.Key_Escape:
            self._drag = None
            self._cancel_temp()
            self.set_tool("select")
            self.toolFinished.emit()
            self.clearSelection()
            ev.accept()
            return
        super().keyPressEvent(ev)

    # ------------------------------------------------------------- Export
    def set_export_mode(self, on: bool):
        for it in list(self.node_items.values()) + list(self.edge_items.values()):
            it.export_mode = on
            it.update()

    def content_rect(self) -> QRectF:
        r = QRectF()
        for it in list(self.node_items.values()) + list(self.edge_items.values()):
            r = r.united(it.sceneBoundingRect())
        return r
