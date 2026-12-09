import pytest

from umlstudio.model import catalog


def undo_all(c):
    while c.undo_stack.canUndo():
        c.undo_stack.undo()


def test_new_project_is_sensible(ctrl):
    assert len(ctrl.project.diagrams) == 1
    assert ctrl.diagram().type == "class"
    assert not ctrl.is_dirty()


def test_create_undo_redo(ctrl):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0, name="A")
    b = ctrl.create_node(did, "class", 300, 0, name="B")
    e = ctrl.create_edge(did, "generalization", a, b)
    sc = ctrl.scene(did)
    assert set(sc.node_items) == {a, b} and set(sc.edge_items) == {e}
    assert ctrl.is_dirty()
    ctrl.undo_stack.undo()
    assert e not in ctrl.diagram().edges and e not in sc.edge_items
    ctrl.undo_stack.redo()
    assert e in ctrl.diagram().edges and e in sc.edge_items
    undo_all(ctrl)
    assert not ctrl.diagram().nodes and not sc.node_items
    assert not ctrl.is_dirty()


def test_delete_cascades_and_undo_restores(ctrl):
    did = ctrl.add_diagram("package")
    p = ctrl.create_node(did, "package", 0, 0, w=400, h=300)
    c1 = ctrl.create_node(did, "class", 50, 60, name="Innen")
    out = ctrl.create_node(did, "class", 600, 0, name="Außen")
    assert ctrl.diagram(did).nodes[c1].parent == p
    e = ctrl.create_edge(did, "dependency", out, c1)
    before = ctrl.diagram(did).to_dict()
    ctrl.delete_elements(did, [p])
    d = ctrl.diagram(did)
    assert set(d.nodes) == {out} and not d.edges
    ctrl.undo_stack.undo()
    assert ctrl.diagram(did).to_dict() == before
    assert e in ctrl.scene(did).edge_items


def test_property_edit_and_autogrow(ctrl):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0, name="A")
    h0 = ctrl.diagram().nodes[a].h
    ctrl.update_node(did, a, props={"attributes": "\n".join(f"- a{i} : int" for i in range(12))})
    n = ctrl.diagram().nodes[a]
    assert n.h > h0
    ctrl.update_node(did, a, name="Neu")
    assert n.name == "Neu"
    ctrl.undo_stack.undo()
    ctrl.undo_stack.undo()
    assert n.name == "A" and "attributes" not in n.props and n.h == h0


def test_move_moves_children_and_messages(ctrl):
    did = ctrl.add_diagram("sequence")
    l1 = ctrl.create_node(did, "lifeline", 0, 0)
    l2 = ctrl.create_node(did, "lifeline", 300, 0)
    act = ctrl.create_node(did, "activation", 0, 100, parent=l1)
    d = ctrl.diagram(did)
    assert d.nodes[act].parent == l1
    assert d.nodes[act].x == pytest.approx(d.nodes[l1].x + d.nodes[l1].w / 2 - d.nodes[act].w / 2)
    m = ctrl.create_edge(did, "sync_msg", act, l2, "1: tu()", {"y": 120})
    ctrl.move_by(did, [l1], 40, 0)
    assert d.nodes[act].x == pytest.approx(40 + d.nodes[l1].w / 2 - d.nodes[act].w / 2)
    ctrl.undo_stack.undo()
    assert d.nodes[l1].x == 0
    pts = ctrl.scene(did).edge_items[m]._points
    assert pts[0].y() == pytest.approx(120) and pts[-1].y() == pytest.approx(120)


def test_reparent_on_move_and_port_snaps(ctrl):
    did = ctrl.add_diagram("component")
    comp = ctrl.create_node(did, "component", 100, 100, w=200, h=120)
    port = ctrl.create_node(did, "port", 290, 150)
    d = ctrl.diagram(did)
    n = d.nodes[port]
    assert n.parent == comp
    assert n.x + n.w / 2 == pytest.approx(300)  # auf rechten Rand eingerastet
    other = ctrl.create_node(did, "component", 600, 100)
    ctrl.move_by(did, [other], -480, 10)  # in die erste Komponente hinein
    assert d.nodes[other].parent == comp
    ctrl.move_by(did, [other], 500, 0)
    assert d.nodes[other].parent is None


def test_connect_rules(ctrl):
    did = ctrl.add_diagram("usecase")
    a = ctrl.create_node(did, "actor", 0, 0)
    u1 = ctrl.create_node(did, "usecase", 200, 0)
    u2 = ctrl.create_node(did, "usecase", 200, 200)
    note = ctrl.create_node(did, "note", 500, 0)
    assert ctrl.can_connect(did, "include", a, u1)
    assert ctrl.create_edge(did, "include", a, u1) is None
    assert ctrl.create_edge(did, "include", u1, u2)
    assert ctrl.can_connect(did, "uc_association", note, u1)
    assert ctrl.create_edge(did, "note_link", note, u1)
    assert ctrl.can_connect(did, "generalization", u1, u1)
    did2 = ctrl.add_diagram("activity")
    f = ctrl.create_node(did2, "final", 0, 0)
    act = ctrl.create_node(did2, "action", 100, 0)
    i = ctrl.create_node(did2, "initial", 0, 100)
    assert ctrl.can_connect(did2, "control_flow", f, act)
    assert ctrl.can_connect(did2, "control_flow", act, i)
    assert ctrl.can_connect(did2, "control_flow", i, act) is None


