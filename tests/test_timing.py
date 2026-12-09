"""Timingdiagramm: Zeitachse, Lebenslinien, Wechsel, Nachrichten und Zeitschranken."""
import json
import math
import os

import pytest

from tests.conftest import EXAMPLES
from umlstudio.model import catalog
from umlstudio.model import timing as tm
from umlstudio.model.validation import check_diagram
from umlstudio.persistence.storage import ProjectFileError, load_project, save_project


def setup(ctrl):
    did = ctrl.add_diagram("timing")
    fr = ctrl.create_node(did, "timing_frame", 0, 0, name="Ablauf", w=800, h=200,
                          props={"t_start": 0, "t_end": 300, "tick": 50, "unit": "ms"})
    a = ctrl.create_node(did, "timing_state_lane", 0, 30, name="tuer",
                         props={"states": "OFFEN\nZU"})
    b = ctrl.create_node(did, "timing_state_lane", 0, 120, name="mag",
                         props={"states": "AN\nAUS"})
    return did, fr, a, b


def errors(d, level="Fehler"):
    return [i for i in check_diagram(d) if i.level == level]


def test_type_registered():
    t = catalog.DIAGRAM_TYPES["timing"]
    assert t.label == "Timingdiagramm"
    assert list(catalog.DIAGRAM_TYPES)[10:12] == ["communication", "timing"]
    for k in ("timing_frame", "timing_state_lane", "timing_value_lane", "note"):
        assert k in t.nodes
    for k in ("timing_msg", "timing_duration", "timing_time", "note_link"):
        assert k in t.edges


def test_lanes_stack_in_frame_and_share_axis(ctrl):
    did, fr, a, b = setup(ctrl)
    d = ctrl.diagram(did)
    A, B, F = d.nodes[a], d.nodes[b], d.nodes[fr]
    assert A.parent == fr and B.parent == fr
    assert A.x == B.x == F.x and A.w == B.w == F.w
    assert A.y == F.y + tm.FRAME_HEADER and B.y == pytest.approx(A.y + A.h)
    assert F.h >= B.y + B.h - F.y + tm.AXIS_HEIGHT - 0.01
    # Standardverlauf beginnt am Achsanfang mit dem letzten Zustand
    assert [(c["t"], c["value"]) for c in tm.changes(A)] == [(0.0, "ZU")]
    # gemeinsame Skala: gleicher Zeitpunkt → gleiche x-Position
    assert tm.t_to_x(F, 150) == pytest.approx((tm.plot_range(F)[0] + tm.plot_range(F)[1]) / 2)
    ctrl.update_node(did, fr, geometry=(0, 0, 1000, F.h))
    d = ctrl.diagram(did)
    assert d.nodes[a].w == 1000 and d.nodes[b].w == 1000
    # Reihenfolge per Verschieben tauschen
    ctrl.move_by(did, [b], 0, -100)
    d = ctrl.diagram(did)
    assert d.nodes[b].y < d.nodes[a].y and d.nodes[b].parent == fr


def test_axis_mapping_and_guards():
    from umlstudio.model.elements import Node
    f = Node("f", "timing_frame", 0, 0, 700, 200, props={"t_start": 10, "t_end": 10})
    ax = tm.axis(f)
    assert ax["t_end"] > ax["t_start"]          # ungültig → gültig gemacht
    f.props.update(t_end=110, tick=0)
    assert tm.axis(f)["tick"] > 0
    f.props.update(tick=1e-9)
    assert len(tm.ticks(f)) <= tm.MAX_TICKS + 1
    f.props.update(tick=10, label_width=100)
    left, right = tm.plot_range(f)
    assert tm.t_to_x(f, 10) == left and tm.t_to_x(f, 110) == right
    assert tm.x_to_t(f, (left + right) / 2) == pytest.approx(60)
    assert tm.x_to_t(f, -5000) == 10                 # auf Achse begrenzt
    f.props["markers"] = "t1 = 20\nkaputt\nt2=3,5"
    assert tm.markers(f) == [("t1", 20.0), ("t2", 3.5)]
    assert tm.bad_marker_lines(f) == ["kaputt"]


