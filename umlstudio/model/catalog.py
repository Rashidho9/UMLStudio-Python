"""Katalog aller unterstützten Diagrammtypen, Elementarten und Verbindungsarten.

Hier ist zentral festgelegt, welche Elemente es je Diagrammtyp gibt, wie sie
heißen (deutsch), welche Standardgröße sie haben, ob sie andere Elemente
enthalten können (Container) und welche Eigenschaften bearbeitbar sind.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# Eigenschaftsdefinition: (Schlüssel, Beschriftung, Typ, Auswahlwerte)
# Typen: "text", "multiline", "bool", "choice", "number" (Zahl, leer = nicht gesetzt)
Prop = Tuple[str, str, str, Optional[List[str]]]


def P(key: str, label: str, typ: str = "text", choices: Optional[List[str]] = None) -> Prop:
    return (key, label, typ, choices)


NAME = P("name", "Name")


@dataclass(frozen=True)
class NodeKind:
    key: str
    label: str
    w: float
    h: float
    shape: str
    props: Tuple[Prop, ...] = (NAME,)
    container: bool = False
    default_name: str = ""
    resizable: bool = True
    tooltip: str = ""
    min_w: float = 10
    min_h: float = 6


@dataclass(frozen=True)
class EdgeKind:
    key: str
    label: str
    line: str = "solid"          # solid | dash
    end: str = "none"            # none | open | filled | triangle | diamond | filled_diamond
    stereotype: str = ""
    props: Tuple[Prop, ...] = (NAME,)
    message: bool = False        # Sequenzdiagramm-Nachricht (waagerecht, mit y-Position)
    tooltip: str = ""


ROLE_PROPS = (
    NAME,
    P("source_role", "Rolle (Quelle)"), P("source_mult", "Multiplizität (Quelle)"),
    P("target_role", "Rolle (Ziel)"), P("target_mult", "Multiplizität (Ziel)"),
)

NODE_KINDS: Dict[str, NodeKind] = {}
EDGE_KINDS: Dict[str, EdgeKind] = {}


def _n(*a, **kw):
    k = NodeKind(*a, **kw)
    NODE_KINDS[k.key] = k


def _e(*a, **kw):
    k = EdgeKind(*a, **kw)
    EDGE_KINDS[k.key] = k


# ---------------------------------------------------------------- Elemente
_n("note", "Notiz", 170, 80, "note", (P("name", "Text", "multiline"),), default_name="Notiz")
_n("class", "Klasse", 160, 80, "class",
   (NAME, P("stereotype", "Stereotyp"), P("abstract", "Abstrakt", "bool"),
    P("attributes", "Attribute (eine Zeile je Attribut)", "multiline"),
    P("operations", "Methoden (eine Zeile je Methode)", "multiline")),
   default_name="Klasse",
   tooltip="Präfix {static} unterstreicht, {abstract} setzt kursiv.")
_n("interface", "Schnittstelle", 190, 90, "class",
   (NAME, P("attributes", "Attribute", "multiline"), P("operations", "Methoden", "multiline")),
   default_name="Schnittstelle")
_n("enum", "Aufzählung", 170, 100, "class",
   (NAME, P("attributes", "Literale (eine Zeile je Wert)", "multiline"),
    P("operations", "Methoden", "multiline")), default_name="Aufzaehlung")
_n("object", "Objekt", 180, 80, "object",
   (P("name", "Objektname"), P("classifier", "Klasse"),
    P("attributes", "Attributwerte (z. B. name = \"Ali\")", "multiline")), default_name="objekt")
_n("package", "Paket", 280, 190, "package", (NAME, P("stereotype", "Stereotyp")),
   container=True, default_name="paket")
_n("structured_class", "Strukturierte Klasse", 340, 220, "structured",
   (NAME, P("stereotype", "Stereotyp")), container=True, default_name="Klasse")
_n("part", "Part (Teil)", 150, 60, "part",
   (P("name", "Name"), P("type", "Typ"), P("multiplicity", "Multiplizität")), default_name="teil",
   container=True)
_n("port", "Port", 18, 18, "port", (NAME,), resizable=False, default_name="p",
   tooltip="Auf den Rand eines Containers setzen.")
_n("provided_interface", "Bereitgestellte Schnittstelle (Ball)", 22, 22, "ball", (NAME,),
   resizable=False, default_name="ISchnittstelle")
_n("required_interface", "Benötigte Schnittstelle (Socket)", 22, 22, "socket", (NAME,),
   resizable=False, default_name="ISchnittstelle")
_n("component", "Komponente", 220, 130, "component", (NAME, P("stereotype", "Stereotyp")),
   container=True, default_name="Komponente")
_n("artifact", "Artefakt", 160, 70, "artifact", (NAME,), default_name="app.jar")
_n("deploy_node", "Knoten", 260, 170, "node3d", (NAME, P("stereotype", "Stereotyp")),
   container=True, default_name="Server")
_n("device", "Gerät", 260, 170, "node3d", (NAME,), container=True, default_name="PC")
_n("exec_env", "Ausführungsumgebung", 220, 130, "node3d", (NAME,), container=True,
   default_name="JVM")
_n("actor", "Akteur", 50, 90, "actor", (NAME,), default_name="Akteur", min_w=30, min_h=50)
_n("usecase", "Anwendungsfall", 170, 70, "usecase",
   (NAME, P("extension_points", "Erweiterungspunkte", "multiline")), default_name="Anwendungsfall")
_n("system_boundary", "Systemgrenze", 320, 380, "boundary", (NAME,), container=True,
   default_name="System")
_n("lifeline", "Lebenslinie", 130, 420, "lifeline",
   (P("name", "Name"), P("type", "Typ (Klasse)")), container=True, default_name="objekt",
   min_h=60)
_n("actor_lifeline", "Akteur-Lebenslinie", 90, 420, "actor_lifeline", (NAME,), container=True,
   default_name="Benutzer", min_h=100)
_n("activation", "Aktivierungsbalken", 14, 90, "activation", (), min_w=8, min_h=10,
   tooltip="Auf eine Lebenslinie setzen.")
_n("fragment", "Kombiniertes Fragment", 320, 170, "fragment",
   (P("operator", "Operator", "choice",
      ["alt", "opt", "loop", "par", "break", "critical", "neg", "ref", "seq", "strict"]),
    P("operands", "Bedingungen (eine Zeile je Operand, z. B. [x > 0])", "multiline")),
   container=True)
_n("destruction", "Zerstörung (X)", 22, 22, "destruction", (), resizable=False)
_n("initial", "Startknoten", 26, 26, "initial", (), resizable=False)
_n("final", "Endknoten", 30, 30, "final", (), resizable=False)
_n("flow_final", "Ablaufende", 28, 28, "flow_final", (), resizable=False)
_n("action", "Aktion", 150, 54, "action", (NAME,), default_name="Aktion")
_n("decision", "Verzweigung / Zusammenführung", 40, 40, "diamond", (NAME,), min_w=20, min_h=20)
_n("fork", "Gabelung / Vereinigung", 130, 8, "bar", (), min_w=4, min_h=4)
_n("object_node", "Objektknoten", 130, 50, "rect",
   (NAME, P("state", "Zustand (z. B. bezahlt)")), default_name="Objekt")
_n("send_signal", "Signal senden", 150, 50, "send_signal", (NAME,), default_name="Signal")
_n("accept_event", "Ereignis annehmen", 150, 50, "accept_event", (NAME,), default_name="Ereignis")
_n("partition", "Aktivitätsbereich (Swimlane)", 230, 520, "partition", (NAME,),
   container=True, default_name="Bereich")
_n("partition_h", "Aktivitätsbereich waagerecht (Swimlane)", 620, 170, "partition_h", (NAME,),
   container=True, default_name="Bereich")
_n("pin", "Pin (Ein-/Ausgabe)", 12, 12, "pin", (NAME, P("type", "Typ")), resizable=False,
   default_name="", tooltip="Auf den Rand einer Aktion setzen – rastet dort ein.")
_n("region", "Region (orthogonaler Bereich)", 340, 100, "region", (P("name", "Name (optional)"),),
   container=True, default_name="",
   tooltip="In einen zusammengesetzten Zustand setzen; Breite passt sich automatisch an.")
_n("collaboration", "Kollaboration", 320, 190, "collaboration", (NAME,), container=True,
   default_name="Kollaboration", tooltip="Gestrichelte Ellipse; Rollen als Parts hineinsetzen.")
_n("comm_object", "Objekt / Rolle", 170, 50, "comm_object",
   (P("name", "Objektname (leer = anonym)"), P("classifier", "Klasse"),
    P("multi", "Multiobjekt (gestapelt)", "bool")),
   default_name="objekt",
   tooltip="Beschriftung „objektName : KlassenName“ oder anonym „: KlassenName“ (unterstrichen).")
_n("io_frame", "Interaktionsrahmen (sd)", 820, 560, "io_frame", (NAME,), container=True,
   default_name="Gesamtablauf", min_w=200, min_h=120,
   tooltip="Äußerer Rahmen „sd Name“ des Gesamtablaufs. Knoten hineinsetzen – sie bewegen sich "
           "mit dem Rahmen.")
_n("io_ref", "Interaktionsreferenz (ref)", 210, 64, "io_ref",
   (P("ref_name", "Freier Name (nur ohne Ziel-Diagramm, z. B. extern)"),),
   default_name="", min_w=80, min_h=36,
   tooltip="Verweist auf ein Sequenz-, Kommunikations- oder Timingdiagramm dieses Projekts "
           "(Auswahl „Ziel-Diagramm“). Doppelklick öffnet das Ziel.")
_n("io_inline", "Inline-Interaktion", 320, 210, "io_inline",
   (P("ref_name", "Freier Name (nur ohne Ziel-Diagramm)"),),
   default_name="", min_w=120, min_h=80,
   tooltip="Zeigt den echten Inhalt des Ziel-Diagramms verkleinert im Knoten. Bearbeitet wird "
           "im Ziel-Diagramm (Doppelklick öffnet es).")
_n("timing_frame", "Timing-Rahmen (Zeitachse)", 760, 260, "timing_frame",
   (NAME, P("t_start", "Zeitachse von", "number"), P("t_end", "Zeitachse bis", "number"),
    P("tick", "Achsenmarke alle", "number"), P("unit", "Zeiteinheit (z. B. ms, s)"),
    P("label_width", "Breite der Namensspalte", "number"),
    P("markers", "Relative Zeitmarken (je Zeile: t1 = 100)", "multiline")),
   container=True, default_name="Ablauf", min_w=300, min_h=120,
   tooltip="Gemeinsame lineare Zeitachse. Lebenslinien hineinsetzen – sie liegen "
           "untereinander und nutzen dieselbe Skala.")
_n("timing_state_lane", "Zustands-Lebenslinie", 600, 80, "timing_state_lane",
   (P("name", "Name"), P("classifier", "Klasse"),
    P("states", "Mögliche Zustände (eine Zeile je Zustand, oben → unten)", "multiline"),
    P("slope", "Dauer eines Wechsels (0 = senkrecht)", "number")),
   default_name="objekt", min_w=200, min_h=40,
   tooltip="In einen Timing-Rahmen setzen. Zustandswechsel in der Tabelle unten eintragen.")
_n("timing_value_lane", "Wertverlauf-Lebenslinie", 600, 46, "timing_value_lane",
   (P("name", "Name"), P("classifier", "Klasse"),
    P("slope", "Dauer eines Wechsels (0 = kurze Kreuzung)", "number")),
   default_name="bus", min_w=200, min_h=40,
   tooltip="In einen Timing-Rahmen setzen. Werte (z. B. 0x3F) in der Tabelle unten eintragen.")
_n("state", "Zustand", 160, 70, "state",
   (NAME, P("activities", "Innere Aktivitäten (entry / ..., do / ..., exit / ...)", "multiline")),
   default_name="Zustand")
_n("composite_state", "Zusammengesetzter Zustand", 340, 230, "composite_state",
   (NAME, P("activities", "Innere Aktivitäten", "multiline")), container=True,
   default_name="Zustand")
_n("choice", "Auswahl (Choice)", 36, 36, "diamond", (NAME,), min_w=20, min_h=20)
_n("history", "Historie", 30, 30, "history", (P("deep", "Tiefe Historie (H*)", "bool"),),
   resizable=False)

# ---------------------------------------------------------- Verbindungen
_e("association", "Assoziation", props=ROLE_PROPS)
_e("directed_association", "Gerichtete Assoziation", end="open", props=ROLE_PROPS)
_e("aggregation", "Aggregation", end="diamond", props=ROLE_PROPS,
   tooltip="Vom Teil zum Ganzen ziehen (Raute am Ganzen).")
_e("composition", "Komposition", end="filled_diamond", props=ROLE_PROPS,
   tooltip="Vom Teil zum Ganzen ziehen (Raute am Ganzen).")
_e("generalization", "Generalisierung (Vererbung)", end="triangle", props=(),
   tooltip="Von der Unterklasse zur Oberklasse ziehen.")
_e("realization", "Realisierung", line="dash", end="triangle", props=(),
   tooltip="Von der Klasse zur Schnittstelle ziehen.")
_e("dependency", "Abhängigkeit", line="dash", end="open",
   props=(NAME, P("stereotype", "Stereotyp")))
_e("usage", "Verwendung «use»", line="dash", end="open", stereotype="use")
_e("note_link", "Notizverbindung", line="dash", props=())
_e("assoc_class_link", "Assoziationsklasse", line="dash", props=(),
   tooltip="Von der Klasse auf eine bestehende Assoziationslinie ziehen.")
_e("link", "Link", props=ROLE_PROPS)
_e("pkg_import", "Paketimport «import»", line="dash", end="open", stereotype="import", props=())
_e("pkg_access", "Paketzugriff «access»", line="dash", end="open", stereotype="access", props=())
_e("pkg_merge", "Paketverschmelzung «merge»", line="dash", end="open", stereotype="merge", props=())
_e("connector", "Konnektor", props=ROLE_PROPS)
_e("delegation", "Delegationskonnektor", end="open", stereotype="delegate", props=(NAME,))
_e("assembly", "Assembly-Konnektor", props=(NAME,),
   tooltip="Verbindet Ball (bereitgestellt) und Socket (benötigt).")
_e("interface_link", "Schnittstellenanbindung", props=(),
   tooltip="Verbindet eine Komponente/Port mit Ball oder Socket.")
_e("communication_path", "Kommunikationspfad", props=ROLE_PROPS)
_e("deploy", "Verteilung «deploy»", line="dash", end="open", stereotype="deploy", props=())
_e("manifest", "Manifestation «manifest»", line="dash", end="open", stereotype="manifest", props=())
_e("uc_association", "Assoziation", props=(NAME, P("source_mult", "Multiplizität (Quelle)"),
                                            P("target_mult", "Multiplizität (Ziel)")))
_e("include", "Einbeziehung «include»", line="dash", end="open", stereotype="include", props=(),
   tooltip="Vom Basis-Anwendungsfall zum einbezogenen ziehen.")
_e("extend", "Erweiterung «extend»", line="dash", end="open", stereotype="extend",
   props=(P("condition", "Bedingung"),),
   tooltip="Vom erweiternden zum Basis-Anwendungsfall ziehen.")
_e("sync_msg", "Synchrone Nachricht", end="filled", message=True,
   props=(P("name", "Nachricht (z. B. 1: bestellen())"),))
_e("async_msg", "Asynchrone Nachricht", end="open", message=True,
   props=(P("name", "Nachricht"),))
_e("reply_msg", "Antwortnachricht", line="dash", end="open", message=True,
   props=(P("name", "Rückgabe"),))
_e("create_msg", "Erzeugungsnachricht", line="dash", end="open", message=True,
   stereotype="create", props=(P("name", "Nachricht"),))
_e("control_flow", "Kontrollfluss", end="open", props=(NAME, P("guard", "Bedingung [Guard]")))
_e("object_flow", "Objektfluss", end="open", props=(NAME, P("guard", "Bedingung [Guard]")))
_e("comm_link", "Kommunikationslink", props=(),
   tooltip="Durchgezogene Linie ohne Pfeilspitzen. Nachrichten werden im Eigenschaftsbereich "
           "zu diesem Link hinzugefügt und als Pfeile parallel zur Linie gezeichnet.")
_e("timing_msg", "Zeitnachricht", end="open",
   props=(P("name", "Nachricht"), P("send", "Sendezeit", "number"),
          P("receive", "Empfangszeit", "number")),
   tooltip="Von der sendenden zur empfangenden Lebenslinie ziehen; die x-Positionen "
           "ergeben Sende- und Empfangszeit (danach genau eintragbar).")
_e("timing_duration", "Dauerschranke", props=(
    P("text", "Text (leer = automatisch, z. B. {d ≤ 2 s})"),
    P("t1", "Beginn", "number"), P("t2", "Ende", "number"),
    P("min", "Mindestdauer (optional)", "number"), P("max", "Höchstdauer (optional)", "number")),
   tooltip="Auf einer Lebenslinie von Beginn bis Ende ziehen. Mit Mindest-/Höchstdauer "
           "prüft „Modell prüfen“ die eingetragene Dauer.")
_e("timing_time", "Zeitpunktschranke", line="dash", props=(
    P("text", "Text (leer = automatisch, z. B. {t = 100 ms})"), P("t", "Zeitpunkt", "number")),
   tooltip="Auf die Lebenslinie am gewünschten Zeitpunkt klicken bzw. kurz ziehen.")
_e("transition", "Transition", end="open",
   props=(P("trigger", "Ereignis (Trigger)"), P("guard", "Bedingung [Guard]"),
          P("effect", "Effekt (Aktion)")))


@dataclass(frozen=True)
class DiagramType:
    key: str
    label: str
    nodes: Tuple[str, ...]
    edges: Tuple[str, ...]
    description: str = ""


DIAGRAM_TYPES: Dict[str, DiagramType] = {}


def _d(*a, **kw):
    t = DiagramType(*a, **kw)
    DIAGRAM_TYPES[t.key] = t


_d("class", "Klassendiagramm", ("class", "interface", "enum", "note"),
   ("association", "directed_association", "aggregation", "composition", "generalization",
    "realization", "dependency", "assoc_class_link", "note_link"), "Statische Struktur: Klassen und Beziehungen")
_d("object", "Objektdiagramm", ("object", "note"),
   ("link", "aggregation", "composition", "dependency", "note_link"), "Momentaufnahme konkreter Objekte")
_d("package", "Paketdiagramm", ("package", "class", "interface", "note"),
   ("dependency", "pkg_import", "pkg_access", "pkg_merge", "note_link"), "Gliederung in Pakete")
_d("composite", "Kompositionsstrukturdiagramm",
   ("structured_class", "collaboration", "part", "port", "provided_interface",
    "required_interface", "note"),
   ("connector", "delegation", "assembly", "interface_link", "note_link"),
   "Innerer Aufbau einer Klasse mit Parts, Ports und Konnektoren")
_d("component", "Komponentendiagramm",
   ("component", "port", "provided_interface", "required_interface", "artifact", "note"),
   ("assembly", "interface_link", "delegation", "dependency", "usage", "realization",
    "manifest", "note_link"), "Komponenten und Schnittstellen")
_d("deployment", "Verteilungsdiagramm",
   ("deploy_node", "device", "exec_env", "artifact", "component", "note"),
   ("communication_path", "deploy", "manifest", "dependency", "note_link"),
   "Hardware, Laufzeitumgebungen und Artefakte")
_d("usecase", "Anwendungsfalldiagramm", ("actor", "usecase", "system_boundary", "note"),
   ("uc_association", "include", "extend", "generalization", "note_link"),
   "Akteure und Anwendungsfälle")
_d("sequence", "Sequenzdiagramm",
   ("lifeline", "actor_lifeline", "activation", "fragment", "destruction", "note"),
   ("sync_msg", "async_msg", "reply_msg", "create_msg", "note_link"),
   "Nachrichtenaustausch in zeitlicher Reihenfolge")
_d("activity", "Aktivitätsdiagramm",
   ("initial", "action", "pin", "decision", "fork", "object_node", "send_signal",
    "accept_event", "final", "flow_final", "partition", "partition_h", "note"),
   ("control_flow", "object_flow", "note_link"), "Abläufe mit Aktionen und Verzweigungen")
_d("state", "Zustandsdiagramm",
   ("initial", "state", "composite_state", "region", "choice", "fork", "history", "final",
    "note"),
   ("transition", "note_link"), "Zustände und Übergänge (Zustandsautomat)")
_d("communication", "Kommunikationsdiagramm", ("comm_object", "note"),
   ("comm_link", "note_link"),
   "Objekte, Links und nummerierte Nachrichten (Interaktion als Netzwerk)")
_d("timing", "Timingdiagramm",
   ("timing_frame", "timing_state_lane", "timing_value_lane", "note"),
   ("timing_msg", "timing_duration", "timing_time", "note_link"),
   "Zustände und Werte über einer gemeinsamen, linearen Zeitachse")

_d("interaction_overview", "Interaktionsübersichtsdiagramm",
   ("io_frame", "initial", "io_ref", "io_inline", "decision", "fork", "final", "flow_final",
    "note"),
   ("control_flow", "note_link"),
   "Kontrollfluss zwischen Interaktionen (Referenzen ref und Inline-Interaktionen)")

# Interaktionsübersicht: Knoten mit Verweis auf ein Diagramm und erlaubte Zieltypen
INTERACTION_NODES = ("io_ref", "io_inline")
INTERACTION_TARGET_TYPES = ("sequence", "communication", "timing")

STEREOTYPE_FIXED = {
    "interface": "interface", "enum": "enumeration", "component": "component",
    "artifact": "artifact", "device": "device", "exec_env": "executionEnvironment",
}


# Assoziationsarten, auf die eine Assoziationsklasse zeigen darf
ASSOCIATION_KINDS = ("association", "directed_association", "aggregation", "composition")
# Elemente, an deren Rand Pins einrasten
PIN_HOSTS = ("action", "send_signal", "accept_event")
# Verbindungen, deren Ziel eine andere Verbindung ist
EDGE_TO_EDGE = ("assoc_class_link",)


# Verbindungen, die Nachrichten (Kommunikationsdiagramm) tragen
MESSAGE_LINKS = ("comm_link",)
# Felder einer Nachricht an einem Kommunikationslink
MESSAGE_TEXT_FIELDS = ("number", "condition", "result", "operation", "arguments", "text")
MESSAGE_DIRECTIONS = ("forward", "backward")   # Quelle → Ziel | Ziel → Quelle
MESSAGE_CALLS = ("sync", "async")              # gefüllte | offene Pfeilspitze


# Zeitbezogene Verbindungen (Timingdiagramm)
TIMING_EDGES = ("timing_msg", "timing_duration", "timing_time")


def edge_group(kind: str) -> str:
    """Verbindungsarten derselben Gruppe dürfen ineinander umgewandelt werden."""
    if kind in EDGE_TO_EDGE:
        return "edge_to_edge"
    if kind in MESSAGE_LINKS:
        return "message_link"
    if kind in TIMING_EDGES:
        return kind
    k = EDGE_KINDS.get(kind)
    return "message" if k is not None and k.message else "normal"


def link_messages(edge) -> list:
    """Nachrichten eines Kommunikationslinks (Liste von dicts, nie ``None``)."""
    m = edge.props.get("messages") if edge is not None else None
    return [x for x in m if isinstance(x, dict)] if isinstance(m, list) else []


def message_label(m: dict) -> str:
    """Beschriftung einer Nachricht nach UML:
    ``Nummer[*] [Bedingung]: [rückgabe :=] operation(argumente)``.

    Ist ``text`` gesetzt, wird dieser Freitext unverändert angezeigt.
    """
    free = str(m.get("text", "") or "").strip()
    if free:
        return free
    num = str(m.get("number", "") or "").strip()
    if m.get("iteration"):
        num += "*"
    cond = str(m.get("condition", "") or "").strip()
    if cond:
        num += (" " if num else "") + "[" + cond.strip("[]").strip() + "]"
    op = str(m.get("operation", "") or "").strip()
    args = str(m.get("arguments", "") or "").strip()
    if op and "(" not in op:
        op = f"{op}({args})"
    elif not op and args:
        op = f"({args})"
    res = str(m.get("result", "") or "").strip()
    if res and op:
        op = f"{res} := {op}"
    elif res:
        op = f"{res} :="
    if num and op:
        return f"{num}: {op}"
    return num + (":" if num else "") if not op else op


def node_kind(key: str) -> NodeKind:
    return NODE_KINDS[key]


def edge_kind(key: str) -> EdgeKind:
    return EDGE_KINDS[key]


def diagram_type(key: str) -> DiagramType:
    return DIAGRAM_TYPES[key]


def edge_label(edge) -> str:
    """Beschriftung in der Mitte einer Verbindung."""
    k = EDGE_KINDS.get(edge.kind)
    p = edge.props
    if edge.kind == "transition":
        txt = p.get("trigger", "") or ""
        if p.get("guard"):
            txt += (" " if txt else "") + "[" + str(p["guard"]).strip("[]") + "]"
        if p.get("effect"):
            txt += " / " + str(p["effect"])
        return txt
    parts = []
    st = (p.get("stereotype") or (k.stereotype if k else "")) if k else ""
    if st:
        parts.append("«" + st.strip("«»") + "»")
    if edge.name:
        parts.append(edge.name)
    if p.get("guard"):
        parts.append("[" + str(p["guard"]).strip("[]") + "]")
    if edge.kind == "extend" and p.get("condition"):
        parts.append("{Bedingung: " + str(p["condition"]) + "}")
    return "\n".join(parts) if edge.kind != "extend" else "\n".join(parts)
