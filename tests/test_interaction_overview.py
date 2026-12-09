"""Interaktionsübersichtsdiagramm: Verweise (ref/Inline), Kontrollfluss, Darstellung, Datei."""
import json
import os

import pytest

from tests.conftest import EXAMPLES, example_files
from umlstudio.model import catalog
from umlstudio.model import overview as ov
from umlstudio.model.validation import check_diagram
from umlstudio.persistence.storage import ProjectFileError, load_project, save_project


def setup(ctrl):
    seq = ctrl.add_diagram("sequence", "Login")
    a = ctrl.create_node(seq, "lifeline", 40, 30, name="web", props={"type": "Webshop"}, h=260)
    b = ctrl.create_node(seq, "lifeline", 260, 30, name="auth", props={"type": "Anmeldung"},
                         h=260)
    ctrl.create_edge(seq, "sync_msg", a, b, "pruefeZugang(name)", {"y": 120})
    com = ctrl.add_diagram("communication", "Bestellung")
    cls = ctrl.add_diagram("class", "Klassen")
    io = ctrl.add_diagram("interaction_overview", "Übersicht")
    fr = ctrl.create_node(io, "io_frame", 0, 0, name="Ablauf", w=700, h=600)
    start = ctrl.create_node(io, "initial", 100, 60)
    ref = ctrl.create_node(io, "io_ref", 40, 120)
    inl = ctrl.create_node(io, "io_inline", 40, 260, w=360, h=220)
    end = ctrl.create_node(io, "final", 100, 540)
    return dict(seq=seq, com=com, cls=cls, io=io, fr=fr, start=start, ref=ref, inl=inl,
                end=end)


def node(ctrl, did, nid):
    return ctrl.diagram(did).nodes[nid]


def issues(ctrl, did, level=None):
    out = check_diagram(ctrl.diagram(did), ctrl.project)
    return [i for i in out if level is None or i.level == level]


def test_type_registered_as_13th_and_not_activity():
    keys = list(catalog.DIAGRAM_TYPES)
    assert keys[12] == "interaction_overview" and len(keys) == 13
    t = catalog.DIAGRAM_TYPES["interaction_overview"]
    assert t.label == "Interaktionsübersichtsdiagramm"
    for k in ("io_frame", "io_ref", "io_inline", "initial", "final", "flow_final", "decision",
              "fork", "note"):
        assert k in t.nodes
    assert "action" not in t.nodes and "lifeline" not in t.nodes   # keine globalen Lebenslinien
    assert t.edges == ("control_flow", "note_link")
    assert ov.TARGET_TYPES == ("sequence", "communication", "timing")


def test_nodes_in_frame_move_and_resize(ctrl):
    s = setup(ctrl)
    d = ctrl.diagram(s["io"])
    for k in ("start", "ref", "inl", "end"):
        assert d.nodes[s[k]].parent == s["fr"]
    ctrl.move_by(s["io"], [s["fr"]], 50, 30)
    d = ctrl.diagram(s["io"])
    assert (d.nodes[s["ref"]].x, d.nodes[s["ref"]].y) == (90, 150)
    ctrl.update_node(s["io"], s["inl"], geometry=(90, 290, 420, 260))
    assert (node(ctrl, s["io"], s["inl"]).w, node(ctrl, s["io"], s["inl"]).h) == (420, 260)
    ctrl.undo_stack.undo()
    ctrl.undo_stack.undo()
    assert node(ctrl, s["io"], s["ref"]).x == 40


def test_set_target_rules_and_undo(ctrl):
    s = setup(ctrl)
    io, ref = s["io"], s["ref"]
    assert ov.resolve(ctrl.project, node(ctrl, io, ref))[1] == ov.EMPTY
    assert "Sequenz" in ctrl.set_interaction_target(io, ref, s["cls"])     # Klassendiagramm
    assert ctrl.set_interaction_target(io, ref, "d_gibtesnicht")
    assert ctrl.set_interaction_target(io, s["start"], s["seq"])           # kein ref-Knoten
    assert ctrl.set_interaction_target(io, ref, s["seq"]) is None
    n = node(ctrl, io, ref)
    assert n.props["target"] == s["seq"] and n.props["target_name"] == "Login"
    assert ov.label(ctrl.project, n) == "Login"
    ctrl.set_interaction_target(io, ref, s["com"])
    assert ov.label(ctrl.project, node(ctrl, io, ref)) == "Bestellung"
    ctrl.undo_stack.undo()
    assert node(ctrl, io, ref).props["target"] == s["seq"]
    ctrl.set_interaction_target(io, ref, None)
    assert "target" not in node(ctrl, io, ref).props
    ctrl.undo_stack.undo()
    ctrl.undo_stack.redo()
    ctrl.undo_stack.undo()
    assert ov.resolve(ctrl.project, node(ctrl, io, ref))[1] == ov.LINKED
    # Kandidaten = nur erlaubte Typen, in Projektreihenfolge
    assert [d.id for d in ov.candidates(ctrl.project)] == [s["seq"], s["com"]]


