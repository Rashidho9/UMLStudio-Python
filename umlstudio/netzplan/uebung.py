"""Übungsmodus für den Netzplan – Logik ohne Qt.

Der Lernende zeichnet die Knoten und Pfeile selbst und rechnet FAZ, FEZ, SAZ, SEZ, GP und FP
selbst aus. Das Programm rechnet nur im Hintergrund (model.Netzplan.berechne) und vergleicht
beim „Prüfen“:

* richtig  -> grün
* falsch   -> 1. Fehlversuch: nur ein Hinweis zur Rechenregel
              2. Fehlversuch: die richtige Lösung wird eingetragen
* leer     -> neutral (noch nicht ausgefüllt)

Hinweis: Dieser Teil wurde von einem KI-Assistenten geschrieben.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import os
import random
import tempfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from umlstudio.netzplan.model import (EPS, Berechnung, Netzplan, NetzplanFehler, Vorgang,
                                      beispiel, fmt, zahl)

FORMAT_ID = "UMLStudio-Netzplan-Uebung"
FORMAT_VERSION = 1
FILE_EXTENSION = ".netzuebung.json"

FELDER = ("faz", "fez", "saz", "sez", "gp", "fp")
FELD_NAMEN = {"faz": "FAZ", "fez": "FEZ", "saz": "SAZ", "sez": "SEZ", "gp": "GP", "fp": "FP",
              "kritisch": "kritisch"}

# Status eines Feldes nach dem Prüfen
LEER, RICHTIG, FALSCH, LOESUNG = "leer", "richtig", "falsch", "loesung"

REGELN = {
    "faz": "FAZ = größter FEZ aller Vorgänger (ohne Vorgänger: 0).",
    "fez": "FEZ = FAZ + Dauer.",
    "sez": "SEZ = kleinster SAZ aller Nachfolger (ohne Nachfolger: Projektende = größter FEZ).",
    "saz": "SAZ = SEZ − Dauer.",
    "gp": "GP = SAZ − FAZ.",
    "fp": "FP = kleinster FAZ aller Nachfolger − FEZ (ohne Nachfolger: Projektende − FEZ).",
    "kritisch": "Kritisch sind genau die Vorgänge mit GP = 0.",
}


@dataclass
class UeKnoten:
    """Ein vom Lernenden gezeichneter Knoten mit seinen Eingaben."""
    nr: str
    x: float = 0.0
    y: float = 0.0
    werte: Dict[str, str] = field(default_factory=dict)          # Eingaben als Text
    kritisch: bool = False                                      # vom Lernenden markiert
    versuche: Dict[str, int] = field(default_factory=dict)       # Fehlversuche je Feld
    letzter_fehler: Dict[str, str] = field(default_factory=dict) # zuletzt falsch geprüfter Wert
    status: Dict[str, str] = field(default_factory=dict)         # Ergebnis des letzten Prüfens
    geloest: List[str] = field(default_factory=list)             # Felder mit angezeigter Lösung

    def to_dict(self) -> dict:
        return {"nr": self.nr, "x": self.x, "y": self.y, "werte": dict(self.werte),
                "kritisch": self.kritisch, "versuche": dict(self.versuche),
                "letzter_fehler": dict(self.letzter_fehler), "status": dict(self.status),
                "geloest": list(self.geloest)}

    @classmethod
    def from_dict(cls, d: dict) -> "UeKnoten":
        def text_dict(v, name):
            if not isinstance(v, dict) or not all(isinstance(k, str) and isinstance(w, str)
                                                  for k, w in v.items()):
                raise NetzplanFehler(f"Knoten „{d.get('nr')}“: {name} ist ungültig.")
            return dict(v)
        nr = d.get("nr")
        if not isinstance(nr, str) or not nr:
            raise NetzplanFehler("Ein Knoten hat keine gültige Nummer.")
        x, y = d.get("x", 0), d.get("y", 0)
        for z in (x, y):
            if isinstance(z, bool) or not isinstance(z, (int, float)) or not math.isfinite(z):
                raise NetzplanFehler(f"Knoten „{nr}“: Die Position ist ungültig.")
        versuche = d.get("versuche", {})
        if not isinstance(versuche, dict) or not all(
                isinstance(v, int) and not isinstance(v, bool) for v in versuche.values()):
            raise NetzplanFehler(f"Knoten „{nr}“: Die Versuche sind ungültig.")
        geloest = d.get("geloest", [])
        if not isinstance(geloest, list) or not all(isinstance(g, str) for g in geloest):
            raise NetzplanFehler(f"Knoten „{nr}“: Die gelösten Felder sind ungültig.")
        return cls(nr, float(x), float(y), text_dict(d.get("werte", {}), "Werte"),
                   bool(d.get("kritisch", False)), dict(versuche),
                   text_dict(d.get("letzter_fehler", {}), "letzte Fehler"),
                   text_dict(d.get("status", {}), "Status"), list(geloest))


@dataclass
class Pruefung:
    """Ergebnis von Uebung.pruefe()."""
    meldungen: List[str] = field(default_factory=list)
    felder_richtig: int = 0
    felder_loesung: int = 0
    felder_gesamt: int = 0
    pfeile_richtig: List[Tuple[str, str]] = field(default_factory=list)
    pfeile_fehlen: List[Tuple[str, str]] = field(default_factory=list)
    pfeile_zuviel: List[Tuple[str, str]] = field(default_factory=list)
    kritisch_richtig: int = 0
    fehlende_knoten: List[str] = field(default_factory=list)
    alles_richtig: bool = False

    def zusammenfassung(self, anzahl_vorgaenge: int, pfeile_soll: int) -> str:
        teile = [f"Felder: {self.felder_richtig} von {self.felder_gesamt} richtig"]
        if self.felder_loesung:
            teile[0] += f" ({self.felder_loesung} Lösungen angezeigt)"
        teile.append(f"Pfeile: {len(self.pfeile_richtig)} von {pfeile_soll} richtig"
                     + (f", {len(self.pfeile_zuviel)} zu viel" if self.pfeile_zuviel else ""))
        teile.append(f"Kritisch markiert: {self.kritisch_richtig} von {anzahl_vorgaenge} richtig")
        teile.append(f"Knoten gezeichnet: {anzahl_vorgaenge - len(self.fehlende_knoten)} von "
                     f"{anzahl_vorgaenge}")
        return " · ".join(teile)


def soll_pfeile(netz: Netzplan) -> List[Tuple[str, str]]:
    """Alle Pfeile laut Aufgabe (Vorgänger -> Vorgang)."""
    return [(p, v.nr) for v in netz.vorgaenge for p in v.vorgaenger]


class Uebung:
    """Eine Übung: Aufgabe (Netzplan) + Zeichnung und Eingaben des Lernenden."""

    def __init__(self, aufgabe: Optional[Netzplan] = None):
        self.aufgabe = aufgabe or Netzplan("Neue Aufgabe")
        self.knoten: Dict[str, UeKnoten] = {}
        self.pfeile: List[Tuple[str, str]] = []

    # ------------------------------------------------------------ Zeichnen
    def nicht_gesetzt(self) -> List[str]:
        return [v.nr for v in self.aufgabe.vorgaenge if v.nr and v.nr not in self.knoten]

    def knoten_setzen(self, nr: str, x: float, y: float) -> UeKnoten:
        if self.aufgabe.finde(nr) is None:
            raise NetzplanFehler(f"Den Vorgang „{nr}“ gibt es in der Aufgabe nicht.")
        if nr in self.knoten:
            raise NetzplanFehler(f"Der Knoten „{nr}“ ist schon gezeichnet.")
        k = UeKnoten(nr, x, y)
        self.knoten[nr] = k
        return k

    def knoten_entfernen(self, nr: str):
        self.knoten.pop(nr, None)
        self.pfeile = [p for p in self.pfeile if nr not in p]   # Pfeile am Knoten mit weg

    def pfeil_hinzufuegen(self, von: str, nach: str) -> bool:
        """Fügt einen Pfeil hinzu. False, wenn er schon da ist oder ungültig ist."""
        if von == nach or von not in self.knoten or nach not in self.knoten:
            return False
        if (von, nach) in self.pfeile:
            return False
        self.pfeile.append((von, nach))
        return True

    def pfeil_entfernen(self, von: str, nach: str):
        if (von, nach) in self.pfeile:
            self.pfeile.remove((von, nach))

    def eingabe(self, nr: str, feld: str, text: str):
        """Eingabe des Lernenden speichern; der alte Prüfstatus des Feldes verfällt."""
        k = self.knoten[nr]
        k.werte[feld] = text.strip()
        if feld not in k.geloest:
            k.status.pop(feld, None)

    def setze_kritisch(self, nr: str, an: bool):
        k = self.knoten[nr]
        k.kritisch = bool(an)
        if "kritisch" not in k.geloest:
            k.status.pop("kritisch", None)

    # ------------------------------------------------------------ Aufgabe geändert
    def aufgabe_angepasst(self, umbenannt: Optional[Tuple[str, str]] = None):
        """Nach einer Änderung der Aufgabe: Knoten/Pfeile anpassen, Prüfstatus zurücksetzen."""
        if umbenannt:
            alt, neu = umbenannt
            if alt in self.knoten and neu not in self.knoten:
                k = self.knoten.pop(alt)
                k.nr = neu
                self.knoten[neu] = k
                self.pfeile = [(neu if a == alt else a, neu if b == alt else b)
                               for a, b in self.pfeile]
        gueltig = {v.nr for v in self.aufgabe.vorgaenge}
        for nr in [n for n in self.knoten if n not in gueltig]:
            self.knoten_entfernen(nr)
        for k in self.knoten.values():   # die alte Prüfung passt nicht mehr zur Aufgabe
            k.status, k.versuche, k.letzter_fehler, k.geloest = {}, {}, {}, []

    # ------------------------------------------------------------ Prüfen
    def _hinweis(self, feld: str, nr: str, b: Berechnung) -> str:
        text = REGELN[feld]
        v = self.aufgabe.finde(nr)
        if feld == "faz" and v.vorgaenger:
            text += " Vorgänger von " + nr + ": " + ", ".join(v.vorgaenger) + "."
        if feld in ("sez", "fp") and b.nachfolger[nr]:
            text += " Nachfolger von " + nr + ": " + ", ".join(b.nachfolger[nr]) + "."
        return text

    def pruefe(self) -> Pruefung:
        """Vergleicht alle Eingaben mit der richtigen Berechnung.

        Fehlversuche zählen nur, wenn sich der falsche Wert seit dem letzten Prüfen geändert hat
        (mehrmals „Prüfen“ mit demselben Fehler verbraucht keinen zweiten Versuch).
        """
        b = self.aufgabe.berechne()          # wirft NetzplanFehler bei fehlerhafter Aufgabe
        e = Pruefung()
        nrs = [v.nr for v in self.aufgabe.vorgaenge]
        e.felder_gesamt = len(FELDER) * len(nrs)
        e.fehlende_knoten = [n for n in nrs if n not in self.knoten]
        if e.fehlende_knoten:
            e.meldungen.append("Noch nicht gezeichnet: " + ", ".join(e.fehlende_knoten) + ".")

        # Pfeile vergleichen
        soll = soll_pfeile(self.aufgabe)
        ist = list(self.pfeile)
        e.pfeile_richtig = [p for p in ist if p in soll]
        e.pfeile_zuviel = [p for p in ist if p not in soll]
        e.pfeile_fehlen = [p for p in soll if p not in ist
                           and p[0] in self.knoten and p[1] in self.knoten]
        for a, c in e.pfeile_fehlen:
            e.meldungen.append(f"Pfeil fehlt: {a} → {c} ({a} ist Vorgänger von {c}).")
        for a, c in e.pfeile_zuviel:
            e.meldungen.append(f"Pfeil zu viel: {a} → {c} ({a} ist kein Vorgänger von {c}).")

        # Felder und kritische Markierung je Knoten
        for nr in nrs:
            k = self.knoten.get(nr)
            if k is None:
                continue
            w = b.werte[nr]
            soll_werte = {"faz": w.faz, "fez": w.fez, "saz": w.saz, "sez": w.sez,
                          "gp": w.gp, "fp": w.fp}
            for feld in FELDER:
                if feld in k.geloest:
                    k.werte[feld] = fmt(soll_werte[feld])
                    k.status[feld] = LOESUNG
                    e.felder_loesung += 1
                    continue
                text = k.werte.get(feld, "").strip()
                if not text:
                    k.status[feld] = LEER
                    continue
                try:
                    wert = zahl(text)
                except NetzplanFehler:
                    k.status[feld] = FALSCH
                    e.meldungen.append(f"{nr}, {FELD_NAMEN[feld]}: „{text}“ ist keine Zahl.")
                    continue
                if abs(wert - soll_werte[feld]) < EPS:
                    k.status[feld] = RICHTIG
                    e.felder_richtig += 1
                    continue
                self._fehlversuch(k, feld, text, fmt(soll_werte[feld]),
                                  self._hinweis(feld, nr, b), e)
            # kritisch markiert?
            if "kritisch" in k.geloest:
                k.kritisch = w.kritisch
                k.status["kritisch"] = LOESUNG
            elif not k.kritisch and not k.werte.get("gp", "").strip():
                # noch nicht bearbeitet (nicht markiert, GP leer): nichts verraten
                k.status["kritisch"] = LEER
            elif k.kritisch == w.kritisch:
                k.status["kritisch"] = RICHTIG
                e.kritisch_richtig += 1
            else:
                ja_nein = "ja" if k.kritisch else "nein"
                loesung = "ja" if w.kritisch else "nein"
                self._fehlversuch(k, "kritisch", ja_nein, loesung, REGELN["kritisch"], e)
                if "kritisch" in k.geloest:
                    k.kritisch = w.kritisch
        e.alles_richtig = (e.felder_richtig == e.felder_gesamt and not e.fehlende_knoten
                           and not e.pfeile_fehlen and not e.pfeile_zuviel
                           and e.kritisch_richtig == len(nrs))
        if e.alles_richtig:
            e.meldungen.insert(0, "Alles richtig! Sehr gut gemacht.")
        return e

    @staticmethod
    def _fehlversuch(k: UeKnoten, feld: str, text: str, loesung: str, hinweis: str,
                     e: Pruefung):
        """1. Fehlversuch: Hinweis. 2. Fehlversuch: Lösung eintragen."""
        if k.letzter_fehler.get(feld) != text:   # nur ein neuer falscher Wert zählt
            k.versuche[feld] = k.versuche.get(feld, 0) + 1
            k.letzter_fehler[feld] = text
        name = FELD_NAMEN[feld]
        if k.versuche[feld] >= 2:
            k.geloest.append(feld)
            k.status[feld] = LOESUNG
            if feld != "kritisch":
                k.werte[feld] = loesung
            e.felder_loesung += 1 if feld != "kritisch" else 0
            e.meldungen.append(f"{k.nr}, {name}: 2. Fehlversuch – Lösung: {loesung}. {hinweis}")
        else:
            k.status[feld] = FALSCH
            e.meldungen.append(f"{k.nr}, {name}: falsch. Hinweis: {hinweis}")

    # ------------------------------------------------------------ Lösung
    def loesung_anzeigen(self, abstand_x: float = 280.0, abstand_y: float = 150.0):
        """Zeichnet fehlende Knoten, setzt alle Pfeile und trägt alle Werte ein."""
        b = self.aufgabe.berechne()
        zeilen: Dict[int, int] = {}
        for nr in b.reihenfolge:
            spalte = b.ebene[nr]
            zeile = zeilen.get(spalte, 0)
            zeilen[spalte] = zeile + 1
            if nr not in self.knoten:
                self.knoten[nr] = UeKnoten(nr, 40 + spalte * abstand_x, 40 + zeile * abstand_y)
            k = self.knoten[nr]
            w = b.werte[nr]
            for feld, wert in zip(FELDER, (w.faz, w.fez, w.saz, w.sez, w.gp, w.fp)):
                k.werte[feld] = fmt(wert)
                k.status[feld] = LOESUNG
                if feld not in k.geloest:
                    k.geloest.append(feld)
            k.kritisch = w.kritisch
            k.status["kritisch"] = LOESUNG
            if "kritisch" not in k.geloest:
                k.geloest.append("kritisch")
        self.pfeile = soll_pfeile(self.aufgabe)

    def eingaben_loeschen(self):
        """Alle Eingaben, Versuche und Prüfergebnisse löschen (Zeichnung bleibt)."""
        for k in self.knoten.values():
            k.werte, k.versuche, k.letzter_fehler, k.status, k.geloest = {}, {}, {}, {}, []
            k.kritisch = False

    # ------------------------------------------------------------ Datei
    def to_dict(self) -> dict:
        return {"aufgabe": self.aufgabe.to_dict(),
                "knoten": [k.to_dict() for k in self.knoten.values()],
                "pfeile": [list(p) for p in self.pfeile]}

    @classmethod
    def from_dict(cls, d) -> "Uebung":
        if not isinstance(d, dict):
            raise NetzplanFehler("Der Übungsteil der Datei ist ungültig.")
        u = cls(Netzplan.from_dict(d.get("aufgabe")))
        liste = d.get("knoten", [])
        if not isinstance(liste, list):
            raise NetzplanFehler("Die Liste der Knoten ist ungültig.")
        for kd in liste:
            if not isinstance(kd, dict):
                raise NetzplanFehler("Ein Knoten ist ungültig.")
            k = UeKnoten.from_dict(kd)
            u.knoten[k.nr] = k
        pfeile = d.get("pfeile", [])
        if not isinstance(pfeile, list):
            raise NetzplanFehler("Die Liste der Pfeile ist ungültig.")
        for p in pfeile:
            if (not isinstance(p, list) or len(p) != 2
                    or not all(isinstance(t, str) for t in p)):
                raise NetzplanFehler("Ein Pfeil ist ungültig.")
            if p[0] in u.knoten and p[1] in u.knoten:
                u.pfeile.append((p[0], p[1]))
        return u


def speichere_uebung(u: Uebung, path: str) -> None:
    from umlstudio import __version__
    doc = {"format": FORMAT_ID, "version": FORMAT_VERSION, "app_version": __version__,
           "saved_at": _dt.datetime.now().isoformat(timespec="seconds"), "uebung": u.to_dict()}
    text = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False)
    folder = os.path.dirname(os.path.abspath(path)) or "."
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(prefix=".netzuebung-", suffix=".tmp", dir=folder)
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


def lade_uebung(path: str) -> Uebung:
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
        raise NetzplanFehler("Die Datei ist keine Netzplan-Übung von UMLStudio.")
    ver = doc.get("version")
    if not isinstance(ver, int) or isinstance(ver, bool) or ver < 1 or ver > FORMAT_VERSION:
        raise NetzplanFehler("Die Formatversion der Datei wird nicht unterstützt.")
    return Uebung.from_dict(doc.get("uebung"))


# ------------------------------------------------------------ Zufallsaufgabe
def zufallsaufgabe(seed: Optional[int] = None, anzahl: Optional[int] = None) -> Netzplan:
    """Erzeugt eine gültige Übungsaufgabe.

    * 6 bis 10 Vorgänge (A, B, C …), ein Start (A) und ein Ende (letzter Vorgang)
    * Vorgänger nur aus früheren Vorgängen -> garantiert kein Kreis
    * mindestens eine Verzweigung (ein Vorgang mit zwei Nachfolgern = paralleler Zweig)
    * Dauern 1 bis 10
    """
    rnd = random.Random(seed)
    n = anzahl if anzahl is not None else rnd.randint(6, 10)
    if not 4 <= n <= 26:
        raise ValueError("anzahl muss zwischen 4 und 26 liegen")
    nrs = [chr(ord("A") + i) for i in range(n)]
    vor: Dict[str, List[str]] = {nrs[0]: []}
    # Zweiter und dritter Vorgang hängen beide an A -> paralleler Zweig ist sicher
    vor[nrs[1]] = [nrs[0]]
    vor[nrs[2]] = [nrs[0]]
    for i in range(3, n - 1):
        kandidaten = nrs[max(1, i - 3):i]           # eher nahe Vorgänger -> übersichtlich
        k = 1 if rnd.random() < 0.65 else 2
        vor[nrs[i]] = sorted(rnd.sample(kandidaten, min(k, len(kandidaten))))
    # Ende: alle Vorgänge, die noch keinen Nachfolger haben
    hat_nachfolger = {p for ps in vor.values() for p in ps}
    vor[nrs[-1]] = [x for x in nrs[:-1] if x not in hat_nachfolger]
    vorgaenge = [Vorgang(nr, f"Vorgang {nr}", rnd.randint(1, 10), vor[nr]) for nr in nrs]
    netz = Netzplan("Zufallsaufgabe", vorgaenge)
    netz.berechne()   # Sicherheitsprüfung: wirft bei Fehlern
    return netz


def beispiel_aufgabe() -> Netzplan:
    return beispiel()
