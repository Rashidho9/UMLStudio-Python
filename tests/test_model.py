from umlstudio.model import catalog
from umlstudio.model.elements import Diagram, Edge, Node, Project


def test_catalog_consistent():
    base = ["class", "object", "package", "composite", "component", "deployment", "usecase",
            "sequence", "activity", "state"]
    keys = list(catalog.DIAGRAM_TYPES)
    assert keys[:10] == base, "Reihenfolge der ursprünglichen 10 Typen bleibt erhalten"
    assert "communication" in keys
    for t in catalog.DIAGRAM_TYPES.values():
        assert t.nodes and t.edges
        for n in t.nodes:
            assert n in catalog.NODE_KINDS
        for e in t.edges:
            assert e in catalog.EDGE_KINDS
    for k in catalog.NODE_KINDS.values():
        assert k.w > 0 and k.h > 0 and k.label
    ends = {"none", "open", "filled", "triangle", "diamond", "filled_diamond"}
    for k in catalog.EDGE_KINDS.values():
        assert k.end in ends and k.line in ("solid", "dash")


def test_semantic_notation():
    E = catalog.EDGE_KINDS
    assert E["generalization"].end == "triangle" and E["generalization"].line == "solid"
    assert E["realization"].end == "triangle" and E["realization"].line == "dash"
    assert E["composition"].end == "filled_diamond"
    assert E["aggregation"].end == "diamond"
    assert E["dependency"].line == "dash" and E["dependency"].end == "open"
    assert E["include"].stereotype == "include" and E["extend"].stereotype == "extend"
    assert E["sync_msg"].end == "filled" and E["async_msg"].end == "open"
    assert E["reply_msg"].line == "dash"
    for c in ("package", "system_boundary", "partition", "fragment", "composite_state",
              "lifeline", "component", "deploy_node"):
        assert catalog.NODE_KINDS[c].container


def test_roundtrip_and_extra_preserved():
    d = Diagram("d1", "class", "K")
    d.nodes["a"] = Node("a", "class", 1, 2, 3, 4, "A", {"attributes": "- x"}, None, 1,
                        extra={"zukunft": {"x": 1}})
    d.nodes["b"] = Node("b", "class", 10, 20, 30, 40, "B", parent="a")
    d.edges["e"] = Edge("e", "association", "a", "b", "r", {"source_mult": "1"},
                        extra={"farbe": "rot"})
    p = Project("P", [d], extra={"meta": 5})
    data = p.to_dict()
    p2 = Project.from_dict(data)
    assert p2.to_dict() == data
    assert p2.diagrams[0].nodes["a"].extra == {"zukunft": {"x": 1}}
    assert p2.diagrams[0].edges["e"].extra == {"farbe": "rot"}
    assert p2.extra == {"meta": 5}


def test_descendants_and_depth():
    d = Diagram("d", "package", "P")
    d.nodes["p"] = Node("p", "package")
    d.nodes["q"] = Node("q", "package", parent="p")
    d.nodes["c"] = Node("c", "class", parent="q")
    assert set(d.descendants("p")) == {"q", "c"}
    assert d.depth("c") == 2 and d.depth("p") == 0