def test_label_follows_rename_and_dangling_after_delete(ctrl):
    s = setup(ctrl)
    io, ref, inl = s["io"], s["ref"], s["inl"]
    ctrl.set_interaction_target(io, ref, s["seq"])
    ctrl.set_interaction_target(io, inl, s["seq"])
    ctrl.rename_diagram(s["seq"], "Anmeldung")
    assert ov.label(ctrl.project, node(ctrl, io, ref)) == "Anmeldung"
    ctrl.undo_stack.undo()
    assert ov.label(ctrl.project, node(ctrl, io, ref)) == "Login"
    assert [n.id for _d, n in ov.references_to(ctrl.project, s["seq"])] == [ref, inl]
    ctrl.remove_diagram(s["seq"])
    # Ein neues Diagramm mit gleichem Namen wird NICHT stillschweigend verknüpft
    ctrl.add_diagram("sequence", "Login")
    n = node(ctrl, io, ref)
    assert ov.resolve(ctrl.project, n) == (None, ov.MISSING)
    assert ov.label(ctrl.project, n) == "Login (fehlt)"
    warn = [i for i in issues(ctrl, io, "Warnung") if "fehlt im Projekt" in i.message]
    assert {i.element_id for i in warn} == {ref, inl}
    assert ctrl.interaction_target(io, ref) is None
    ctrl.undo_stack.undo()      # neues Diagramm weg
    ctrl.undo_stack.undo()      # Löschen rückgängig: gleiche ID → wieder verknüpft
    assert ov.resolve(ctrl.project, node(ctrl, io, ref))[1] == ov.LINKED
    assert not [i for i in issues(ctrl, io) if "fehlt" in i.message]


def test_external_and_empty_references(ctrl):
    s = setup(ctrl)
    io = s["io"]
    ctrl.update_node(io, s["ref"], props={"ref_name": "Versand (Fremdsystem)"})
    ctrl.update_node(io, s["inl"], props={"ref_name": "https://example.invalid/x"})
    n = node(ctrl, io, s["ref"])
    assert ov.resolve(ctrl.project, n)[1] == ov.EXTERNAL
    assert ov.label(ctrl.project, n) == "Versand (Fremdsystem)"
    msgs = [(i.level, i.element_id, i.message) for i in issues(ctrl, io)]
    assert any(lv == "Hinweis" and e == s["ref"] and "Externe Referenz" in m for lv, e, m in msgs)
    assert any(lv == "Warnung" and e == s["inl"] and "kein Inhalt" in m for lv, e, m in msgs)
    # freie Namen werden nie geöffnet (keine Datei, keine Adresse, kein Programm)
    cur = ctrl.current_id
    assert ctrl.open_interaction_target(io, s["inl"]) is None and ctrl.current_id == cur
    ctrl.update_node(io, s["ref"], props={"ref_name": ""})
    assert any("ohne zugeordnete Interaktion" in i.message and i.element_id == s["ref"]
               for i in issues(ctrl, io, "Warnung"))


def test_open_target_switches_view_only(ctrl):
    s = setup(ctrl)
    ctrl.set_interaction_target(s["io"], s["ref"], s["seq"])
    n_undo = ctrl.undo_stack.count()
    ctrl.set_current(s["io"])
    assert ctrl.open_interaction_target(s["io"], s["ref"]) == s["seq"]
    assert ctrl.current_id == s["seq"] and ctrl.undo_stack.count() == n_undo
    assert ctrl.is_dirty()      # ungespeicherte Änderungen bleiben erhalten


