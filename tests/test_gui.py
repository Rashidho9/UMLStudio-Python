"""GUI-Rauchtests mit echter Mausbedienung (QT_QPA_PLATFORM=offscreen)."""
import os

import pytest
from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtTest import QTest

from tests.conftest import example_files
from umlstudio.ui import dialogs


@pytest.fixture
def win(qapp, tmp_path, monkeypatch):
    from umlstudio.persistence.autosave import AutosaveManager
    from umlstudio.ui.main_window import MainWindow
    calls = {"error": [], "info": []}
    monkeypatch.setattr(dialogs, "error", lambda p, t, m: calls["error"].append((t, m)))
    monkeypatch.setattr(dialogs, "info", lambda p, t, m: calls["info"].append((t, m)))
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    w = MainWindow(autosave=AutosaveManager(str(tmp_path / "auto")), settings=settings)
    w.calls = calls
    w.resize(1300, 850)
    w.show()
    QTest.qWaitForWindowExposed(w)
    w.view.set_zoom(1.0)
    yield w
    w.c.undo_stack.setClean()
    w.c._forced_dirty = False
    w.close()


def vp(win, x, y):
    return win.view.mapFromScene(QPointF(x, y))


def click(win, x, y, mods=Qt.NoModifier):
    QTest.mouseClick(win.view.viewport(), Qt.LeftButton, mods, vp(win, x, y))


def drag(win, a, b, steps=5):
    v = win.view.viewport()
    QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, vp(win, *a))
    for i in range(1, steps + 1):
        x = a[0] + (b[0] - a[0]) * i / steps
        y = a[1] + (b[1] - a[1]) * i / steps
        QTest.mouseMove(v, vp(win, x, y))
    QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, vp(win, *b))


def test_window_starts_german(win):
    assert "UMLStudio" in win.windowTitle()
    menus = [a.text() for a in win.menuBar().actions()]
    assert menus == ["&Datei", "&Bearbeiten", "&Ansicht", "A&nordnen", "D&iagramm", "&Hilfe"]
    assert win.diagram_list.count() == 1
    assert win.stack.currentIndex() == 1


def test_mouse_create_connect_move_resize_undo(win):
    c = win.c
    win.view.centerOn(300, 200)
    win.palette.button("node", "class").click()
    click(win, 100, 100)
    win.palette.button("node", "class").click()
    click(win, 400, 100)
    d = c.diagram()
    assert len(d.nodes) == 2
    a, b = sorted(d.nodes.values(), key=lambda n: n.x)
    assert win.palette.button("select", "").isChecked(), "Werkzeug springt zurück"
    from PySide6.QtWidgets import QGraphicsView
    assert win.view.dragMode() == QGraphicsView.RubberBandDrag
    # Verbindung ziehen
    win.palette.button("edge", "generalization").click()
    drag(win, (a.x + 30, a.y + 30), (b.x + 30, b.y + 30))
    assert len(d.edges) == 1
    e = next(iter(d.edges.values()))
    assert (e.source, e.target, e.kind) == (a.id, b.id, "generalization")
    # Verschieben
    ox, oy = a.x, a.y
    drag(win, (a.x + 20, a.y + 20), (a.x + 120, a.y + 220))
    assert (a.x, a.y) == (ox + 100, oy + 200)
    pts = win._scene.edge_items[e.id]._points
    assert pts, "Verbindung folgt dem Element"
    # Größe ändern
    win._scene.select_ids([b.id])
    w0 = b.w
    drag(win, (b.x + b.w, b.y + b.h), (b.x + b.w + 60, b.y + b.h + 40))
    assert b.w == pytest.approx(w0 + 60, abs=20)
    # Rückgängig: Größe, Bewegung, Verbindung, 2 Elemente
    for _ in range(5):
        win.a_undo.trigger()
    assert not d.nodes and not d.edges
    assert not c.is_dirty()
    for _ in range(5):
        win.a_redo.trigger()
    assert len(d.nodes) == 2 and len(d.edges) == 1


def test_rubberband_keyboard_clipboard(win):
    c = win.c
    did = c.current_id
    ids = [c.create_node(did, "class", x, 100) for x in (100, 300)]
    win.view.centerOn(300, 200)
    drag(win, (60, 60), (520, 260))
    assert set(win._scene.selected_node_ids()) == set(ids)
    win.a_copy.trigger()
    win.a_paste.trigger()
    assert len(c.diagram().nodes) == 4
    win.view.setFocus()
    QTest.keyClick(win.view.viewport(), Qt.Key_Right)
    win.a_del.trigger()
    assert len(c.diagram().nodes) == 2
    win.a_all.trigger()
    win.a_cut.trigger()
    assert not c.diagram().nodes
    win.a_paste.trigger()
    assert len(c.diagram().nodes) == 2


