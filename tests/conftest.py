import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")


@pytest.fixture(scope="session")
def qapp():
    QCoreApplication.setOrganizationName("UMLStudioTests")
    QCoreApplication.setApplicationName("UMLStudioTests")
    app = QApplication.instance() or QApplication([])
    yield app
    from umlstudio.controller import release_clipboard
    release_clipboard()


@pytest.fixture
def ctrl(qapp):
    from umlstudio.controller import DocumentController
    c = DocumentController()
    yield c


def example_files():
    return sorted(os.path.join(EXAMPLES, f) for f in os.listdir(EXAMPLES) if f.endswith(".umls"))