def test_control_flow_rules_and_graph_hints(ctrl):
    s = setup(ctrl)
    io = s["io"]
    assert ctrl.can_connect(io, "control_flow", s["fr"], s["ref"])
    assert ctrl.can_connect(io, "control_flow", s["end"], s["ref"])
    assert ctrl.can_connect(io, "control_flow", s["ref"], s["start"])
    assert ctrl.can_connect(io, "control_flow", s["ref"], s["inl"]) is None
    ctrl.set_interaction_target(io, s["ref"], s["seq"])
    ctrl.set_interaction_target(io, s["inl"], s["seq"])
    hints = [i.message for i in issues(ctrl, io, "Hinweis")]
    assert any("keinen eingehenden" in m for m in hints)
    dec = ctrl.create_node(io, "decision", 500, 200, name="")
    fork = ctrl.create_node(io, "fork", 400, 120, w=8, h=120)       # senkrechter Balken
    assert node(ctrl, io, fork).w == 8
    for a, b in ((s["start"], s["ref"]), (s["ref"], dec), (s["inl"], s["end"])):
        assert ctrl.create_edge(io, "control_flow", a, b, "", {})
    e1 = ctrl.create_edge(io, "control_flow", dec, s["inl"], "", {"guard": "ok"})
    e2 = ctrl.create_edge(io, "control_flow", dec, s["ref"], "", {"routing": "orthogonal"})
    assert any("Bedingungen [Guard]" in i.message for i in issues(ctrl, io, "Warnung"))
    ctrl.update_edge(io, e2, props={"guard": "erneut"})
    assert not any("Bedingungen" in i.message for i in issues(ctrl, io))
    # Gabelung ohne passende Vereinigung ist KEIN Fehler (nur Hinweis bei Wirkungslosigkeit)
    assert not [i for i in issues(ctrl, io, "Fehler")]
    assert any("Gabelung" in i.message for i in issues(ctrl, io, "Hinweis"))
    assert ctrl.diagram(io).edges[e1].props["guard"] == "ok"


def test_back_edge_routed_around(ctrl):
    s = setup(ctrl)
    io = s["io"]
    dec = ctrl.create_node(io, "decision", 105, 200, name="")
    e = ctrl.create_edge(io, "control_flow", dec, s["ref"], "", {"routing": "orthogonal",
                                                               "guard": "nochmal"})
    pts = ctrl.scene(io).edge_items[e]._points
    ref = node(ctrl, io, s["ref"])
    assert len(pts) == 4 and pts[1].x() > ref.x + ref.w and pts[-1].x() == ref.x + ref.w


def test_copy_paste_delete_duplicate_keep_references(ctrl):
    s = setup(ctrl)
    io = s["io"]
    ctrl.set_interaction_target(io, s["ref"], s["seq"])
    ctrl.update_node(io, s["inl"], props={"ref_name": "Extern"})
    ctrl.copy_elements(io, [s["ref"], s["inl"]])
    new = ctrl.paste(io)
    d = ctrl.diagram(io)
    props = sorted((d.nodes[i].kind, d.nodes[i].props.get("target"),
                    d.nodes[i].props.get("ref_name")) for i in new)
    assert props == [("io_inline", None, "Extern"), ("io_ref", s["seq"], None)]
    # in ein anderes Übersichtsdiagramm einfügen: gleiche Ziel-ID
    io2 = ctrl.add_diagram("interaction_overview")
    new2 = ctrl.paste(io2)
    assert any(ctrl.diagram(io2).nodes[i].props.get("target") == s["seq"] for i in new2)
    before = ctrl.diagram(io).nodes[s["ref"]].to_dict()
    ctrl.delete_elements(io, [s["ref"]])
    assert s["ref"] not in ctrl.diagram(io).nodes
    ctrl.undo_stack.undo()
    assert ctrl.diagram(io).nodes[s["ref"]].to_dict() == before
    dup = ctrl.duplicate_diagram(io)
    refs = [n for n in ctrl.diagram(dup).nodes.values() if n.kind == "io_ref"]
    assert sorted(str(n.props.get("target")) for n in refs) == sorted([s["seq"], s["seq"]])
    # Ziel duplizieren: Verweise zeigen weiter auf das Original
    seq2 = ctrl.duplicate_diagram(s["seq"])
    assert seq2 != s["seq"] and node(ctrl, io, s["ref"]).props["target"] == s["seq"]