def test_set_changes_sorting_validation_undo(ctrl):
    did, fr, a, b = setup(ctrl)
    assert ctrl.set_lane_changes(did, a, [{"t": "150", "value": "OFFEN", "event": "oeffnen"},
                                          {"t": 0, "value": "ZU"}]) is None
    ch = ctrl.diagram(did).nodes[a].props["changes"]
    assert [c["t"] for c in ch] == [0.0, 150.0]       # sortiert
    assert ch[1]["event"] == "oeffnen" and all(c["id"] for c in ch)
    before = json.dumps(ch)
    for bad in ([{"t": "abc", "value": "ZU"}], [{"t": float("nan"), "value": "ZU"}],
                [{"t": float("inf"), "value": "ZU"}], [{"t": 5, "value": "HALB"}]):
        err = ctrl.set_lane_changes(did, a, bad)
        assert err, bad
        assert json.dumps(ctrl.diagram(did).nodes[a].props["changes"]) == before
    assert "HALB" in ctrl.set_lane_changes(did, a, [{"t": 5, "value": "HALB"}])
    ctrl.undo_stack.undo()
    assert [c["t"] for c in tm.changes(ctrl.diagram(did).nodes[a])] == [0.0]
    ctrl.undo_stack.redo()
    assert [c["t"] for c in tm.changes(ctrl.diagram(did).nodes[a])] == [0.0, 150.0]
    assert tm.value_at(ctrl.diagram(did).nodes[a], 149) == "ZU"
    assert tm.value_at(ctrl.diagram(did).nodes[a], 150) == "OFFEN"


def test_semantic_checks(ctrl):
    did, fr, a, b = setup(ctrl)
    d = ctrl.diagram(did)
    assert not errors(d)
    # doppelte Zeit, unbekannter Zustand (Zustandsliste nachträglich geändert)
    ctrl.set_lane_changes(did, a, [{"t": 0, "value": "ZU"}, {"t": 0, "value": "OFFEN"}])
    assert any("selben Zeitpunkt" in i.message for i in errors(ctrl.diagram(did)))
    ctrl.update_node(did, a, props={"states": "AUF\nZU"})
    assert any("Unbekannter Zustand „OFFEN“" in i.message for i in errors(ctrl.diagram(did)))
    # unsortiert in Datei → Hinweis
    lane = ctrl.diagram(did).nodes[b]
    lane.props["changes"] = [{"id": "x1", "t": 50, "value": "AN"},
                             {"id": "x2", "t": 10, "value": "AUS"}]
    assert any("nicht nach Zeit sortiert" in i.message for i in check_diagram(ctrl.diagram(did)))
    # Achse ungültig
    ctrl.update_node(did, fr, props={"t_end": -5})
    assert any("Zeitachse" in i.message for i in errors(ctrl.diagram(did)))
    ctrl.update_node(did, fr, props={"t_end": 300, "tick": -1})
    assert any("Achsenmarken" in i.message for i in errors(ctrl.diagram(did)))


def test_message_latency_and_rules(ctrl):
    did, fr, a, b = setup(ctrl)
    assert ctrl.can_connect(did, "timing_msg", a, a)
    note = ctrl.create_node(did, "note", 900, 0)
    assert ctrl.can_connect(did, "timing_msg", a, note)
    free = ctrl.create_node(did, "timing_value_lane", 0, 900)
    assert ctrl.diagram(did).nodes[free].parent is None
    assert ctrl.can_connect(did, "timing_msg", a, free)
    m = ctrl.create_edge(did, "timing_msg", a, b, "stop()", {"send": 100, "receive": 120})
    assert m and not errors(ctrl.diagram(did))
    it = ctrl.scene(did).edge_items[m]
    p0, p1 = it._points
    F = ctrl.diagram(did).nodes[fr]
    assert p0.x() == pytest.approx(tm.t_to_x(F, 100)) and p1.x() == pytest.approx(tm.t_to_x(F, 120))
    assert p1.y() > p0.y()
    ctrl.update_edge(did, m, props={"receive": 100})          # gleiche Zeit → senkrecht
    p0, p1 = ctrl.scene(did).edge_items[m]._points
    assert p0.x() == pytest.approx(p1.x())
    ctrl.update_edge(did, m, props={"receive": 90})
    assert any("Negative Latenz" in i.message for i in errors(ctrl.diagram(did)))
    # Achse ändern verschiebt die Nachricht (Endpunkte folgen der Skala)
    ctrl.update_edge(did, m, props={"receive": 120})
    x_before = ctrl.scene(did).edge_items[m]._points[1].x()
    ctrl.update_node(did, fr, props={"t_end": 600})
    assert ctrl.scene(did).edge_items[m]._points[1].x() < x_before
    ctrl.update_edge(did, m, reverse=True)
    e = ctrl.diagram(did).edges[m]
    assert (e.source, e.target, e.props["send"], e.props["receive"]) == (b, a, 120, 100)