def test_sequence_message_drag(win):
    c = win.c
    did = c.add_diagram("sequence")
    c.create_node(did, "lifeline", 100, 40)
    c.create_node(did, "lifeline", 350, 40)
    win.view.centerOn(300, 250)
    win.palette.button("edge", "sync_msg").click()
    drag(win, (165, 200), (415, 200))
    d = c.diagram(did)
    e = next(iter(d.edges.values()))
    assert e.props["y"] == pytest.approx(200, abs=2)
    drag(win, (290, 200), (290, 260))
    assert e.props["y"] == pytest.approx(260, abs=2)
    win.a_undo.trigger()
    assert e.props["y"] == pytest.approx(200, abs=2)


def test_property_panel_and_element_dialog(win):
    c = win.c
    did = c.current_id
    a = c.create_node(did, "class", 100, 100, name="Alt")
    win._scene.select_ids([a])
    f = win.props._fields["name"]
    f.setText("Kunde")
    f.editingFinished.emit()
    assert c.diagram().nodes[a].name == "Kunde"
    att = win.props._fields["attributes"]
    att.setPlainText("- id : int")
    att.committed.emit()
    assert c.diagram().nodes[a].props["attributes"] == "- id : int"
    win.a_undo.trigger()
    assert "attributes" not in c.diagram().nodes[a].props
    assert win.props._fields["attributes"].toPlainText() == ""
    dlg = dialogs.ElementDialog(c, did, a, win)
    dlg.fields["name"].setText("Kunde2")
    dlg.fields["abstract"].setChecked(True)
    dlg.apply()
    n = c.diagram().nodes[a]
    assert n.name == "Kunde2" and n.props["abstract"] is True
    b = c.create_node(did, "class", 400, 100)
    e = c.create_edge(did, "association", a, b)
    dlg = dialogs.ElementDialog(c, did, e, win)
    dlg.fields["kind"].setCurrentIndex(dlg.fields["kind"].findData("aggregation"))
    dlg.fields["target_mult"].setText("0..1")
    dlg.apply()
    assert c.diagram().edges[e].kind == "aggregation"
    assert c.diagram().edges[e].props["target_mult"] == "0..1"


def test_open_all_examples_and_save_reopen(win, tmp_path):
    for path in example_files():
        assert win.open_path(path, ask=False)
        assert win.diagram_list.count() >= 1
    out = str(tmp_path / "kopie.umls")
    win.c.create_node(win.c.current_id, "note", 0, 0, name="geändert")
    assert win._save_to(out)
    assert not win.c.is_dirty()
    data = win.c.project.to_dict()
    assert win.open_path(out, ask=False)
    assert win.c.project.to_dict() == data


def test_save_failure_keeps_dirty_and_shows_german_error(win, tmp_path):
    win.c.create_node(win.c.current_id, "class", 0, 0)
    assert not win._save_to(str(tmp_path / "fehlt" / "x.umls"))
    assert win.c.is_dirty()
    assert win.calls["error"] and win.calls["error"][0][0] == "Speichern fehlgeschlagen"
    assert "[*]" in win.windowTitle() and win.isWindowModified()


def test_close_asks_and_cancel_keeps_window(win, monkeypatch):
    win.c.create_node(win.c.current_id, "class", 0, 0)
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "cancel")
    assert not win.maybe_save()
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    assert win.maybe_save()


def test_open_corrupt_file_shows_error(win, tmp_path):
    p = tmp_path / "x.umls"
    p.write_text("kaputt", encoding="utf-8")
    assert not win.open_path(str(p), ask=False)
    assert win.calls["error"][0][0] == "Öffnen fehlgeschlagen"


def test_empty_project_placeholder(win):
    win.c.remove_diagram(win.c.current_id)
    assert win.stack.currentIndex() == 0
    assert not win.a_png.isEnabled()
    win.a_undo.trigger()
    assert win.stack.currentIndex() == 1