def test_save_load_roundtrip_and_malformed(ctrl, tmp_path):
    s = setup(ctrl)
    ctrl.set_interaction_target(s["io"], s["ref"], s["seq"])
    ctrl.update_node(s["io"], s["inl"], props={"ref_name": "Extern"})
    p = tmp_path / "io.umls"
    save_project(ctrl.project, str(p))
    proj = load_project(str(p))
    assert [d.to_dict() for d in proj.diagrams] == [d.to_dict() for d in ctrl.project.diagrams]
    data = json.loads(p.read_text("utf-8"))
    assert data["version"] == 1
    for key, val, frag in (("target", 5, "Ziel-Diagramm"), ("ref_name", ["x"], "Freier Name"),
                           ("target_name", None, "Name des Ziels")):
        bad = json.loads(p.read_text("utf-8"))
        dd = [d for d in bad["project"]["diagrams"] if d["type"] == "interaction_overview"][0]
        n = [n for n in dd["nodes"] if n["kind"] == "io_ref"][0]
        n.setdefault("props", {})[key] = val
        q = tmp_path / f"bad_{key}.umls"
        q.write_text(json.dumps(bad), "utf-8")
        with pytest.raises(ProjectFileError) as ex:
            load_project(str(q))
        assert frag in str(ex.value)
    # Verweis auf nicht vorhandenes Diagramm lädt (Warnung statt Ladefehler)
    bad = json.loads(p.read_text("utf-8"))
    dd = [d for d in bad["project"]["diagrams"] if d["type"] == "interaction_overview"][0]
    [n for n in dd["nodes"] if n["kind"] == "io_ref"][0]["props"]["target"] = "d_weg"
    q = tmp_path / "dangling.umls"
    q.write_text(json.dumps(bad), "utf-8")
    proj = load_project(str(q))
    io = [d for d in proj.diagrams if d.type == "interaction_overview"][0]
    assert any("fehlt im Projekt" in i.message for i in check_diagram(io, proj))


@pytest.mark.parametrize("path", [p for p in example_files()
                                  if os.path.basename(p)[:2] in
                                  {f"{i:02d}" for i in range(1, 13)}])
def test_older_type_examples_roundtrip_unchanged(path, tmp_path):
    """Dateien der Typen 1–12 (Format wie 1.3) laden und speichern inhaltlich unverändert."""
    proj = load_project(path)
    q = tmp_path / "x.umls"
    save_project(proj, str(q))
    a = json.load(open(path, encoding="utf-8"))["project"]
    b = json.load(open(q, encoding="utf-8"))["project"]
    assert a == b


def _svg(ctrl, did, tmp_path, name="x.svg"):
    from umlstudio.export import export_svg
    export_svg(ctrl.scene(did), str(tmp_path / name))
    return (tmp_path / name).read_text("utf-8")


def svg_texts(svg: str):
    """Alle <text>-Inhalte des SVG in Dokumentreihenfolge (XML-Entitäten aufgelöst).

    Qt schreibt jede umbrochene Zeile als eigenes <text>-Element. Wo umbrochen wird, hängt von
    den Schriftmetriken der Plattform ab (Windows bricht z. B. nach jedem Wort um, Linux nicht).
    """
    import xml.etree.ElementTree as ET
    root = ET.fromstring(svg.encode("utf-8"))
    out = []
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] == "text":
            t = "".join(el.itertext()).strip()
            if t:
                out.append(t)
    return out


def svg_plain(svg: str) -> str:
    """Alle Texte zu einem Fließtext verbunden (Zeilenumbrüche = Leerzeichen)."""
    return " ".join(" ".join(svg_texts(svg)).split())


def test_svg_text_helpers_handle_wrapped_lines():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg"><g><text x="1">Verschachtelte</text>'
           '<text x="2">Vorschau wird</text><text>nicht</text><text>gezeichnet.</text>'
           '<text>a &amp; b</text></g></svg>')
    assert svg_texts(svg)[:2] == ["Verschachtelte", "Vorschau wird"]
    assert "Verschachtelte Vorschau wird nicht gezeichnet." in svg_plain(svg)
    assert svg_plain(svg).endswith("a & b")