def test_duration_constraint_check(ctrl):
    did, fr, a, b = setup(ctrl)
    assert ctrl.can_connect(did, "timing_duration", a, b)     # nur auf einer Linie
    c = ctrl.create_edge(did, "timing_duration", b, b, "", {"t1": 100, "t2": 140, "max": 50})
    e = ctrl.diagram(did).edges[c]
    assert tm.duration_status(e) is True and tm.duration_label(e, "ms") == "{d ≤ 50 ms}"
    ctrl.update_edge(did, c, props={"t2": 170})
    e = ctrl.diagram(did).edges[c]
    assert tm.duration_status(e) is False
    assert any("Zeitschranke verletzt" in i.message for i in errors(ctrl.diagram(did)))
    assert ctrl.scene(did).edge_items[c].timing_violated()
    ctrl.update_edge(did, c, props={"min": 80, "max": 60})
    assert any("Mindestdauer größer" in i.message for i in errors(ctrl.diagram(did)))
    ctrl.update_edge(did, c, props={"min": None, "max": None, "text": "{duration < 5ms}"})
    e = ctrl.diagram(did).edges[c]
    assert tm.duration_status(e) is None and tm.duration_label(e) == "{duration < 5ms}"
    tp = ctrl.create_edge(did, "timing_time", a, a, "", {"t": 400})
    assert tm.time_label(ctrl.diagram(did).edges[tp], "ms") == "{t = 400 ms}"
    assert any(i.element_id == tp and "außerhalb" in i.message
               for i in check_diagram(ctrl.diagram(did)))


def test_edge_props_from_mouse_positions(ctrl):
    did, fr, a, b = setup(ctrl)
    F = ctrl.diagram(did).nodes[fr]
    x = lambda t: tm.t_to_x(F, t)  # noqa: E731
    p = ctrl.timing_edge_props(did, "timing_msg", a, b, x(100), x(130))
    assert p == {"send": pytest.approx(100), "receive": pytest.approx(130)}
    p = ctrl.timing_edge_props(did, "timing_msg", a, b, x(100), x(60))
    assert p["receive"] >= p["send"]                          # nie negative Latenz
    p = ctrl.timing_edge_props(did, "timing_duration", a, a, x(200), x(150))
    assert (p["t1"], p["t2"]) == (pytest.approx(150), pytest.approx(200))
    p = ctrl.timing_edge_props(did, "timing_time", a, a, x(10), x(75))
    assert p == {"t": pytest.approx(75)}


def test_delete_copy_duplicate(ctrl):
    did, fr, a, b = setup(ctrl)
    m = ctrl.create_edge(did, "timing_msg", a, b, "x", {"send": 1, "receive": 2})
    c = ctrl.create_edge(did, "timing_duration", b, b, "", {"t1": 1, "t2": 2})
    ctrl.delete_elements(did, [b])
    d = ctrl.diagram(did)
    assert m not in d.edges and c not in d.edges
    ctrl.undo_stack.undo()
    d = ctrl.diagram(did)
    assert m in d.edges and c in d.edges and d.nodes[b].parent == fr
    ctrl.copy_elements(did, [fr])
    new = ctrl.paste(did)
    d = ctrl.diagram(did)
    frames = [i for i in new if d.nodes[i].kind == "timing_frame"]
    lanes = [i for i in new if d.nodes[i].kind in tm.LANES]
    assert len(frames) == 1 and len(lanes) == 2
    assert all(d.nodes[i].parent == frames[0] for i in lanes)
    copied = [e for e in d.edges.values() if e.source in lanes]
    assert {e.kind for e in copied} == {"timing_msg", "timing_duration"}
    assert {e.id for e in copied}.isdisjoint({m, c})
    dup = ctrl.duplicate_diagram(did)
    dd = ctrl.diagram(dup)
    assert len([e for e in dd.edges.values() if e.kind in tm.EDGES]) == 4
    assert not errors(dd)


def test_save_load_roundtrip(ctrl, tmp_path):
    did, fr, a, b = setup(ctrl)
    ctrl.set_lane_changes(did, a, [{"t": 0, "value": "ZU"},
                                   {"t": 100, "value": "OFFEN", "event": "e"}])
    ctrl.update_node(did, fr, props={"markers": "t1 = 100"})
    ctrl.create_edge(did, "timing_msg", a, b, "x", {"send": 100, "receive": 112.5})
    ctrl.create_edge(did, "timing_duration", b, b, "", {"t1": 100, "t2": 140, "min": 1,
                                                       "max": 50})
    p = tmp_path / "t.umls"
    save_project(ctrl.project, str(p))
    proj = load_project(str(p))
    d1, d2 = ctrl.diagram(did), [x for x in proj.diagrams if x.id == did][0]
    assert d1.to_dict() == d2.to_dict()


