"""Netzplan (Vorgangsknoten-Netzplan) – Datenmodell und Berechnung, ohne Qt.

Berechnet werden wie im Projektmanagement-Unterricht:

* Vorwärtsrechnung:  FAZ = größter FEZ aller Vorgänger (ohne Vorgänger: 0),
                     FEZ = FAZ + Dauer
* Rückwärtsrechnung: SEZ = kleinster SAZ aller Nachfolger (ohne Nachfolger: Projektende),
                     SAZ = SEZ - Dauer
* Gesamtpuffer  GP = SAZ - FAZ
* Freier Puffer FP = kleinster FAZ aller Nachfolger - FEZ (ohne Nachfolger: Projektende - FEZ)
* Kritischer Pfad: alle Vorgänge mit GP = 0

Hinweis: Dieser Teil wurde von einem KI-Assistenten geschrieben.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import os
import tempfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional

FORMAT_ID = "UMLStudio-Netzplan"
FORMAT_VERSION = 1
FILE_EXTENSION = ".netz.json"
EPS = 1e-9  # Toleranz für Kommazahlen beim Vergleich mit 0


class NetzplanFehler(Exception):
    """Fehler in den Vorgängen oder in der Datei (deutsche Meldung)."""


@dataclass
class Vorgang:
    nr: str
    name: str = ""
    dauer: float = 0
    vorgaenger: List[str] = field(default_factory=list)
    x: Optional[float] = None  # Position auf der Zeichenfläche (None = automatisch)
    y: Optional[float] = None

    def to_dict(self) -> dict:
        d = {"nr": self.nr, "name": self.name, "dauer": self.dauer,
             "vorgaenger": list(self.vorgaenger)}
        if self.x is not None and self.y is not None:
            d["x"], d["y"] = self.x, self.y
        return d


@dataclass
class Ergebnis:
    """Berechnete Werte eines Vorgangs."""
    faz: float
    fez: float
    saz: float
    sez: float
    gp: float
    fp: float
    kritisch: bool


@dataclass
class Berechnung:
    werte: Dict[str, Ergebnis]
    reihenfolge: List[str]          # topologische Reihenfolge (Vorgänger vor Nachfolger)
    nachfolger: Dict[str, List[str]]
    projektdauer: float
    kritischer_pfad: List[str]      # kritische Vorgänge in Reihenfolge
    ebene: Dict[str, int]           # Spalte für das automatische Anordnen

    def pfeil_kritisch(self, von: str, nach: str) -> bool:
        """Ein Pfeil ist kritisch, wenn beide Vorgänge kritisch sind und es keine Lücke gibt."""
        a, b = self.werte[von], self.werte[nach]
        return a.kritisch and b.kritisch and abs(a.fez - b.faz) < EPS


def fmt(v: float) -> str:
    """Zahl ohne unnötige Nachkommastellen (3.0 -> "3", 2.5 -> "2,5")."""
    if abs(v - round(v)) < EPS:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def zahl(text) -> float:
    """Liest eine Dauer (auch mit Komma). Wirft NetzplanFehler bei ungültiger Eingabe."""
    if isinstance(text, bool):
        raise NetzplanFehler(f"Ungültige Dauer: {text!r}")
    if isinstance(text, (int, float)):
        v = float(text)
    else:
        t = str(text).strip().replace(",", ".")
        if not t:
            return 0.0
        try:
            v = float(t)
        except ValueError:
            raise NetzplanFehler(f"Die Dauer „{text}“ ist keine Zahl.") from None
    if not math.isfinite(v):
        raise NetzplanFehler(f"Die Dauer „{text}“ ist keine gültige Zahl.")
    return v


def vorgaenger_liste(text: str) -> List[str]:
    """ "A, B; C" -> ["A", "B", "C"] (Trennzeichen: Komma, Semikolon, Leerzeichen)."""
    for sep in (";", " "):
        text = text.replace(sep, ",")
    return [t.strip() for t in text.split(",") if t.strip()]


class Netzplan:
    """Container für alle Vorgänge eines Netzplans."""

    def __init__(self, name: str = "Netzplan", vorgaenge: Optional[List[Vorgang]] = None):
        self.name = name
        self.vorgaenge: List[Vorgang] = list(vorgaenge or [])

    # ------------------------------------------------------------ Zugriff
    def finde(self, nr: str) -> Optional[Vorgang]:
        for v in self.vorgaenge:
            if v.nr == nr:
                return v
        return None

    def neue_nr(self) -> str:
        """Nächste freie Nummer: A, B, … Z, dann V27, V28 …"""
        vorhanden = {v.nr for v in self.vorgaenge}
        for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if c not in vorhanden:
                return c
        i = 27
        while f"V{i}" in vorhanden:
            i += 1
        return f"V{i}"

    # ------------------------------------------------------------ Prüfen
    def pruefe(self) -> List[str]:
        """Gibt alle Fehler als deutsche Sätze zurück (leere Liste = alles in Ordnung)."""
        fehler = []
        if not self.vorgaenge:
            return ["Der Netzplan enthält noch keine Vorgänge."]
        nummern = set()
        for i, v in enumerate(self.vorgaenge, 1):
            if not v.nr.strip():
                fehler.append(f"Zeile {i}: Die Nummer (Nr) fehlt.")
                continue
            if v.nr in nummern:
                fehler.append(f"Die Nummer „{v.nr}“ kommt mehrfach vor.")
            nummern.add(v.nr)
            if v.dauer < 0:
                fehler.append(f"Vorgang „{v.nr}“: Die Dauer darf nicht negativ sein "
                              f"({fmt(v.dauer)}).")
        for v in self.vorgaenge:
            for p in v.vorgaenger:
                if p == v.nr:
                    fehler.append(f"Vorgang „{v.nr}“ kann nicht sein eigener Vorgänger sein.")
                elif p not in nummern:
                    fehler.append(f"Vorgang „{v.nr}“: Der Vorgänger „{p}“ existiert nicht.")
            if len(set(v.vorgaenger)) != len(v.vorgaenger):
                fehler.append(f"Vorgang „{v.nr}“: Ein Vorgänger ist doppelt eingetragen.")
        if not fehler:
            zyklus = self._zyklus()
            if zyklus:
                fehler.append("Der Netzplan enthält einen Kreis (Zyklus): "
                              + " → ".join(zyklus) + ". Ein Vorgang darf nicht (über "
                              "Umwege) von sich selbst abhängen.")
        return fehler

    def _zyklus(self) -> List[str]:
        """Sucht einen Kreis mit Tiefensuche; gibt ihn zurück oder []."""
        vor = {v.nr: v.vorgaenger for v in self.vorgaenge}
        farbe = {n: 0 for n in vor}  # 0 = neu, 1 = in Arbeit, 2 = fertig
        stapel: List[str] = []

        def besuche(n) -> List[str]:
            farbe[n] = 1
            stapel.append(n)
            for p in vor[n]:
                if farbe[p] == 1:  # zurück auf einen Knoten im Stapel = Kreis
                    kreis = stapel[stapel.index(p):] + [p]
                    return list(reversed(kreis))
                if farbe[p] == 0:
                    k = besuche(p)
                    if k:
                        return k
            stapel.pop()
            farbe[n] = 2
            return []

        for n in vor:
            if farbe[n] == 0:
                k = besuche(n)
                if k:
                    return k
        return []

    # ------------------------------------------------------------ Rechnen
    def berechne(self) -> Berechnung:
        fehler = self.pruefe()
        if fehler:
            raise NetzplanFehler("\n".join(fehler))
        vor = {v.nr: list(v.vorgaenger) for v in self.vorgaenge}
        dauer = {v.nr: float(v.dauer) for v in self.vorgaenge}
        nach: Dict[str, List[str]] = {n: [] for n in vor}
        for n, ps in vor.items():
            for p in ps:
                nach[p].append(n)

        # Topologische Reihenfolge (Kahn), stabil in Eingabereihenfolge
        offen = {n: len(ps) for n, ps in vor.items()}
        reihenfolge: List[str] = []
        bereit = [n for n in vor if offen[n] == 0]
        while bereit:
            n = bereit.pop(0)
            reihenfolge.append(n)
            for s in nach[n]:
                offen[s] -= 1
                if offen[s] == 0:
                    bereit.append(s)

        # Vorwärtsrechnung
        faz, fez, ebene = {}, {}, {}
        for n in reihenfolge:
            faz[n] = max((fez[p] for p in vor[n]), default=0.0)  # größter FEZ der Vorgänger
            fez[n] = faz[n] + dauer[n]
            ebene[n] = max((ebene[p] + 1 for p in vor[n]), default=0)  # längster Weg
        ende = max(fez.values(), default=0.0)

        # Rückwärtsrechnung
        saz, sez = {}, {}
        for n in reversed(reihenfolge):
            sez[n] = min((saz[s] for s in nach[n]), default=ende)  # kleinster SAZ der Nachf.
            saz[n] = sez[n] - dauer[n]

        werte = {}
        for n in reihenfolge:
            gp = saz[n] - faz[n]
            fp = min((faz[s] for s in nach[n]), default=ende) - fez[n]
            gp = 0.0 if abs(gp) < EPS else gp
            fp = 0.0 if abs(fp) < EPS else fp
            werte[n] = Ergebnis(faz[n], fez[n], saz[n], sez[n], gp, fp, abs(gp) < EPS)
        kritisch = [n for n in reihenfolge if werte[n].kritisch]
        return Berechnung(werte, reihenfolge, nach, ende, kritisch, ebene)

    # ------------------------------------------------------------ Speichern / Laden
    def to_dict(self) -> dict:
        return {"name": self.name, "vorgaenge": [v.to_dict() for v in self.vorgaenge]}

    @classmethod
    def from_dict(cls, d) -> "Netzplan":
        if not isinstance(d, dict):
            raise NetzplanFehler("Der Netzplan-Teil der Datei ist ungültig.")
        name = d.get("name", "Netzplan")
        if not isinstance(name, str):
            raise NetzplanFehler("Der Name des Netzplans ist kein Text.")
        liste = d.get("vorgaenge", [])
        if not isinstance(liste, list):
            raise NetzplanFehler("Die Liste der Vorgänge ist ungültig.")
        vorgaenge = []
        for i, v in enumerate(liste, 1):
            wo = f"Vorgang {i}"
            if not isinstance(v, dict):
                raise NetzplanFehler(f"{wo}: ungültiger Eintrag.")
            nr, vname = v.get("nr"), v.get("name", "")
            if not isinstance(nr, str) or not isinstance(vname, str):
                raise NetzplanFehler(f"{wo}: Nr und Name müssen Text sein.")
            vg = v.get("vorgaenger", [])
            if not isinstance(vg, list) or not all(isinstance(p, str) for p in vg):
                raise NetzplanFehler(f"{wo}: Die Vorgänger müssen eine Liste von Texten sein.")
            try:
                dauer = zahl(v.get("dauer", 0))
            except NetzplanFehler as exc:
                raise NetzplanFehler(f"{wo}: {exc}") from None
            x, y = v.get("x"), v.get("y")
            if x is not None or y is not None:
                if not all(isinstance(z, (int, float)) and not isinstance(z, bool)
                           and math.isfinite(z) for z in (x, y)):
                    raise NetzplanFehler(f"{wo}: Die Position ist ungültig.")
            vorgaenge.append(Vorgang(nr, vname, dauer, list(vg), x, y))
        return cls(name, vorgaenge)


def beispiel() -> Netzplan:
    """Beispiel aus dem Unterricht (Projektdauer 33)."""
    daten = [("A", "Start", 0, []), ("B", "Vorgang B", 3, ["A"]), ("C", "Vorgang C", 4, ["B"]),
             ("D", "Vorgang D", 21, ["C"]), ("E", "Vorgang E", 15, ["A"]),
             ("F", "Vorgang F", 7, ["C"]), ("6a", "Nachbereitung F", 3, ["F"]),
             ("G", "Vorgang G", 1, ["D"]), ("H", "Vorgang H", 4, ["G"]),
             ("I", "Ende", 0, ["E", "H", "6a"])]
    return Netzplan("Beispiel-Netzplan", [Vorgang(n, t, d, v) for n, t, d, v in daten])


def lade(path: str) -> Netzplan:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        raise NetzplanFehler(f"Die Datei wurde nicht gefunden:\n{path}") from None
    except UnicodeDecodeError:
        raise NetzplanFehler("Die Datei ist keine Textdatei im UTF-8-Format.") from None
    except json.JSONDecodeError as exc:
        raise NetzplanFehler(f"Die Datei ist beschädigt (kein gültiges JSON, Zeile "
                             f"{exc.lineno}, Spalte {exc.colno}).") from None
    except OSError as exc:
        raise NetzplanFehler(f"Die Datei konnte nicht gelesen werden: {exc}") from None
    if not isinstance(doc, dict) or doc.get("format") != FORMAT_ID:
        raise NetzplanFehler("Die Datei ist keine Netzplan-Datei von UMLStudio.")
    ver = doc.get("version")
    if not isinstance(ver, int) or isinstance(ver, bool) or ver < 1:
        raise NetzplanFehler("Die Formatversion der Datei fehlt oder ist ungültig.")
    if ver > FORMAT_VERSION:
        raise NetzplanFehler(f"Die Datei wurde mit einer neueren Version erstellt "
                             f"(Format {ver}).")
    return Netzplan.from_dict(doc.get("netzplan"))


def speichere(netz: Netzplan, path: str) -> None:
    """Speichert atomar (erst temporäre Datei, dann umbenennen)."""
    from umlstudio import __version__
    doc = {"format": FORMAT_ID, "version": FORMAT_VERSION, "app_version": __version__,
           "saved_at": _dt.datetime.now().isoformat(timespec="seconds"),
           "netzplan": netz.to_dict()}
    text = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False)
    folder = os.path.dirname(os.path.abspath(path)) or "."
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(prefix=".netzplan-", suffix=".tmp", dir=folder)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
        tmp = None
    except OSError as exc:
        raise NetzplanFehler(f"Speichern fehlgeschlagen:\n{path}\n\n{exc}") from None
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
