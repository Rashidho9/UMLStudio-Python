"""Tests für den Netzplan (Berechnung, Prüfung, Speichern, Zeichnen, Export).

Hinweis: Diese Tests wurden von einem KI-Assistenten geschrieben.
"""
import json
import os

import pytest

from tests.conftest import EXAMPLES
from umlstudio.netzplan.model import (Netzplan, NetzplanFehler, Vorgang, beispiel, fmt, lade,
                                      speichere, vorgaenger_liste, zahl)


def _plan(*daten):
    return Netzplan("Test", [Vorgang(n, n, d, list(v)) for n, d, v in daten])


# ---------------------------------------------------------------- Berechnung
def test_beispiel_projektdauer_und_kritischer_pfad():
    b = beispiel().berechne()
    assert b.projektdauer == 33
    assert b.kritischer_pfad == ["A", "B", "C", "D", "G", "H", "I"]


@pytest.mark.parametrize("nr, faz, fez, saz, sez, gp, fp", [
    ("A", 0, 0, 0, 0, 0, 0),
    ("B", 0, 3, 0, 3, 0, 0),
    ("C", 3, 7, 3, 7, 0, 0),
    ("D", 7, 28, 7, 28, 0, 0),
    ("E", 0, 15, 18, 33, 18, 18),
    ("F", 7, 14, 23, 30, 16, 0),
    ("6a", 14, 17, 30, 33, 16, 16),
    ("G", 28, 29, 28, 29, 0, 0),
    ("H", 29, 33, 29, 33, 0, 0),
    ("I", 33, 33, 33, 33, 0, 0),
])
def test_beispiel_alle_werte(nr, faz, fez, saz, sez, gp, fp):
    e = beispiel().berechne().werte[nr]
    assert (e.faz, e.fez, e.saz, e.sez, e.gp, e.fp) == (faz, fez, saz, sez, gp, fp)
    assert e.kritisch == (gp == 0)


def test_pfeile_kritisch():
    b = beispiel().berechne()
    assert b.pfeil_kritisch("C", "D")
    assert not b.pfeil_kritisch("C", "F")
    assert not b.pfeil_kritisch("A", "E")


def test_spalten_fuer_layout():
    b = beispiel().berechne()
    assert b.ebene["A"] == 0 and b.ebene["E"] == 1 and b.ebene["D"] == 3
    assert b.ebene["I"] == 6   # längster Weg A-B-C-D-G-H-I


def test_kommazahlen():
    b = _plan(("A", 1.5, []), ("B", 2, ["A"])).berechne()
    assert b.projektdauer == 3.5
    assert fmt(3.5) == "3,5" and fmt(4.0) == "4"
    assert zahl("2,5") == 2.5


def test_mehrere_startknoten():
    b = _plan(("A", 2, []), ("B", 5, []), ("C", 1, ["A", "B"])).berechne()
    assert b.werte["C"].faz == 5
    assert b.werte["A"].gp == 3 and b.werte["A"].fp == 3
    assert b.kritischer_pfad == ["B", "C"]


# ---------------------------------------------------------------- Prüfung
def test_fehler_unbekannter_vorgaenger():
    with pytest.raises(NetzplanFehler, match="Vorgänger „X“ existiert nicht"):
        _plan(("A", 1, []), ("B", 1, ["X"])).berechne()


def test_fehler_zyklus():
    with pytest.raises(NetzplanFehler, match="Kreis") as info:
        _plan(("A", 1, []), ("B", 1, ["A", "D"]), ("C", 1, ["B"]), ("D", 1, ["C"])).berechne()
    assert "B" in str(info.value) and "C" in str(info.value) and "D" in str(info.value)


def test_fehler_negative_dauer():
    with pytest.raises(NetzplanFehler, match="nicht negativ"):
        _plan(("A", -2, [])).berechne()


def test_fehler_doppelt_und_selbst_und_leer():
    assert any("mehrfach" in f for f in _plan(("A", 1, []), ("A", 2, [])).pruefe())
    assert any("eigener Vorgänger" in f for f in _plan(("A", 1, ["A"])).pruefe())
    assert Netzplan().pruefe() == ["Der Netzplan enthält noch keine Vorgänge."]
    with pytest.raises(NetzplanFehler, match="keine Zahl"):
        zahl("drei")


def test_vorgaenger_liste():
    assert vorgaenger_liste("E, H; 6a") == ["E", "H", "6a"]
    assert vorgaenger_liste("") == []


# ---------------------------------------------------------------- Datei
def test_speichern_und_laden(tmp_path):
    netz = beispiel()
    netz.vorgaenge[1].x, netz.vorgaenge[1].y = 100.0, 50.0
    pfad = str(tmp_path / "plan.netz.json")
    speichere(netz, pfad)
    neu = lade(pfad)
    assert neu.to_dict() == netz.to_dict()
    assert neu.berechne().projektdauer == 33


def test_laden_fehler(tmp_path):
    p = tmp_path / "x.netz.json"
    p.write_text("{kaputt", encoding="utf-8")
    with pytest.raises(NetzplanFehler, match="beschädigt"):
        lade(str(p))
    p.write_text(json.dumps({"format": "etwas"}), encoding="utf-8")
    with pytest.raises(NetzplanFehler, match="keine Netzplan-Datei"):
        lade(str(p))
    with pytest.raises(NetzplanFehler, match="nicht gefunden"):
        lade(str(tmp_path / "fehlt.netz.json"))


def test_beispieldatei():
    netz = lade(os.path.join(EXAMPLES, "netzplan_beispiel.netz.json"))
    assert netz.berechne().projektdauer == 33