@pytest.mark.parametrize("mutate,fragment", [
    (lambda d: d["nodes"][1]["props"]["changes"][0].update(t="10"), "endliche Zahl"),
    (lambda d: d["nodes"][1]["props"]["changes"][0].update(t=None), "endliche Zahl"),
    (lambda d: d["nodes"][1]["props"]["changes"][0].update(t=True), "endliche Zahl"),
    (lambda d: d["nodes"][1]["props"]["changes"][0].pop("id"), "ID fehlt"),
    (lambda d: d["nodes"][1]["props"].update(changes="kaputt"), "Wechsel"),
    (lambda d: d["nodes"][1]["props"].update(states=["A"]), "Zustandsliste"),
    (lambda d: d["nodes"][0]["props"].update(t_end="viel"), "t_end"),
    (lambda d: d["edges"][0]["props"].update(receive="spaeter"), "receive"),
])
def test_malformed_timing_files_rejected(ctrl, tmp_path, mutate, fragment):
    did, fr, a, b = setup(ctrl)
    ctrl.create_edge(did, "timing_msg", a, b, "x", {"send": 1, "receive": 2})
    p = tmp_path / "t.umls"
    save_project(ctrl.project, str(p))
    data = json.loads(p.read_text("utf-8"))
    dd = [d for d in data["project"]["diagrams"] if d["id"] == did][0]
    dd["nodes"].sort(key=lambda n: n["kind"] != "timing_frame")
    mutate(dd)
    p.write_text(json.dumps(data), "utf-8")
    with pytest.raises(ProjectFileError) as ex:
        load_project(str(p))
    assert fragment in str(ex.value)


def test_nonfinite_json_rejected(ctrl, tmp_path):
    did, fr, a, b = setup(ctrl)
    p = tmp_path / "t.umls"
    save_project(ctrl.project, str(p))
    txt = p.read_text("utf-8").replace('"t_end": 300', '"t_end": Infinity')
    assert "Infinity" in txt
    p.write_text(txt, "utf-8")
    with pytest.raises(ProjectFileError):
        load_project(str(p))
    ctrl.diagram(did).nodes[fr].props["t_end"] = math.nan   # nie speichern
    with pytest.raises(ProjectFileError):
        save_project(ctrl.project, str(tmp_path / "nan.umls"))


def test_exports(ctrl, tmp_path):
    from umlstudio.export import export_pdf, export_png, export_svg
    did, fr, a, b = setup(ctrl)
    ctrl.create_edge(did, "timing_duration", b, b, "", {"t1": 100, "t2": 140, "max": 50})
    sc = ctrl.scene(did)
    export_png(sc, str(tmp_path / "t.png"))
    export_svg(sc, str(tmp_path / "t.svg"))
    export_pdf(sc, str(tmp_path / "t.pdf"))
    svg = (tmp_path / "t.svg").read_text("utf-8")
    assert "Zeit [ms]" in svg and "tuer" in svg and "50 ms}" in svg
    assert (tmp_path / "t.pdf").read_bytes()[:4] == b"%PDF"


def test_examples_are_consistent():
    p = load_project(os.path.join(EXAMPLES, "12_timing.umls"))
    assert [d.type for d in p.diagrams] == ["timing"] * 3
    kinds = {n.kind for d in p.diagrams for n in d.nodes.values()}
    assert {"timing_state_lane", "timing_value_lane", "timing_frame"} <= kinds
    ekinds = {e.kind for d in p.diagrams for e in d.edges.values()}
    assert {"timing_msg", "timing_duration", "timing_time"} <= ekinds
    for d in p.diagrams:
        assert not errors(d), d.name
        for e in d.edges.values():
            if e.kind == "timing_duration" and (e.props.get("min") is not None
                                                or e.props.get("max") is not None):
                assert tm.duration_status(e) is True
    amp = [n for n in p.diagrams[0].nodes.values() if n.kind == "timing_state_lane"][0]
    assert tm.states(amp) == ["GRUEN", "GELB", "ROT"]
    allp = load_project(os.path.join(EXAMPLES, "00_alle_diagrammtypen.umls"))
    assert {d.type for d in allp.diagrams} == set(catalog.DIAGRAM_TYPES)
