"""Programmstart."""
from __future__ import annotations

import os
import sys


def _install_translations(app):
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    tr = QTranslator(app)
    path = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
    if tr.load(QLocale(QLocale.German, QLocale.Germany), "qtbase", "_", path):
        app.installTranslator(tr)
    app._umlstudio_translator = tr  # Referenz halten


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    from PySide6.QtCore import QCoreApplication, QLocale, QTimer
    from PySide6.QtWidgets import QApplication

    from umlstudio import APP_NAME, __version__
    from umlstudio.persistence.autosave import AutosaveManager
    from umlstudio.persistence.storage import ProjectFileError

    QCoreApplication.setOrganizationName("UMLStudio")
    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setApplicationVersion(__version__)
    QLocale.setDefault(QLocale(QLocale.German, QLocale.Germany))
    app = QApplication.instance() or QApplication(argv)
    _install_translations(app)

    from umlstudio.controller import release_clipboard
    from umlstudio.ui import dialogs
    from umlstudio.ui.main_window import MainWindow

    app.aboutToQuit.connect(release_clipboard)

    try:
        autosave = AutosaveManager()
    except OSError:
        autosave = None
    win = MainWindow(autosave=autosave)
    win.restore_window_state()
    win.show()

    files = [a for a in argv[1:] if not a.startswith("-")]
    if files and os.path.exists(files[0]):
        win.open_path(files[0], ask=False)
    elif autosave is not None:
        recs = autosave.find_recoverable()
        for rec in recs:
            text = (f"Es wurde eine automatische Sicherung gefunden:\n\n"
                    f"Projekt: {rec.project_name}\nZeitpunkt: {rec.timestamp}\n"
                    f"Ursprüngliche Datei: {rec.original_path or '(noch nie gespeichert)'}\n\n"
                    "Möchten Sie diese Sicherung wiederherstellen?")
            if dialogs.ask_yes_no(win, "Wiederherstellung", text, "Wiederherstellen",
                                  "Verwerfen"):
                try:
                    project = AutosaveManager.load(rec)
                except ProjectFileError as exc:
                    dialogs.error(win, "Wiederherstellung fehlgeschlagen", str(exc))
                    AutosaveManager.discard(rec)
                    continue
                win.c.set_project(project, rec.original_path, dirty=True)
                AutosaveManager.discard(rec)
                QTimer.singleShot(0, win.view.fit)
                break
            AutosaveManager.discard(rec)
    quit_ms = os.environ.get("UMLSTUDIO_QUIT_AFTER_MS")  # nur für automatische Starttests
    if quit_ms:
        def _exercise_clipboard():
            win.select_all()
            win.copy()
        QTimer.singleShot(max(0, int(quit_ms) // 2), _exercise_clipboard)
        QTimer.singleShot(int(quit_ms), win.close)
    return app.exec()
