"""Tests für die Registerkarten-Integration (Tabs) von Netzplan und Übungsmodus im Hauptfenster."""
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import pytest

from umlstudio.persistence.autosave import AutosaveManager
from umlstudio.ui import dialogs
from umlstudio.ui.main_window import MainWindow


@pytest.fixture
def hauptfenster(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    w = MainWindow(autosave=AutosaveManager(str(tmp_path / "auto")), settings=settings)
    w.resize(1300, 820)
    w.show()
    QTest.qWaitForWindowExposed(w)
    yield w
    w.c.undo_stack.setClean()
    w.c._forced_dirty = False
    for i in range(1, w.tabs.count()):
        tab = w.tabs.widget(i)
        if hasattr(tab, "setWindowModified"):
            tab.setWindowModified(False)
    w.close()


def test_netzplan_oeffnet_als_tab_ohne_zweites_fenster(hauptfenster):
    w = hauptfenster
    assert w.tabs.count() == 1
    assert w.tabs.tabText(0) == "UML"
    assert all(d.isVisible() for d in w.docks)

    nf = w.open_netzplan()
    assert not nf.isWindow()
    assert nf.als_tab is True
    assert w.tabs.count() == 2
    assert w.tabs.currentWidget() is nf
    assert nf.isVisible()
    # UML-Docks und Haupt-Toolbar ausgeblendet, damit Netzplan vollen Platz hat
    assert all(not d.isVisible() for d in w.docks)
    assert not w.main_toolbar.isVisible()
    # Nur ein sichtbares Top-Level-Fenster (das Hauptfenster)
    top_visible = [t for t in QApplication.topLevelWidgets() if t.isVisible() and t.isWindow()]
    assert top_visible == [w]

    # Erneutes Öffnen wechselt auf den bestehenden Netzplan-Tab statt Duplikat
    w.tabs.setCurrentIndex(0)
    assert all(d.isVisible() for d in w.docks)
    assert w.main_toolbar.isVisible()
    nf2 = w.open_netzplan()
    assert nf2 is nf
    assert w.tabs.count() == 2
    assert w.tabs.currentWidget() is nf


def test_uebungsmodus_aus_netzplan_tab_oeffnet_ebenfalls_als_tab(hauptfenster):
    w = hauptfenster
    nf = w.open_netzplan()
    nf.beispiel_laden()
    uf = nf.uebung_oeffnen()
    assert not uf.isWindow()
    assert uf.als_tab is True
    assert w.tabs.count() == 3
    assert w.tabs.currentWidget() is uf
    assert uf.tabelle.rowCount() == 10
    top_visible = [t for t in QApplication.topLevelWidgets() if t.isVisible() and t.isWindow()]
    assert top_visible == [w]


def test_tab_titel_aendert_sich_bei_bearbeitung_und_speichern(hauptfenster, tmp_path):
    w = hauptfenster
    nf = w.open_netzplan()
    idx = w.tabs.indexOf(nf)
    assert w.tabs.tabText(idx) == "Netzplan – Neuer Netzplan"

    nf.vorgang_hinzufuegen()
    assert w.tabs.tabText(idx).endswith(" *")

    ziel = str(tmp_path / "projekt.netz.json")
    assert nf.speichern_nach(ziel)
    assert w.tabs.tabText(idx) == "Netzplan – projekt.netz.json"


def test_tab_schliessen_und_ungespeicherte_aenderungen(hauptfenster, monkeypatch):
    w = hauptfenster
    # UML-Tab (Index 0) darf nicht geschlossen werden
    w._close_tab(0)
    assert w.tabs.count() == 1

    nf = w.open_netzplan()
    nf.vorgang_hinzufuegen()
    idx = w.tabs.indexOf(nf)

    # Abbrechen hält den Tab offen
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "cancel")
    w.tabs.tabCloseRequested.emit(idx)
    assert w.tabs.count() == 2
    assert w.tabs.indexOf(nf) == idx

    # Verwerfen schließt den Tab sauber
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    w.tabs.tabCloseRequested.emit(idx)
    assert w.tabs.count() == 1
    assert w.tabs.currentWidget() is w.stack
    assert all(d.isVisible() for d in w.docks)


def test_hauptfenster_schliessen_fragt_bei_ungespeichertem_netzplan_tab(hauptfenster, monkeypatch):
    w = hauptfenster
    nf = w.open_netzplan()
    nf.vorgang_hinzufuegen()
    w.tabs.setCurrentIndex(0)  # Zurück auf UML wechseln

    abfragen = []
    monkeypatch.setattr(dialogs, "ask_save_changes",
                        lambda p, n: (abfragen.append(n), "cancel")[1])
    assert not w.close()
    assert abfragen == [nf.netz.name]
    assert w.tabs.currentWidget() is nf  # Hat auf den ungespeicherten Tab gewechselt

    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    assert w.close()


def test_tastenkuerzel_und_aktionen_im_netzplan_tab(hauptfenster):
    w = hauptfenster
    assert w.a_save.isEnabled()
    nf = w.open_netzplan()
    # UML-Aktionen sind deaktiviert, solange Netzplan-Tab aktiv ist (keine Shortcut-Kollision)
    assert not w.a_save.isEnabled()
    assert not w.a_help.isEnabled()
    assert w.a_netzplan.isEnabled()
    assert w.a_netzuebung.isEnabled()

    # F9 schaltet Tabelle im eingebetteten Netzplan-Tab um
    assert nf.links.isVisible()
    QTest.keyClick(nf.view, Qt.Key_F9)
    QApplication.processEvents()
    assert not nf.links.isVisible()
    QTest.keyClick(nf.view, Qt.Key_F9)
    QApplication.processEvents()
    assert nf.links.isVisible()

    # Zurück auf UML: UML-Aktionen wieder aktiv
    w.tabs.setCurrentIndex(0)
    assert w.a_save.isEnabled()
    assert w.a_help.isEnabled()
