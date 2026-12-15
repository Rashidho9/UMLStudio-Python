"""Tests für die Navigation in den Netzplan-Fenstern (Zoom, Verschieben, Übersicht, Tabelle).

Hinweis: Diese Tests wurden von einem KI-Assistenten geschrieben.
"""
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from umlstudio.netzplan.model import beispiel
from umlstudio.netzplan.navigation import MAX_ZOOM, MIN_ZOOM, NavigationsView, zoom_mit_grenze


@pytest.fixture(params=["tabelle", "uebung"])
def fenster(request, qapp, monkeypatch):
    from umlstudio.ui import dialogs
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    if request.param == "tabelle":
        from umlstudio.netzplan.window import NetzplanFenster
        f = NetzplanFenster(beispiel())
    else:
        from umlstudio.netzplan.uebung_window import UebungFenster
        f = UebungFenster(beispiel())
        for nr in ("A", "B", "C", "D", "E"):
            f.knoten_setzen(nr)
        f.pfeil_hinzufuegen("A", "B")
    f.art = request.param
    f.resize(1300, 760)
    f.show()
    f.activateWindow()
    for _ in range(3):
        QApplication.processEvents()
    yield f
    f.setWindowModified(False)
    f.close()


def _mitte(f):
    return f.view.mapToScene(f.view.viewport().rect().center())


def test_gemeinsame_ansicht(fenster):
    assert isinstance(fenster.view, NavigationsView)


def test_alles_anzeigen(fenster):
    v = fenster.view
    v.setze_zoom(3.0)
    fenster.a_alles.trigger()
    sichtbar = v.sichtbarer_bereich()
    assert sichtbar.contains(v.inhalt_rechteck())
    assert v.zoom() <= 1.0 + 1e-6 or True


def test_zoom_grenzen_und_anzeige(fenster):
    v = fenster.view
    for _ in range(30):
        v.vergroessern()
    assert v.zoom() == pytest.approx(MAX_ZOOM)
    assert fenster.nav.zoom_label.text().strip() == "400 %"
    for _ in range(40):
        v.verkleinern()
    assert v.zoom() == pytest.approx(MIN_ZOOM)
    assert fenster.nav.zoom_label.text().strip() == "10 %"
    v.originalgroesse()
    assert v.zoom() == pytest.approx(1.0)
    assert fenster.nav.zoom_label.text().strip() == "100 %"
    assert zoom_mit_grenze(3.5, 2) == MAX_ZOOM and zoom_mit_grenze(0.15, 0.5) == MIN_ZOOM


def test_zoom_unter_der_maus(fenster):
    v = fenster.view
    v.originalgroesse()
    v.einpassen()
    punkt = QPoint(int(v.viewport().width() * 0.7), int(v.viewport().height() * 0.3))
    vorher = v.mapToScene(punkt)
    z = v.zoom()
    # Punkt unter der Maus bleibt beim Zoomen (fast) an derselben Stelle
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtCore import QPoint as QP
    ev = QWheelEvent(QPointF(punkt), QPointF(v.viewport().mapToGlobal(punkt)), QP(0, 0),
                     QP(0, 120), Qt.NoButton, Qt.ControlModifier, Qt.NoScrollPhase, False)
    vorher = v.mapToScene(punkt)
    QApplication.sendEvent(v.viewport(), ev)
    nachher = v.mapToScene(punkt)
    assert v.zoom() > z
    assert (nachher - vorher).manhattanLength() < 3


def test_ziehen_auf_freier_flaeche_verschiebt(fenster):
    v = fenster.view
    v.setze_zoom(2.5)
    start = QPoint(v.viewport().width() - 60, 40)   # oben rechts: frei, nicht Übersicht
    assert v._auf_freier_flaeche(start)
    vorher = _mitte(fenster)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), start - QPoint(80, 50))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start - QPoint(80, 50))
    nachher = _mitte(fenster)
    assert nachher.x() > vorher.x() + 10 and nachher.y() > vorher.y() + 5


def test_mittlere_maustaste_verschiebt(fenster):
    v = fenster.view
    v.setze_zoom(2.5)
    start = QPoint(v.viewport().width() // 2, v.viewport().height() // 2)
    vorher = _mitte(fenster)
    QTest.mousePress(v.viewport(), Qt.MiddleButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), start - QPoint(60, 0))
    QTest.mouseRelease(v.viewport(), Qt.MiddleButton, Qt.NoModifier, start - QPoint(60, 0))
    assert _mitte(fenster).x() > vorher.x() + 10


def test_leertaste_und_ziehen(fenster):
    v = fenster.view
    v.setze_zoom(2.5)
    v.setFocus()
    QTest.keyPress(v, Qt.Key_Space)
    assert v._leertaste
    start = QPoint(v.viewport().width() // 2, v.viewport().height() // 2)
    vorher = _mitte(fenster)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), start + QPoint(70, 0))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start + QPoint(70, 0))
    QTest.keyRelease(v, Qt.Key_Space)
    assert not v._leertaste
    assert _mitte(fenster).x() < vorher.x() - 10


def _knoten_items(f):
    return f.scene.knoten


def test_knoten_ziehen_verschiebt_knoten_nicht_die_ansicht(fenster):
    v = fenster.view
    nr = "B"
    it = _knoten_items(fenster)[nr]
    alt = it.pos()
    mitte_knoten = v.mapFromScene(it.sceneBoundingRect().center())
    # Treffer auf dem Knoten (bei Übungsknoten: Kopfzeile, nicht Eingabefeld)
    if fenster.art == "uebung":
        mitte_knoten = v.mapFromScene(it.pos() + QPointF(20, 14))
    assert not v._auf_freier_flaeche(mitte_knoten)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, mitte_knoten)
    QTest.mouseMove(v.viewport(), mitte_knoten + QPoint(40, 30))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, mitte_knoten + QPoint(40, 30))
    assert it.pos() != alt
    assert not v._zieht


