"""Gemeinsame Navigation für beide Netzplan-Fenster (Tabelle und Übungsmodus).

* Zoom: +, −, 100 %, Strg+Mausrad (zoomt an der Mausposition), Grenzen 10 % bis 400 %
* „Alles anzeigen“ (Taste F): ganze Zeichnung ins Fenster einpassen
* Verschieben: Leertaste + Ziehen, mittlere Maustaste ziehen, linke Maustaste auf freier Fläche
* Scrollen: Mausrad senkrecht, Umschalt+Mausrad waagerecht, Pos1 = Anfang, Ende = Ende
* Übersichtskarte (Minimap) unten rechts: Klick/Ziehen springt an diese Stelle
* Tabelle/Aufgabenliste ein- und ausblenden

Tasten-Kürzel greifen nicht, während man in ein Feld oder eine Tabellenzelle tippt.

Hinweis: Dieser Teil wurde von einem KI-Assistenten geschrieben.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QGraphicsProxyWidget, QGraphicsView, QLabel,
                               QLineEdit, QMainWindow, QPlainTextEdit, QSplitter, QTextEdit,
                               QToolBar, QWidget)

MIN_ZOOM = 0.10
MAX_ZOOM = 4.00
ZOOM_SCHRITT = 1.25
RAND = 30.0


def zoom_mit_grenze(aktuell: float, faktor: float) -> float:
    """Neuer Zoomfaktor, begrenzt auf MIN_ZOOM … MAX_ZOOM."""
    return max(MIN_ZOOM, min(MAX_ZOOM, aktuell * faktor))


def tippt_gerade() -> bool:
    """True, wenn der Tastatur-Fokus in einem Eingabefeld liegt."""
    w = QApplication.focusWidget()
    return isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit))


class Minimap(QWidget):
    """Kleine Übersichtskarte mit Rahmen für den sichtbaren Bereich."""

    BREITE, HOEHE = 190, 120

    def __init__(self, view: "NavigationsView"):
        super().__init__(view)
        self.view = view
        self.setFixedSize(self.BREITE, self.HOEHE)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Übersicht: Klicken oder Ziehen, um dorthin zu springen")
        self._zieht = False

    def _szene_rechteck(self) -> QRectF:
        r = self.view.inhalt_rechteck()
        sichtbar = self.view.sichtbarer_bereich()
        return r.united(sichtbar) if not sichtbar.isEmpty() else r

    def abbildung(self):
        """Gibt (Maßstab, Verschiebung x, Verschiebung y) zurück."""
        r = self._szene_rechteck()
        if r.isEmpty():
            return 1.0, 0.0, 0.0
        m = min((self.width() - 8) / r.width(), (self.height() - 8) / r.height())
        ox = (self.width() - r.width() * m) / 2 - r.left() * m
        oy = (self.height() - r.height() * m) / 2 - r.top() * m
        return m, ox, oy

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(255, 255, 255, 225))
        p.setPen(QPen(QColor("#888888"), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        sc = self.view.scene()
        r = self._szene_rechteck()
        if sc is None or r.isEmpty():
            p.end()
            return
        m, ox, oy = self.abbildung()
        p.save()
        p.translate(ox, oy)
        p.scale(m, m)
        sc.render(p, QRectF(r.left(), r.top(), r.width(), r.height()), r)
        p.restore()
        # Sichtbarer Bereich als roter Rahmen
        s = self.view.sichtbarer_bereich()
        rahmen = QRectF(s.left() * m + ox, s.top() * m + oy, s.width() * m, s.height() * m)
        p.setPen(QPen(QColor("#d02020"), 2))
        p.setBrush(QColor(208, 32, 32, 30))
        p.drawRect(rahmen.intersected(QRectF(self.rect()).adjusted(1, 1, -1, -1)))
        p.end()

    def _springe(self, pos):
        m, ox, oy = self.abbildung()
        if m <= 0:
            return
        self.view.centerOn((pos.x() - ox) / m, (pos.y() - oy) / m)
        self.update()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._zieht = True
            self._springe(ev.position())
            ev.accept()

    def mouseMoveEvent(self, ev):
        if self._zieht:
            self._springe(ev.position())
            ev.accept()

    def mouseReleaseEvent(self, ev):
        self._zieht = False
        ev.accept()


class NavigationsView(QGraphicsView):
    """Zeichenfläche mit Zoom, Verschieben, Scrollen und Übersichtskarte."""

    zoom_geaendert = Signal(float)

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setFocusPolicy(Qt.StrongFocus)
        self._leertaste = False
        self._zieht = False
        self._letzte_pos = QPoint()
        self.minimap = Minimap(self)
        self.minimap.hide()
        self._minimap_an = True
        self.horizontalScrollBar().valueChanged.connect(lambda _v: self.minimap.update())
        self.verticalScrollBar().valueChanged.connect(lambda _v: self.minimap.update())
        if scene is not None:
            scene.changed.connect(lambda _r: self._aktualisiere())

    # ------------------------------------------------------------ Zoom
    def zoom(self) -> float:
        return self.transform().m11()

    def setze_zoom(self, z: float, unter_maus: bool = False):
        z = max(MIN_ZOOM, min(MAX_ZOOM, z))
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse if unter_maus
                                     else QGraphicsView.AnchorViewCenter)
        f = z / self.zoom()
        self.scale(f, f)
        self._aktualisiere()

    def zoom_um(self, faktor: float, unter_maus: bool = False):
        self.setze_zoom(zoom_mit_grenze(self.zoom(), faktor), unter_maus)

    def zoom_an_punkt(self, faktor: float, pos):
        """Zoomt so, dass der Szenenpunkt unter „pos“ (Viewport-Koordinaten) dort bleibt."""
        ziel = zoom_mit_grenze(self.zoom(), faktor)
        if abs(ziel - self.zoom()) < 1e-12:
            return
        alt_punkt = self.mapToScene(pos)
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        f = ziel / self.zoom()
        self.scale(f, f)
        # Um so viele Pixel ist der alte Punkt verrutscht -> Scrollbalken nachziehen
        d = self.mapFromScene(alt_punkt) - pos
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + d.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() + d.y())
        self._aktualisiere()

    def vergroessern(self):
        self.zoom_um(ZOOM_SCHRITT)

    def verkleinern(self):
        self.zoom_um(1 / ZOOM_SCHRITT)

    def originalgroesse(self):
        self.setze_zoom(1.0)

    def inhalt_rechteck(self) -> QRectF:
        sc = self.scene()
        return sc.itemsBoundingRect() if sc is not None else QRectF()

    def sichtbarer_bereich(self) -> QRectF:
        return self.mapToScene(self.viewport().rect()).boundingRect()

    def einpassen(self):
        """„Alles anzeigen“: ganze Zeichnung ins Fenster."""
        r = self.inhalt_rechteck()
        if r.isEmpty():
            return
        r = r.adjusted(-RAND, -RAND, RAND, RAND)
        self.fitInView(r, Qt.KeepAspectRatio)
        z = self.zoom()
        if z < MIN_ZOOM or z > MAX_ZOOM:   # Grenzen auch hier einhalten
            self.setze_zoom(z)
        self._aktualisiere()

    def _aktualisiere(self):
        self._passe_szenenbereich_an()
        self.zoom_geaendert.emit(self.zoom())
        self._platziere_minimap()
        self.minimap.update()

    def _passe_szenenbereich_an(self):
        """Szenenbereich groß genug, damit man auch über den Rand hinaus schieben kann."""
        sc = self.scene()
        if sc is None:
            return
        r = sc.itemsBoundingRect()
        if r.isEmpty():
            return
        sichtbar = self.sichtbarer_bereich()
        dx = max(200.0, sichtbar.width())
        dy = max(200.0, sichtbar.height())
        neu = r.adjusted(-dx, -dy, dx, dy)
        if neu != sc.sceneRect():
            sc.setSceneRect(neu)

    # ------------------------------------------------------------ Springen
    def _springe_x(self, x_mitte: float):
        mitte = self.mapToScene(self.viewport().rect().center())
        self.centerOn(x_mitte, mitte.y())
        self.minimap.update()

    def zum_anfang(self):
        """Pos1: linke Kante der Zeichnung zeigen."""
        r = self.inhalt_rechteck()
        if not r.isEmpty():
            self._springe_x(r.left() - RAND + self.sichtbarer_bereich().width() / 2)

    def zum_ende(self):
        """Ende: rechte Kante der Zeichnung zeigen."""
        r = self.inhalt_rechteck()
        if not r.isEmpty():
            self._springe_x(r.right() + RAND - self.sichtbarer_bereich().width() / 2)

    # ------------------------------------------------------------ Übersicht
    def zeige_minimap(self, an: bool):
        self._minimap_an = bool(an)
        self._platziere_minimap()

    def _platziere_minimap(self):
        vp = self.viewport()
        gross_genug = vp.width() > Minimap.BREITE + 40 and vp.height() > Minimap.HOEHE + 40
        self.minimap.setVisible(self._minimap_an and gross_genug
                                and not self.inhalt_rechteck().isEmpty())
        unten_rechts = vp.mapTo(self, QPoint(vp.width(), vp.height()))
        self.minimap.move(unten_rechts.x() - Minimap.BREITE - 12,
                          unten_rechts.y() - Minimap.HOEHE - 12)
        self.minimap.raise_()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._platziere_minimap()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._aktualisiere()

    # ------------------------------------------------------------ Maus
    def _auf_freier_flaeche(self, pos) -> bool:
        """True, wenn unter der Maus kein Knoten, Pfeil oder Eingabefeld liegt."""
        return not self.items(pos)

    def mousePressEvent(self, ev):
        mitte = ev.button() == Qt.MiddleButton
        links = ev.button() == Qt.LeftButton
        pos = ev.position().toPoint()
        if mitte or (links and self._leertaste) or (links and self._auf_freier_flaeche(pos)):
            self.setFocus()
            self._zieht = True
            self._letzte_pos = pos
            self.viewport().setCursor(Qt.ClosedHandCursor)
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._zieht:
            pos = ev.position().toPoint()
            d = pos - self._letzte_pos
            self._letzte_pos = pos
            # Bild folgt der Maus
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._zieht and ev.button() in (Qt.LeftButton, Qt.MiddleButton):
            self._zieht = False
            self.viewport().setCursor(Qt.OpenHandCursor if self._leertaste else Qt.ArrowCursor)
            ev.accept()
            return
        super().mouseReleaseEvent(ev)

    def wheelEvent(self, ev):
        mods = ev.modifiers()
        delta = ev.angleDelta().y() or ev.angleDelta().x()
        if mods & Qt.ControlModifier:          # Strg + Mausrad: Zoom an der Mausposition
            if delta:
                self.zoom_an_punkt(ZOOM_SCHRITT if delta > 0 else 1 / ZOOM_SCHRITT,
                                   ev.position().toPoint())
            ev.accept()
            return
        bar = self.horizontalScrollBar() if mods & Qt.ShiftModifier else self.verticalScrollBar()
        bar.setValue(bar.value() - delta)      # Umschalt: waagerecht, sonst senkrecht
        ev.accept()

    # ------------------------------------------------------------ Tastatur
    def _tippt_im_knoten(self) -> bool:
        fokus = self.scene().focusItem() if self.scene() is not None else None
        return isinstance(fokus, QGraphicsProxyWidget)

    def keyPressEvent(self, ev):
        if self._tippt_im_knoten():          # man tippt in ein Feld im Knoten
            super().keyPressEvent(ev)
            return
        k = ev.key()
        if k == Qt.Key_Space and not ev.isAutoRepeat():
            self._leertaste = True
            if not self._zieht:
                self.viewport().setCursor(Qt.OpenHandCursor)
            ev.accept()
            return
        if k == Qt.Key_F:
            self.einpassen()
            return
        if k == Qt.Key_Home:
            self.zum_anfang()
            return
        if k == Qt.Key_End:
            self.zum_ende()
            return
        super().keyPressEvent(ev)

    def keyReleaseEvent(self, ev):
        if ev.key() == Qt.Key_Space and not ev.isAutoRepeat():
            self._leertaste = False
            if not self._zieht:
                self.viewport().unsetCursor()
        super().keyReleaseEvent(ev)

    def focusOutEvent(self, ev):
        self._leertaste = False
        super().focusOutEvent(ev)


class NavigationsLeiste(QToolBar):
    """Knöpfe für Zoom, „Alles anzeigen“, Übersicht und Tabelle ein/aus."""

    def __init__(self, fenster: QMainWindow, view: NavigationsView, tabelle: QWidget,
                 splitter: QSplitter, tabelle_name: str):
        super().__init__("Navigation", fenster)
        self.setObjectName("toolbar_navigation")
        self.setMovable(False)
        self.fenster, self.view = fenster, view
        self.tabelle, self.splitter = tabelle, splitter
        self.tabelle_name = tabelle_name
        self._letzte_groessen = None

        def knopf(text, tip, slot):
            a = self.addAction(text)
            a.setToolTip(tip)
            a.triggered.connect(lambda _=False: slot())
            return a

        self.a_raus = knopf("−", "Verkleinern (Strg+−)", view.verkleinern)
        self.zoom_label = QLabel(" 100 % ")
        self.zoom_label.setMinimumWidth(52)
        self.zoom_label.setAlignment(Qt.AlignCenter)
        self.zoom_label.setToolTip("Aktueller Zoom")
        self.addWidget(self.zoom_label)
        self.a_rein = knopf("+", "Vergrößern (Strg++)", view.vergroessern)
        self.a_100 = knopf("100 %", "Originalgröße (Strg+0)", view.originalgroesse)
        self.a_alles = knopf("Alles anzeigen", "Ganze Zeichnung ins Fenster (F)", view.einpassen)
        self.addSeparator()
        self.a_anfang = knopf("|◀ Anfang", "Zum Anfang der Zeichnung (Pos1)", view.zum_anfang)
        self.a_ende = knopf("Ende ▶|", "Zum Ende der Zeichnung (Ende)", view.zum_ende)
        self.addSeparator()
        self.a_minimap = self.addAction("Übersicht")
        self.a_minimap.setCheckable(True)
        self.a_minimap.setChecked(True)
        self.a_minimap.setToolTip("Kleine Übersichtskarte unten rechts ein-/ausblenden")
        self.a_minimap.toggled.connect(view.zeige_minimap)
        self.a_tabelle = self.addAction(f"{tabelle_name} ausblenden")
        self.a_tabelle.setCheckable(True)
        self.a_tabelle.setToolTip(f"{tabelle_name} ein-/ausblenden (F9)")
        self.a_tabelle.toggled.connect(self._tabelle_umschalten)
        view.zoom_geaendert.connect(self._zoom_anzeigen)
        self._zoom_anzeigen(view.zoom())

    def _zoom_anzeigen(self, z: float):
        self.zoom_label.setText(f" {round(z * 100)} % ")

    def tabelle_sichtbar(self) -> bool:
        return self.tabelle.isVisible()

    def _tabelle_umschalten(self, ausblenden: bool):
        if ausblenden and self.tabelle.isVisible():
            self._letzte_groessen = self.splitter.sizes()   # Breite für später merken
            self.tabelle.hide()
        elif not ausblenden and not self.tabelle.isVisible():
            self.tabelle.show()
            if self._letzte_groessen:
                self.splitter.setSizes(self._letzte_groessen)
        self.a_tabelle.setText(f"{self.tabelle_name} " + ("einblenden" if ausblenden
                                                          else "ausblenden"))

    def tabelle_umschalten(self):
        self.a_tabelle.toggle()


def wenn_nicht_tippt(slot):
    """Für Menü-Kürzel: nicht ausführen, während man in ein Feld tippt."""
    def aufruf(*_args):
        if not tippt_gerade():
            slot()
    return aufruf


NAV_HILFE = """
Ansicht und Navigation:
   Alles anzeigen: Taste F oder Knopf „Alles anzeigen“ (ganze Zeichnung ins Fenster)
   Zoom: Knöpfe − / + / 100 %, Strg+Mausrad zoomt an der Mausposition (10 % bis 400 %),
         Strg+0 = 100 %
   Verschieben: Leertaste gedrückt halten + ziehen, mittlere Maustaste ziehen,
                oder mit der linken Maustaste auf einer freien Stelle ziehen
   Scrollen: Mausrad = hoch/runter, Umschalt+Mausrad = links/rechts
   Pos1 = zum Anfang (links), Ende = zum Ende (rechts) der Zeichnung
   Übersichtskarte unten rechts: Klick oder Ziehen springt dorthin (Knopf „Übersicht“)
   {tabelle} ausblenden/zeigen: Taste F9 oder Knopf in der Leiste
   (Tasten wie F, Pos1, Ende wirken nicht, während man in ein Feld tippt.)
"""