def test_edge_update_kind_reverse(ctrl):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0)
    b = ctrl.create_node(did, "class", 300, 0)
    e = ctrl.create_edge(did, "association", a, b, props={"source_mult": "1",
                                                          "target_mult": "*"})
    ctrl.update_edge(did, e, kind="composition")
    ctrl.update_edge(did, e, reverse=True)
    ed = ctrl.diagram().edges[e]
    assert ed.kind == "composition" and ed.source == b
    assert ed.props["source_mult"] == "*" and ed.props["target_mult"] == "1"
    ctrl.update_edge(did, e, props={"routing": "orthogonal"})
    assert len(ctrl.scene(did).edge_items[e]._points) == 4
    undo_all(ctrl)


def test_copy_paste_duplicate(ctrl):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0, name="A")
    b = ctrl.create_node(did, "class", 300, 0, name="B")
    ctrl.create_edge(did, "association", a, b)
    assert ctrl.copy_elements(did, [a, b]) == 2
    new = ctrl.paste(did)
    d = ctrl.diagram()
    assert len(new) == 2 and not set(new) & {a, b}
    assert len(d.edges) == 2
    assert {d.nodes[i].x for i in new} == {20, 320}
    dup = ctrl.duplicate(did, [a])
    assert len(dup) == 1 and len(d.nodes) == 5
    did2 = ctrl.add_diagram("class")
    assert len(ctrl.paste(did2)) == 2
    ctrl.undo_stack.undo()
    assert not ctrl.diagram(did2).nodes


def test_align_distribute_samesize_z(ctrl):
    did = ctrl.current_id
    ids = [ctrl.create_node(did, "class", x, y) for x, y in ((10, 0), (100, 50), (400, 90))]
    d = ctrl.diagram()
    ctrl.align(did, ids, "left")
    assert {d.nodes[i].x for i in ids} == {10}
    ctrl.align(did, ids, "top")
    assert {d.nodes[i].y for i in ids} == {0}
    ctrl.undo_stack.undo()
    ctrl.undo_stack.undo()
    ctrl.distribute(did, ids, True)
    xs = sorted(d.nodes[i].x for i in ids)
    w = d.nodes[ids[0]].w
    assert xs[1] - (xs[0] + w) == pytest.approx(xs[2] - (xs[1] + w))
    d.nodes[ids[0]].w = 333
    ctrl.same_size(did, ids)
    assert d.nodes[ids[2]].w == 333
    ctrl.z_order(did, [ids[0]], True)
    assert d.nodes[ids[0]].z == max(n.z for n in d.nodes.values())


def test_diagram_management_undo(ctrl):
    first = ctrl.current_id
    s = ctrl.add_diagram("state")
    assert ctrl.current_id == s and len(ctrl.project.diagrams) == 2
    ctrl.create_node(s, "state", 0, 0)
    ctrl.rename_diagram(s, "Ampel")
    assert ctrl.diagram(s).name == "Ampel"
    dup = ctrl.duplicate_diagram(s)
    assert len(ctrl.diagram(dup).nodes) == 1
    assert not set(ctrl.diagram(dup).nodes) & set(ctrl.diagram(s).nodes)
    ctrl.remove_diagram(s)
    assert ctrl.project.diagram(s) is None
    ctrl.undo_stack.undo()
    assert ctrl.diagram(s).name == "Ampel" and len(ctrl.diagram(s).nodes) == 1
    ctrl.move_diagram(s, -1)
    assert ctrl.project.diagrams[0].id == s
    ctrl.undo_stack.undo()
    assert ctrl.project.diagrams[0].id == first
    ctrl.remove_diagram(first)
    ctrl.remove_diagram(s)
    ctrl.remove_diagram(dup)
    assert ctrl.project.diagrams == [] and ctrl.current_id is None
    ctrl.undo_stack.undo()
    assert len(ctrl.project.diagrams) == 1


def test_every_kind_can_be_created_and_undone(ctrl):
    for dtype, t in catalog.DIAGRAM_TYPES.items():
        did = ctrl.add_diagram(dtype)
        ids = [ctrl.create_node(did, k, 100 + i * 250, 100) for i, k in enumerate(t.nodes)]
        assert len(ctrl.scene(did).node_items) == len(ids)
        ctrl.scene(did).update()
    n = ctrl.undo_stack.count()
    undo_all(ctrl)
    assert len(ctrl.project.diagrams) == 1
    for _ in range(n):
        ctrl.undo_stack.redo()
    assert len(ctrl.project.diagrams) == 1 + len(catalog.DIAGRAM_TYPES)


def test_project_name_undo(ctrl):
    ctrl.set_project_name("Ausbildung")
    assert ctrl.project.name == "Ausbildung"
    ctrl.undo_stack.undo()
    assert ctrl.project.name == "Neues Projekt"


def test_validation_rules(ctrl):
    from umlstudio.model.validation import check_diagram
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0, name="A")
    b = ctrl.create_node(did, "class", 300, 0, name="A")
    ctrl.create_edge(did, "generalization", a, b)
    ctrl.create_edge(did, "generalization", b, a)
    msgs = " ".join(i.message for i in check_diagram(ctrl.diagram()))
    assert "Zyklische Vererbung" in msgs and "mehrfach" in msgs
    did2 = ctrl.add_diagram("activity")
    dec = ctrl.create_node(did2, "decision", 0, 0)
    x = ctrl.create_node(did2, "action", 100, 0)
    y = ctrl.create_node(did2, "action", 100, 200)
    ctrl.create_edge(did2, "control_flow", dec, x)
    ctrl.create_edge(did2, "control_flow", dec, y)
    msgs = " ".join(i.message for i in check_diagram(ctrl.diagram(did2)))
    assert "Guard" in msgs and "Startknoten" in msgs
