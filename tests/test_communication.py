"""Kommunikationsdiagramm: Objekte, Links, mehrere Nachrichten je Link."""
import json

import pytest
from PySide6.QtCore import QPointF

from umlstudio.model import catalog
from umlstudio.model.validation import check_diagram
from umlstudio.persistence.storage import ProjectFileError, load_project, save_project


def setup(ctrl, x2=500, y2=0):
    did = ctrl.add_diagram("communication")
    a = ctrl.create_node(did, "comm_object", 0, 0, name="", props={"classifier": "Steuerung"})
    b = ctrl.create_node(did, "comm_object", x2, y2, name="db",
                         props={"classifier": "Datenbank"})
    link = ctrl.create_edge(did, "comm_link", a, b)
    return did, a, b, link


def msgs(ctrl, did, link):
    return catalog.link_messages(ctrl.diagram(did).edges[link])


def test_type_registered_and_old_types_unchanged():
    t = catalog.DIAGRAM_TYPES["communication"]
    assert t.label == "Kommunikationsdiagramm"
    assert "comm_object" in t.nodes and "comm_link" in t.edges and "note" in t.nodes
    assert catalog.EDGE_KINDS["comm_link"].end == "none"
    assert catalog.EDGE_KINDS["comm_link"].line == "solid"


@pytest.mark.parametrize("m,expected", [
    ({"number": "1", "operation": "aktivieren"}, "1: aktivieren()"),
    ({"number": "1.2.1", "result": "status", "operation": "pruefeValiditaet",
      "arguments": "daten"}, "1.2.1: status := pruefeValiditaet(daten)"),
    ({"number": "2", "iteration": True, "condition": "i := 1..N",
      "operation": "aktualisiereDaten"}, "2* [i := 1..N]: aktualisiereDaten()"),
    ({"number": "3", "iteration": True, "operation": "druckeElement"}, "3*: druckeElement()"),
    ({"number": "2", "condition": "[kontostand >= preis]", "operation": "bucheBetrag"},
     "2 [kontostand >= preis]: bucheBetrag()"),
    ({"number": "1a", "operation": "berechneX()"}, "1a: berechneX()"),
    ({"operation": "ohneNummer"}, "ohneNummer()"),
    ({"number": "9", "text": "frei: beliebiger Text", "operation": "x"},
     "frei: beliebiger Text"),
])
def test_message_label(m, expected):
    assert catalog.message_label(m) == expected


def test_link_rules(ctrl):
    did, a, b, link = setup(ctrl)
    assert link is not None
    note = ctrl.create_node(did, "note", 0, 300)
    assert ctrl.can_connect(did, "comm_link", a, note)
    assert ctrl.create_edge(did, "comm_link", a, a) is not None   # Selbstaufruf erlaubt
    assert ctrl.create_edge(did, "note_link", note, a) is not None


def test_add_edit_reorder_remove_with_undo(ctrl):
    did, a, b, link = setup(ctrl)
    m1 = ctrl.add_message(did, link, operation="aktivieren")
    m2 = ctrl.add_message(did, link, operation="antworten", direction="backward", kind="async")
    ms = msgs(ctrl, did, link)
    assert [m["id"] for m in ms] == [m1, m2]
    assert ms[0]["number"] == "1" and ms[1]["number"] == "2"   # nur Vorschlag
    assert ms[1]["direction"] == "backward" and ms[1]["kind"] == "async"
    assert ctrl.update_message(did, link, m1, number="1.2.1", result="status",
                               iteration=True, condition="i := 1..N")
    assert catalog.message_label(msgs(ctrl, did, link)[0]) == \
        "1.2.1* [i := 1..N]: status := aktivieren()"
    ctrl.update_message(did, link, m1, iteration=False, condition="")
    assert "iteration" not in msgs(ctrl, did, link)[0]
    assert ctrl.move_message(did, link, m2, -1)
    assert [m["id"] for m in msgs(ctrl, did, link)] == [m2, m1]
    assert ctrl.remove_message(did, link, m2)
    assert [m["id"] for m in msgs(ctrl, did, link)] == [m1]
    # jeder Schritt einzeln rückgängig
    for expect in ([m2, m1], [m1, m2], None, None, [m1]):
        ctrl.undo_stack.undo()
        if expect:
            assert [m["id"] for m in msgs(ctrl, did, link)] == expect
    ctrl.undo_stack.undo()
    assert msgs(ctrl, did, link) == []
    for _ in range(6):
        ctrl.undo_stack.redo()
    assert [m["id"] for m in msgs(ctrl, did, link)] == [m1]


