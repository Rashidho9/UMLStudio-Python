import os

import pytest

from tests.conftest import example_files
from umlstudio.export import ExportError, export_pdf, export_png, export_svg


@pytest.mark.parametrize("path", example_files())
def test_export_all_formats(qapp, tmp_path, path):
    from umlstudio.controller import DocumentController
    c = DocumentController()
    c.open(path)
    for d in c.project.diagrams:
        sc = c.scene(d.id)
        first = next(iter(sc.node_items.values()))
        first.setSelected(True)
        base = tmp_path / d.id
        export_png(sc, str(base) + ".png")
        export_svg(sc, str(base) + ".svg", title=d.name)
        export_pdf(sc, str(base) + ".pdf", title=d.name)
        assert open(str(base) + ".png", "rb").read(8) == b"\x89PNG\r\n\x1a\n"
        svg = open(str(base) + ".svg", encoding="utf-8").read()
        assert "<svg" in svg and "</svg>" in svg
        assert open(str(base) + ".pdf", "rb").read(5) == b"%PDF-"
        assert os.path.getsize(str(base) + ".pdf") > 1000
        assert first.isSelected(), "Auswahl wird nach dem Export wiederhergestellt"
        assert not first.export_mode


def test_png_content_not_blank(qapp, tmp_path):
    from PySide6.QtGui import QImage
    from umlstudio.controller import DocumentController
    c = DocumentController()
    c.create_node(c.current_id, "class", 0, 0, name="Kunde")
    out = str(tmp_path / "k.png")
    export_png(c.scene(c.current_id), out, scale=1.0)
    img = QImage(out)
    dark = sum(1 for x in range(0, img.width(), 2) for y in range(0, img.height(), 2)
               if img.pixelColor(x, y).lightness() < 100)
    assert dark > 20


def test_empty_diagram_export_error(ctrl, tmp_path):
    with pytest.raises(ExportError, match="leer"):
        export_png(ctrl.scene(ctrl.current_id), str(tmp_path / "x.png"))
    with pytest.raises(ExportError, match="Zielordner"):
        ctrl.create_node(ctrl.current_id, "class", 0, 0)
        export_pdf(ctrl.scene(ctrl.current_id), str(tmp_path / "nein" / "x.pdf"))