def test_check_model_and_background_export(win, tmp_path):
    from PySide6.QtGui import QColor, QImage
    img = QImage(200, 100, QImage.Format_RGB32)
    img.fill(QColor("red"))
    ip = str(tmp_path / "scan.png")
    img.save(ip)
    c = win.c
    c.create_node(c.current_id, "class", 0, 0, name="")
    win.load_background(ip)
    assert c.diagram().props["background"]["png_base64"]
    assert win._scene.background_item() is not None
    from umlstudio.export import export_png
    export_png(win._scene, str(tmp_path / "o.png"))
    assert win._scene.background_item().isVisible()
    win.a_undo.trigger()
    assert win._scene.background_item() is None
    win.check_model()
    assert win.issues.count() >= 1 and win.issues_dock.isVisible()


def test_autosave_writes_when_dirty(win):
    win.do_autosave()
    assert not os.path.exists(win.autosave.file)
    win.c.create_node(win.c.current_id, "class", 0, 0)
    win.do_autosave()
    assert os.path.exists(win.autosave.file)
    assert win._save_to(os.path.join(os.path.dirname(win.autosave.folder), "s.umls"))
    assert not os.path.exists(win.autosave.file)


def test_screenshot(win, tmp_path):
    path = [p for p in example_files() if p.endswith("01_class.umls")][0]
    win.open_path(path, ask=False)
    win.view.fit()
    win._scene.select_ids([n.id for n in win.c.diagram().nodes.values() if n.name == "Kunde"])
    for _ in range(3):
        QTest.qWait(20)
    img = win.grab()
    assert img.width() > 800
    out = os.environ.get("UMLSTUDIO_SCREENSHOT")
    if out:
        img.save(out)


def test_pdf_background_if_qtpdf_available(win, tmp_path):
    from umlstudio.ui.background import pdf_available
    if not pdf_available():
        pytest.skip("PySide6-Addons (QtPdf) nicht installiert")
    from umlstudio.export import export_pdf
    c = win.c
    c.create_node(c.current_id, "class", 0, 0, name="Vorlage")
    pdf = str(tmp_path / "vorlage.pdf")
    export_pdf(win._scene, pdf)
    win.load_background(pdf, page=1)
    bg = win._scene.background_item()
    assert bg is not None and bg.pixmap().width() > 100
    win.background_scale  # Aktion vorhanden