def test_reverse_keeps_sender(ctrl):
    did, a, b, link = setup(ctrl)
    ctrl.add_message(did, link, operation="x")
    ctrl.update_edge(did, link, reverse=True)
    e = ctrl.diagram(did).edges[link]
    assert (e.source, e.target) == (b, a)
    assert msgs(ctrl, did, link)[0]["direction"] == "backward"
    ctrl.update_edge(did, link, kind="note_link")    # Art nicht wechselbar
    assert ctrl.diagram(did).edges[link].kind == "comm_link"


def test_delete_cascade_and_undo(ctrl):
    did, a, b, link = setup(ctrl)
    mid = ctrl.add_message(did, link, operation="x")
    ctrl.delete_elements(did, [b])
    d = ctrl.diagram(did)
    assert link not in d.edges and link not in ctrl.scene(did).edge_items
    ctrl.undo_stack.undo()
    assert msgs(ctrl, did, link)[0]["id"] == mid
    ctrl.delete_elements(did, [link])
    assert link not in ctrl.diagram(did).edges
    ctrl.undo_stack.undo()
    assert msgs(ctrl, did, link)[0]["id"] == mid


def test_copy_paste_and_duplicate_renew_ids(ctrl):
    did, a, b, link = setup(ctrl)
    mid = ctrl.add_message(did, link, operation="x")
    ctrl.copy_elements(did, [a, b])
    new = ctrl.paste(did)
    d = ctrl.diagram(did)
    pasted = [e for e in d.edges.values() if e.source in new]
    assert len(pasted) == 1
    pm = catalog.link_messages(pasted[0])
    assert len(pm) == 1 and pm[0]["id"] != mid and pm[0]["operation"] == "x"
    dup = ctrl.duplicate_diagram(did)
    all_ids = [m["id"] for e in ctrl.diagram(dup).edges.values()
               for m in catalog.link_messages(e)]
    assert mid not in all_ids and len(all_ids) == 2


def test_save_load_roundtrip_keeps_ids(ctrl, tmp_path):
    did, a, b, link = setup(ctrl)
    ids = [ctrl.add_message(did, link, number="1", operation="a"),
           ctrl.add_message(did, link, number="1.1", operation="b", direction="backward",
                            kind="async", iteration=True, condition="i < 3")]
    p = tmp_path / "k.umls"
    save_project(ctrl.project, str(p))
    proj = load_project(str(p))
    d2 = [d for d in proj.diagrams if d.id == did][0]
    assert d2.edges[link].props == ctrl.diagram(did).edges[link].props
    assert [m["id"] for m in catalog.link_messages(d2.edges[link])] == ids
    assert d2.nodes[b].props["classifier"] == "Datenbank"


@pytest.mark.parametrize("mutate,fragment", [
    (lambda m: m.update(direction="seitwaerts"), "Richtung"),
    (lambda m: m.update(kind="blitz"), "Aufrufart"),
    (lambda m: m.pop("id"), "ID fehlt"),
    (lambda m: m.update(number=5), "kein Text"),
    (lambda m: m.update(iteration="ja"), "wahr/falsch"),
])
def test_malformed_messages_rejected(ctrl, tmp_path, mutate, fragment):
    did, a, b, link = setup(ctrl)
    ctrl.add_message(did, link, operation="a")
    p = tmp_path / "k.umls"
    save_project(ctrl.project, str(p))
    data = json.loads(p.read_text("utf-8"))
    for d in data["project"]["diagrams"]:
        for e in d["edges"]:
            if e["kind"] == "comm_link":
                mutate(e["props"]["messages"][0])
    p.write_text(json.dumps(data), "utf-8")
    with pytest.raises(ProjectFileError) as ex:
        load_project(str(p))
    assert fragment in str(ex.value)


def test_duplicate_message_id_and_bad_list_rejected(ctrl, tmp_path):
    did, a, b, link = setup(ctrl)
    mid = ctrl.add_message(did, link, operation="a")
    p = tmp_path / "k.umls"
    save_project(ctrl.project, str(p))
    data = json.loads(p.read_text("utf-8"))
    e = [e for d in data["project"]["diagrams"] for e in d["edges"]
         if e["kind"] == "comm_link"][0]
    e["props"]["messages"].append({"id": mid, "operation": "b"})
    p.write_text(json.dumps(data), "utf-8")
    with pytest.raises(ProjectFileError):
        load_project(str(p))
    e["props"]["messages"] = "kaputt"
    p.write_text(json.dumps(data), "utf-8")
    with pytest.raises(ProjectFileError):
        load_project(str(p))