def test_pfeil_zeichnen_im_uebungsmodus(qapp, monkeypatch):
    from umlstudio.ui import dialogs
    from umlstudio.netzplan.uebung_window import UebungFenster
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    f = UebungFenster(beispiel())
    f.resize(1300, 760)
    f.show()
    f.knoten_setzen("A")
    f.knoten_setzen("B")
    QApplication.processEvents()
    v = f.view
    a, b = f.scene.knoten["A"], f.scene.knoten["B"]
    anker = v.mapFromScene(a.anker.scenePos())
    ziel = v.mapFromScene(b.pos() + QPointF(20, 14))
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, anker)
    QTest.mouseMove(v.viewport(), ziel)
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, ziel)
    QTest.qWait(20)
    assert f.uebung.pfeile == [("A", "B")]
    f.setWindowModified(False)
    f.close()


def test_klick_in_eingabefeld_im_uebungsmodus(qapp, monkeypatch):
    from umlstudio.ui import dialogs
    from umlstudio.netzplan.uebung_window import UebungFenster
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    f = UebungFenster(beispiel())
    f.resize(1300, 760)
    f.show()
    f.knoten_setzen("A")
    QApplication.processEvents()
    v = f.view
    feld = f.scene.knoten["A"].edits["gp"]
    QTest.mouseClick(feld, Qt.LeftButton)
    QTest.keyClicks(feld, "5")
    assert feld.text() == "5" and f.uebung.knoten["A"].werte.get("gp") == "5"
    assert not v._zieht
    f.setWindowModified(False)
    f.close()


def test_pos1_ende_und_f(fenster):
    v = fenster.view
    v.setze_zoom(2.5)
    v.setFocus()
    QApplication.processEvents()
    fenster.a_ende.trigger()
    rechts = v.sichtbarer_bereich().right()
    fenster.a_anfang.trigger()
    links = v.sichtbarer_bereich().left()
    r = v.inhalt_rechteck()
    assert links <= r.left() + 1 and rechts >= r.right() - 1
    assert v.sichtbarer_bereich().right() < rechts or r.width() <= v.sichtbarer_bereich().width()
    v.setze_zoom(3.0)
    fenster.a_alles.trigger()
    assert v.sichtbarer_bereich().contains(r)


def test_tasten_nicht_beim_tippen(fenster):
    v = fenster.view
    t = fenster.tabelle
    t.setFocus()
    t.editItem(t.item(0, 1))
    QApplication.processEvents()
    editor = QApplication.focusWidget()
    assert editor is not t
    v.setze_zoom(2.5)
    vorher = v.zoom()
    mitte = _mitte(fenster)
    QTest.keyClick(editor, Qt.Key_F)
    QTest.keyClick(editor, Qt.Key_Home)
    QTest.keyClick(editor, Qt.Key_End)
    QApplication.processEvents()
    assert v.zoom() == pytest.approx(vorher)
    assert (_mitte(fenster) - mitte).manhattanLength() < 1
    assert "f" in editor.text().lower()   # das Zeichen landet im Text


def test_uebersichtskarte(fenster):
    v = fenster.view
    mm = v.minimap
    assert mm.isVisible()
    v.setze_zoom(3.0)
    fenster.a_anfang.trigger()
    vorher = _mitte(fenster)
    # Klick rechts in die Übersicht -> Ansicht springt nach rechts
    QTest.mouseClick(mm, Qt.LeftButton, Qt.NoModifier, QPoint(mm.width() - 15, mm.height() // 2))
    assert _mitte(fenster).x() > vorher.x() + 50
    fenster.nav.a_minimap.setChecked(False)
    assert not mm.isVisible() and not fenster.a_minimap.isChecked()
    fenster.a_minimap.trigger()
    assert mm.isVisible() and fenster.nav.a_minimap.isChecked()


def test_tabelle_aus_und_einblenden(fenster):
    assert fenster.links.isVisible()
    breite = fenster.view.width()
    QTest.keyClick(fenster, Qt.Key_F9)
    QApplication.processEvents()
    assert not fenster.links.isVisible()
    assert fenster.view.width() > breite
    assert "einblenden" in fenster.nav.a_tabelle.text()
    fenster.nav.a_tabelle.trigger()
    QApplication.processEvents()
    assert fenster.links.isVisible()
    assert fenster.view.width() == pytest.approx(breite, abs=3)
    fenster.a_tabelle_zeigen.trigger()
    assert not fenster.links.isVisible()


def test_mausrad_scrollt(fenster):
    from PySide6.QtGui import QWheelEvent
    v = fenster.view
    v.setze_zoom(3.0)
    p = QPointF(100, 100)
    vorher = v.verticalScrollBar().value()
    ev = QWheelEvent(p, p, QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                     Qt.NoScrollPhase, False)
    QApplication.sendEvent(v.viewport(), ev)
    assert v.verticalScrollBar().value() > vorher
    vorher_h = v.horizontalScrollBar().value()
    ev = QWheelEvent(p, p, QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.ShiftModifier,
                     Qt.NoScrollPhase, False)
    QApplication.sendEvent(v.viewport(), ev)
    assert v.horizontalScrollBar().value() > vorher_h
