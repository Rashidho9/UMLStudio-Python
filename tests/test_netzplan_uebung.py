"""Tests für den Netzplan-Übungsmodus.

Hinweis: Diese Tests wurden von einem KI-Assistenten geschrieben.
"""
import pytest

from umlstudio.netzplan.model import NetzplanFehler, beispiel, fmt
from umlstudio.netzplan.uebung import (FALSCH, FELDER, LEER, LOESUNG, RICHTIG, Uebung,
                                       lade_uebung, soll_pfeile, speichere_uebung,
                                       zufallsaufgabe)


def _alles_gezeichnet():
    u = Uebung(beispiel())
    for i, v in enumerate(u.aufgabe.vorgaenge):
        u.knoten_setzen(v.nr, i * 250.0, 0.0)
    for a, b in soll_pfeile(u.aufgabe):
        assert u.pfeil_hinzufuegen(a, b)
    return u


def _richtig_ausfuellen(u):
    b = u.aufgabe.berechne()
    for nr, k in u.knoten.items():
        w = b.werte[nr]
        for feld, wert in zip(FELDER, (w.faz, w.fez, w.saz, w.sez, w.gp, w.fp)):
            u.eingabe(nr, feld, fmt(wert))
        u.setze_kritisch(nr, w.kritisch)


# ---------------------------------------------------------------- Prüflogik
def test_alles_richtig():
    u = _alles_gezeichnet()
    _richtig_ausfuellen(u)
    e = u.pruefe()
    assert e.alles_richtig
    assert e.felder_richtig == e.felder_gesamt == 60
    assert e.kritisch_richtig == 10 and not e.pfeile_fehlen and not e.pfeile_zuviel
    assert all(k.status[f] == RICHTIG for k in u.knoten.values() for f in FELDER)


def test_leere_felder_und_fehlende_knoten():
    u = Uebung(beispiel())
    u.knoten_setzen("A", 0, 0)
    e = u.pruefe()
    assert not e.alles_richtig
    assert u.knoten["A"].status["faz"] == LEER
    assert len(e.fehlende_knoten) == 9
    assert e.felder_richtig == 0 and e.felder_gesamt == 60
    assert "Knoten gezeichnet: 1 von 10" in e.zusammenfassung(10, 11)


def test_hinweis_dann_loesung_nach_zweitem_fehlversuch():
    u = _alles_gezeichnet()
    u.eingabe("F", "fez", "15")                     # richtig wäre 14
    e = u.pruefe()
    k = u.knoten["F"]
    assert k.status["fez"] == FALSCH and k.versuche["fez"] == 1
    hinweis = [m for m in e.meldungen if m.startswith("F, FEZ")]
    assert hinweis and "FEZ = FAZ + Dauer" in hinweis[0] and "14" not in hinweis[0]
    u.pruefe()                                       # gleicher Fehler zählt nicht doppelt
    assert k.versuche["fez"] == 1 and k.status["fez"] == FALSCH
    u.eingabe("F", "fez", "13")                     # 2. Fehlversuch
    e = u.pruefe()
    assert k.status["fez"] == LOESUNG and k.werte["fez"] == "14"
    assert any("Lösung: 14" in m for m in e.meldungen)
    u.eingabe("F", "fez", "99")                     # Lösung bleibt stehen
    u.pruefe()
    assert k.werte["fez"] == "14" and k.status["fez"] == LOESUNG


def test_hinweise_mit_vorgaengern_und_nachfolgern():
    u = _alles_gezeichnet()
    u.eingabe("I", "faz", "1")
    u.eingabe("C", "sez", "1")
    u.eingabe("E", "fp", "1")
    e = u.pruefe()
    text = "\n".join(e.meldungen)
    assert "FAZ = größter FEZ aller Vorgänger" in text and "Vorgänger von I: E, H, 6a" in text
    assert "SEZ = kleinster SAZ aller Nachfolger" in text and "Nachfolger von C: D, F" in text
    assert "FP = kleinster FAZ" in text


def test_richtige_zahl_mit_komma_und_keine_zahl():
    u = _alles_gezeichnet()
    u.eingabe("D", "fez", "28,0")
    u.eingabe("D", "faz", "sieben")
    e = u.pruefe()
    assert u.knoten["D"].status["fez"] == RICHTIG
    assert u.knoten["D"].status["faz"] == FALSCH
    assert u.knoten["D"].versuche.get("faz", 0) == 0   # keine Zahl verbraucht keinen Versuch
    assert any("keine Zahl" in m for m in e.meldungen)


def test_kritisch_markierung():
    u = _alles_gezeichnet()
    u.setze_kritisch("E", True)                      # E ist nicht kritisch
    e = u.pruefe()
    assert u.knoten["E"].status["kritisch"] == FALSCH
    assert u.knoten["D"].status["kritisch"] == LEER     # nicht markiert, GP leer: nichts verraten
    u.eingabe("B", "gp", "0")
    u.pruefe()
    assert u.knoten["B"].status["kritisch"] == FALSCH   # GP eingetragen, aber nicht markiert
    assert any("GP = 0" in m for m in e.meldungen)
    u.setze_kritisch("D", True)
    e = u.pruefe()
    assert u.knoten["D"].status["kritisch"] == RICHTIG
    assert e.kritisch_richtig == 1   # richtig: D (markiert); F, 6a noch nicht bearbeitet
    # 2. Fehlversuch bei E: nur wenn sich die Antwort ändert – hier gleich -> weiter Hinweis
    assert u.knoten["E"].status["kritisch"] == FALSCH


