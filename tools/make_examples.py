"""Erzeugt die Beispielprojekte in ./examples (ein Projekt je Diagrammtyp + Gesamtprojekt).

Aufruf:  python tools/make_examples.py [--png]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def build(c, dtype):
    """Legt ein Beispieldiagramm des Typs an und gibt die Diagramm-ID zurück."""
    did = c.add_diagram(dtype)
    N = lambda kind, x, y, name=None, parent="auto", **kw: c.create_node(  # noqa: E731
        did, kind, x, y, name=name, props=kw.pop("props", None), parent=parent, **kw)
    E = lambda kind, s, t, name="", **props: c.create_edge(did, kind, s, t, name, props)  # noqa
    if dtype == "class":
        c.rename_diagram(did, "Klassendiagramm Onlineshop")
        kunde = N("class", 40, 40, "Kunde", props={
            "attributes": "- kundenNr : int\n- name : String\n{static} - anzahl : int",
            "operations": "+ bestellen(a : Artikel) : Bestellung\n+ getName() : String"})
        best = N("class", 440, 40, "Bestellung", props={
            "attributes": "- datum : Date\n- status : Status", "operations": "+ summe() : double"})
        pos = N("class", 420, 300, "Position", props={"attributes": "- menge : int"})
        art = N("class", 760, 300, "Artikel", props={
            "abstract": True, "attributes": "# preis : double",
            "operations": "{abstract} + beschreibung() : String"})
        buch = N("class", 640, 520, "Buch", props={"attributes": "- isbn : String"})
        dvd = N("class", 880, 520, "DVD", props={"attributes": "- laufzeit : int"})
        ifc = N("interface", 140, 410, "Bezahlbar", props={"operations": "+ bezahlen() : bool"})
        st = N("enum", 760, 40, "Status", props={"attributes": "OFFEN\nBEZAHLT\nVERSENDET"})
        E("association", kunde, best, "gibt auf", source_mult="1", target_mult="0..*",
          target_role="bestellungen", routing="orthogonal")
        E("composition", pos, best, source_mult="1..*", target_mult="1")
        E("directed_association", pos, art, source_mult="*", target_mult="1")
        E("generalization", buch, art)
        E("generalization", dvd, art)
        E("realization", best, ifc)
        E("dependency", best, st)
        bv = N("class", 250, 190, "Kundenkonto", w=140, h=60, props={"attributes": "- seit : Date"})
        gibt = [e for e in c.diagram(did).edges.values() if e.kind == "association"][0]
        c.create_edge(did, "assoc_class_link", bv, gibt.id)  # Assoziationsklasse
        note = N("note", 40, 520, "Komposition: Positionen\nexistieren nur mit Bestellung.")
        E("note_link", note, pos)
    elif dtype == "object":
        k = N("object", 40, 40, "k1", props={"classifier": "Kunde",
                                             "attributes": 'kundenNr = 4711\nname = "Ali"'})
        b = N("object", 400, 40, "b1", props={"classifier": "Bestellung",
                                              "attributes": "datum = 10.11.2026\nstatus = OFFEN"})
        p = N("object", 400, 240, "", props={"classifier": "Position", "attributes": "menge = 2"})
        E("link", k, b, target_role="bestellungen")
        E("composition", p, b)
        w = N("object", 40, 240, "w", props={"classifier": "Warenkorb"})
        E("aggregation", p, w)
    elif dtype == "package":
        ui = N("package", 40, 40, "ui", w=300, h=200)
        N("class", 70, 100, "MainWindow")
        model = N("package", 460, 40, "model", w=320, h=200)
        N("class", 490, 100, "Kunde")
        N("class", 640, 160, "Artikel", w=110, h=60)
        db = N("package", 460, 320, "datenbank", w=320, h=150)
        E("pkg_import", ui, model)
        E("dependency", model, db, "nutzt")
        E("pkg_access", ui, db)
    elif dtype == "composite":
        car = N("structured_class", 140, 40, "Auto", w=560, h=260)
        port = N("port", 130, 150, "p", parent=car)
        mot = N("part", 200, 130, "m", props={"type": "Motor", "multiplicity": "1"}, w=150, h=60)
        rad = N("part", 500, 130, "r", props={"type": "Rad", "multiplicity": "4"}, w=150, h=60)
        E("connector", mot, rad, "antrieb", source_mult="1", target_mult="4")
        E("delegation", port, mot)
        ball = N("provided_interface", 30, 148, "IFahren")
        E("interface_link", port, ball)
        N("collaboration", 140, 340, "Fahrzeugsteuerung", w=440, h=200)
        fa = N("part", 190, 420, "f", props={"type": "Fahrer"}, w=130, h=50)
        au = N("part", 400, 420, "a", props={"type": "Auto"}, w=130, h=50)
        E("connector", fa, au, "steuert")
    elif dtype == "component":
        shop = N("component", 40, 60, "Webshop", w=260, h=150)
        p1 = N("port", 290, 120, "p1", parent=shop)
        pay = N("component", 560, 60, "Zahlungsdienst", w=240, h=150)
        ball = N("provided_interface", 520, 125, "IZahlung")
        sock = N("required_interface", 380, 125, "IZahlung")
        E("interface_link", p1, sock)
        E("interface_link", pay, ball)
        E("assembly", sock, ball)
        jar = N("artifact", 560, 300, "zahlung.jar")
        E("dependency", shop, jar)
        E("manifest", jar, pay)
    elif dtype == "deployment":
        client = N("device", 40, 60, "Client-PC", w=260, h=170)
        N("exec_env", 70, 120, "Browser", w=200, h=80)
        server = N("deploy_node", 480, 60, "Webserver", w=320, h=220,
                   props={"stereotype": "server"})
        N("exec_env", 510, 120, "Tomcat", w=250, h=120)
        N("artifact", 540, 170, "shop.war", w=170, h=55)
        db = N("deploy_node", 480, 360, "DB-Server", w=320, h=150)
        E("communication_path", client, server, "HTTPS")
        E("communication_path", server, db, "JDBC/TCP")
        jar = N("artifact", 100, 360, "shop.jar")
        E("deploy", jar, server)
    elif dtype == "usecase":
        N("system_boundary", 220, 30, "Onlineshop", w=440, h=420)
        kunde = N("actor", 60, 140, "Kunde")
        admin = N("actor", 760, 160, "Administrator")
        uc1 = N("usecase", 260, 80, "Artikel bestellen", w=190, h=70)
        uc2 = N("usecase", 260, 250, "Anmelden", w=190, h=70)
        uc3 = N("usecase", 470, 170, "Gutschein einlösen", w=170, h=70)
        uc4 = N("usecase", 470, 340, "Artikel verwalten", w=170, h=70)
        E("uc_association", kunde, uc1)
        E("uc_association", kunde, uc2)
        E("uc_association", admin, uc4)
        E("include", uc1, uc2)
        E("extend", uc3, uc1, condition="Gutschein vorhanden")
    elif dtype == "sequence":
        u = N("actor_lifeline", 40, 30, "Kunde", h=440)
        s = N("lifeline", 220, 30, "shop", props={"type": "Webshop"}, h=440)
        b = N("lifeline", 460, 130, "b", props={"type": "Bestellung"}, h=340)
        a1 = N("activation", 0, 120, parent=s, h=230)
        a2 = N("activation", 0, 180, parent=b, h=60)
        E("sync_msg", u, a1, "1: bestellen(artikel)", y=125)
        E("create_msg", a1, b, "2: new()", y=150)
        E("sync_msg", a1, a2, "3: hinzufuegen(artikel)", y=185)
        E("reply_msg", a2, a1, "summe", y=235)
        N("fragment", 20, 270, w=560, h=130,
                 props={"operator": "alt", "operands": "[bezahlt]\n[else]"})
        E("reply_msg", a1, u, "Bestätigung", y=300)
        E("async_msg", a1, u, "Fehlermeldung", y=365)
    elif dtype == "activity":
        N("partition", 40, 20, "Kunde", w=260, h=560)
        N("partition", 300, 20, "Shop", w=300, h=560)
        st = N("initial", 157, 70)
        a1 = N("action", 95, 120, "Artikel wählen", w=150, h=50)
        d1 = N("decision", 150, 210, "")
        a2 = N("action", 375, 205, "Bestellung prüfen", w=150, h=50)
        f1 = N("fork", 385, 300, w=130, h=8)
        a3 = N("action", 315, 350, "Rechnung senden", w=130, h=50)
        a4 = N("send_signal", 455, 350, "Ware versenden", w=135, h=50)
        j1 = N("fork", 385, 440, w=130, h=8)
        end = N("final", 435, 500)
        ff = N("flow_final", 156, 320)
        E("control_flow", st, a1)
        E("control_flow", a1, d1)
        E("control_flow", d1, a2, guard="Artikel verfügbar")
        E("control_flow", d1, ff, guard="sonst")
        E("control_flow", a2, f1)
        E("control_flow", f1, a3)
        E("control_flow", f1, a4)
        E("control_flow", a3, j1)
        E("control_flow", a4, j1)
        E("control_flow", j1, end)
        po = N("pin", 239, 139, "artikel")
        pi = N("pin", 444, 199, "artikel")
        E("object_flow", po, pi)
    elif dtype == "state":
        i = N("initial", 60, 80)
        s1 = N("state", 140, 60, "Offen", props={"activities": "entry / anlegen()"})
        s2 = N("composite_state", 520, 30, "In Bearbeitung", w=360, h=260)
        i2 = N("initial", 550, 100)
        s21 = N("state", 610, 80, "Bezahlt", w=110, h=50)
        N("history", 810, 90)
        r2 = c.add_region(did, s2, "Versand")
        d = c.diagram(did)
        r1 = [n for n in d.nodes.values() if n.kind == "region" and n.id != r2][0]
        c.update_node(did, r1.id, name="Zahlung")
        ry = d.nodes[r2].y
        i3 = N("initial", 545, ry + 45)
        s22 = N("state", 660, ry + 30, "Verpackt", w=110, h=50)
        ch = N("choice", 230, 330)
        s3 = N("state", 520, 360, "Versendet", props={"activities": "do / sendungVerfolgen()"})
        f = N("final", 140, 430)
        E("transition", i, s1)
        E("transition", s1, s2, trigger="bezahlen", guard="Betrag ok", effect="quittieren()")
        E("transition", i2, s21)
        E("transition", i3, s22, trigger="verpacken")
        E("transition", s2, ch, trigger="abschließen")
        E("transition", ch, s3, guard="Adresse ok")
        E("transition", ch, f, guard="sonst")
        E("transition", s1, s1, trigger="ändern")
        E("transition", s1, f, trigger="stornieren")
    elif dtype == "communication":
        c.rename_diagram(did, "Kommunikation: Anmeldung und Bestellung")
        ui = N("comm_object", 40, 60, "", props={"classifier": "Benutzeroberflaeche"})
        st = N("comm_object", 400, 300, "strg", props={"classifier": "Steuerung"})
        db = N("comm_object", 900, 300, "", props={"classifier": "Datenbank"})
        log = N("comm_object", 400, 640, "", props={"classifier": "Protokolleintrag",
                                                   "multi": True})
        l1 = E("comm_link", ui, st)
        l2 = E("comm_link", st, db)
        l3 = E("comm_link", st, log)
        M = lambda link, **kw: c.add_message(did, link, **kw)  # noqa: E731
        M(l1, number="1", operation="anmelden", arguments="name, passwort")
        M(l1, number="3", direction="backward", kind="async", operation="zeigeErgebnis",
          arguments="ok")
        M(l2, number="1.1", result="status", operation="pruefeValiditaet", arguments="daten")
        M(l2, number="1.2", iteration=True, condition="i := 1..N",
          operation="aktualisiereDaten")
        M(l2, number="2", condition="kontostand >= preis", operation="bucheBetrag",
          arguments="preis")
        M(l2, number="1.1.1", direction="backward", kind="async", operation="meldeSperre")
        M(l3, number="1a", kind="async", operation="protokolliere", arguments="eintrag")
        M(l3, number="1b", kind="async", operation="zaehleZugriff")
        note = N("note", 880, 600, "1a und 1b laufen parallel.\n* = Iteration, [ ] = Wächter")
        E("note_link", note, log)
    elif dtype == "timing":
        c.rename_diagram(did, "Timing: Ampelphase")
        N("timing_frame", 20, 20, "Ampelphase", w=900, h=160,
          props={"t_start": 0, "t_end": 16, "tick": 1, "unit": "s"})
        amp = N("timing_state_lane", 20, 50, "ampelSteuerung",
                props={"classifier": "Ampel", "states": "GRUEN\nGELB\nROT", "slope": 0.15})
        c.set_lane_changes(did, amp, [
            {"t": 0, "value": "GRUEN"},
            {"t": 6, "value": "GELB", "event": "timerAbgelaufen"},
            {"t": 8, "value": "ROT"},
            {"t": 13, "value": "GRUEN", "event": "freigabe"}])
        E("timing_duration", amp, amp, t1=6, t2=8, max=2)
        E("timing_duration", amp, amp, t1=8, t2=13, min=5, max=5)
    elif dtype == "interaction_overview":
        c.rename_diagram(did, "Übersicht: Bestellabwicklung")
        t = build_io_targets(c)
        c.set_current(did)
        N("io_frame", 20, 20, "Bestellabwicklung", w=640, h=1000)
        ref = lambda key, x, y, **kw: N("io_ref", x, y, w=210, h=64,  # noqa: E731
                                         props={"target": t[key][0], "target_name": t[key][1]})
        start = N("initial", 317, 70)
        login = ref("login", 225, 120)
        d1 = N("decision", 310, 220, "")
        pay = ref("zahlung", 225, 300)
        d2 = N("decision", 310, 400, "")
        stop = N("final", 140, 405)
        fork = N("fork", 180, 490, w=300, h=8)
        best = ref("bestellung", 90, 540)
        lager = ref("lager", 360, 540)
        join = N("fork", 180, 650, w=300, h=8)
        beleg = N("io_inline", 170, 700, w=320, h=210,
                  props={"target": t["beleg"][0], "target_name": t["beleg"][1]})
        end = N("final", 315, 950)
        E("control_flow", start, login)
        E("control_flow", login, d1)
        E("control_flow", d1, login, guard="Anmeldung fehlgeschlagen", routing="orthogonal")
        E("control_flow", d1, pay, guard="angemeldet")
        E("control_flow", pay, d2)
        E("control_flow", d2, pay, guard="abgelehnt und Versuch < 3", routing="orthogonal")
        E("control_flow", d2, stop, guard="abgelehnt, 3. Versuch")
        E("control_flow", d2, fork, guard="bezahlt")
        E("control_flow", fork, best)
        E("control_flow", fork, lager)
        E("control_flow", best, join)
        E("control_flow", lager, join)
        E("control_flow", join, beleg)
        E("control_flow", beleg, end)
        note = N("note", 700, 120, "ref = Verweis auf ein eigenes Diagramm\n"
                 "(Doppelklick öffnet es).\nUnten: Inline-Interaktion mit dem\n"
                 "echten Inhalt von „Beleg senden“.")
        E("note_link", note, login)
    return did


def build_io_targets(c):
    """Kleine Ziel-Diagramme für die Interaktionsübersicht; {schlüssel: (id, name)}."""
    out = {}

    def seq(key, name, lines, msgs):
        did = c.add_diagram("sequence", name)
        ids = []
        for i, (kind, nm, typ) in enumerate(lines):
            ids.append(c.create_node(did, kind, 40 + i * 200, 30, name=nm,
                                     props={"type": typ} if typ else None, h=110 + 40 * len(msgs)
                                     + (40 if kind == "lifeline" else 0)))
        for j, (kind, a, b, text) in enumerate(msgs):
            c.create_edge(did, kind, ids[a], ids[b], text, {"y": 130 + 40 * j})
        out[key] = (did, name)

    seq("login", "Login", [("actor_lifeline", "Kunde", ""), ("lifeline", "web", "Webshop"),
                           ("lifeline", "auth", "Anmeldedienst")],
        [("sync_msg", 0, 1, "anmelden(name, passwort)"), ("sync_msg", 1, 2, "pruefe(daten)"),
         ("reply_msg", 2, 1, "ok / fehler"), ("reply_msg", 1, 0, "Ergebnis")])
    seq("zahlung", "Zahlung", [("lifeline", "shop", "Webshop"),
                               ("lifeline", "zd", "Zahlungsdienst")],
        [("sync_msg", 0, 1, "bezahlen(betrag)"), ("reply_msg", 1, 0, "bezahlt / abgelehnt")])
    did = c.add_diagram("communication", "Bestellung erfassen")
    s = c.create_node(did, "comm_object", 40, 60, name="strg", props={"classifier": "Steuerung"})
    b = c.create_node(did, "comm_object", 380, 60, name="", props={"classifier": "Bestellung"})
    lk = c.create_edge(did, "comm_link", s, b, "", {})
    c.add_message(did, lk, number="1", operation="anlegen", arguments="kunde")
    c.add_message(did, lk, number="1.1", operation="hinzufuegen", arguments="positionen")
    out["bestellung"] = (did, "Bestellung erfassen")
    seq("lager", "Lager reservieren", [("lifeline", "shop", "Webshop"),
                                       ("lifeline", "lager", "Lager")],
        [("sync_msg", 0, 1, "reservieren(artikel)"), ("reply_msg", 1, 0, "reserviert")])
    seq("beleg", "Beleg senden", [("lifeline", "shop", "Webshop"),
                                  ("actor_lifeline", "Kunde", "")],
        [("async_msg", 0, 1, "sendeBeleg(nr)"), ("async_msg", 1, 0, "bestaetigeEmpfang()")])
    return out


def build_timing_extra(c):
    """Zusatzdiagramme Timing: Mikrowelle (Nachricht + Schranken) und Datenbus (Werte)."""
    did = c.add_diagram("timing")
    c.rename_diagram(did, "Timing: Mikrowellen-Sicherheit")
    N = lambda kind, x, y, name=None, **kw: c.create_node(did, kind, x, y, name=name,  # noqa
                                                          **kw)
    N("timing_frame", 20, 20, "Tuer oeffnen", w=900, h=200,
      props={"t_start": 0, "t_end": 300, "tick": 25, "unit": "ms", "markers": "t1 = 100"})
    tuer = N("timing_state_lane", 20, 50, "tuer",
             props={"classifier": "Mikrowellentuer", "states": "OFFEN\nGESCHLOSSEN"})
    mag = N("timing_state_lane", 20, 130, "magnetron",
            props={"classifier": "Strahlungsquelle", "states": "AN\nAUS"})
    c.set_lane_changes(did, tuer, [{"t": 0, "value": "GESCHLOSSEN"},
                                   {"t": 100, "value": "OFFEN", "event": "tuerOeffnen"}])
    c.set_lane_changes(did, mag, [{"t": 0, "value": "AN"},
                                  {"t": 135, "value": "AUS", "event": "abgeschaltet"}])
    c.create_edge(did, "timing_msg", tuer, mag, "unterbrechen()",
                  {"send": 100, "receive": 115})
    c.create_edge(did, "timing_duration", mag, mag, "",
                  {"t1": 100, "t2": 135, "max": 50, "text": "{d < 50 ms}"})
    c.create_edge(did, "timing_time", tuer, tuer, "", {"t": 100, "text": "{t = t1}"})
    out = [did]
    did = c.add_diagram("timing")
    c.rename_diagram(did, "Timing: Datenbus")
    N = lambda kind, x, y, name=None, **kw: c.create_node(did, kind, x, y, name=name,  # noqa
                                                          **kw)
    N("timing_frame", 20, 20, "Bus-Transfer", w=900, h=200,
      props={"t_start": 0, "t_end": 200, "tick": 20, "unit": "ns"})
    clk = N("timing_state_lane", 20, 50, "strobe", props={"classifier": "Signal",
                                                          "states": "HIGH\nLOW"})
    bus = N("timing_value_lane", 20, 130, "daten", props={"classifier": "Datenbus",
                                                          "slope": 4})
    c.set_lane_changes(did, clk, [{"t": 0, "value": "LOW"}, {"t": 40, "value": "HIGH"},
                                  {"t": 60, "value": "LOW"}, {"t": 120, "value": "HIGH"},
                                  {"t": 140, "value": "LOW"}])
    c.set_lane_changes(did, bus, [{"t": 0, "value": "0x00"},
                                  {"t": 30, "value": "0x3F", "event": "schreiben"},
                                  {"t": 110, "value": "0xA2"}, {"t": 170, "value": "0xFF"}])
    c.create_edge(did, "timing_duration", bus, bus, "", {"t1": 30, "t2": 40, "min": 5,
                                                          "text": "{Setup ≥ 5 ns}"})
    out.append(did)
    return out


def build_extra(c):
    """Zusatzdiagramm: waagerechte Aktivitätsbereiche (Swimlanes)."""
    did = c.add_diagram("activity")
    c.rename_diagram(did, "Aktivität – waagerechte Bereiche")
    N = lambda kind, x, y, name=None, **kw: c.create_node(did, kind, x, y, name=name,  # noqa
                                                          **kw)
    N("partition_h", 20, 20, "Kunde", w=760, h=150)
    N("partition_h", 20, 170, "Lager", w=760, h=150)
    st = N("initial", 80, 80)
    a1 = N("action", 140, 65, "Bestellen", w=140, h=50)
    a2 = N("action", 360, 215, "Kommissionieren", w=160, h=50)
    a3 = N("action", 540, 65, "Ware annehmen", w=150, h=50)
    po = N("pin", 354, 234, "auftrag")
    end = N("final", 730, 75)
    c.create_edge(did, "control_flow", st, a1)
    c.create_edge(did, "object_flow", a1, po)
    c.create_edge(did, "control_flow", a2, a3)
    c.create_edge(did, "control_flow", a3, end)
    return did


def main():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)  # noqa: F841
    from umlstudio.controller import DocumentController
    from umlstudio.model import catalog
    from umlstudio.model.elements import Project
    from umlstudio.export import export_png

    out = os.path.join(ROOT, "examples")
    os.makedirs(out, exist_ok=True)
    png = "--png" in sys.argv
    allc = DocumentController(Project(name="Alle Diagrammtypen"))
    for i, dtype in enumerate(catalog.DIAGRAM_TYPES):
        c = DocumentController(Project(name=catalog.DIAGRAM_TYPES[dtype].label + " – Beispiel"))
        did = build(c, dtype)
        extra = [build_extra(c)] if dtype == "activity" else \
            build_timing_extra(c) if dtype == "timing" else []
        if dtype == "activity":
            build_extra(allc)
        elif dtype == "timing":
            build_timing_extra(allc)
        fn = f"{i + 1:02d}_{dtype}.umls"
        c.save(os.path.join(out, fn))
        build(allc, dtype)
        if png:
            os.makedirs(os.path.join(ROOT, "docs", "beispiele"), exist_ok=True)
            export_png(c.scene(did), os.path.join(ROOT, "docs", "beispiele", fn[:-5] + ".png"),
                       scale=1.5)
            suffixes = ["_waagerecht"] if dtype == "activity" else ["_mikrowelle", "_datenbus"]
            for xid, suf in zip(extra, suffixes):
                export_png(c.scene(xid), os.path.join(ROOT, "docs", "beispiele",
                                                      fn[:-5] + suf + ".png"), scale=1.5)
        print("geschrieben:", fn)
    allc.save(os.path.join(out, "00_alle_diagrammtypen.umls"))
    print("geschrieben: 00_alle_diagrammtypen.umls")


if __name__ == "__main__":
    main()
