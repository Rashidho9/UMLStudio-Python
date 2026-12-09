"""Speichern und Laden von UMLStudio-Projekten (JSON, Dateiendung .umls).

* Das Format enthält eine Formatkennung und eine Versionsnummer.
* Beim Laden wird die Datei vollständig geprüft; Fehler werden als
  ``ProjectFileError`` mit verständlicher deutscher Meldung gemeldet.
* Gespeichert wird atomar: zuerst in eine temporäre Datei im selben Ordner,
  danach wird sie per ``os.replace`` an die Zielstelle verschoben. Bricht das
  Speichern ab, bleibt die alte Datei unverändert.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import os
import tempfile
from typing import Any, Dict

from umlstudio import __version__
from umlstudio.model import catalog
from umlstudio.model.elements import Project

FORMAT_ID = "UMLStudio-Projekt"
FORMAT_VERSION = 1
FILE_EXTENSION = ".umls"


class ProjectFileError(Exception):
    """Fehler beim Lesen oder Schreiben einer Projektdatei (deutsche Meldung)."""


def project_to_document(project: Project) -> Dict[str, Any]:
    return {
        "format": FORMAT_ID,
        "version": FORMAT_VERSION,
        "app_version": __version__,
        "saved_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "project": project.to_dict(),
    }


def _fail(msg: str):
    raise ProjectFileError(msg)


def _check_number(v, where: str):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        _fail(f"{where}: Zahl erwartet, gefunden: {v!r}")
    if v != v or v in (float("inf"), float("-inf")):
        _fail(f"{where}: ungültige Zahl")


def validate_document(doc: Any) -> None:
    """Prüft Aufbau und Verweise eines geladenen Dokuments."""
    if not isinstance(doc, dict):
        _fail("Die Datei enthält kein UMLStudio-Projekt (JSON-Objekt erwartet).")
    if doc.get("format") != FORMAT_ID:
        _fail("Die Datei ist keine UMLStudio-Projektdatei (Formatkennung fehlt).")
    ver = doc.get("version")
    if not isinstance(ver, int) or isinstance(ver, bool):
        _fail("Die Formatversion der Datei fehlt oder ist ungültig.")
    if ver > FORMAT_VERSION:
        _fail(f"Die Datei wurde mit einer neueren Version erstellt (Format {ver}). "
              f"Diese Programmversion unterstützt nur Format {FORMAT_VERSION}.")
    if ver < 1:
        _fail(f"Unbekannte Formatversion {ver}.")
    proj = doc.get("project")
    if not isinstance(proj, dict):
        _fail("Der Projektteil der Datei fehlt.")
    diagrams = proj.get("diagrams", [])
    if not isinstance(diagrams, list):
        _fail("Die Diagrammliste ist ungültig.")
    seen_diagrams = set()
    for di, d in enumerate(diagrams, 1):
        where = f"Diagramm {di}"
        if not isinstance(d, dict):
            _fail(f"{where}: ungültiger Eintrag.")
        did = d.get("id")
        if not isinstance(did, str) or not did:
            _fail(f"{where}: ID fehlt.")
        if did in seen_diagrams:
            _fail(f"{where}: doppelte Diagramm-ID {did}.")
        seen_diagrams.add(did)
        dtype = d.get("type")
        if dtype not in catalog.DIAGRAM_TYPES:
            _fail(f"{where}: unbekannter Diagrammtyp {dtype!r}.")
        where = f"Diagramm „{d.get('name', did)}“"
        nodes = d.get("nodes", [])
        edges = d.get("edges", [])
        if not isinstance(nodes, list) or not isinstance(edges, list):
            _fail(f"{where}: Elemente oder Verbindungen sind ungültig.")
        ids = set()
        for n in nodes:
            if not isinstance(n, dict):
                _fail(f"{where}: ungültiges Element.")
            nid = n.get("id")
            if not isinstance(nid, str) or not nid:
                _fail(f"{where}: Element ohne ID.")
            if nid in ids:
                _fail(f"{where}: doppelte Element-ID {nid}.")
            ids.add(nid)
            if n.get("kind") not in catalog.NODE_KINDS:
                _fail(f"{where}: Element {nid} hat unbekannte Art {n.get('kind')!r}.")
            for key in ("x", "y", "w", "h"):
                _check_number(n.get(key, 0), f"{where}, Element {nid}, Feld {key}")
            if float(n.get("w", 1)) <= 0 or float(n.get("h", 1)) <= 0:
                _fail(f"{where}: Element {nid} hat keine positive Größe.")
            if "props" in n and not isinstance(n["props"], dict):
                _fail(f"{where}: Eigenschaften von Element {nid} sind ungültig.")
            if not isinstance(n.get("name", ""), str):
                _fail(f"{where}: Name von Element {nid} ist kein Text.")
            _check_timing_node(n, f"{where}, Element {nid}")
            _check_interaction_node(n, f"{where}, Element {nid}")
        for n in nodes:
            par = n.get("parent")
            if par is not None and par not in ids:
                _fail(f"{where}: Element {n['id']} verweist auf fehlenden Container {par}.")
        # Zyklen in der Verschachtelung verhindern
        parents = {n["id"]: n.get("parent") for n in nodes}
        for nid in parents:
            seen, cur = set(), nid
            while cur is not None:
                if cur in seen:
                    _fail(f"{where}: zyklische Verschachtelung bei Element {nid}.")
                seen.add(cur)
                cur = parents.get(cur)
        edge_kinds = {e.get("id"): e.get("kind") for e in edges if isinstance(e, dict)}
        for e in edges:
            if not isinstance(e, dict):
                _fail(f"{where}: ungültige Verbindung.")
            eid = e.get("id")
            if not isinstance(eid, str) or not eid:
                _fail(f"{where}: Verbindung ohne ID.")
            if eid in ids:
                _fail(f"{where}: doppelte ID {eid}.")
            ids.add(eid)
            if e.get("kind") not in catalog.EDGE_KINDS:
                _fail(f"{where}: Verbindung {eid} hat unbekannte Art {e.get('kind')!r}.")
            if e.get("kind") in catalog.EDGE_TO_EDGE:
                if e.get("source") not in parents:
                    _fail(f"{where}: Verbindung {eid} verweist auf fehlendes Element "
                          f"{e.get('source')!r}.")
                if edge_kinds.get(e.get("target")) not in catalog.ASSOCIATION_KINDS:
                    _fail(f"{where}: Assoziationsklasse {eid} verweist auf keine gültige "
                          f"Assoziation ({e.get('target')!r}).")
                if "props" in e and not isinstance(e["props"], dict):
                    _fail(f"{where}: Eigenschaften von Verbindung {eid} sind ungültig.")
                continue
            for end in ("source", "target"):
                if e.get(end) not in parents:
                    _fail(f"{where}: Verbindung {eid} verweist auf fehlendes Element "
                          f"{e.get(end)!r}.")
            if "props" in e and not isinstance(e["props"], dict):
                _fail(f"{where}: Eigenschaften von Verbindung {eid} sind ungültig.")
            _check_numbers(e.get("props") or {}, TIMING_EDGE_NUMBERS.get(e.get("kind"), ()),
                           f"{where}, Verbindung {eid}")
            if e.get("kind") in catalog.MESSAGE_LINKS:
                _check_messages((e.get("props") or {}).get("messages"), f"{where}, Link {eid}",
                                ids)


TIMING_EDGE_NUMBERS = {"timing_msg": ("send", "receive"),
                       "timing_duration": ("t1", "t2", "min", "max"),
                       "timing_time": ("t",)}
TIMING_NODE_NUMBERS = {"timing_frame": ("t_start", "t_end", "tick", "label_width"),
                       "timing_state_lane": ("slope",), "timing_value_lane": ("slope",)}


def _is_finite_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _check_numbers(props: dict, keys, where: str):
    for k in keys:
        if k in props and not _is_finite_number(props[k]):
            _fail(f"{where}: Feld {k} muss eine endliche Zahl sein (gefunden: {props[k]!r}).")


def _check_interaction_node(n: dict, where: str):
    """ref-/Inline-Knoten: Verweis ist eine Diagramm-ID (Text). Ein fehlendes Ziel ist kein
    Ladefehler – es wird beim Prüfen als Warnung gemeldet."""
    if n.get("kind") not in catalog.INTERACTION_NODES:
        return
    props = n.get("props") or {}
    for key, label in (("target", "Ziel-Diagramm"), ("target_name", "Name des Ziels"),
                       ("ref_name", "Freier Name")):
        if key in props and not isinstance(props[key], str):
            _fail(f"{where}: {label} ({key}) muss Text sein.")


def _check_timing_node(n: dict, where: str):
    kind = n.get("kind")
    props = n.get("props") or {}
    _check_numbers(props, TIMING_NODE_NUMBERS.get(kind, ()), where)
    if kind not in ("timing_state_lane", "timing_value_lane"):
        return
    if "states" in props and not isinstance(props["states"], str):
        _fail(f"{where}: Zustandsliste muss Text sein.")
    ch = props.get("changes")
    if ch is None:
        return
    if not isinstance(ch, list):
        _fail(f"{where}: Liste der Wechsel ist ungültig.")
    seen = set()
    for i, c in enumerate(ch, 1):
        w = f"{where}, Wechsel {i}"
        if not isinstance(c, dict):
            _fail(f"{w}: ungültiger Eintrag.")
        cid = c.get("id")
        if not isinstance(cid, str) or not cid:
            _fail(f"{w}: ID fehlt.")
        if cid in seen:
            _fail(f"{w}: doppelte ID {cid}.")
        seen.add(cid)
        if not _is_finite_number(c.get("t")):
            _fail(f"{w}: Zeit muss eine endliche Zahl sein (gefunden: {c.get('t')!r}).")
        for k in ("value", "event"):
            if not isinstance(c.get(k, ""), str):
                _fail(f"{w}: Feld {k} ist kein Text.")


def _check_messages(msgs, where: str, ids: set):
    """Nachrichten eines Kommunikationslinks prüfen (fehlend = keine Nachrichten)."""
    if msgs is None:
        return
    if not isinstance(msgs, list):
        _fail(f"{where}: Nachrichtenliste ist ungültig.")
    for i, m in enumerate(msgs, 1):
        w = f"{where}, Nachricht {i}"
        if not isinstance(m, dict):
            _fail(f"{w}: ungültiger Eintrag.")
        mid = m.get("id")
        if not isinstance(mid, str) or not mid:
            _fail(f"{w}: ID fehlt.")
        if mid in ids:
            _fail(f"{w}: doppelte ID {mid}.")
        ids.add(mid)
        if m.get("direction", "forward") not in catalog.MESSAGE_DIRECTIONS:
            _fail(f"{w}: unbekannte Richtung {m.get('direction')!r}.")
        if m.get("kind", "sync") not in catalog.MESSAGE_CALLS:
            _fail(f"{w}: unbekannte Aufrufart {m.get('kind')!r}.")
        for k in catalog.MESSAGE_TEXT_FIELDS:
            if not isinstance(m.get(k, ""), str):
                _fail(f"{w}: Feld {k} ist kein Text.")
        if not isinstance(m.get("iteration", False), bool):
            _fail(f"{w}: Feld iteration muss wahr/falsch sein.")


def project_from_document(doc: Any) -> Project:
    validate_document(doc)
    return Project.from_dict(doc["project"])


def load_project(path: str) -> Project:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        raise ProjectFileError(f"Die Datei wurde nicht gefunden:\n{path}") from None
    except PermissionError:
        raise ProjectFileError(f"Keine Berechtigung, die Datei zu lesen:\n{path}") from None
    except UnicodeDecodeError:
        raise ProjectFileError("Die Datei ist keine Textdatei im UTF-8-Format.") from None
    except json.JSONDecodeError as exc:
        raise ProjectFileError(f"Die Datei ist beschädigt (kein gültiges JSON, Zeile "
                               f"{exc.lineno}, Spalte {exc.colno}).") from None
    except OSError as exc:
        raise ProjectFileError(f"Die Datei konnte nicht gelesen werden: {exc}") from None
    return project_from_document(doc)


def save_project(project: Project, path: str, extra_doc: Dict[str, Any] | None = None) -> None:
    """Speichert atomar. Bei Fehlern bleibt eine vorhandene Datei unverändert."""
    doc = project_to_document(project)
    if extra_doc:
        doc.update(extra_doc)
    try:
        text = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ProjectFileError(f"Das Projekt enthält nicht speicherbare Daten: {exc}") from None
    folder = os.path.dirname(os.path.abspath(path)) or "."
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".umlstudio-", suffix=".tmp", dir=folder)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    except OSError as exc:
        raise ProjectFileError(f"Speichern fehlgeschlagen:\n{path}\n\n{exc}") from None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