# ---------------------------------------------------------------- Oberfläche (offscreen)
@pytest.fixture
def fenster(qapp, monkeypatch):
    from umlstudio.ui import dialogs
    from umlstudio.netzplan.window import NetzplanFenster
    meldungen = []
    monkeypatch.setattr(dialogs, "error", lambda p, t, m: meldungen.append((t, m)))
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    f = NetzplanFenster(beispiel())
    f.meldungen = meldungen
    yield f
    f.setWindowModified(False)
    f.close()


def test_fenster_zeichnet_beispiel(fenster):
    sc = fenster.scene
    assert len(sc.knoten) == 10
    assert len(sc.pfeile) == 11
    assert sc.knoten["D"].kritisch and not sc.knoten["E"].kritisch
    assert sc.knoten["F"].texte["gp"] == "16" and sc.knoten["F"].texte["fp"] == "0"
    assert sum(1 for p in sc.pfeile if p.kritisch) == 6
    assert "33" in fenster.ergebnis.text()
    # automatische Anordnung: Spalten von links nach rechts
    assert sc.knoten["A"].pos().x() < sc.knoten["B"].pos().x() < sc.knoten["C"].pos().x()


def test_fenster_korrigieren(fenster):
    zeile_d = [v.nr for v in fenster.netz.vorgaenge].index("D")
    fenster.setze_zelle(zeile_d, 2, "23")          # D dauert 2 Tage länger
    assert fenster.berechnung.projektdauer == 35
    assert fenster.isWindowModified()
    fenster.setze_zelle(zeile_d, 3, "X")           # unbekannter Vorgänger
    assert fenster.berechnung is None
    assert "existiert nicht" in fenster.fehler.text()
    fenster.setze_zelle(zeile_d, 3, "C")
    assert fenster.berechnung is not None and fenster.fehler.text() == ""
    fenster.setze_zelle(zeile_d, 2, "abc")         # ungültige Zahl: alter Wert bleibt
    assert "keine Zahl" in fenster.fehler.text()
    assert fenster.tabelle.item(zeile_d, 2).text() == "23"


def test_fenster_umbenennen_hinzufuegen_loeschen(fenster):
    zeile_c = [v.nr for v in fenster.netz.vorgaenge].index("C")
    fenster.setze_zelle(zeile_c, 0, "C1")          # Verweise in D und F wandern mit
    assert fenster.netz.finde("D").vorgaenger == ["C1"]
    assert fenster.berechnung.projektdauer == 33
    fenster.tabelle.selectRow(len(fenster.netz.vorgaenge) - 1)
    fenster.vorgang_hinzufuegen()
    neu = fenster.netz.vorgaenge[-1]
    assert neu.vorgaenger == ["I"] and fenster.berechnung.projektdauer == 34
    fenster.tabelle.clearSelection()
    fenster.tabelle.selectRow(len(fenster.netz.vorgaenge) - 1)
    fenster.vorgang_loeschen()
    assert fenster.netz.finde(neu.nr) is None and fenster.berechnung.projektdauer == 33


def test_fenster_verschieben_und_anordnen(fenster):
    it = fenster.scene.knoten["E"]
    it.setPos(500, 600)
    fenster.scene._verschoben(it)                  # wie Maus loslassen
    v = fenster.netz.finde("E")
    assert (v.x, v.y) == (500, 600)
    fenster.neu_berechnen()
    assert fenster.scene.knoten["E"].pos().x() == 500   # Position bleibt erhalten
    fenster.automatisch_anordnen()
    assert v.x is None and fenster.scene.knoten["E"].pos().x() != 500


def test_fenster_speichern_laden_export(fenster, tmp_path):
    pfad = str(tmp_path / "plan.netz.json")
    assert fenster.speichern_nach(pfad)
    assert not fenster.isWindowModified()
    assert fenster.oeffnen(pfad)
    assert fenster.berechnung.projektdauer == 33
    for fmt_, magic in (("png", b"\x89PNG"), ("svg", b"<?xml"), ("pdf", b"%PDF-")):
        out = str(tmp_path / f"plan.{fmt_}")
        assert fenster.exportiere_nach(fmt_, out)
        assert open(out, "rb").read(len(magic)) == magic
    assert fenster.meldungen == []


def test_png_hat_rote_und_dunkle_pixel(fenster, tmp_path):
    from PySide6.QtGui import QImage
    out = str(tmp_path / "plan.png")
    fenster.exportiere_nach("png", out)
    img = QImage(out)
    rot = dunkel = 0
    for x in range(0, img.width(), 3):
        for y in range(0, img.height(), 3):
            c = img.pixelColor(x, y)
            if c.red() > 150 and c.green() < 60 and c.blue() < 60:
                rot += 1
            elif c.lightness() < 100:
                dunkel += 1
    assert rot > 50 and dunkel > 50


def test_hauptfenster_hat_menuepunkt(qapp, tmp_path):
    from PySide6.QtCore import QSettings
    from umlstudio.persistence.autosave import AutosaveManager
    from umlstudio.ui.main_window import MainWindow
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    w = MainWindow(autosave=AutosaveManager(str(tmp_path / "auto")), settings=settings)
    assert "Netzplan" in w.a_netzplan.text()
    w.show()
    f = w.open_netzplan()
    assert not f.isWindow()
    assert f.isVisible() and f in w._netzplan_fenster
    assert w.tabs.currentWidget() is f
    f.close()
    assert w.tabs.count() == 1 and w.tabs.currentWidget() is w.stack
    w.c.dirty = False
    w.close()
