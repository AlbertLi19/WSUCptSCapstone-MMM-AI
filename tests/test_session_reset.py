"""Reset removes active measurements and charts without deleting saved datasets."""
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from controllers.main_controller import MainController


def load_view(name):
    path = Path(__file__).resolve().parents[1] / 'src/app/views' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(f'reset_test_{name}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_reset_clears_worker_and_analysis_but_preserves_saved_datasets(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    analysis_module = load_view('analysis_view')
    segmentation_module = load_view('segmentation_view')
    monkeypatch.setattr(analysis_module, 'DatabaseHandler', lambda: SimpleNamespace(
        _get_all_distributions=lambda: []))
    monkeypatch.setattr(segmentation_module, 'app_data_path',
                        lambda *parts: str(tmp_path.joinpath(*parts)))
    folders = ('Impurity_Data', 'Impurity_Segmented_Images', 'Ready Images',
               'Combined_Impurity_Data', 'PDF Images')
    for folder in folders:
        directory = tmp_path / folder
        directory.mkdir()
        (directory / 'existing.txt').write_text('preserved' if folder == 'PDF Images' else 'temporary')
    saved = tmp_path / 'PDF Images' / 'previous_dataset.json'
    saved.write_text('{"Size": {"distribution": "normal"}}')
    controller = MainController()
    segmentation = segmentation_module.SegmentationView(main_controller=controller)
    analysis = analysis_module.AnalysisView(main_controller=controller)
    try:
        controller.segmentation_worker.impurity_data = [object()]
        segmentation._images = ['old_image']
        segmentation._image_settings = [object()]
        analysis.pdf_name = 'old_dataset'
        analysis._update_measurement_counts({'Size': {'skipped': 2, 'total': 30}})
        chart = QPixmap(100, 100)
        chart.fill(Qt.white)
        path = tmp_path / 'chart.png'
        chart.save(str(path))
        analysis.display_fitter(str(path))
        analysis.display_fitter2(str(path))
        analysis.show()
        app.processEvents()
        segmentation._reset_application_button.click()
        for _ in range(100):
            app.processEvents()
            if not controller.session_reset_pending:
                break
            QTest.qWait(10)
        assert not controller.session_reset_pending
        assert controller.segmentation_worker.impurity_data == []
        assert segmentation._images == []
        assert segmentation._image_settings == []
        assert analysis.pdf_name == ''
        assert analysis.measurement_counts_label.text() == 'Measurements skipped: — / —'
        assert analysis.measurement_counts_label.toolTip() == ''
        for size in ((600, 400), (1000, 700)):
            analysis.resize(*size)
            app.processEvents()
            for label, expected in ((analysis.analysis_label, 'Waiting for probability plot...'),
                                    (analysis.analysis_label2, 'Waiting for PDF plot...')):
                assert label._source_pixmap.isNull()
                assert label.pixmap() is None or label.pixmap().isNull()
                assert label.text() == expected
        assert saved.read_text() == '{"Size": {"distribution": "normal"}}'
        assert (tmp_path / 'PDF Images' / 'existing.txt').read_text() == 'preserved'
        for folder in folders[:-1]:
            assert not list((tmp_path / folder).iterdir())
        messages = []
        monkeypatch.setattr(analysis_module, 'SettingsDialog', lambda *args: SimpleNamespace(
            exec=lambda: messages.append('segmentation required')))
        assert not analysis._can_generate_analysis()
        assert messages == ['segmentation required']
        # The same widgets can display the next run's results.
        analysis.display_fitter(str(path))
        assert not analysis.analysis_label._source_pixmap.isNull()
    finally:
        controller.close()
        assert controller._segmentation_thread.wait(5000)
        analysis.close()
        segmentation.close()
