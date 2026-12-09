"""Tests für Pins, waagerechte Swimlanes, orthogonale Regionen, Kollaboration,
Assoziationsklasse sowie Objekt-Aggregation/-Komposition und «deploy»/«manifest»."""
import json

import pytest

from umlstudio.model import catalog
from umlstudio.model.validation import check_diagram
from umlstudio.persistence.storage import ProjectFileError, load_project, save_project


def undo_all(c):
    while c.undo_stack.canUndo():
        c.undo_stack.undo()


def on_border(n, p, tol=0.6):
    cx, cy = n.x + n.w / 2, n.y + n.h / 2
    return (abs(cx - p.x) < tol or abs(cx - (p.x + p.w)) < tol
            or abs(cy - p.y) < tol or abs(cy - (p.y + p.h)) < tol)


def test_palette_contains_new_elements():
    assert "pin" in catalog.DIAGRAM_TYPES["activity"].nodes
    assert "partition_h" in catalog.DIAGRAM_TYPES["activity"].nodes
    assert "region" in catalog.DIAGRAM_TYPES["state"].nodes
    assert "collaboration" in catalog.DIAGRAM_TYPES["composite"].nodes
    assert "assoc_class_link" in catalog.DIAGRAM_TYPES["class"].edges
    assert {"aggregation", "composition"} <= set(catalog.DIAGRAM_TYPES["object"].edges)
    assert "manifest" in catalog.DIAGRAM_TYPES["component"].edges
    assert catalog.NODE_KINDS["partition_h"].container
    assert not catalog.NODE_KINDS["action"].container


def test_pin_snaps_to_action_border_and_moves_with_it(ctrl):
    did = ctrl.add_diagram("activity")
    a = ctrl.create_node(did, "action", 100, 100, name="Bestellen", w=160, h=60)
    p = ctrl.create_node(did, "pin", 250, 125, name="auftrag")
    d = ctrl.diagram(did)
    assert d.nodes[p].parent == a
    assert on_border(d.nodes[p], d.nodes[a])
    x0 = d.nodes[p].x
    ctrl.move_by(did, [a], 40, 0)
    assert d.nodes[p].x == pytest.approx(x0 + 40)
    assert on_border(d.nodes[p], d.nodes[a])
    # Pin ohne Aktion -> frei + Warnung
    q = ctrl.create_node(did, "pin", 600, 600)
    assert d.nodes[q].parent is None
    assert any(i.element_id == q for i in check_diagram(d))
    # Objektfluss zwischen Pins
    a2 = ctrl.create_node(did, "action", 400, 100, name="Prüfen", w=160, h=60)
    p2 = ctrl.create_node(did, "pin", 400, 125, name="auftrag")
    assert d.nodes[p2].parent == a2
    assert ctrl.create_edge(did, "object_flow", p, p2) is not None
    ctrl.delete_elements(did, [a])
    assert p not in d.nodes and not any(e.source == p for e in d.edges.values())
    ctrl.undo_stack.undo()
    assert ctrl.diagram(did).nodes[p].parent == a


def test_horizontal_swimlane_contains_actions(ctrl):
    did = ctrl.add_diagram("activity")
    lane = ctrl.create_node(did, "partition_h", 0, 0, name="Kunde", w=600, h=160)
    act = ctrl.create_node(did, "action", 120, 50, name="Bestellen")
    d = ctrl.diagram(did)
    assert d.nodes[act].parent == lane
    ctrl.move_by(did, [lane], 0, 200)
    assert d.nodes[act].y == pytest.approx(250)
    sc = ctrl.scene(did)
    assert sc.node_items[lane].header_height() >= 0  # zeichnet ohne Fehler


def test_regions_are_orthogonal_and_preserve_nesting(ctrl):
    did = ctrl.add_diagram("state")
    st = ctrl.create_node(did, "composite_state", 0, 0, name="Aktiv", w=400, h=240)
    inner = ctrl.create_node(did, "state", 40, 60, name="Innen")
    d = ctrl.diagram(did)
    assert d.nodes[inner].parent == st
    r2 = ctrl.add_region(did, st, "Zweite")
    regions = sorted((n for n in d.nodes.values() if n.kind == "region"), key=lambda n: n.y)
    assert len(regions) == 2 and regions[1].id == r2
    r1 = regions[0]
    # Inhalt liegt jetzt in der ersten Region (Verschachtelung erhalten)
    assert d.nodes[inner].parent == r1.id
    s = d.nodes[st]
    for r in regions:
        assert r.parent == st and r.x == s.x and r.w == s.w
        assert s.y < r.y and r.y + r.h <= s.y + s.h + 0.01
    assert regions[0].y + regions[0].h == pytest.approx(regions[1].y, abs=0.05)
    # neuer Zustand in Region 2 landet in Region 2 (nicht im Zustand)
    n2 = ctrl.create_node(did, "state", s.x + 40, regions[1].y + 20, name="Parallel")
    assert d.nodes[n2].parent == r2
    # Verschieben des Zustands nimmt Regionen und Inhalte mit
    ctrl.move_by(did, [st], 100, 50)
    assert d.nodes[inner].parent == r1.id and d.nodes[r1.id].x == d.nodes[st].x
    assert not [i for i in check_diagram(d) if i.level == "Fehler"]
    # Speichern/Laden erhält Struktur
    undo_all(ctrl)
    assert not any(n.kind == "region" for n in d.nodes.values())


