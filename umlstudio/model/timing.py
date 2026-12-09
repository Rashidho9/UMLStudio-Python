"""Timingdiagramm: Zeitachse, Lebenslinien-Verläufe und Zeitschranken (ohne Qt).

Aufbau im Modell
----------------
* ``timing_frame`` (Container): gemeinsame, **lineare** Zeitachse aller enthaltenen
  Lebenslinien. Eigenschaften: ``t_start``, ``t_end``, ``tick`` (Abstand der
  Achsenmarken), ``unit`` (z. B. ``ms``), ``label_width`` (Breite der Namensspalte),
  ``markers`` (relative Marken, je Zeile ``t1 = 100``).
* ``timing_state_lane``: Zustands-Lebenslinie. ``states`` = mögliche Zustände (eine
  Zeile je Zustand, von oben nach unten), ``changes`` = Liste von Wechseln
  ``{"id", "t", "value", "event"}``, ``slope`` = Dauer eines Wechsels (0 = senkrecht).
* ``timing_value_lane``: Wertverlauf-Lebenslinie, ``changes`` wie oben (``value`` = Text).
* Verbindungen ``timing_msg`` (``send``/``receive``), ``timing_duration`` (``t1``/``t2``,
  optional ``min``/``max``) und ``timing_time`` (``t``) zwischen bzw. auf Lebenslinien.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

FRAME = "timing_frame"
STATE_LANE = "timing_state_lane"
VALUE_LANE = "timing_value_lane"
LANES = (STATE_LANE, VALUE_LANE)
MSG = "timing_msg"
DURATION = "timing_duration"
TIMEPOINT = "timing_time"
EDGES = (MSG, DURATION, TIMEPOINT)
SELF_EDGES = (DURATION, TIMEPOINT)   # liegen auf einer einzigen Lebenslinie

FRAME_HEADER = 26.0      # Kopfzeile des Rahmens (Name)
AXIS_HEIGHT = 40.0       # Bereich der Zeitachse unten im Rahmen
RIGHT_PAD = 20.0
STATE_ROW = 24.0         # Höhe je Zustand
BAND = 30.0              # oberer Streifen je Lebenslinie für Schranken und Zeitpunkte
VALUE_LANE_H = 56.0 + BAND
MAX_TICKS = 400
DEFAULT_AXIS = {"t_start": 0.0, "t_end": 100.0, "tick": 10.0, "unit": "ms",
                "label_width": 170.0}


def num(v, default=None) -> Optional[float]:
    """Zahl aus Modellwert (int/float/Text mit Komma) oder ``default``."""
    if isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else default
    if isinstance(v, str) and v.strip():
        try:
            f = float(v.strip().replace(",", "."))
        except ValueError:
            return default
        return f if math.isfinite(f) else default
    return default


def fmt(v: float) -> str:
    """Zahl kurz darstellen (100.0 → 100, 0.25 → 0.25)."""
    return f"{v:g}" if v is not None else ""


def axis(frame) -> Dict[str, float]:
    """Gültige Achsdaten eines Rahmens (fehlerhafte Werte → Standardwerte)."""
    p = frame.props if frame is not None else {}
    t0 = num(p.get("t_start"), DEFAULT_AXIS["t_start"])
    t1 = num(p.get("t_end"), DEFAULT_AXIS["t_end"])
    if t1 <= t0:
        t1 = t0 + 1.0
    tick = num(p.get("tick"), None)
    if tick is None or tick <= 0 or (t1 - t0) / tick > MAX_TICKS:
        tick = nice_tick(t1 - t0)
    lw = num(p.get("label_width"), DEFAULT_AXIS["label_width"])
    lw = max(60.0, min(lw, 600.0))
    return {"t_start": t0, "t_end": t1, "tick": tick, "label_width": lw,
            "unit": str(p.get("unit", DEFAULT_AXIS["unit"]) if frame is not None
                        else DEFAULT_AXIS["unit"])}


def nice_tick(span: float) -> float:
    raw = span / 10.0
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1.0
    for f in (1, 2, 5, 10):
        if raw <= f * mag:
            return f * mag
    return 10 * mag


def plot_range(frame, x=None, w=None) -> Tuple[float, float]:
    """Linke und rechte x-Koordinate des Zeitbereichs eines Rahmens."""
    ax = axis(frame)
    fx = frame.x if x is None else x
    fw = frame.w if w is None else w
    left = fx + ax["label_width"]
    right = max(left + 20.0, fx + fw - RIGHT_PAD)
    return left, right


def t_to_x(frame, t: float, x=None, w=None) -> float:
    ax = axis(frame)
    left, right = plot_range(frame, x, w)
    return left + (t - ax["t_start"]) / (ax["t_end"] - ax["t_start"]) * (right - left)


def x_to_t(frame, x: float) -> float:
    ax = axis(frame)
    left, right = plot_range(frame)
    t = ax["t_start"] + (x - left) / (right - left) * (ax["t_end"] - ax["t_start"])
    return max(ax["t_start"], min(ax["t_end"], t))


def ticks(frame) -> List[float]:
    ax = axis(frame)
    out, k = [], 0
    start = math.ceil(ax["t_start"] / ax["tick"] - 1e-9)
    while k <= MAX_TICKS:
        t = (start + k) * ax["tick"]
        if t > ax["t_end"] + 1e-9:
            break
        out.append(round(t, 10))
        k += 1
    return out


def markers(frame) -> List[Tuple[str, float]]:
    """Relative Marken aus ``markers`` (Zeilen ``t1 = 100``); fehlerhafte Zeilen fehlen."""
    out = []
    for line in str((frame.props if frame else {}).get("markers", "") or "").splitlines():
        if "=" not in line:
            continue
        name, _, val = line.partition("=")
        t = num(val)
        if name.strip() and t is not None:
            out.append((name.strip(), t))
    return out


def bad_marker_lines(frame) -> List[str]:
    bad = []
    for line in str(frame.props.get("markers", "") or "").splitlines():
        if not line.strip():
            continue
        name, sep, val = line.partition("=")
        if not sep or not name.strip() or num(val) is None:
            bad.append(line.strip())
    return bad


def states(lane) -> List[str]:
    return [s.strip() for s in str(lane.props.get("states", "") or "").splitlines()
            if s.strip()]


def changes(lane) -> List[dict]:
    """Gültige Wechsel einer Lebenslinie, stabil nach Zeit sortiert."""
    raw = lane.props.get("changes") if lane is not None else None
    out = []
    for c in raw if isinstance(raw, list) else []:
        if isinstance(c, dict) and num(c.get("t")) is not None:
            out.append(dict(c, t=num(c.get("t"))))
    return sorted(out, key=lambda c: c["t"])


def value_at(lane, t: float) -> Optional[str]:
    """Zustand/Wert zum Zeitpunkt ``t`` (letzter Wechsel bei oder vor ``t``)."""
    cur = None
    for c in changes(lane):
        if c["t"] <= t + 1e-12:
            cur = str(c.get("value", ""))
        else:
            break
    return cur


def min_lane_height(lane) -> float:
    if lane.kind == STATE_LANE:
        return max(44.0 + BAND, len(states(lane)) * STATE_ROW + 8.0 + BAND)
    return VALUE_LANE_H


def state_y(lane, value: str, y=None, h=None) -> Optional[float]:
    """y-Position einer Zustandsebene (Mitte der Zeile) oder ``None`` bei unbekanntem Zustand."""
    st = states(lane)
    if value not in st:
        return None
    ly = lane.y if y is None else y
    lh = lane.h if h is None else h
    top = ly + BAND
    row = (lh - BAND - 6.0) / max(1, len(st))
    return top + row * (st.index(value) + 0.5)


def lane_y_at(lane, t: float) -> float:
    """y-Position der Verlaufslinie zum Zeitpunkt t (für Nachrichten-Endpunkte)."""
    if lane.kind == STATE_LANE:
        v = value_at(lane, t)
        y = state_y(lane, v) if v is not None else None
        if y is not None:
            return y
    return value_mid(lane)


def value_mid(lane, y=None, h=None) -> float:
    ly = lane.y if y is None else y
    lh = lane.h if h is None else h
    return ly + BAND + (lh - BAND - 16.0) / 2.0


def frame_of(d, node) -> Optional[object]:
    par = d.nodes.get(node.parent) if node is not None and node.parent else None
    return par if par is not None and par.kind == FRAME else None


def edge_times(edge) -> Tuple[float, float]:
    p = edge.props
    if edge.kind == MSG:
        return num(p.get("send"), 0.0), num(p.get("receive"), num(p.get("send"), 0.0))
    if edge.kind == DURATION:
        return num(p.get("t1"), 0.0), num(p.get("t2"), num(p.get("t1"), 0.0))
    t = num(p.get("t"), 0.0)
    return t, t


def duration_label(edge, unit: str = "") -> str:
    txt = str(edge.props.get("text", "") or "").strip()
    if txt:
        return txt
    lo, hi = num(edge.props.get("min")), num(edge.props.get("max"))
    u = (" " + unit) if unit else ""
    if lo is not None and hi is not None:
        return f"{{d = {fmt(lo)}{u}}}" if lo == hi else f"{{{fmt(lo)}{u} ≤ d ≤ {fmt(hi)}{u}}}"
    if hi is not None:
        return f"{{d ≤ {fmt(hi)}{u}}}"
    if lo is not None:
        return f"{{d ≥ {fmt(lo)}{u}}}"
    t1, t2 = edge_times(edge)
    return f"{{d = {fmt(t2 - t1)}{u}}}"


def time_label(edge, unit: str = "") -> str:
    txt = str(edge.props.get("text", "") or "").strip()
    if txt:
        return txt
    return f"{{t = {fmt(edge_times(edge)[0])}{(' ' + unit) if unit else ''}}}"


def duration_status(edge) -> Optional[bool]:
    """True = eingehalten, False = verletzt, None = keine Zahlengrenzen angegeben.

    Geprüft wird nur die eingetragene Dauer ``t2 - t1`` gegen ``min``/``max``
    (Zahlenvergleich, keine Auswertung von Freitext und keine Simulation).
    """
    lo, hi = num(edge.props.get("min")), num(edge.props.get("max"))
    if lo is None and hi is None:
        return None
    t1, t2 = edge_times(edge)
    dur = t2 - t1
    eps = 1e-9
    return not ((lo is not None and dur < lo - eps) or (hi is not None and dur > hi + eps))