def test_app_main_starts_and_quits(tmp_path):
    import subprocess
    import sys
    env = dict(os.environ, UMLSTUDIO_QUIT_AFTER_MS="800", QT_QPA_PLATFORM="offscreen",
               HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path / "cfg"),
               XDG_DATA_HOME=str(tmp_path / "data"))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ex = os.path.join(root, "examples", "08_sequence.umls")
    r = subprocess.run([sys.executable, os.path.join(root, "run.py"), ex], env=env,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


def test_dialogs_and_palette_per_type(win):
    from umlstudio.model import catalog
    dlg = dialogs.NewDiagramDialog(win.c, win)
    dlg.type_box.setCurrentIndex(dlg.type_box.findData("sequence"))
    assert dlg.result_values() == ("sequence", "Sequenzdiagramm 1")
    assert dialogs.TextDialog("Bedienung", dialogs.SHORTCUTS, win).windowTitle() == "Bedienung"
    for dtype, t in catalog.DIAGRAM_TYPES.items():
        win.c.add_diagram(dtype)
        for k in t.nodes:
            assert win.palette.button("node", k) is not None
        for k in t.edges:
            assert win.palette.button("edge", k) is not None
        # jedes Element einmal per Maus setzen
        for i, k in enumerate(t.nodes):
            win.view.centerOn(400, 300)
            win.palette.button("node", k).click()
            click(win, 150 + (i % 4) * 180, 120 + (i // 4) * 160)
        assert len(win.c.diagram().nodes) == len(t.nodes)
    assert win.diagram_list.count() == 1 + len(catalog.DIAGRAM_TYPES)


def test_mouse_association_class_pin_and_region(win):
    from PySide6.QtWidgets import QPushButton
    c = win.c
    did = c.current_id
    win.view.centerOn(300, 200)
    a = c.create_node(did, "class", 60, 60, name="A")
    b = c.create_node(did, "class", 460, 60, name="B")
    k = c.create_node(did, "class", 260, 260, name="K")
    e = c.create_edge(did, "association", a, b)
    d = c.diagram(did)
    pts = win._scene.edge_items[e]._points
    mid = (pts[0] + pts[-1]) / 2
    win.palette.button("edge", "assoc_class_link").click()
    drag(win, (d.nodes[k].x + 40, d.nodes[k].y + 30), (mid.x(), mid.y()))
    links = [x for x in c.diagram(did).edges.values() if x.kind == "assoc_class_link"]
    assert len(links) == 1 and links[0].target == e and links[0].source == k
    # Pin per Maus an eine Aktion setzen
    ad = c.add_diagram("activity")
    act = c.create_node(ad, "action", 100, 100, name="Tun", w=160, h=60)
    win.view.centerOn(300, 200)
    win.palette.button("node", "pin").click()
    click(win, 258, 128)
    pins = [n for n in c.diagram(ad).nodes.values() if n.kind == "pin"]
    assert len(pins) == 1 and pins[0].parent == act
    # Region über die Eigenschaftsleiste hinzufügen
    sd = c.add_diagram("state")
    st = c.create_node(sd, "composite_state", 100, 100, name="Z", w=300, h=200)
    win._scene.select_ids([st])
    QTest.qWait(10)
    btns = [x for x in win.findChildren(QPushButton) if x.text().startswith("Region hinzufügen")]
    assert btns
    btns[-1].click()
    regs = [n for n in c.diagram(sd).nodes.values() if n.kind == "region"]
    assert len(regs) == 2 and all(r.parent == st for r in regs)
    win.a_undo.trigger()
    assert not [n for n in c.diagram(sd).nodes.values() if n.kind == "region"]


def test_communication_message_editor_ui(win):
    from umlstudio.model import catalog
    c = win.c
    did = c.add_diagram("communication")
    win.view.centerOn(350, 150)
    # Objekte und Link per Palette + Maus
    win.palette.button("node", "comm_object").click()
    click(win, 120, 100)
    win.palette.button("node", "comm_object").click()
    click(win, 560, 100)
    d = c.diagram(did)
    a, b = sorted(d.nodes.values(), key=lambda n: n.x)
    c.update_node(did, a.id, props={"classifier": "Steuerung"})
    c.update_node(did, b.id, props={"classifier": "Datenbank"})
    win.palette.button("edge", "comm_link").click()
    drag(win, (a.x + a.w / 2, a.y + a.h / 2), (b.x + b.w / 2, b.y + b.h / 2))
    links = [e for e in c.diagram(did).edges.values() if e.kind == "comm_link"]
    assert len(links) == 1
    link = links[0].id
    win._scene.select_ids([link])
    QTest.qWait(10)
    ed = win.props.message_editor
    assert ed is not None and ed.eid == link
    # zwei Nachrichten über die Oberfläche anlegen und bearbeiten
    ed.b_add.click()
    f = ed.fields
    f["operation"].setFocus()
    f["operation"].selectAll()
    QTest.keyClicks(f["operation"], "pruefeValiditaet")
    f["arguments"].setFocus()                      # Fokuswechsel = übernehmen
    QTest.keyClicks(f["arguments"], "daten")
    f["result"].setFocus()
    QTest.keyClicks(f["result"], "status")
    f["number"].setFocus()
    f["number"].selectAll()
    QTest.keyClicks(f["number"], "1.2.1")
    f["condition"].setFocus()
    ed = win.props.message_editor
    m = catalog.link_messages(c.diagram(did).edges[link])[0]
    assert catalog.message_label(m) == "1.2.1: status := pruefeValiditaet(daten)"
    assert ed.preview.text() == "1.2.1: status := pruefeValiditaet(daten)"
    ed.b_add.click()
    ed = win.props.message_editor
    ed.direction.setCurrentIndex(1)                # Datenbank → Steuerung
    ed.call.setCurrentIndex(1)                     # asynchron
    ed.iteration.setChecked(True)
    ms = catalog.link_messages(c.diagram(did).edges[link])
    assert len(ms) == 2 and ms[1]["direction"] == "backward" and ms[1]["kind"] == "async"
    assert ms[1]["iteration"] is True and ms[1]["number"] == "2"
    assert ed.list.count() == 2 and ed.list.item(1).text().startswith("←")
    assert "Datenbank" in ed.direction.itemText(1).split("→")[0]
    # Pfeile auf der Zeichenfläche: Klick wählt die Nachricht im Editor
    it = win._scene.edge_items[link]
    lay = {x["id"]: x for x in it.messages()}
    first = ms[0]["id"]
    click(win, lay[first]["rect"].center().x(), lay[first]["rect"].center().y())
    QTest.qWait(10)
    assert win._scene.selected_ids() == [link]
    assert win.props.message_editor.current == first
    # Reihenfolge, Entfernen, Undo/Redo über die Menüaktionen
    win.props.message_editor.b_down.click()
    assert [x["id"] for x in catalog.link_messages(c.diagram(did).edges[link])][1] == first
    win.props.message_editor.b_del.click()
    assert len(catalog.link_messages(c.diagram(did).edges[link])) == 1
    win.a_undo.trigger()
    assert len(catalog.link_messages(c.diagram(did).edges[link])) == 2
    assert win.props.message_editor.list.count() == 2      # Liste folgt dem Undo
    win.a_redo.trigger()
    assert win.props.message_editor.list.count() == 1
    # Löschen des Links entfernt die Nachrichten, Undo stellt sie wieder her
    c.delete_elements(did, [link])
    assert link not in c.diagram(did).edges
    win.a_undo.trigger()
    assert len(catalog.link_messages(c.diagram(did).edges[link])) == 1


def test_timing_ui_palette_table_and_drag(win):
    from umlstudio.model import timing as tm
    c = win.c
    did = c.add_diagram("timing")
    win.view.centerOn(400, 200)
    win.palette.button("node", "timing_frame").click()
    click(win, 60, 40)
    d = c.diagram(did)
    fr = [n for n in d.nodes.values() if n.kind == "timing_frame"][0]
    for kind in ("timing_state_lane", "timing_value_lane"):
        win.palette.button("node", kind).click()
        click(win, fr.x + 300, fr.y + fr.h - 60)
    d = c.diagram(did)
    st = [n for n in d.nodes.values() if n.kind == "timing_state_lane"][0]
    va = [n for n in d.nodes.values() if n.kind == "timing_value_lane"][0]
    assert st.parent == fr.id and va.parent == fr.id and st.w == va.w == fr.w
    # Zeitachse über das Zahlenfeld ändern; ungültige Eingabe wird verworfen
    win._scene.select_ids([fr.id])
    QTest.qWait(10)
    f = win.props._fields["t_end"]
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, "abc")
    win.props._fields["tick"].setFocus()
    assert tm.axis(c.diagram(did).nodes[fr.id])["t_end"] == 100
    f = win.props._fields["t_end"]
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, "200")
    win.props._fields["tick"].setFocus()
    assert c.diagram(did).nodes[fr.id].props["t_end"] == 200
    # Wechseltabelle der Zustandslinie
    win._scene.select_ids([st.id])
    QTest.qWait(10)
    tab = win.props.change_table
    assert tab is not None and tab.table.rowCount() == 1
    tab.b_add.click()
    tab = win.props.change_table
    assert tab.table.rowCount() == 2
    tab.table.item(1, 0).setText("40")
    tab = win.props.change_table
    tab.table.item(1, 2).setText("einschalten")
    ch = tm.changes(c.diagram(did).nodes[st.id])
    assert [(x["t"], x["value"], x.get("event")) for x in ch] == \
        [(0.0, "AUS", None), (40.0, "AN", "einschalten")]
    tab = win.props.change_table
    tab.table.item(1, 1).setText("HALB")                  # unbekannter Zustand
    tab = win.props.change_table
    assert "HALB" in tab.error.text()
    assert tm.changes(c.diagram(did).nodes[st.id])[1]["value"] == "AN"
    assert tab.table.item(1, 1).text() == "AN"
    tab.table.item(1, 0).setText("nan")
    assert tm.changes(c.diagram(did).nodes[st.id])[1]["t"] == 40.0
    win.a_undo.trigger()
    assert tm.changes(c.diagram(did).nodes[st.id])[1].get("event") is None
    c.undo_stack.redo()
    # Nachricht per Maus ziehen: Sende-/Empfangszeit aus der x-Position
    F = c.diagram(did).nodes[fr.id]
    st, va = c.diagram(did).nodes[st.id], c.diagram(did).nodes[va.id]
    win.palette.button("edge", "timing_msg").click()
    drag(win, (tm.t_to_x(F, 40), st.y + st.h / 2), (tm.t_to_x(F, 60), va.y + va.h / 2))
    msgs = [e for e in c.diagram(did).edges.values() if e.kind == "timing_msg"]
    assert len(msgs) == 1
    assert msgs[0].props["send"] == pytest.approx(40, abs=2)
    assert msgs[0].props["receive"] == pytest.approx(60, abs=2)
    win.palette.button("edge", "timing_duration").click()
    drag(win, (tm.t_to_x(F, 40), st.y + st.h / 2), (tm.t_to_x(F, 80), va.y + va.h / 2))
    durs = [e for e in c.diagram(did).edges.values() if e.kind == "timing_duration"]
    assert len(durs) == 1 and durs[0].source == durs[0].target == st.id
    assert (durs[0].props["t1"], durs[0].props["t2"]) == (pytest.approx(40, abs=2),
                                                          pytest.approx(80, abs=2))
    win._scene.select_ids([durs[0].id])
    QTest.qWait(10)
    assert "max" in win.props._fields


def test_interaction_overview_ui(win):
    from umlstudio.model import overview as ov
    c = win.c
    seq = c.add_diagram("sequence", "Login")
    a = c.create_node(seq, "lifeline", 40, 30, name="web", h=200)
    b = c.create_node(seq, "lifeline", 240, 30, name="auth", h=200)
    c.create_edge(seq, "sync_msg", a, b, "pruefe()", {"y": 110})
    com = c.add_diagram("communication", "Bestellung")
    did = c.add_diagram("interaction_overview")
    assert c.current_id == did
    win.view.centerOn(300, 200)
    win.palette.button("node", "io_ref").click()
    click(win, 150, 100)
    win.palette.button("node", "io_inline").click()
    click(win, 150, 260)
    d = c.diagram(did)
    ref = [n for n in d.nodes.values() if n.kind == "io_ref"][0]
    inl = [n for n in d.nodes.values() if n.kind == "io_inline"][0]
    # Ziel über die Auswahlliste „Ziel-Diagramm“ wählen (Tastatur auf der Combobox)
    win._scene.select_ids([ref.id])
    QTest.qWait(10)
    ed = win.props.target_editor
    assert ed is not None and ed.combo.itemText(0).startswith("– kein Diagramm")
    texts = [ed.combo.itemText(i) for i in range(ed.combo.count())]
    assert texts[1] == "Login  (Sequenzdiagramm)" and texts[2].startswith("Bestellung")
    assert not ed.b_open.isEnabled()
    ed.combo.setFocus()
    QTest.keyClick(ed.combo, Qt.Key_Down)
    QTest.qWait(10)
    assert c.diagram(did).nodes[ref.id].props.get("target") == seq
    ed = win.props.target_editor
    assert "verknüpft" in ed.status.text() and ed.b_open.isEnabled()
    QTest.keyClick(ed.combo, Qt.Key_Down)
    assert c.diagram(did).nodes[ref.id].props.get("target") == com
    win.a_undo.trigger()
    assert c.diagram(did).nodes[ref.id].props.get("target") == seq
    # „Ziel-Diagramm öffnen“
    win._scene.select_ids([ref.id])
    QTest.qWait(10)
    win.props.target_editor.b_open.click()
    assert c.current_id == seq and win._scene.diagram.id == seq
    c.set_current(did)
    # Umbenennen des Ziels über die Diagrammliste → Beschriftung und Auswahl folgen
    for i in range(win.diagram_list.count()):
        it = win.diagram_list.item(i)
        if it.data(Qt.UserRole) == seq:
            it.setText("Anmeldung")
    assert c.project.diagram(seq).name == "Anmeldung"
    c.set_current(did)
    win._scene.select_ids([ref.id])
    QTest.qWait(10)
    assert ov.label(c.project, c.diagram(did).nodes[ref.id]) == "Anmeldung"
    assert win.props.target_editor.combo.currentText().startswith("Anmeldung")
    # Inline: Ziel wählen, Vorschau zeichnet echten Inhalt; Doppelklick öffnet das Ziel
    win._scene.select_ids([inl.id])
    QTest.qWait(10)
    ed = win.props.target_editor
    ed.combo.setFocus()
    QTest.keyClick(ed.combo, Qt.Key_Down)
    assert c.diagram(did).nodes[inl.id].props.get("target") == seq
    win._scene.clearSelection()
    img = win.view.grab()
    assert img.width() > 100
    n = c.diagram(did).nodes[inl.id]
    p = vp(win, n.x + n.w / 2, n.y + n.h / 2)
    QTest.mouseDClick(win.view.viewport(), Qt.LeftButton, Qt.NoModifier, p)
    QTest.qWait(10)
    assert c.current_id == seq
    # Ziel löschen → Warnung im Eigenschaftsbereich, Undo stellt die Verknüpfung her
    c.remove_diagram(seq)
    c.set_current(did)
    win._scene.select_ids([ref.id])
    QTest.qWait(10)
    ed = win.props.target_editor
    assert "fehlt" in ed.status.text() and ed.combo.currentText().startswith("⚠ fehlt")
    c.undo_stack.undo()
    c.set_current(did)
    win._scene.select_ids([ref.id])
    QTest.qWait(10)
    assert "verknüpft" in win.props.target_editor.status.text()