def test_validation_rules(ctrl):
    did, a, b, link = setup(ctrl)
    m = ctrl.add_message(did, link, number="1", operation="a")
    ctrl.add_message(did, link, number="1", operation="b")
    issues = check_diagram(ctrl.diagram(did))
    assert any("Sequenznummer 1" in i.message for i in issues)
    ctrl.update_message(did, link, m, operation="", number="")
    assert any("ohne Beschriftung" in i.message for i in check_diagram(ctrl.diagram(did)))


def _arrow_dir(item, mid):
    m = [x for x in item.messages() if x["id"] == mid][0]
    return m["b"] - m["a"], m


@pytest.mark.parametrize("x2,y2", [(500, 0), (0, 400), (400, 400), (-400, 300)])
def test_layout_parallel_and_sided(ctrl, x2, y2):
    did, a, b, link = setup(ctrl, x2, y2)
    f = ctrl.add_message(did, link, operation="hin")
    f2 = ctrl.add_message(did, link, operation="hinZwei")
    r = ctrl.add_message(did, link, operation="zurueck", direction="backward", kind="async")
    it = ctrl.scene(did).edge_items[link]
    p0, p1 = it._points[0], it._points[-1]
    link_dir = p1 - p0
    ln = (link_dir.x() ** 2 + link_dir.y() ** 2) ** 0.5
    u = QPointF(link_dir.x() / ln, link_dir.y() / ln)
    nrm = QPointF(-u.y(), u.x())

    def side(pt):
        return (pt.x() - p0.x()) * nrm.x() + (pt.y() - p0.y()) * nrm.y()
    sides = {}
    for mid, sign in ((f, 1), (f2, 1), (r, -1)):
        v, m = _arrow_dir(it, mid)
        vl = (v.x() ** 2 + v.y() ** 2) ** 0.5
        dot = (v.x() * u.x() + v.y() * u.y()) / vl
        assert dot == pytest.approx(sign, abs=1e-6), "parallel zur Linie, richtige Richtung"
        rect = m["row"]
        corners = [rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()]
        ss = {side(c) > 0 for c in corners}
        assert len(ss) == 1, "Zeile liegt vollständig auf einer Seite der Linie"
        sides[mid] = ss.pop()
    assert sides[f] == sides[f2] != sides[r]
    rows = [m["row"] for m in it.messages()]
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            assert not rows[i].adjusted(1, 1, -1, -1).intersects(rows[j].adjusted(1, 1, -1, -1))
    # Nachricht folgt beim Verschieben
    before = it.messages()[0]["a"]
    ctrl.move_by(did, [b], 0, 150)
    assert it.messages()[0]["a"] != before
    assert it.boundingRect().contains(it.messages()[0]["row"])


def test_exports_with_messages(ctrl, tmp_path):
    from umlstudio.export import export_pdf, export_png, export_svg
    did, a, b, link = setup(ctrl)
    ctrl.add_message(did, link, number="1", operation="aktivieren")
    sc = ctrl.scene(did)
    export_png(sc, str(tmp_path / "k.png"))
    export_svg(sc, str(tmp_path / "k.svg"))
    export_pdf(sc, str(tmp_path / "k.pdf"))
    assert (tmp_path / "k.png").read_bytes()[:4] == b"\x89PNG"
    assert "aktivieren" in (tmp_path / "k.svg").read_text("utf-8")
    assert (tmp_path / "k.pdf").read_bytes()[:4] == b"%PDF"


def test_example_file(ctrl):
    import os
    from tests.conftest import EXAMPLES
    p = load_project(os.path.join(EXAMPLES, "11_communication.umls"))
    d = p.diagrams[0]
    assert d.type == "communication"
    all_msgs = [m for e in d.edges.values() for m in catalog.link_messages(e)]
    labels = {catalog.message_label(m) for m in all_msgs}
    assert "1.1: status := pruefeValiditaet(daten)" in labels
    assert "1.2* [i := 1..N]: aktualisiereDaten()" in labels
    assert "2 [kontostand >= preis]: bucheBetrag(preis)" in labels
    assert {m.get("direction") for m in all_msgs} == {"forward", "backward"}
    assert {m.get("kind") for m in all_msgs} == {"sync", "async"}
    assert any(n.props.get("multi") for n in d.nodes.values())
    assert not [i for i in check_diagram(d) if i.level == "Fehler"]