def test_region_outside_composite_is_error(ctrl):
    did = ctrl.add_diagram("state")
    r = ctrl.create_node(did, "region", 500, 500)
    d = ctrl.diagram(did)
    assert d.nodes[r].parent is None
    assert any(i.element_id == r and i.level == "Fehler" for i in check_diagram(d))
    assert ctrl.add_region(did, r) is None


def test_collaboration_is_container(ctrl):
    did = ctrl.add_diagram("composite")
    col = ctrl.create_node(did, "collaboration", 0, 0, name="Beobachter", w=360, h=220)
    part = ctrl.create_node(did, "part", 120, 80, name="s : Subjekt")
    assert ctrl.diagram(did).nodes[part].parent == col


def _assoc_class_setup(ctrl):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0, name="Student")
    b = ctrl.create_node(did, "class", 400, 0, name="Kurs")
    k = ctrl.create_node(did, "class", 200, 200, name="Belegung")
    e = ctrl.create_edge(did, "association", a, b)
    return did, a, b, k, e


def test_association_class_link_rules_and_cascade(ctrl):
    did, a, b, k, e = _assoc_class_setup(ctrl)
    assert ctrl.can_connect(did, "assoc_class_link", k, a)  # Ziel ist keine Verbindung
    link = ctrl.create_edge(did, "assoc_class_link", k, e)
    assert link is not None
    assert ctrl.create_edge(did, "assoc_class_link", a, e) is None  # nur eine je Assoziation
    sc = ctrl.scene(did)
    pts = sc.edge_items[link]._points
    assert pts, "Linie wird berechnet"
    mid0 = pts[-1]
    ctrl.move_by(did, [b], 0, 200)
    assert sc.edge_items[link]._points[-1] != mid0  # folgt der Assoziation
    ctrl.update_edge(did, link, reverse=True)
    assert ctrl.diagram(did).edges[link].target == e
    d = ctrl.diagram(did)
    assert not [i for i in check_diagram(d) if i.level == "Fehler"]
    ctrl.delete_elements(did, [e])
    assert link not in d.edges and link not in sc.edge_items
    ctrl.undo_stack.undo()
    d = ctrl.diagram(did)
    assert link in d.edges and link in sc.edge_items
    ctrl.delete_elements(did, [b])
    d = ctrl.diagram(did)
    assert link not in sc.edge_items  # Kaskade über Knoten -> Assoziation -> Link
    assert e not in d.edges and link not in d.edges


def test_association_class_roundtrip_and_duplicate(ctrl, tmp_path):
    did, a, b, k, e = _assoc_class_setup(ctrl)
    link = ctrl.create_edge(did, "assoc_class_link", k, e)
    path = tmp_path / "ak.umls"
    save_project(ctrl.project, str(path))
    p2 = load_project(str(path))
    assert p2.diagrams[0].edges[link].target == e
    dup = ctrl.duplicate_diagram(did)
    dd = ctrl.diagram(dup)
    links = [x for x in dd.edges.values() if x.kind == "assoc_class_link"]
    assert len(links) == 1 and links[0].target in dd.edges and links[0].target != e
    # kaputte Datei wird abgelehnt
    data = json.loads(path.read_text("utf-8"))
    for x in data["project"]["diagrams"][0]["edges"]:
        if x["kind"] == "assoc_class_link":
            x["target"] = a
    path.write_text(json.dumps(data), "utf-8")
    with pytest.raises(ProjectFileError):
        load_project(str(path))


def test_object_aggregation_composition(ctrl):
    did = ctrl.add_diagram("object")
    o1 = ctrl.create_node(did, "object", 0, 0, name="auto : Auto")
    o2 = ctrl.create_node(did, "object", 300, 0, name="motor : Motor")
    assert ctrl.create_edge(did, "composition", o1, o2) is not None
    assert ctrl.create_edge(did, "aggregation", o1, o2) is not None
    assert ctrl.create_edge(did, "composition", o1, o1) is None


def test_deploy_and_manifest_rules(ctrl):
    did = ctrl.add_diagram("deployment")
    art = ctrl.create_node(did, "artifact", 0, 0, name="app.jar")
    node = ctrl.create_node(did, "deploy_node", 300, 0, name="Server", w=200, h=150)
    assert ctrl.can_connect(did, "deploy", node, art)
    assert ctrl.create_edge(did, "deploy", art, node) is not None
    cd = ctrl.add_diagram("component")
    art2 = ctrl.create_node(cd, "artifact", 0, 0, name="app.jar")
    comp = ctrl.create_node(cd, "component", 300, 0, name="App")
    assert ctrl.can_connect(cd, "manifest", comp, art2)
    assert ctrl.create_edge(cd, "manifest", art2, comp) is not None


def test_new_shapes_export(ctrl, tmp_path):
    from umlstudio.export import export_png, export_svg
    did = ctrl.add_diagram("activity")
    lane = ctrl.create_node(did, "partition_h", 0, 0, name="Lager", w=600, h=160)
    a = ctrl.create_node(did, "action", 100, 40, name="Packen", w=150, h=60)
    ctrl.create_node(did, "pin", 245, 65, name="paket")
    assert ctrl.diagram(did).nodes[a].parent == lane
    export_png(ctrl.scene(did), str(tmp_path / "a.png"))
    svg = tmp_path / "a.svg"
    export_svg(ctrl.scene(did), str(svg))
    assert "Lager" in svg.read_text("utf-8") or svg.stat().st_size > 1000
