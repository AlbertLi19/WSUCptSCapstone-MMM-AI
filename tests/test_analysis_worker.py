"""Analysis must leave the Qt event loop responsive and recover after errors."""
import importlib.util
import os
import threading
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PyQt5.QtCore import QThread, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from controllers.main_controller import MainController, SegmentationWorker

spec = importlib.util.spec_from_file_location(
    'analysis_view_worker_test', Path(__file__).resolve().parents[1] / 'src/app/views/analysis_view.py')
view_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(view_module)


def wait_until(app, predicate):
    for _ in range(300):
        app.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    pytest.fail('Analysis worker did not finish')


def test_analysis_is_queued_responsive_and_recovers(monkeypatch, tmp_path):
    from utility import analysis_diagnostics
    monkeypatch.setattr(analysis_diagnostics, 'app_data_path',
                        lambda *parts: str(tmp_path.joinpath(*parts)))
    app = QApplication.instance() or QApplication([])
    release = threading.Event()
    threads = []
    calls = []

    def analyze(worker, overlay, name):
        threads.append(QThread.currentThread())
        calls.append(name)
        assert release.wait(3), 'UI timer failed to run while analysis was working'
        worker.analysis_progress.emit(4)
        if name == 'failure':
            raise ValueError('Invalid measurements')
        worker.analysis_measurement_counts.emit({'Size': {'total': 40, 'skipped': 0}})
        worker.finished.emit('probabilities.png')
        worker.finished2.emit('curves.png')

    monkeypatch.setattr(SegmentationWorker, '_run_pdf', analyze)
    monkeypatch.setattr(view_module, 'DatabaseHandler', lambda: SimpleNamespace(
        _get_all_distributions=lambda: []))
    errors = []
    monkeypatch.setattr(view_module.QMessageBox, 'warning',
                        lambda *args: errors.append((QThread.currentThread(), args[-1])))
    controller = MainController()
    view = view_module.AnalysisView(main_controller=controller)
    delivered = []
    controller.segmentation_worker.finished.connect(
        lambda path: delivered.append((QThread.currentThread(), path)))
    try:
        for name in ('first', 'failure', 'second'):
            release.clear()
            controller.start_analysis(False, name)
            controller.start_analysis(False, 'duplicate')
            assert controller.analysis_busy
            assert not view._generate_analysis_button.isEnabled()
            assert view._progress_dialog.isVisible()
            view._progress_dialog.reject()  # Escape must not permit reset during a run.
            assert view._progress_dialog.isVisible()
            QTimer.singleShot(30, release.set)
            wait_until(app, lambda: not controller.analysis_busy)
            assert view._generate_analysis_button.isEnabled()
            assert view._progress_dialog is None
            expected = ('Measurements skipped: unavailable' if name == 'failure'
                        else 'Measurements skipped: 0 / 40')
            assert view.measurement_counts_label.text() == expected
        assert calls == ['first', 'failure', 'second']
        assert all(thread == controller._segmentation_thread for thread in threads)
        assert all(thread == app.thread() for thread, _ in delivered + errors)
        assert len(delivered) == 2
        assert errors[0][1].startswith('Invalid measurements')
        log = (tmp_path / 'logs/analysis.log').read_text()
        assert 'Traceback' in log and 'ValueError: Invalid measurements' in log
    finally:
        release.set()
        controller.close()
        assert controller._segmentation_thread.wait(5000)
        view.close()


def test_real_analysis_renders_and_exports_on_worker_thread(monkeypatch, tmp_path):
    import numpy as np
    import pandas as pd
    from scipy.stats import norm
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from controllers import main_controller as controller_module
    from analysis_scripts import pdf_generator as charts

    app = QApplication.instance() or QApplication([])
    for constant in ('COMBINED_IMPURITY_DATA', 'IMPURITY_DATA_FOLDER', 'PDF_FOLDER'):
        monkeypatch.setattr(controller_module, constant, str(tmp_path))
    monkeypatch.setattr(controller_module, 'COMBINED_IMPURITY_DATA', str(tmp_path / 'combined'))
    monkeypatch.setattr(charts, 'PDF_FOLDER', str(tmp_path))
    names = ('gamma', 'expon', 'chi2', 'cauchy', 'invgauss', 'laplace', 'levy',
             'logistic', 'lognorm', 'maxwell', 'norm', 'rayleigh', 'weibull_min')
    monkeypatch.setattr(charts, 'ss', SimpleNamespace(**{name: norm for name in names}))
    data = np.linspace(1, 10, 30)

    def write_measurements(values):
        pd.DataFrame({name: values for name in charts.COL_NAMES[:3]}).to_csv(
            tmp_path / 'image_impurity_measurements.csv', index=False)
        pd.DataFrame({'Distance': values}).to_csv(tmp_path / 'image_coord_spacing.csv', index=False)

    write_measurements(np.r_[data, np.inf, np.nan])
    rendering_threads = []
    savefig = Figure.savefig

    def save(fig, path, **kwargs):
        assert isinstance(fig.canvas, FigureCanvasAgg)
        rendering_threads.append(QThread.currentThread())
        savefig(fig, path, **{**kwargs, 'dpi': 25})

    monkeypatch.setattr(Figure, 'savefig', save)
    monkeypatch.setattr(charts, '_preview_figure', lambda fig: pytest.fail('Opened a GUI chart'))
    monkeypatch.setattr(view_module, 'DatabaseHandler', lambda: SimpleNamespace(
        _get_all_distributions=lambda: []))
    controller = MainController()
    view = view_module.AnalysisView(main_controller=controller)
    errors, completed = [], []
    controller.segmentation_worker.analysis_failed.connect(errors.append)
    controller.segmentation_worker.analysis_progress.connect(
        lambda value: completed.append((value, (tmp_path / 'result.json').exists())))
    try:
        controller.start_analysis(False, 'result')
        wait_until(app, lambda: not controller.analysis_busy)
        assert not errors
        assert len(rendering_threads) == 6  # Four curves, one grid, one probabilities chart.
        assert all(thread == controller._segmentation_thread for thread in rendering_threads)
        assert completed[-1] == (8, True)
        assert (tmp_path / 'Combined_PDF_2x2.png').is_file()
        assert view.measurement_counts_label.text() == 'Measurements skipped: 8 / 128'
        assert 'Distance: 2 / 32 skipped' in view.measurement_counts_label.toolTip()
        # Counts must reflect the next run rather than accumulating.
        write_measurements(data)
        controller.start_analysis(False, 'result_next')
        wait_until(app, lambda: not controller.analysis_busy)
        assert not errors
        assert view.measurement_counts_label.text() == 'Measurements skipped: 0 / 120'
        import json
        assert json.loads((tmp_path / 'result.json').read_text()) == json.loads(
            (tmp_path / 'result_next.json').read_text())
    finally:
        controller.close()
        assert controller._segmentation_thread.wait(5000)
        view.close()