def test_pfeile_vergleich():
    u = Uebung(beispiel())
    for v in u.aufgabe.vorgaenge:
        u.knoten_setzen(v.nr, 0, 0)
    u.pfeil_hinzufuegen("A", "B")
    u.pfeil_hinzufuegen("B", "E")                    # falsch
    assert not u.pfeil_hinzufuegen("A", "B")          # doppelt
    assert not u.pfeil_hinzufuegen("A", "A")          # auf sich selbst
    e = u.pruefe()
    assert e.pfeile_richtig == [("A", "B")]
    assert e.pfeile_zuviel == [("B", "E")]
    assert ("A", "E") in e.pfeile_fehlen and len(e.pfeile_fehlen) == 10
    assert any("Pfeil zu viel: B → E" in m for m in e.meldungen)
    u.knoten_entfernen("B")
    assert all("B" not in p for p in u.pfeile)


def test_loesung_anzeigen_und_eingaben_loeschen():
    u = Uebung(beispiel())
    u.loesung_anzeigen()
    assert len(u.knoten) == 10 and sorted(u.pfeile) == sorted(soll_pfeile(u.aufgabe))
    assert u.knoten["E"].werte["gp"] == "18" and u.knoten["H"].kritisch
    e = u.pruefe()
    assert e.felder_loesung == 60
    u.eingaben_loeschen()
    assert all(not k.werte and not k.kritisch for k in u.knoten.values())


def test_aufgabe_geaendert_umbenennen():
    u = _alles_gezeichnet()
    u.aufgabe.finde("C").nr = "C1"
    for v in u.aufgabe.vorgaenge:
        v.vorgaenger = ["C1" if p == "C" else p for p in v.vorgaenger]
    u.aufgabe_angepasst(("C", "C1"))
    assert "C1" in u.knoten and ("C1", "D") in u.pfeile
    assert u.pruefe().pfeile_fehlen == []


def test_fehlerhafte_aufgabe():
    u = Uebung(beispiel())
    u.aufgabe.finde("B").vorgaenger = ["X"]
    with pytest.raises(NetzplanFehler, match="existiert nicht"):
        u.pruefe()


# ---------------------------------------------------------------- Zufallsaufgabe
@pytest.mark.parametrize("seed", range(40))
def test_zufallsaufgabe_gueltig(seed):
    n = zufallsaufgabe(seed)
    b = n.berechne()                                 # kein Kreis, keine Fehler
    assert 6 <= len(n.vorgaenge) <= 10
    starts = [v.nr for v in n.vorgaenge if not v.vorgaenger]
    enden = [nr for nr in b.reihenfolge if not b.nachfolger[nr]]
    assert starts == ["A"] and len(enden) == 1
    assert any(len(s) >= 2 for s in b.nachfolger.values())   # paralleler Zweig
    assert all(1 <= v.dauer <= 10 for v in n.vorgaenge)


def test_zufallsaufgabe_reproduzierbar():
    assert zufallsaufgabe(7).to_dict() == zufallsaufgabe(7).to_dict()


# ---------------------------------------------------------------- Datei
def test_speichern_laden(tmp_path):
    u = _alles_gezeichnet()
    u.eingabe("F", "fez", "15")
    u.setze_kritisch("A", True)
    u.pruefe()
    pfad = str(tmp_path / "u.netzuebung.json")
    speichere_uebung(u, pfad)
    neu = lade_uebung(pfad)
    assert neu.to_dict() == u.to_dict()
    assert neu.knoten["F"].versuche["fez"] == 1 and neu.knoten["F"].status["fez"] == FALSCH
    (tmp_path / "x.json").write_text('{"format": "UMLStudio-Netzplan"}', encoding="utf-8")
    with pytest.raises(NetzplanFehler, match="keine Netzplan-Übung"):
        lade_uebung(str(tmp_path / "x.json"))


# ---------------------------------------------------------------- Fenster (offscreen)
@pytest.fixture
def fenster(qapp, monkeypatch):
    from umlstudio.ui import dialogs
    from umlstudio.netzplan.uebung_window import UebungFenster
    meldungen = []
    monkeypatch.setattr(dialogs, "error", lambda p, t, m: meldungen.append((t, m)))
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    monkeypatch.setattr(dialogs, "ask_yes_no", lambda *a, **k: True)
    f = UebungFenster(beispiel())
    f.meldungen_fehler = meldungen
    yield f
    f.setWindowModified(False)
    f.close()


def test_fenster_startet_leer(fenster):
    assert fenster.tabelle.rowCount() == 10
    assert fenster.scene.knoten == {} and fenster.uebung.knoten == {}