def test_inline_renders_real_content_and_updates(ctrl, tmp_path):
    from umlstudio.export import export_pdf, export_png
    s = setup(ctrl)
    io = s["io"]
    ctrl.set_interaction_target(io, s["inl"], s["seq"])
    ctrl.set_interaction_target(io, s["ref"], s["com"])
    svg = _svg(ctrl, io, tmp_path)
    texts, plain = svg_texts(svg), svg_plain(svg)
    assert "web : Webshop" in plain and "pruefeZugang(name)" in plain     # echter Inhalt
    assert "sd Login" in plain and "ref" in texts
    # Ziel bearbeiten → Vorschau zeigt neue Nachricht; Umbenennen → neuer Titel
    lines = [n.id for n in ctrl.diagram(s["seq"]).nodes.values()]
    ctrl.create_edge(s["seq"], "reply_msg", lines[1], lines[0], "zugangOk", {"y": 180})
    ctrl.rename_diagram(s["seq"], "Anmeldung")
    svg = _svg(ctrl, io, tmp_path, "y.svg")
    plain = svg_plain(svg)
    assert "zugangOk" in plain and "sd Anmeldung" in plain
    export_png(ctrl.scene(io), str(tmp_path / "x.png"))
    export_pdf(ctrl.scene(io), str(tmp_path / "x.pdf"))
    assert (tmp_path / "x.pdf").read_bytes()[:4] == b"%PDF"
    from PySide6.QtGui import QImage
    img = QImage(str(tmp_path / "x.png"))
    assert img.width() > 300
    # Ziel gelöscht → Hinweistext statt Inhalt, kein Absturz
    ctrl.remove_diagram(s["seq"])
    svg = _svg(ctrl, io, tmp_path, "z.svg")
    plain = svg_plain(svg)
    assert "pruefeZugang" not in plain and "Ziel-Diagramm fehlt (gelöscht?)." in plain


def test_timing_and_communication_targets_render(ctrl, tmp_path):
    s = setup(ctrl)
    io = s["io"]
    a = ctrl.create_node(s["com"], "comm_object", 0, 0, name="", props={"classifier": "Kasse"})
    b = ctrl.create_node(s["com"], "comm_object", 300, 0, name="", props={"classifier": "Bank"})
    lk = ctrl.create_edge(s["com"], "comm_link", a, b, "", {})
    ctrl.add_message(s["com"], lk, number="1", operation="buche")
    tdid = ctrl.add_diagram("timing", "Takt")
    ctrl.create_node(tdid, "timing_frame", 0, 0, name="T", w=600, h=200)
    ctrl.create_node(tdid, "timing_state_lane", 0, 30, name="sig", props={"states": "HI\nLO"})
    ctrl.set_interaction_target(io, s["inl"], s["com"])
    inl2 = ctrl.create_node(io, "io_inline", 420, 260, w=260, h=200)
    assert ctrl.set_interaction_target(io, inl2, tdid) is None
    svg = _svg(ctrl, io, tmp_path)
    plain = svg_plain(svg)
    assert ": Kasse" in plain and "1: buche()" in plain and "HI" in svg_texts(svg)


@pytest.mark.parametrize("pixel_size", [None, 26])
def test_recursion_guard_with_manipulated_files(ctrl, tmp_path, monkeypatch, pixel_size):
    """Inline-Knoten sind in Zieltypen unüblich – auch wenn eine Datei sie enthält, endet das
    Zeichnen (keine Endlosrekursion)."""
    s = setup(ctrl)
    io = s["io"]
    seq_b = ctrl.add_diagram("sequence", "B")
    x = ctrl.create_node(s["seq"], "io_inline", 500, 30, w=200, h=150)
    y = ctrl.create_node(seq_b, "io_inline", 0, 0, w=200, h=150)
    ctrl.diagram(s["seq"]).nodes[x].props["target"] = seq_b
    ctrl.diagram(seq_b).nodes[y].props["target"] = s["seq"]
    ctrl.set_interaction_target(io, s["inl"], s["seq"])
    from umlstudio.scene import preview, style
    if pixel_size:      # größere Schrift erzwingt wortweisen Umbruch wie unter Windows
        monkeypatch.setattr(style, "BASE_PIXEL_SIZE", pixel_size)
    calls = []          # (Ziel-Diagramm, Tiefe beim Aufruf, Ergebnis)
    real = preview.render_into

    def spy(painter, controller, d, area):
        depth = preview._depth
        res = real(painter, controller, d, area)
        calls.append((d.id, depth, res))
        return res

    monkeypatch.setattr(preview, "render_into", spy)
    svg = _svg(ctrl, io, tmp_path)
    # Platzhalter ist wirklich gezeichnet (Umbruch je nach Plattform-Schrift egal)
    assert "Verschachtelte Vorschau wird nicht gezeichnet." in svg_plain(svg)
    if pixel_size:
        assert "Verschachtelte" in svg_texts(svg)       # wirklich einzeln umbrochen
    # Struktur: genau eine Ebene wird gezeichnet; die verschachtelte Inline-Interaktion
    # (A → B) wird abgewiesen, B wird nie aufgebaut oder gezeichnet
    drawn = [c for c in calls if c[2] == ""]
    refused = [c for c in calls if c[2]]
    assert drawn and all(c[0] == s["seq"] and c[1] == 0 for c in drawn)
    assert refused and all(c[0] == seq_b and c[1] == 1 and "Verschachtelte" in c[2]
                           for c in refused)
    assert max(c[1] for c in calls) == 1 and preview._depth == 0
    assert seq_b not in ctrl.__dict__.get("_preview_cache", {})
    assert any("unüblich" in i.message for i in check_diagram(ctrl.diagram(s["seq"]),
                                                              ctrl.project))


