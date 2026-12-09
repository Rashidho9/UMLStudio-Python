"""Automatische Sicherung und Wiederherstellung nach einem Absturz.

Jede laufende Programminstanz hält eine Sperrdatei (QLockFile). Sicherungen,
deren Sperre nicht mehr gehalten wird, stammen von einer abgestürzten oder
beendeten Sitzung und werden beim Start zur Wiederherstellung angeboten.
"""
from __future__ import annotations

import json
import os
import uuid
import datetime as _dt
from dataclasses import dataclass
from typing import List, Optional

from PySide6.QtCore import QLockFile, QStandardPaths

from umlstudio.persistence.storage import (ProjectFileError, project_from_document,
                                           save_project)


def default_autosave_dir() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".umlstudio")
    return os.path.join(base, "autosave")


@dataclass
class Recoverable:
    path: str
    original_path: Optional[str]
    timestamp: str
    project_name: str


class AutosaveManager:
    def __init__(self, folder: Optional[str] = None):
        self.folder = folder or default_autosave_dir()
        os.makedirs(self.folder, exist_ok=True)
        self.session = uuid.uuid4().hex[:12]
        self.file = os.path.join(self.folder, f"autosave-{self.session}.umls")
        self._lock = QLockFile(os.path.join(self.folder, f"autosave-{self.session}.lock"))
        self._lock.setStaleLockTime(0)
        self._lock.tryLock(0)

    def write(self, project, original_path: Optional[str]) -> None:
        save_project(project, self.file, extra_doc={"autosave": {
            "original_path": original_path,
            "timestamp": _dt.datetime.now().isoformat(timespec="seconds")}})

    def clear(self) -> None:
        if os.path.exists(self.file):
            try:
                os.remove(self.file)
            except OSError:
                pass

    def shutdown(self) -> None:
        self.clear()
        self._lock.unlock()

    def find_recoverable(self) -> List[Recoverable]:
        out = []
        for fn in sorted(os.listdir(self.folder)):
            if not (fn.startswith("autosave-") and fn.endswith(".umls")):
                continue
            session = fn[len("autosave-"):-len(".umls")]
            if session == self.session:
                continue
            lock = QLockFile(os.path.join(self.folder, f"autosave-{session}.lock"))
            if not lock.tryLock(0):
                continue  # andere Instanz läuft noch
            lock.unlock()
            path = os.path.join(self.folder, fn)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    doc = json.load(fh)
                info = doc.get("autosave", {}) if isinstance(doc, dict) else {}
                name = doc.get("project", {}).get("name", "?")
            except (OSError, ValueError, AttributeError):
                continue
            out.append(Recoverable(path, info.get("original_path"), info.get("timestamp", ""),
                                   name))
        return out

    @staticmethod
    def load(rec: Recoverable):
        with open(rec.path, "r", encoding="utf-8") as fh:
            try:
                doc = json.load(fh)
            except ValueError:
                raise ProjectFileError("Die Sicherung ist beschädigt.") from None
        return project_from_document(doc)

    @staticmethod
    def discard(rec: Recoverable) -> None:
        for p in (rec.path, rec.path[:-5] + ".lock"):
            try:
                os.remove(p)
            except OSError:
                pass
