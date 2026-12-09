"""Startet UMLStudio: python run.py [projekt.umls]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MIN_PY = (3, 11)

if sys.version_info < MIN_PY:
    sys.stderr.write("UMLStudio benötigt Python %d.%d oder neuer (gefunden: %s).\n"
                     % (MIN_PY + (sys.version.split()[0],)))
    raise SystemExit(1)

try:
    import PySide6
except ImportError:
    sys.stderr.write("PySide6 ist nicht installiert.\n"
                     "Bitte ausführen:  python -m pip install -r requirements.txt\n")
    raise SystemExit(1)

_qt = tuple(int(x) for x in PySide6.__version__.split(".")[:2])
if sys.version_info < (3, 12) and _qt >= (6, 12):
    # PySide6 6.12 hat unter Python 3.11 einen Referenzzähler-Fehler (Absturz nach kurzer Zeit).
    sys.stderr.write("PySide6 %s läuft unter Python 3.11 nicht stabil.\n"
                     "Bitte Python 3.12 oder neuer verwenden oder ausführen:\n"
                     "  python -m pip install -r requirements.txt\n"
                     "(installiert für Python 3.11 automatisch PySide6-Essentials 6.11.3)\n"
                     % PySide6.__version__)
    raise SystemExit(1)

from umlstudio.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
