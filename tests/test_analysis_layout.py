"""Check probability plots retain equal space and fit after window resizing."""
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5")
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication

# Avoid the unrelated controllers imported eagerly by views/__init__.py.
view_path = Path(__file__).resolve().parents[1] / "src/app/views/analysis_view.py"
spec = importlib.util.spec_from_file_location("analysis_view_layout_test", view_path)
view_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(view_module)


def test_probability_plots_fill_equal_areas_and_resize(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(view_module, "DatabaseHandler", lambda: SimpleNamespace(
        _get_all_distributions=lambda: []
    ))
    window = view_module.AnalysisView()
    sources = []
    for index, (width, height) in enumerate([(1200, 800), (1200, 1000)]):
        source = QPixmap(width, height)
        source.fill(Qt.white)
        path = tmp_path / f"plot{index}.png"
        assert source.save(str(path))
        sources.append(source)
        [window.display_fitter, window.display_fitter2][index](str(path))

    window.show()
    try:
        # Shrink and enlarge repeatedly, including loading before the first show.
        for width, height in [(1200, 800), (800, 600), (1600, 1000), (1200, 800)]:
            window.resize(width, height)
            app.processEvents()
            left, right = window.analysis_label, window.analysis_label2
            assert window.measurement_counts_label.x() > window._generate_analysis_button.geometry().right()
            assert window.measurement_counts_label.geometry().right() < window.analysis_download_button.x()
            assert abs(left.width() - right.width()) <= 1
            assert left.y() == right.y()
            assert left.height() == right.height()
            assert left.width() > window.width() * 0.45
            assert left.height() > window.height() * 0.6
            for label, source in zip((left, right), sources):
                expected = source.scaled(label.contentsRect().size(),
                                         Qt.KeepAspectRatio, Qt.SmoothTransformation)
                assert label.pixmap() is not None
                assert label.pixmap().toImage() == expected.toImage()
    finally:
        window.close()