def test_render_into_guard_unit(ctrl, monkeypatch):
    """Tiefe > 0: nichts aufbauen, nichts zeichnen; Tiefe wird auch nach Fehlern zurückgesetzt."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    from umlstudio.scene import preview
    s = setup(ctrl)
    d = ctrl.diagram(s["seq"])
    img = QImage(200, 200, QImage.Format_ARGB32)
    p = QPainter(img)
    try:
        def boom(*_a):
            raise AssertionError("darf nicht aufgerufen werden")
        monkeypatch.setattr(preview, "_scene_for", boom)
        monkeypatch.setattr(preview, "_depth", 1)
        assert "Verschachtelte" in preview.render_into(p, ctrl, d, QRectF(0, 0, 200, 200))
        assert preview._depth == 1
        monkeypatch.setattr(preview, "_depth", 0)
        with pytest.raises(AssertionError):
            preview.render_into(p, ctrl, d, QRectF(0, 0, 200, 200))
        assert preview._depth == 0          # finally setzt zurück
    finally:
        p.end()


def test_example_project():
    p = load_project(os.path.join(EXAMPLES, "13_interaction_overview.umls"))
    assert p.diagrams[0].type == "interaction_overview"
    io = p.diagrams[0]
    assert not [i for i in check_diagram(io, p) if i.level in ("Fehler", "Warnung")]
    kinds = [n.kind for n in io.nodes.values()]
    assert kinds.count("io_ref") >= 4 and "io_inline" in kinds and kinds.count("fork") == 2
    assert kinds.count("decision") == 2 and "io_frame" in kinds
    targets = {p.diagram(n.props["target"]).name for n in io.nodes.values()
               if n.kind in ov.NODES}
    assert {"Login", "Zahlung", "Beleg senden", "Bestellung erfassen",
            "Lager reservieren"} == targets
    guards = {e.props.get("guard") for e in io.edges.values()}
    assert {"Anmeldung fehlgeschlagen", "abgelehnt und Versuch < 3", "bezahlt"} <= guards
    # Rücksprünge (Schleifen) vorhanden
    order = {n.id: n.y for n in io.nodes.values()}
    assert sum(1 for e in io.edges.values() if e.kind == "control_flow"
               and order[e.target] < order[e.source]) == 2
    inline = [n for n in io.nodes.values() if n.kind == "io_inline"][0]
    beleg = p.diagram(inline.props["target"])
    assert beleg.type == "sequence" and len(beleg.edges) >= 2
    allp = load_project(os.path.join(EXAMPLES, "00_alle_diagrammtypen.umls"))
    assert {d.type for d in allp.diagrams} == set(catalog.DIAGRAM_TYPES)
    for d in allp.diagrams:
        assert not [i for i in check_diagram(d, allp) if i.level == "Fehler"], d.name


def test_svg_helpers_on_real_windows_output():
    """Regression: echtes SVG des Windows-Laufs (1.4.0), dort wortweise umbrochen."""
    path = os.path.join(os.path.dirname(__file__), "data", "windows-1.4.0-recursion.svg")
    svg = open(path, encoding="utf-8").read()
    assert "Verschachtelte Vorschau" not in svg            # genau daran scheiterte 1.4.0
    assert "Verschachtelte" in svg_texts(svg) and "gezeichnet." in svg_texts(svg)
    plain = svg_plain(svg)
    assert "Verschachtelte Vorschau wird nicht gezeichnet." in plain
    assert "web : Webshop" in plain and "pruefeZugang(name)" in plain and "sd B" in plain
