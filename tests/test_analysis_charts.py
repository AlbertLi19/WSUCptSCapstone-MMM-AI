"""Repeated analysis runs should release charts and assemble one final grid."""
import json
from pathlib import Path
from types import SimpleNamespace

from matplotlib import pyplot as plt
from matplotlib.figure import Figure
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from analysis_scripts import pdf_generator as charts


def test_repeated_analysis_saves_one_grid_and_releases_figures(tmp_path, monkeypatch):
    monkeypatch.setattr(charts, 'PDF_FOLDER', str(tmp_path))
    # Keep the orchestration test fast while exercising every fitting branch.
    names = ('gamma', 'expon', 'chi2', 'cauchy', 'invgauss', 'laplace', 'levy',
             'logistic', 'lognorm', 'maxwell', 'norm', 'rayleigh', 'weibull_min')
    monkeypatch.setattr(charts, 'ss', SimpleNamespace(**{name: norm for name in names}))
    saves = []
    savefig = Figure.savefig

    def save(fig, path, **kwargs):
        saves.append(Path(path).name)
        savefig(fig, path, **{**kwargs, 'dpi': 25})

    monkeypatch.setattr(Figure, 'savefig', save)
    monkeypatch.setattr(charts, '_preview_figure', lambda fig: pytest.fail('Analysis opened a plot window'))
    figures = []
    new_figure = charts._new_figure

    def make_figure(**kwargs):
        fig = new_figure(**kwargs)
        figures.append(fig)
        return fig

    monkeypatch.setattr(charts, '_new_figure', make_figure)
    data = np.linspace(1, 10, 30)
    impurity = pd.DataFrame({name: data for name in charts.COL_NAMES[:3]})
    spacing = pd.DataFrame({'Distance': data})
    initial_figures = plt.get_fignums()
    outputs = []
    for run in range(2):
        charts.fit_and_plot(impurity, spacing, f'run_{run}')
        assert saves.count('Combined_PDF_2x2.png') == run + 1
        assert plt.get_fignums() == initial_figures
        assert all(not fig.axes for fig in figures)
        outputs.append(json.loads((tmp_path / f'run_{run}.json').read_text()))
    assert outputs[0] == outputs[1]


def test_curve_figure_is_closed_when_save_fails(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError('Cannot save chart')

    monkeypatch.setattr(Figure, 'savefig', fail)
    initial_figures = plt.get_fignums()
    with pytest.raises(OSError, match='Cannot save chart'):
        charts.plot_best_pdf_curves(
            np.linspace(1, 10, 30), pd.DataFrame({'dist': ['normal'], 'prob': [100]}),
            save_path=str(tmp_path / 'chart.png'), show=False, n_samples=2)
    assert plt.get_fignums() == initial_figures


def test_nonfinite_pdf_samples_and_overflowing_sum_do_not_reach_plot(monkeypatch, tmp_path):
    class Distribution:
        calls = 0

        def fit(self, data):
            return (0., 1.)

        def pdf(self, x, *params):
            self.calls += 1
            # Invalid parameter perturbations must be rejected; valid large
            # samples must not overflow when the average is computed.
            value = np.inf if self.calls == 1 else 1e307
            return np.full_like(x, value)

    monkeypatch.setattr(charts.ss, 'norm', Distribution())
    verified = []

    def save(fig, *args, **kwargs):
        for line in fig.axes[0].lines:
            assert np.isfinite(line.get_ydata()).all()
        verified.append(True)

    monkeypatch.setattr(Figure, 'savefig', save)
    charts.plot_best_pdf_curves(
        np.linspace(1, 10, 30), pd.DataFrame({'dist': ['normal'], 'prob': [100]}),
        save_path=str(tmp_path / 'chart.png'), show=False, n_samples=100)
    assert verified


def test_rendering_overflow_is_logged_and_replaced_with_notice(monkeypatch, tmp_path):
    notices = []
    saves = []
    monkeypatch.setattr(charts, 'record_analysis_issue', lambda *args: notices.append(args))

    def save(fig, path, **kwargs):
        saves.append(kwargs)
        if len(saves) == 1:
            raise OverflowError('cannot convert float infinity to integer')
        assert 'numerical overflow' in fig.axes[0].texts[0].get_text()

    monkeypatch.setattr(Figure, 'savefig', save)
    charts.plot_best_pdf_curves(
        np.linspace(1, 10, 30), pd.DataFrame({'dist': ['normal'], 'prob': [100]}),
        save_path=str(tmp_path / 'chart.png'), show=False, n_samples=2)
    assert len(saves) == 2
    assert 'bbox_inches' not in saves[1]
    assert isinstance(notices[0][1], OverflowError)


def test_invalid_measurements_and_fit_scores_do_not_poison_valid_results(monkeypatch, tmp_path):
    names = ('gamma', 'expon', 'chi2', 'cauchy', 'invgauss', 'laplace', 'levy',
             'logistic', 'lognorm', 'maxwell', 'norm', 'rayleigh', 'weibull_min')
    invalid_fit = SimpleNamespace(fit=norm.fit, logpdf=lambda data, *params: np.full(len(data), np.inf))
    distributions = {name: invalid_fit for name in names}
    distributions['norm'] = norm
    monkeypatch.setattr(charts, 'ss', SimpleNamespace(**distributions))
    monkeypatch.setattr(charts, 'PDF_FOLDER', str(tmp_path))
    notices = []
    monkeypatch.setattr(charts, 'record_analysis_issue', lambda *args: notices.append(args))
    monkeypatch.setattr(Figure, 'savefig', lambda *args, **kwargs: None)
    values = np.r_[np.linspace(1, 10, 30), np.nan, np.inf, -np.inf]
    impurity = pd.DataFrame({name: values for name in charts.COL_NAMES[:3]})
    counts = charts.fit_and_plot(impurity, pd.DataFrame({'Distance': values}), 'filtered')
    assert counts == {name: {'total': 33, 'skipped': 3} for name in charts.COL_NAMES}
    output = json.loads((tmp_path / 'filtered.json').read_text())
    assert len(output) == 4
    for result in output.values():
        assert result['distribution'] == 'normal'
        assert result['probability'] == 100
        assert np.isfinite(result['pdf']).all()
        assert result['parameters'] == list(norm.fit(values[:30]))
    assert any('non-finite measurements' in note[0] for note in notices)
    assert any('non-finite AIC' in note[0] for note in notices)
