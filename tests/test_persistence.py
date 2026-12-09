import json
import os

import pytest

from tests.conftest import example_files
from umlstudio.model import catalog
from umlstudio.persistence import storage
from umlstudio.persistence.storage import (FORMAT_VERSION, ProjectFileError, load_project,
                                           project_from_document, project_to_document,
                                           save_project)


def _doc(ctrl):
    return project_to_document(ctrl.project)


def test_save_load_roundtrip(ctrl, tmp_path):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 10, 20, name="Ä Kunde", props={"attributes": "- ü : int"})
    b = ctrl.create_node(did, "class", 300, 20, name="B")
    ctrl.create_edge(did, "aggregation", a, b, props={"source_mult": "0..*"})
    path = str(tmp_path / "p.umls")
    save_project(ctrl.project, path)
    p = load_project(path)
    assert p.to_dict() == ctrl.project.to_dict()
    raw = json.load(open(path, encoding="utf-8"))
    assert raw["format"] == "UMLStudio-Projekt" and raw["version"] == FORMAT_VERSION


@pytest.mark.parametrize("path", example_files())
def test_examples_load(path):
    p = load_project(path)
    assert p.diagrams
    for d in p.diagrams:
        assert d.type in catalog.DIAGRAM_TYPES and d.nodes


def test_examples_cover_all_types():
    types = set()
    for path in example_files():
        types |= {d.type for d in load_project(path).diagrams}
    assert types == set(catalog.DIAGRAM_TYPES)


def test_atomic_save_keeps_old_file(ctrl, tmp_path, monkeypatch):
    path = str(tmp_path / "p.umls")
    ctrl.save(path)
    old = open(path, encoding="utf-8").read()
    ctrl.create_node(ctrl.current_id, "class", 0, 0)
    assert ctrl.is_dirty()

    def boom(*a, **k):
        raise OSError("Datenträger voll")
    monkeypatch.setattr(storage.os, "replace", boom)
    with pytest.raises(ProjectFileError) as ei:
        ctrl.save(path)
    assert "Speichern fehlgeschlagen" in str(ei.value)
    assert open(path, encoding="utf-8").read() == old
    assert ctrl.is_dirty(), "Änderungsstatus muss bei Fehler erhalten bleiben"
    assert [f for f in os.listdir(tmp_path) if f.endswith(".tmp")] == []


def test_save_into_missing_folder_fails(ctrl, tmp_path):
    ctrl.create_node(ctrl.current_id, "class", 0, 0)
    with pytest.raises(ProjectFileError):
        ctrl.save(str(tmp_path / "gibtsnicht" / "x.umls"))
    assert ctrl.is_dirty() and ctrl.path is None


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d.update(format="anders"), "keine UMLStudio"),
    (lambda d: d.update(version=FORMAT_VERSION + 1), "neueren Version"),
    (lambda d: d.update(version="1"), "Formatversion"),
    (lambda d: d["project"]["diagrams"][0].update(type="xyz"), "unbekannter Diagrammtyp"),
    (lambda d: d["project"]["diagrams"][0]["nodes"][0].update(kind="xyz"), "unbekannte Art"),
    (lambda d: d["project"]["diagrams"][0]["nodes"][0].update(w=-5), "positive Größe"),
    (lambda d: d["project"]["diagrams"][0]["nodes"][0].update(x="abc"), "Zahl erwartet"),
    (lambda d: d["project"]["diagrams"][0]["nodes"][1].update(
        id=d["project"]["diagrams"][0]["nodes"][0]["id"]), "doppelte"),
    (lambda d: d["project"]["diagrams"][0]["edges"][0].update(target="fehlt"), "fehlendes"),
    (lambda d: d["project"]["diagrams"][0]["nodes"][0].update(parent="fehlt"), "Container"),
])
def test_invalid_documents(ctrl, mutate, msg):
    did = ctrl.current_id
    a = ctrl.create_node(did, "class", 0, 0)
    b = ctrl.create_node(did, "class", 200, 0)
    ctrl.create_edge(did, "association", a, b)
    doc = _doc(ctrl)
    mutate(doc)
    with pytest.raises(ProjectFileError) as ei:
        project_from_document(doc)
    assert msg in str(ei.value)


def test_parent_cycle_rejected(ctrl):
    did = ctrl.current_id
    ctrl.create_node(did, "class", 0, 0)
    ctrl.create_node(did, "class", 200, 0)
    doc = _doc(ctrl)
    n = doc["project"]["diagrams"][0]["nodes"]
    n[0]["parent"], n[1]["parent"] = n[1]["id"], n[0]["id"]
    with pytest.raises(ProjectFileError, match="zyklisch"):
        project_from_document(doc)


def test_corrupt_files(tmp_path):
    p = tmp_path / "kaputt.umls"
    p.write_text("{ nicht json", encoding="utf-8")
    with pytest.raises(ProjectFileError, match="beschädigt"):
        load_project(str(p))
    p.write_bytes(b"\xff\xfe\x00\x00garbage")
    with pytest.raises(ProjectFileError):
        load_project(str(p))
    with pytest.raises(ProjectFileError, match="nicht gefunden"):
        load_project(str(tmp_path / "fehlt.umls"))


def test_unknown_fields_survive_resave(tmp_path, ctrl):
    ctrl.create_node(ctrl.current_id, "class", 0, 0)
    doc = _doc(ctrl)
    doc["project"]["diagrams"][0]["nodes"][0]["neues_feld"] = [1, 2]
    doc["project"]["diagrams"][0]["layer"] = "x"
    path = tmp_path / "f.umls"
    path.write_text(json.dumps(doc), encoding="utf-8")
    p = load_project(str(path))
    save_project(p, str(path))
    again = json.loads(path.read_text(encoding="utf-8"))
    assert again["project"]["diagrams"][0]["nodes"][0]["neues_feld"] == [1, 2]
    assert again["project"]["diagrams"][0]["layer"] == "x"


def test_autosave_recovery(qapp, tmp_path, ctrl):
    from umlstudio.persistence.autosave import AutosaveManager
    folder = str(tmp_path / "auto")
    m1 = AutosaveManager(folder)
    ctrl.create_node(ctrl.current_id, "class", 0, 0, name="Gerettet")
    m1.write(ctrl.project, "C:/x/projekt.umls")
    m2 = AutosaveManager(folder)
    assert m2.find_recoverable() == [], "laufende Sitzung darf nicht angeboten werden"
    m1._lock.unlock()  # simulierter Absturz: Sperre weg, Datei bleibt
    recs = m2.find_recoverable()
    assert len(recs) == 1 and recs[0].original_path == "C:/x/projekt.umls"
    p = AutosaveManager.load(recs[0])
    assert any(n.name == "Gerettet" for n in p.diagrams[0].nodes.values())
    AutosaveManager.discard(recs[0])
    assert m2.find_recoverable() == []
    m2.shutdown()
