"""Fachliche Prüfregeln („Modell prüfen“). Liefert Hinweise, keine harten Fehler."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from umlstudio.model import catalog
from umlstudio.model.elements import Diagram

NAMED_KINDS = {"class", "interface", "enum", "object", "package", "component", "usecase",
               "actor", "lifeline", "state", "action", "deploy_node", "device", "exec_env",
               "artifact", "structured_class", "composite_state"}


@dataclass
class Issue:
    level: str          # "Fehler" | "Warnung" | "Hinweis"
    message: str
    element_id: Optional[str] = None


def check_diagram(d: Diagram, project=None) -> List[Issue]:
    """Prüft ein Diagramm. Mit ``project`` werden auch Verweise der Interaktionsübersicht auf
    andere Diagramme geprüft."""
    issues: List[Issue] = []
    dtype = catalog.DIAGRAM_TYPES[d.type]
    for n in d.nodes.values():
        k = catalog.NODE_KINDS[n.kind]
        if n.kind not in dtype.nodes:
            issues.append(Issue("Warnung", f"„{k.label}“ ist im {dtype.label} unüblich.", n.id))
        if n.kind in NAMED_KINDS and not n.name.strip():
            issues.append(Issue("Warnung", f"{k.label} ohne Namen.", n.id))
    for e in d.edges.values():
        k = catalog.EDGE_KINDS[e.kind]
        if e.kind not in dtype.edges:
            issues.append(Issue("Warnung", f"„{k.label}“ ist im {dtype.label} unüblich.", e.id))
        if e.kind in catalog.EDGE_TO_EDGE:
            if e.source not in d.nodes or e.target not in d.edges:
                issues.append(Issue("Fehler", "Assoziationsklasse ohne Klasse oder Assoziation.",
                                    e.id))
            continue
        s, t = d.nodes.get(e.source), d.nodes.get(e.target)
        if s is None or t is None:
            issues.append(Issue("Fehler", "Verbindung mit fehlendem Endpunkt.", e.id))
            continue
        if e.kind == "note_link" and "note" not in (s.kind, t.kind):
            issues.append(Issue("Warnung", "Notizverbindung ohne Notiz.", e.id))
        if e.kind in catalog.MESSAGE_LINKS:
            if s.kind != "comm_object" or t.kind != "comm_object":
                issues.append(Issue("Fehler", "Kommunikationslink muss zwei Objekte verbinden.",
                                    e.id))
            for m in catalog.link_messages(e):
                if not catalog.message_label(m).strip():
                    issues.append(Issue("Warnung", "Nachricht ohne Beschriftung.", e.id))
        if e.kind in ("generalization",) and e.source == e.target:
            issues.append(Issue("Fehler", "Ein Element kann nicht von sich selbst erben.", e.id))
        if e.kind == "uc_association" and s.kind == "actor" and t.kind == "actor":
            issues.append(Issue("Fehler", "Akteure werden nicht per Assoziation verbunden.", e.id))
        if e.kind in ("include", "extend") and not (s.kind == t.kind == "usecase"):
            issues.append(Issue("Fehler", "«include»/«extend» nur zwischen Anwendungsfällen.",
                                e.id))
        if e.kind == "realization" and t.kind not in ("interface", "provided_interface"):
            issues.append(Issue("Hinweis", "Realisierung zeigt normalerweise auf eine "
                                           "Schnittstelle.", e.id))
        if k.message and not s.kind.endswith("lifeline") and s.kind != "activation":
            issues.append(Issue("Warnung", "Nachricht beginnt nicht an einer Lebenslinie.", e.id))
        if s.kind in ("final", "flow_final") and e.kind in ("control_flow", "transition",
                                                         "object_flow"):
            issues.append(Issue("Fehler", "Vom Endknoten darf keine Kante ausgehen.", e.id))
        if t.kind == "initial" and e.kind in ("control_flow", "transition", "object_flow"):
            issues.append(Issue("Fehler", "Zum Startknoten darf keine Kante führen.", e.id))
    for n in d.nodes.values():
        par = d.nodes.get(n.parent) if n.parent else None
        if n.kind == "pin" and (par is None or par.kind not in catalog.PIN_HOSTS):
            issues.append(Issue("Warnung", "Pin ist an keiner Aktion befestigt.", n.id))
        if n.kind == "region" and (par is None or par.kind != "composite_state"):
            issues.append(Issue("Fehler", "Region liegt in keinem zusammengesetzten Zustand.",
                                n.id))
        if n.kind == "composite_state":
            regs = [r for r in d.nodes.values() if r.parent == n.id and r.kind == "region"]
            if len(regs) == 1:
                issues.append(Issue("Hinweis", "Nur eine Region – orthogonale Bereiche "
                                               "brauchen mindestens zwei.", n.id))
    for e in d.edges.values():
        if e.kind == "deploy":
            s = d.nodes.get(e.source)
            if s is not None and s.kind != "artifact":
                issues.append(Issue("Warnung", "«deploy» sollte von einem Artefakt ausgehen.",
                                    e.id))
    issues.extend(_check_timing(d))
    if d.type == "interaction_overview" or any(n.kind in catalog.INTERACTION_NODES
                                               for n in d.nodes.values()):
        issues.extend(_check_overview(d, project))
    if d.type == "communication":
        seen = {}
        for e in d.edges.values():
            for m in catalog.link_messages(e):
                num = str(m.get("number", "") or "").strip()
                if num and not str(m.get("text", "") or "").strip():
                    seen.setdefault(num, []).append(e.id)
        for num, where in seen.items():
            if len(where) > 1:
                issues.append(Issue("Hinweis", f"Sequenznummer {num} kommt {len(where)}-mal "
                                               f"vor.", where[0]))
    # Generalisierungszyklen
    parents = {}
    for e in d.edges.values():
        if e.kind == "generalization":
            parents.setdefault(e.source, set()).add(e.target)

    def has_cycle(start):
        stack, seen = list(parents.get(start, ())), set()
        while stack:
            cur = stack.pop()
            if cur == start:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(parents.get(cur, ()))
        return False

    for nid in parents:
        if has_cycle(nid):
            issues.append(Issue("Fehler", "Zyklische Vererbung.", nid))
    # doppelte Klassennamen
    names = {}
    for n in d.nodes.values():
        if n.kind in ("class", "interface", "enum") and n.name.strip():
            names.setdefault((n.parent, n.name.strip()), []).append(n.id)
    for (_, name), ids in names.items():
        if len(ids) > 1:
            issues.append(Issue("Warnung", f"Name „{name}“ kommt mehrfach vor.", ids[1]))
    # Start-/Endknoten
    if d.type in ("activity", "state", "interaction_overview"):
        top_initial = [n for n in d.nodes.values() if n.kind == "initial"
                       and (n.parent is None
                            or d.nodes[n.parent].kind in ("partition", "io_frame"))]
        if not top_initial:
            issues.append(Issue("Hinweis", "Kein Startknoten vorhanden."))
        elif len(top_initial) > 1 and d.type == "state":
            issues.append(Issue("Warnung", "Mehrere Startzustände auf oberster Ebene.",
                                top_initial[1].id))
    if d.type in ("activity", "interaction_overview"):
        for n in d.nodes.values():
            if n.kind == "decision":
                outs = [e for e in d.edges.values() if e.source == n.id]
                if len(outs) > 1 and any(not e.props.get("guard") for e in outs):
                    issues.append(Issue("Warnung", "Ausgänge einer Verzweigung brauchen "
                                                   "Bedingungen [Guard].", n.id))
    for n in d.nodes.values():
        if n.kind in ("action", "state") and not d.edges_of([n.id]):
            issues.append(Issue("Hinweis", f"„{n.name or n.kind}“ ist mit nichts verbunden.",
                                n.id))
    return issues


def _check_overview(d: Diagram, project) -> List[Issue]:
    """Interaktionsübersicht: Verweise und einfache Graph-Hinweise (keine Ablaufanalyse)."""
    from umlstudio.model import overview as ov
    out: List[Issue] = []
    flows = [e for e in d.edges.values() if e.kind == "control_flow"]
    for n in d.nodes.values():
        if n.kind in ov.NODES:
            kind_label = catalog.NODE_KINDS[n.kind].label
            if project is not None:
                t, st = ov.resolve(project, n)
                if st == ov.MISSING:
                    known = str(n.props.get("target_name") or "").strip()
                    out.append(Issue("Warnung", f"{kind_label}: Ziel-Diagramm "
                                     f"{'„' + known + '“ ' if known else ''}fehlt im Projekt "
                                     f"(gelöscht?). Bitte neu zuordnen.", n.id))
                elif st == ov.WRONG_TYPE:
                    out.append(Issue("Fehler", f"{kind_label}: „{t.name}“ ist kein Sequenz-, "
                                     f"Kommunikations- oder Timingdiagramm.", n.id))
                elif st == ov.EXTERNAL:
                    name = str(n.props.get("ref_name")).strip()
                    if n.kind == "io_inline":
                        out.append(Issue("Warnung", f"Inline-Interaktion „{name}“ ist nicht mit "
                                         f"einem Diagramm des Projekts verknüpft – es wird kein "
                                         f"Inhalt gezeigt.", n.id))
                    else:
                        out.append(Issue("Hinweis", f"Externe Referenz „{name}“ – nicht im "
                                         f"Projekt, wird nicht geprüft.", n.id))
                elif st == ov.EMPTY:
                    out.append(Issue("Warnung", f"{kind_label} ohne zugeordnete Interaktion.",
                                     n.id))
            ins = [e for e in flows if e.target == n.id]
            outs = [e for e in flows if e.source == n.id]
            if not ins:
                out.append(Issue("Hinweis", f"{kind_label} „{ov.label(project, n)}“ hat keinen "
                                 f"eingehenden Kontrollfluss.", n.id))
            if not outs:
                out.append(Issue("Hinweis", f"{kind_label} „{ov.label(project, n)}“ hat keinen "
                                 f"ausgehenden Kontrollfluss.", n.id))
        elif n.kind == "fork" and d.type == "interaction_overview":
            ins = [e for e in flows if e.target == n.id]
            outs = [e for e in flows if e.source == n.id]
            if len(ins) <= 1 and len(outs) <= 1:
                out.append(Issue("Hinweis", "Gabelung/Vereinigung mit nur einem Ein- und "
                                            "Ausgang ist wirkungslos.", n.id))
        elif n.kind == "decision" and d.type == "interaction_overview":
            if not [e for e in flows if e.target == n.id] or \
                    not [e for e in flows if e.source == n.id]:
                out.append(Issue("Warnung", "Verzweigung ohne Ein- oder Ausgang.", n.id))
    if d.type == "interaction_overview":
        if not any(n.kind == "final" or n.kind == "flow_final" for n in d.nodes.values()):
            out.append(Issue("Hinweis", "Kein Endknoten vorhanden."))
        if not any(n.kind == "io_frame" for n in d.nodes.values()):
            out.append(Issue("Hinweis", "Kein Interaktionsrahmen (sd) vorhanden."))
        for n in d.nodes.values():
            if n.kind != "io_frame" and n.kind != "note" and n.parent is None and any(
                    f.kind == "io_frame" for f in d.nodes.values()):
                out.append(Issue("Hinweis", "Knoten liegt außerhalb des Interaktionsrahmens.",
                                 n.id))
    return out


def _check_timing(d: Diagram) -> List[Issue]:
    """Prüfregeln des Timingdiagramms (nur Zahlenvergleiche, keine Simulation)."""
    from umlstudio.model import timing as tm
    out: List[Issue] = []
    for n in d.nodes.values():
        p = n.props
        if n.kind == tm.FRAME:
            t0, t1 = tm.num(p.get("t_start"), 0.0), tm.num(p.get("t_end"), 100.0)
            if t1 <= t0:
                out.append(Issue("Fehler", f"Zeitachse: Ende ({tm.fmt(t1)}) muss größer als "
                                           f"Start ({tm.fmt(t0)}) sein.", n.id))
            tick = tm.num(p.get("tick"))
            if "tick" in p and (tick is None or tick <= 0):
                out.append(Issue("Fehler", "Achsenmarken-Abstand muss größer als 0 sein.", n.id))
            elif tick and t1 > t0 and (t1 - t0) / tick > tm.MAX_TICKS:
                out.append(Issue("Warnung", f"Zu viele Achsenmarken – es wird automatisch "
                                            f"{tm.fmt(tm.axis(n)['tick'])} verwendet.", n.id))
            for line in tm.bad_marker_lines(n):
                out.append(Issue("Warnung", f"Zeitmarke „{line}“ nicht lesbar "
                                            f"(Form: t1 = 100).", n.id))
            ax = tm.axis(n)
            for name, t in tm.markers(n):
                if not ax["t_start"] <= t <= ax["t_end"]:
                    out.append(Issue("Warnung", f"Zeitmarke {name} liegt außerhalb der "
                                                f"Zeitachse.", n.id))
        if n.kind not in tm.LANES:
            continue
        fr = tm.frame_of(d, n)
        if fr is None:
            out.append(Issue("Warnung", "Lebenslinie liegt in keinem Timing-Rahmen "
                                        "(keine gemeinsame Zeitachse).", n.id))
        ax = tm.axis(fr or n)
        st = tm.states(n)
        if n.kind == tm.STATE_LANE:
            if not st:
                out.append(Issue("Fehler", "Zustands-Lebenslinie ohne Zustände.", n.id))
            elif len(set(st)) != len(st):
                out.append(Issue("Warnung", "Ein Zustand ist mehrfach aufgeführt.", n.id))
        raw = p.get("changes") if isinstance(p.get("changes"), list) else []
        times = [tm.num(c.get("t")) for c in raw if isinstance(c, dict)]
        if not raw:
            out.append(Issue("Hinweis", "Lebenslinie ohne Verlauf (keine Wechsel).", n.id))
        if times != sorted(t for t in times if t is not None):
            out.append(Issue("Hinweis", "Wechsel sind nicht nach Zeit sortiert "
                                        "(werden sortiert dargestellt).", n.id))
        seen = set()
        for c in tm.changes(n):
            t = c["t"]
            if t in seen:
                out.append(Issue("Fehler", f"Zwei Wechsel zum selben Zeitpunkt {tm.fmt(t)}.",
                                 n.id))
            seen.add(t)
            if n.kind == tm.STATE_LANE and str(c.get("value", "")) not in st:
                out.append(Issue("Fehler", f"Unbekannter Zustand „{c.get('value', '')}“ bei "
                                           f"t = {tm.fmt(t)}.", n.id))
            if not ax["t_start"] <= t <= ax["t_end"]:
                out.append(Issue("Warnung", f"Wechsel bei t = {tm.fmt(t)} liegt außerhalb der "
                                            f"Zeitachse.", n.id))
    for e in d.edges.values():
        if e.kind not in tm.EDGES:
            continue
        s, t = d.nodes.get(e.source), d.nodes.get(e.target)
        if s is None or t is None:
            continue
        if s.kind not in tm.LANES or t.kind not in tm.LANES:
            out.append(Issue("Fehler", "Timing-Verbindung muss auf Lebenslinien liegen.", e.id))
            continue
        a, b = tm.edge_times(e)
        ax = tm.axis(tm.frame_of(d, s) or s)
        unit = ax["unit"]
        if e.kind == tm.MSG:
            if b < a:
                out.append(Issue("Fehler", f"Negative Latenz: Empfang ({tm.fmt(b)}) vor dem "
                                           f"Senden ({tm.fmt(a)}).", e.id))
            if tm.frame_of(d, s) is not tm.frame_of(d, t):
                out.append(Issue("Warnung", "Zeitnachricht zwischen verschiedenen "
                                            "Zeitachsen.", e.id))
        if e.kind in tm.SELF_EDGES and e.source != e.target:
            out.append(Issue("Fehler", "Zeitschranke muss auf einer Lebenslinie liegen.", e.id))
        if e.kind == tm.DURATION:
            if b < a:
                out.append(Issue("Fehler", "Dauerschranke: Ende liegt vor dem Beginn.", e.id))
            lo, hi = tm.num(e.props.get("min")), tm.num(e.props.get("max"))
            if lo is not None and hi is not None and lo > hi:
                out.append(Issue("Fehler", "Dauerschranke: Mindestdauer größer als "
                                           "Höchstdauer.", e.id))
            elif tm.duration_status(e) is False:
                rng = f"[{tm.fmt(lo) if lo is not None else '–'} … " \
                      f"{tm.fmt(hi) if hi is not None else '–'}] {unit}"
                out.append(Issue("Fehler", f"Zeitschranke verletzt: Dauer {tm.fmt(b - a)} "
                                           f"{unit} liegt nicht in {rng}.", e.id))
        for x in {a, b}:
            if not ax["t_start"] <= x <= ax["t_end"]:
                out.append(Issue("Warnung", f"Zeitpunkt {tm.fmt(x)} liegt außerhalb der "
                                            f"Zeitachse.", e.id))
    return out