def test_fenster_zeichnen_rechnen_pruefen(fenster, tmp_path):
    from PySide6.QtCore import QPointF
    fenster.tabelle.selectRow(3)                     # D markiert
    assert fenster.knoten_setzen() == "D"
    assert fenster.knoten_setzen("C", QPointF(100, 300)) == "C"
    assert fenster.knoten_setzen() == "A"            # nächster freier Vorgang
    assert fenster.pfeil_hinzufuegen("C", "D")
    assert len(fenster.scene.pfeile) == 1
    fenster.setze_eingabe("D", "faz", "7")
    fenster.setze_eingabe("D", "fez", "27")         # falsch
    fenster.kritisch_gesetzt("D", True)
    e = fenster.pruefen()
    assert e is not None
    k = fenster.uebung.knoten["D"]
    assert k.status["faz"] == RICHTIG and k.status["fez"] == FALSCH
    assert "background:#c8f2c2" in fenster.scene.knoten["D"].edits["faz"].styleSheet()
    assert "background:#f7c0c0" in fenster.scene.knoten["D"].edits["fez"].styleSheet()
    assert fenster.scene.pfeile[0].status == "richtig"
    assert "Felder: 1 von 60 richtig" in fenster.ergebnis.text()
    assert fenster.meldungen.count() > 0
    fenster.setze_eingabe("D", "fez", "29")         # 2. Fehlversuch -> Lösung
    fenster.pruefen()
    assert fenster.scene.knoten["D"].edits["fez"].text() == "28"
    assert fenster.scene.knoten["D"].edits["fez"].isReadOnly()
    # Speichern, neu laden, exportieren
    pfad = str(tmp_path / "ue.netzuebung.json")
    assert fenster.speichern_nach(pfad) and not fenster.isWindowModified()
    assert fenster.oeffnen(pfad)
    assert fenster.uebung.knoten["D"].werte["fez"] == "28"
    assert fenster.scene.knoten["C"].pos().y() == pytest.approx(300 - 28)
    for fmt_, magic in (("png", b"\x89PNG"), ("svg", b"<?xml"), ("pdf", b"%PDF-")):
        out = str(tmp_path / f"ue.{fmt_}")
        assert fenster.exportiere_nach(fmt_, out)
        assert open(out, "rb").read(len(magic)) == magic
    assert fenster.meldungen_fehler == []


def test_fenster_loeschen_und_aufgabe_aendern(fenster):
    for nr in ("A", "B", "E"):
        fenster.knoten_setzen(nr)
    fenster.pfeil_hinzufuegen("A", "B")
    fenster.pfeil_hinzufuegen("A", "E")
    fenster.scene.pfeile[0].setSelected(True)
    fenster.auswahl_loeschen()
    assert fenster.uebung.pfeile == [("A", "E")]
    fenster.scene.knoten["E"].setSelected(True)
    fenster.auswahl_loeschen()
    assert "E" not in fenster.uebung.knoten and fenster.uebung.pfeile == []
    fenster.setze_zelle(0, 0, "S")                   # A -> S umbenennen
    assert "S" in fenster.uebung.knoten and fenster.uebung.aufgabe.finde("B").vorgaenger == ["S"]
    fenster.setze_zelle(1, 3, "X")                   # fehlerhafte Aufgabe
    assert "existiert nicht" in fenster.aufgabe_fehler.text()
    assert fenster.pruefen() is None


def test_fenster_loesung_und_zufall(fenster):
    from umlstudio.netzplan.uebung import zufallsaufgabe
    fenster.loesung_anzeigen(frage=True)             # Rückfrage per monkeypatch = Ja
    assert len(fenster.scene.knoten) == 10 and len(fenster.scene.pfeile) == 11
    fenster.setWindowModified(False)
    fenster.neue_aufgabe(zufallsaufgabe(3))
    assert fenster.uebung.knoten == {} and fenster.tabelle.rowCount() >= 6


def test_einstieg_aus_netzplanfenster_und_hauptfenster(qapp, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from umlstudio.netzplan.window import NetzplanFenster
    from umlstudio.persistence.autosave import AutosaveManager
    from umlstudio.ui import dialogs
    from umlstudio.ui.main_window import MainWindow
    monkeypatch.setattr(dialogs, "ask_save_changes", lambda p, n: "discard")
    nf = NetzplanFenster(beispiel())
    uf = nf.uebung_oeffnen()
    assert uf.isVisible() and uf.tabelle.rowCount() == 10 and uf.uebung.knoten == {}
    assert all(v.x is None for v in uf.uebung.aufgabe.vorgaenge)
    uf.close()
    nf.close()
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    w = MainWindow(autosave=AutosaveManager(str(tmp_path / "auto")), settings=settings)
    assert "üben" in w.a_netzuebung.text()
    w.show()
    f = w.open_netzplan_uebung()
    assert not f.isWindow()
    assert f.isVisible() and w.tabs.currentWidget() is f
    f.close()
    assert w.tabs.count() == 1 and w.tabs.currentWidget() is w.stack
    w.close()
